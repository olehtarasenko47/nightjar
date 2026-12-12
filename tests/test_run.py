import json

from sim.engine import SimPair
from sim.record import record


def test_run_stops_cleanly_at_540():
    p = SimPair(7, autoplay=True)
    p.step(1000)
    assert p.t == 540 and p.finished
    p.step(10)
    assert p.t == 540
    snap = p.snapshot()
    assert snap["t"] == 540 and len(json.dumps(snap)) < 30_000


def test_record_writes_one_snapshot_per_second(tmp_path):
    out = tmp_path / "run.jsonl"
    record(7, str(out))
    lines = [json.loads(x) for x in out.read_text().splitlines()]
    assert [s["t"] for s in lines] == list(range(541))
    seqs = [e["seq"] for s in lines for e in s["events"]]
    assert seqs == list(range(1, len(seqs) + 1))


def test_story_is_narrated_in_every_stage():
    p = SimPair(7, autoplay=True)
    p.go_dark()
    log = []
    for i in range(540):
        p.step(1)
        if i == 120:
            p.restore()
        log += p.drain_events()
    kinds = {e["kind"] for e in log}
    assert {"tasking", "report", "processing", "assessment", "ack", "courier", "delivery",
            "evidence", "eject", "turn", "blackout", "trust"} <= kinds
    stages = {e["stage"] for e in log}
    assert {"direction", "collection", "processing", "analysis", "feedback"} <= stages
    assert any(e["kind"] == "assessment" and "weights" in e.get("why", "") for e in log)
    snap = p.snapshot()
    for a in snap["assessments"]:
        assert {"task_id", "checkpoint", "value", "confidence", "grade", "correct", "rev"} <= set(a)
        assert "mode_on" in a or "mode_off" in a
    assert snap["metrics"]["on"]["ejected"] and not snap["metrics"]["off"]["ejected"]
