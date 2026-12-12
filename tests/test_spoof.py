import pytest

from sim import mesh
from sim.engine import Engine, SimPair


@pytest.mark.parametrize("kind", ["TASKING", "ASSESSMENT"])
def test_forged_bundle_is_rejected_with_an_audit_event(kind):
    p = SimPair(7)
    p.step(20)
    p.drain_events()
    p.command({"cmd": "spoof", "kind": kind})
    log = p.drain_events()
    forged = [e for e in log if e["kind"] == "forged"]
    assert len(forged) == 1
    e = forged[0]
    assert kind in e["text"] and "forged" in e["text"] and e["severity"] == "alert"
    assert "signature does not match" in e["why"] and e["node"] == "A1"
    assert p.snapshot()["metrics"]["on"]["forged_rejected"] == 1
    victim = p.on.nodes["A1"]
    assert not any(b.body.get("task_id", "").startswith("T9") for b in victim.store.values())


def test_forged_bundle_never_spreads_or_changes_trust():
    eng = Engine(7, True)
    eng.step(20)
    for _ in range(3):
        eng.spoof("ASSESSMENT")
    eng.step(60)
    assert eng.forged_rejected == 3
    assert not [b for n in eng.nodes.values() for b in n.store.values() if b.body.get("task_id", "").startswith("T9")]
    assert "OUTSIDER" not in eng.nodes["A1"].trust
    assert eng.ejected == {}


def test_spoof_targets_leaders_in_turn():
    eng = Engine(7, True)
    for _ in range(3):
        eng.spoof("TASKING")
    nodes = [e.node for e in eng.events if e.kind == "forged"]
    assert nodes == ["A1", "B1", "C1"]


def test_validly_signed_bundle_from_a_non_assessor_is_rejected():
    eng = Engine(7, True)
    eng.step(5)
    b = mesh.create_bundle(eng, "B2", "ASSESSMENT",
                           {"task_id": "T1", "checkpoint": "CP1", "value": "CLEAR", "confidence": 0.9,
                            "grade": "A1", "rev": 1, "reports": []})
    b = b.copy()
    assert mesh.receive(eng, "B2", eng.nodes["B1"], b) is False
    forged = [e for e in eng.events if e.kind == "forged"]
    assert forged and "not an authorised assessor" in forged[-1].text


def test_trust_off_accepts_the_forgery_which_is_the_point():
    eng = Engine(7, False)
    eng.step(20)
    eng.spoof("TASKING")
    assert eng.forged_rejected == 0
    assert any(b.body.get("task_id", "").startswith("T9") for b in eng.nodes["A1"].store.values())


def test_bad_spoof_kind_is_an_error():
    assert SimPair(7).command({"cmd": "spoof", "kind": "REPORT"})["ok"] is False


def test_scripted_run_includes_a_spoof_at_t60_that_is_rejected():
    p = SimPair(7, autoplay=True)
    log = []
    for _ in range(59):
        p.step(1)
        log += p.drain_events()
    assert p.on.forged_rejected == 0
    for _ in range(2):
        p.step(1)
        log += p.drain_events()
    assert p.on.forged_rejected == 1 and p.off.forged_rejected == 0
    forged = [e for e in log if e["kind"] == "forged"]
    assert len(forged) == 1 and forged[0]["t"] == 60
    assert "forged ASSESSMENT claiming to be HQ" in forged[0]["text"]
    p.step(479)
    assert p.snapshot()["metrics"]["on"]["forged_rejected"] == 1
    assert set(p.on.ejected) <= {"A3", "B2", "C3"}
