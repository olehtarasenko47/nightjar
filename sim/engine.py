"""Engine (one run) and SimPair (trust ON and OFF in lockstep)."""
import random

from . import config as C
from . import crypto, intel, mesh, scenario, snapshot, trust, world
from .models import Event, Node

CELL_IDS = [f"{c}{i}" for c in "ABC" for i in range(1, 5)]
BEHAVIOURS = ("honest", "liar", "tamperer", "sleeper")
STAGES = ("direction", "collection", "processing", "analysis", "dissemination", "feedback")


class Engine:
    def __init__(self, seed=C.SEED, trust_on=True, scripted=False, end=C.SCENARIO_LEN):
        self.seed = seed
        self.trust_on = trust_on
        self.end = end
        self.t = 0
        self.blackout = False
        self.dark_until = 0          # drop checks are suspended until this tick
        self.scripted = False
        self.ground = world.Ground(seed)
        self.rng_mesh = random.Random(f"{seed}:mesh")
        self.events = []        # activity log, newest last (capped)
        self.event_seq = 0
        self.delivered_seq = 0  # highest seq already drained by GLUE
        self.arrived = set()    # (bundle_id, place) first-arrival bookkeeping
        self.packets = []       # recent packets, for the snapshot
        self.inflight = []      # (Packet, Bundle) not yet delivered
        self.pkt_n = 0
        self.evidence_seen = set()
        self.tasks = {}         # HQ's task table
        self.assess = {}        # task_id -> latest published assessment record
        self.report_delays = []
        self.reports_created = 0
        self.ejected = {}       # node -> tick the first revocation quorum formed
        self.cycle_counts = {k: 0 for k in STAGES}
        self.cycle_stage = "direction"
        self.cell_pos = world.cell_positions()
        self.nodes = self._build_nodes()
        if scripted:
            scenario.apply(self)

    def _build_nodes(self):
        nodes = {}
        pos = world.cell_positions()

        def add(nid, role, cluster, leader, xy):
            n = Node(nid, role, cluster, leader, xy[0], xy[1])
            n.sk, n.pk = crypto.make_keypair(self.seed, nid)
            nodes[nid] = n

        add("HQ", "hq", "", False, world.HQ_POS)
        for nid in CELL_IDS:
            add(nid, "cell", nid[0], nid.endswith("1"), pos[nid])
        self.couriers, start = mesh.make_couriers()
        add("K1", "courier", "", False, start["K1"])
        add("K2", "courier", "", False, start["K2"])
        for n in nodes.values():
            n.trust = {m: [C.INIT_A, C.INIT_B] for m in nodes if m != n.id}
        return nodes

    @property
    def finished(self):
        return self.t >= self.end

    def emit(self, kind, stage, text, node="", severity="info", why=""):
        self.event_seq += 1
        self.events.append(Event(self.t, kind, stage, text, node, severity, self.event_seq, why))
        del self.events[:-1000]
        if stage in self.cycle_counts:
            self.cycle_stage = stage

    def drain_events(self, limit=60):
        """Undelivered events (oldest first, at most `limit`) as dicts; marks them delivered."""
        out = [e for e in self.events if e.seq > self.delivered_seq][:limit]
        if out:
            self.delivered_seq = out[-1].seq
        return [e.to_dict() for e in out]

    def on_receive(self, node, bundle):
        intel.on_receive(self, node, bundle)

    def step(self, n=1):
        """Advance up to n ticks; the run stops cleanly at `end`."""
        for _ in range(n):
            if self.finished:
                break
            self.t += 1
            mesh.move_couriers(self)
            scenario.tick(self)
            mesh.deliver(self)
            intel.tick(self)
            if self.trust_on:
                trust.tick(self)
            mesh.exchange(self)
            mesh.expire(self)

    def go_dark(self):
        if not self.blackout:
            self.blackout = True
            self.emit("blackout", "", "GO DARK: backbone links down, radio and couriers only", severity="warn")

    def restore(self):
        if self.blackout:
            self.blackout = False
            self.dark_until = self.t + C.DROP_CHECK_AFTER + C.ACK_EVERY
            self.emit("blackout", "", "Backbone restored", severity="info")

    def turn(self, node, behaviour):
        """Operator command: the node behaves as `behaviour` from now (a sleeper flips now)."""
        if node in self.nodes and node != "HQ" and behaviour in BEHAVIOURS:
            n = self.nodes[node]
            n.behaviour, n.active_from = behaviour, self.t
            self.emit("turn", "", f"Operator turned {node}: now behaving as {behaviour}",
                      node=node, severity="warn" if behaviour != "honest" else "info")

    def set_scripted(self, flag):
        if flag and not self.scripted:
            scenario.apply(self)
        elif not flag and self.scripted:
            scenario.clear(self)

    def links(self):
        out = [{"a": a, "b": b, "kind": "radio", "active": True} for a, b in mesh.radio_pairs(self)]
        for lead in mesh.LEADERS:
            out.append({"a": "HQ", "b": lead, "kind": "backbone", "active": not self.blackout})
        return out

    def metrics(self):
        return intel.metrics(self)

    def snapshot(self, speed=1, drain=True):
        events = self.drain_events() if drain else []
        rows = snapshot.assessment_rows(self, self, None) if self.trust_on else snapshot.assessment_rows(self, None, self)
        return snapshot.build(self, {"on": self.metrics(), "off": self.metrics()}, mode="single",
                              speed=speed, events=events, assessments=rows)


class SimPair:
    """Trust ON and OFF engines from the same seed, stepped in lockstep."""

    def __init__(self, seed=C.SEED, autoplay=False, end=C.SCENARIO_LEN):
        self.seed = seed
        self.end = end
        self.speed = 1
        self.view_mode = "on"
        self.autoplay = autoplay
        self.on = Engine(seed, True, autoplay, end)
        self.off = Engine(seed, False, autoplay, end)

    @property
    def t(self):
        return self.on.t

    @property
    def finished(self):
        return self.on.finished

    def step(self, n=1):
        self.on.step(n)
        self.off.step(n)

    # Method names used by GLUE's adapter
    def go_dark(self):
        self.on.go_dark(); self.off.go_dark()

    def restore(self):
        self.on.restore(); self.off.restore()

    def turn(self, node, behaviour):
        self.on.turn(node, behaviour); self.off.turn(node, behaviour)

    def set_view(self, value):
        if value in ("on", "off"):
            self.view_mode = value

    def set_speed(self, value):
        self.speed = int(value)

    def set_autoplay(self, flag):
        self.autoplay = bool(flag)
        self.on.set_scripted(self.autoplay)
        self.off.set_scripted(self.autoplay)

    def reset(self, seed=None):
        speed, view, auto, end = self.speed, self.view_mode, self.autoplay, self.end
        self.__init__(int(seed) if seed is not None else self.seed, auto, end)
        self.speed, self.view_mode = speed, view

    def node_ids(self):
        return list(self.on.nodes)

    def command(self, cmd: dict) -> dict:
        name = cmd.get("cmd")
        if name == "go_dark":
            self.go_dark()
        elif name == "restore":
            self.restore()
        elif name == "turn":
            node, beh = cmd.get("node"), cmd.get("behaviour")
            if node not in self.on.nodes or node == "HQ":
                return {"ok": False, "error": f"cannot turn {node!r}"}
            if beh not in BEHAVIOURS:
                return {"ok": False, "error": f"unknown behaviour {beh!r}"}
            self.turn(node, beh)
        elif name == "view":
            self.set_view(cmd.get("value"))
        elif name == "speed":
            self.set_speed(cmd.get("value", 1))
        elif name == "autoplay":
            self.set_autoplay(cmd.get("value", True))
        elif name == "reset":
            self.reset(cmd.get("seed"))
        else:
            return {"ok": False, "error": f"unknown cmd {name!r}"}
        return {"ok": True}

    def drain_events(self, limit=60):
        """Undelivered events from the trust-ON engine (the narrated run), oldest first."""
        return self.on.drain_events(limit)

    def snapshot(self, drain=True):
        """Section 9 snapshot. With drain=True `events` carries the undelivered events (max 60)."""
        eng = self.on if self.view_mode == "on" else self.off
        events = self.drain_events() if drain else []
        return snapshot.build(eng, {"on": self.on.metrics(), "off": self.off.metrics()}, mode="pair",
                              speed=self.speed, events=events,
                              assessments=snapshot.assessment_rows(eng, self.on, self.off))
