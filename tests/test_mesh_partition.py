import pytest

from sim import mesh
from sim.engine import Engine


def author_report(eng, node):
    body = {"task_id": "Tx", "checkpoint": "CP1", "value": "PATROL", "grid": "x"}
    return mesh.create_bundle(eng, node, "REPORT", body)


@pytest.mark.parametrize("trust_on", [True, False])
@pytest.mark.parametrize("src", ["A4", "B3", "C2"])
@pytest.mark.parametrize("offset", [0, 17, 34, 51, 68, 85, 100])
def test_report_crosses_blackout_via_courier(src, offset, trust_on):
    eng = Engine(7, trust_on)
    eng.step(5 + offset)
    eng.go_dark()
    b = author_report(eng, src)
    start = eng.t
    assert all(not l["active"] for l in eng.links() if l["kind"] == "backbone")
    for _ in range(120):
        eng.step(1)
        if b.id in eng.nodes["HQ"].store:
            break
    assert b.id in eng.nodes["HQ"].store, f"{src} report not at HQ by t+{eng.t - start}"


def test_clusters_isolated_from_each_other_without_couriers_near():
    eng = Engine(7)
    eng.go_dark()
    b = author_report(eng, "A4")
    eng.step(3)
    # radio inside the cluster works at once; HQ cannot have it yet
    assert b.id in eng.nodes["A1"].store
    assert b.id not in eng.nodes["HQ"].store
    assert b.id not in eng.nodes["B1"].store


def test_backbone_delivers_when_up():
    eng = Engine(7)
    b = author_report(eng, "A4")
    eng.step(12)
    assert b.id in eng.nodes["HQ"].store
