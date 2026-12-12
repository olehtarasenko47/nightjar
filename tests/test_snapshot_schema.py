import json

from sim.engine import Engine, SimPair

TOP = {"v", "t", "speed", "blackout", "mode", "world", "nodes", "links", "packets",
       "events", "cycle", "assessments", "metrics"}
NODE = {"id", "x", "y", "role", "cluster", "leader", "state", "truth_behaviour",
        "trust_hq", "trust_consensus", "ejected", "store"}
METRIC = {"accuracy_rolling", "accuracy_total", "delivery_ratio", "median_delay_s",
          "ejected", "time_to_eject"}


def check(snap):
    assert TOP <= set(snap) and snap["v"] == 1
    assert len(snap["nodes"]) == 15
    for n in snap["nodes"]:
        assert NODE <= set(n)
        assert n["state"] in ("ok", "doubt", "hostile", "ejected")
        assert 0 <= n["x"] <= 1000 and 0 <= n["y"] <= 700
    assert {"w", "h", "checkpoints"} <= set(snap["world"])
    for cp in snap["world"]["checkpoints"]:
        assert {"id", "x", "y", "truth"} <= set(cp)
    for link in snap["links"]:
        assert {"a", "b", "kind", "active"} <= set(link) and link["kind"] in ("radio", "backbone")
    assert {"stage", "counts"} <= set(snap["cycle"])
    for side in ("on", "off"):
        assert METRIC <= set(snap["metrics"][side])
    assert len(snap["events"]) <= 60 and len(snap["assessments"]) <= 8
    assert len(json.dumps(snap)) < 30_000


def test_snapshot_schema_pair():
    p = SimPair(7)
    check(p.snapshot())
    p.step(5)
    check(p.snapshot())


def test_snapshot_schema_engine():
    check(Engine(7).snapshot())


def test_layout():
    snap = Engine(7).snapshot()
    pos = {n["id"]: (n["x"], n["y"]) for n in snap["nodes"]}
    assert pos["HQ"] == (500, 350)
    d = lambda a, b: ((pos[a][0] - pos[b][0]) ** 2 + (pos[a][1] - pos[b][1]) ** 2) ** 0.5
    assert min(d("A1", "B1"), d("A1", "C1"), d("B1", "C1")) > 300
    assert pos["A1"][0] < 500 and pos["A1"][1] < 350      # north-west
    assert pos["B1"][0] > 500 and pos["B1"][1] < 350      # north-east
    assert pos["C1"][1] > 350                              # south


def test_clusters_only_linked_by_backbone_and_couriers():
    eng = Engine(7)
    cells = [n for n in eng.nodes.values() if n.role == "cell"]
    for a in cells:
        assert ((a.x - 500) ** 2 + (a.y - 350) ** 2) ** 0.5 > 170          # HQ out of radio range
        for b in cells:
            if a.cluster != b.cluster:
                assert ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5 > 300
    kinds = {(l["a"], l["b"]) for l in eng.links() if l["kind"] == "radio"}
    assert not any("HQ" in pair and not any(x.startswith("K") for x in pair) for pair in kinds)
