"""SPEC section 20 scoreboard metrics (optional keys in metrics.on / metrics.off)."""
from sim.engine import SimPair


def full_run(kill=False, spoofs=0):
    p = SimPair(7, autoplay=True)
    while not p.finished:
        p.step(1)
        if kill and p.t == 380:
            p.kill_hq()
        if spoofs and p.t in (100, 140, 180)[:spoofs]:
            p.spoof("TASKING")
    return p


def test_metric_keys_and_types():
    p = SimPair(7, autoplay=True)
    p.step(370)                      # before the scripted HQ loss at t=380
    m = p.snapshot()["metrics"]["on"]
    assert isinstance(m["forged_rejected"], int) and m["forged_rejected"] == 1   # the scripted spoof at t=60
    assert isinstance(m["graded"], int) and m["graded"] > 15
    assert isinstance(m["audit"], int) and m["audit"] > 15
    assert set(m["overload"]) == {"processed", "flagged"}
    assert m["overload"]["processed"] >= m["graded"] - 2
    assert 0 < m["overload"]["flagged"] < m["overload"]["processed"]
    assert "accuracy_post_hq_loss" not in m, "only present once HQ has been lost"


def test_post_hq_loss_accuracy_appears_after_kill():
    m = full_run(kill=True).snapshot()["metrics"]
    assert m["on"]["accuracy_post_hq_loss"] >= 0.8
    assert m["off"]["accuracy_post_hq_loss"] == 0.0


def test_forged_rejected_counts_spoofs():
    p = full_run(spoofs=3)
    assert p.on.metrics()["forged_rejected"] == 3 + 1       # plus the scripted spoof
    assert p.on.metrics()["overload"]["flagged"] >= 3


def test_audit_counts_audit_events_only():
    p = full_run()
    kinds = {"processing", "assessment", "evidence", "eject", "trust", "dispute", "authority", "forged"}
    expected = sum(e.kind in kinds for e in p.on.events)
    assert p.on.events and p.on.metrics()["audit"] >= expected


def test_flagged_includes_tampered_and_contradicted_reports():
    p = full_run()
    assert any(k[1] == "A3" or k[1] == "B2" for k in p.on.flagged)
