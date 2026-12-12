import pytest

from sim import mesh
from sim.engine import Engine, SimPair


def run_to(e, t):
    while e.t < t and not e.finished:
        e.step(1)


def test_offline_node_stops_exchanging_and_resyncs_on_return():
    eng = Engine(7, True, end=900)
    run_to(eng, 20)
    assert eng.node_offline("A2")
    held = len(eng.nodes["A2"].store)
    run_to(eng, 140)
    assert len(eng.nodes["A2"].store) == held, "an offline node must not receive anything"
    assert all("A2" not in (l["a"], l["b"]) for l in eng.links())
    assert len(eng.nodes["A1"].store) > held + 5
    assert eng.node_online("A2")
    run_to(eng, 160)
    assert len(eng.nodes["A2"].store) > held + 5, "coming back online re-syncs from neighbours"
    assert any("back online" in e.text for e in eng.events)


def test_offline_cell_does_not_report_and_flag_is_in_snapshot():
    p = SimPair(7)
    p.step(2)
    assert p.node_offline("B3")
    p.step(60)
    snap = p.snapshot()
    assert next(n for n in snap["nodes"] if n["id"] == "B3")["online"] is False
    assert all(n["online"] for n in snap["nodes"] if n["id"] != "B3")
    assert not any(b.author == "B3" for b in p.on.nodes["B1"].store.values())


def test_commands_validate_and_are_idempotent():
    p = SimPair(7)
    assert p.command({"cmd": "offline", "node": "ZZ"})["ok"] is False
    assert p.command({"cmd": "offline", "node": "HQ"})["ok"] is True       # HQ may drop off and return
    assert p.command({"cmd": "online", "node": "HQ"})["ok"] is True
    p.kill_hq()
    assert p.command({"cmd": "online", "node": "HQ"})["ok"] is False       # but a killed HQ stays dead
    assert p.command({"cmd": "offline", "node": "C2"})["ok"] is True
    assert p.command({"cmd": "offline", "node": "C2"})["ok"] is True
    p.step(1)
    assert [e["text"] for e in p.drain_events() if e["kind"] == "offline"].count(
        "C2 went offline: radio off, it stops exchanging bundles") == 1
    assert p.command({"cmd": "online", "node": "C2"})["ok"] is True


def test_in_flight_packets_to_a_node_that_goes_offline_are_dropped_cleanly():
    eng = Engine(7, True)
    run_to(eng, 30)
    for _ in range(40):
        eng.step(1)
        dst = [p.dst for p, _, _ in eng.inflight if p.dst.startswith("A")]
        if dst:
            eng.node_offline(dst[0])
            break
    run_to(eng, 120)
    assert eng.ejected == {}


@pytest.mark.parametrize("node", ["A2", "B1", "C4", "K1"])
def test_going_offline_and_back_never_ejects_an_honest_node(node):
    eng = Engine(7, True, end=900)
    run_to(eng, 50)
    eng.node_offline(node)
    run_to(eng, 250)
    eng.node_online(node)
    run_to(eng, 520)
    assert eng.ejected == {}, eng.ejected


def test_offline_courier_stops_carrying_during_blackout():
    eng = Engine(7, True)
    run_to(eng, 10)
    eng.go_dark()
    eng.node_offline("K1")
    eng.node_offline("K2")
    b = mesh.create_bundle(eng, "A4", "REPORT", {"task_id": "T1", "checkpoint": "CP1", "value": "PATROL", "grid": "x"})
    run_to(eng, 120)
    assert b.id not in eng.nodes["HQ"].store
    eng.node_online("K1")
    eng.node_online("K2")
    run_to(eng, 240)               # the report lives 240 s, so it must arrive before t=250
    assert b.id in eng.nodes["HQ"].store


def test_offline_leader_cuts_its_cluster_off_but_not_the_rest():
    eng = Engine(7, True)
    run_to(eng, 60)
    eng.node_offline("B1")
    b = mesh.create_bundle(eng, "C4", "REPORT", {"task_id": "T1", "checkpoint": "CP4", "value": "PATROL", "grid": "x"})
    run_to(eng, 80)
    assert b.id in eng.nodes["HQ"].store and b.id not in eng.nodes["B3"].store
