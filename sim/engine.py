"""Engine (one run) and SimPair (trust ON and OFF in lockstep)."""
from . import config as C
from . import crypto, snapshot, world
from .models import Node

CELL_IDS = [f"{c}{i}" for c in "ABC" for i in range(1, 5)]


class Engine:
    def __init__(self, seed=C.SEED, trust_on=True):
        self.seed = seed
        self.trust_on = trust_on
        self.t = 0
        self.blackout = False
        self.ground = world.Ground(seed)
        self.nodes = self._build_nodes()
        self.events = []
        self.packets = []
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
        way = world.courier_waypoints()
        add("K1", "courier", "", False, way[0])
        add("K2", "courier", "", False, way[3])
        for n in nodes.values():
            n.trust = {m: [1.0, 1.0] for m in nodes if m != n.id}
        return nodes

    def step(self, n=1):
        for _ in range(n):
            self.t += 1

    # --- commands (M1 fills in the effects) ---
    def go_dark(self):
        self.blackout = True

    def restore(self):
        self.blackout = False

    def turn(self, node, behaviour):
        if node in self.nodes and node != "HQ":
            self.nodes[node].behaviour = behaviour

    def links(self):
        out = []
        ids = list(self.nodes)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                na, nb = self.nodes[a], self.nodes[b]
                if (na.x - nb.x) ** 2 + (na.y - nb.y) ** 2 <= C.RADIO_RANGE ** 2:
                    out.append({"a": a, "b": b, "kind": "radio", "active": True})
        for lead in ("A1", "B1", "C1"):
            out.append({"a": "HQ", "b": lead, "kind": "backbone", "active": not self.blackout})
        return out

    def metrics(self):
        return {"accuracy_rolling": 0.0, "accuracy_total": 0.0, "delivery_ratio": 0.0,
                "median_delay_s": 0, "ejected": [], "time_to_eject": {}}

    def snapshot(self, speed=1):
        return snapshot.build(self, {"on": self.metrics(), "off": self.metrics()},
                              mode="single", speed=speed)


class SimPair:
    """Trust ON and OFF engines from the same seed, stepped in lockstep."""

    def __init__(self, seed=C.SEED):
        self.seed = seed
        self.speed = 1
        self.view_mode = "on"
        self.on = Engine(seed, True)
        self.off = Engine(seed, False)

    @property
    def t(self):
        return self.on.t

    def step(self, n=1):
        self.on.step(n)
        self.off.step(n)

    def command(self, cmd: dict) -> dict:
        name = cmd.get("cmd")
        if name == "go_dark":
            self.on.go_dark(); self.off.go_dark()
        elif name == "restore":
            self.on.restore(); self.off.restore()
        elif name == "turn":
            self.on.turn(cmd["node"], cmd["behaviour"]); self.off.turn(cmd["node"], cmd["behaviour"])
        elif name == "view":
            if cmd.get("value") in ("on", "off"):
                self.view_mode = cmd["value"]
        elif name == "speed":
            self.speed = int(cmd.get("value", 1))
        elif name == "reset":
            seed = cmd.get("seed")
            speed, view = self.speed, self.view_mode
            self.__init__(int(seed) if seed is not None else self.seed)
            self.speed, self.view_mode = speed, view
        else:
            return {"ok": False, "error": f"unknown cmd {name!r}"}
        return {"ok": True}

    def snapshot(self):
        eng = self.on if self.view_mode == "on" else self.off
        return snapshot.build(eng, {"on": self.on.metrics(), "off": self.off.metrics()},
                              mode="pair", speed=self.speed)
