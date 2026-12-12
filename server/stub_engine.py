"""Stub engine: schema-valid static data (section 9), 15 nodes, ticking t."""
import math

CLUSTERS = {
    "A": [("A1", 150, 140), ("A2", 80, 220), ("A3", 210, 230), ("A4", 120, 90)],
    "B": [("B1", 850, 140), ("B2", 780, 220), ("B3", 900, 230), ("B4", 880, 80)],
    "C": [("C1", 500, 600), ("C2", 420, 640), ("C3", 580, 640), ("C4", 500, 670)],
}
CHECKPOINTS = [
    ("CP1", 120, 300, "CLEAR"), ("CP2", 500, 120, "PATROL"),
    ("CP3", 840, 300, "CONVOY"), ("CP4", 300, 520, "CLEAR"),
    ("CP5", 700, 520, "PATROL"), ("CP6", 500, 480, "CLEAR"),
]
TRUTH = {"A3": "tamperer", "B2": "liar", "C3": "sleeper"}
STAGES = ["direction", "collection", "processing", "analysis",
          "dissemination", "feedback"]


class StubEngine:
    def __init__(self, seed=None):
        self.seed = 7 if seed is None else seed
        self.t = 0
        self.speed = 1
        self.blackout = False
        self.view = "on"
        self.autoplay = False
        self.behaviour = dict(TRUTH)
        self.events = []
        self.nodes = [("HQ", 500, 350, "hq", "-")]
        for cl, members in CLUSTERS.items():
            for nid, x, y in members:
                self.nodes.append((nid, x, y, "cell", cl))
        self.nodes += [("K1", 0, 0, "courier", "-"), ("K2", 0, 0, "courier", "-")]

    # engine protocol
    def step(self, n):
        for _ in range(n):
            self.t += 1
            if self.t % 10 == 0:
                self._event("direction", "info", f"stub tasking issued at T+{self.t}")

    def go_dark(self):
        self.blackout = True
        self._event("direction", "alert", "GO DARK: backbone disabled")

    def restore(self):
        self.blackout = False
        self._event("direction", "info", "backbone restored")

    def turn(self, node, behaviour):
        self.behaviour[node] = behaviour
        self._event("collection", "warn", f"{node} turned {behaviour}")

    def set_view(self, view):
        self.view = view

    def set_speed(self, v):
        self.speed = v

    def set_autoplay(self, flag):
        self.autoplay = flag


    def node_ids(self):
        return [n[0] for n in self.nodes]

    # internals
    def _event(self, stage, severity, text):
        self.events.append({"t": self.t, "kind": "info", "stage": stage,
                            "text": text, "node": "HQ", "severity": severity})
        del self.events[:-12]

    def _courier(self, k):
        a = self.t / 20.0 + (math.pi if k else 0)
        return 500 + 300 * math.cos(a), 350 + 220 * math.sin(a)

    def snapshot(self):
        t = self.t
        nodes = []
        for nid, x, y, role, cl in self.nodes:
            if role == "courier":
                x, y = self._courier(nid == "K2")
            beh = self.behaviour.get(nid, "honest")
            trust = 0.15 if beh in ("liar", "tamperer") else 0.9
            state = "ok" if trust >= .6 else "doubt" if trust >= .35 else "hostile"
            nodes.append({"id": nid, "x": round(x, 1), "y": round(y, 1),
                          "role": role, "cluster": cl,
                          "leader": nid in ("A1", "B1", "C1"), "state": state,
                          "truth_behaviour": beh, "trust_hq": trust,
                          "trust_consensus": trust, "ejected": False,
                          "store": (t // 5 + len(nid)) % 9})
        links = []
        for members in CLUSTERS.values():
            ids = [m[0] for m in members]
            for i in range(1, len(ids)):
                links.append({"a": ids[0], "b": ids[i], "kind": "radio", "active": True})
            links.append({"a": "HQ", "b": ids[0], "kind": "backbone",
                          "active": not self.blackout})
        sent = t - t % 3
        packets = [{"id": f"p{sent}", "from": "A2", "to": "A1", "type": "REPORT",
                    "sent": sent, "arrive": sent + 2, "tampered": False}]
        return {
            "v": 1, "t": t, "speed": self.speed, "blackout": self.blackout,
            "mode": "pair",
            "world": {"w": 1000, "h": 700, "checkpoints": [
                {"id": i, "x": x, "y": y, "truth": tr} for i, x, y, tr in CHECKPOINTS]},
            "nodes": nodes, "links": links, "packets": packets,
            "events": self.events[-12:],
            "cycle": {"stage": STAGES[(t // 5) % 6],
                      "counts": {s: t // 10 + i for i, s in enumerate(STAGES)}},
            "assessments": [{"task_id": "T1", "checkpoint": "CP3", "value": "CONVOY",
                             "confidence": 0.91, "grade": "A1", "correct": True,
                             "rev": 1,
                             "mode_on": {"value": "CONVOY", "correct": True},
                             "mode_off": {"value": "CLEAR", "correct": False}}],
            "metrics": {
                "on": {"accuracy_rolling": 0.92, "accuracy_total": 0.88,
                       "delivery_ratio": 0.81, "median_delay_s": 24,
                       "ejected": [], "time_to_eject": {}},
                "off": {"accuracy_rolling": 0.5, "accuracy_total": 0.55,
                        "delivery_ratio": 0.80, "median_delay_s": 25,
                        "ejected": [], "time_to_eject": {}}},
        }
