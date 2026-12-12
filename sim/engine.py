"""Engine (one run) and SimPair (trust ON and OFF in lockstep)."""
from . import config as C
from . import crypto, mesh, snapshot, world
from .models import Event, Node

CELL_IDS = [f"{c}{i}" for c in "ABC" for i in range(1, 5)]


class Engine:
    def __init__(self, seed=C.SEED, trust_on=True):
        self.seed = seed
        self.trust_on = trust_on
        self.t = 0
        self.blackout = False
        self.ground = world.Ground(seed)
        self.nodes = self._build_nodes()
        self.events = []        # activity log, newest last (capped)
        self.event_seq = 0
        self.delivered_seq = 0  # highest seq already drained by GLUE
        self.arrived = set()    # (bundle_id, place) first-arrival bookkeeping
        self.packets = []       # recent packets, for the snapshot
        self.inflight = []      # (Packet, Bundle) not yet delivered
        self.pkt_n = 0
        self.evidence_seen = set()
        self.assessments = []
        self.cycle_counts = {k: 0 for k in ("direction", "collection", "processing",
                                            "analysis", "dissemination", "feedback")}
        self.cycle_stage = "direction"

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
            n.trust = {m: [1.0, 1.0] for m in nodes if m != n.id}
        return nodes

    def emit(self, kind, stage, text, node="", severity="info", why=""):
        self.event_seq += 1
        self.events.append(Event(self.t, kind, stage, text, node, severity, self.event_seq, why))
        del self.events[:-1000]

    def drain_events(self, limit=60):
        """Undelivered events (oldest first, at most `limit`) as dicts; marks them delivered."""
        out = [e for e in self.events if e.seq > self.delivered_seq][:limit]
        if out:
            self.delivered_seq = out[-1].seq
        return [e.to_dict() for e in out]

    def on_receive(self, node, bundle):
        """Hook for the intel cycle (M2): a node just accepted a bundle."""

    def step(self, n=1):
        for _ in range(n):
            self.t += 1
            mesh.move_couriers(self)
            mesh.deliver(self)
            mesh.exchange(self)
            mesh.expire(self)

    def go_dark(self):
        if not self.blackout:
            self.blackout = True
            self.emit("blackout", "", "GO DARK: backbone links down, radio and couriers only", severity="warn")

    def restore(self):
        if self.blackout:
            self.blackout = False
            self.emit("blackout", "", "Backbone restored", severity="info")

    def turn(self, node, behaviour):
        if node in self.nodes and node != "HQ":
            self.nodes[node].behaviour = behaviour
            self.emit("turn", "", f"Operator turned {node}: now behaving as {behaviour}",
                      node=node, severity="warn" if behaviour != "honest" else "info")

    def links(self):
        out = []
        for a, b in mesh.radio_pairs(self):
            out.append({"a": a, "b": b, "kind": "radio", "active": True})
        for lead in mesh.LEADERS:
            out.append({"a": "HQ", "b": lead, "kind": "backbone", "active": not self.blackout})
        return out

    def metrics(self):
        return {"accuracy_rolling": 0.0, "accuracy_total": 0.0, "delivery_ratio": 0.0,
                "median_delay_s": 0, "ejected": [], "time_to_eject": {}}

    def snapshot(self, speed=1, drain=True):
        events = self.drain_events() if drain else []
        return snapshot.build(self, {"on": self.metrics(), "off": self.metrics()},
                              mode="single", speed=speed, events=events)


class SimPair:
    """Trust ON and OFF engines from the same seed, stepped in lockstep."""

    def __init__(self, seed=C.SEED):
        self.seed = seed
        self.speed = 1
        self.view_mode = "on"
        self.autoplay = False
        self.on = Engine(seed, True)
        self.off = Engine(seed, False)

    @property
    def t(self):
        return self.on.t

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

    def reset(self, seed=None):
        speed, view, auto = self.speed, self.view_mode, self.autoplay
        self.__init__(int(seed) if seed is not None else self.seed)
        self.speed, self.view_mode, self.autoplay = speed, view, auto

    def node_ids(self):
        return list(self.on.nodes)

    def step(self, n=1):
        self.on.step(n)
        self.off.step(n)

    def command(self, cmd: dict) -> dict:
        name = cmd.get("cmd")
        if name == "go_dark":
            self.go_dark()
        elif name == "restore":
            self.restore()
        elif name == "turn":
            self.turn(cmd["node"], cmd["behaviour"])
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
        return snapshot.build(eng, {"on": self.on.metrics(), "off": self.off.metrics()},
                              mode="pair", speed=self.speed, events=events)
