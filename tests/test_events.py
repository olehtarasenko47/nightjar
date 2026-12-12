import hashlib
import json

from sim import mesh
from sim.engine import Engine, SimPair


def scripted(seed=7):
    p = SimPair(seed)
    log = []
    for i in range(1, 241):
        p.step(1)
        if i == 20:
            p.go_dark()
            mesh.create_bundle(p.on, "A4", "REPORT",
                               {"task_id": "T1", "checkpoint": "CP3", "value": "CONVOY", "grid": "x"})
        if i == 150:
            p.restore()
        if i == 160:
            p.turn("B2", "liar")
        log += p.drain_events()
    return log


def test_seq_unique_increasing_from_one():
    log = scripted()
    seqs = [e["seq"] for e in log]
    assert seqs[0] == 1 and seqs == sorted(set(seqs)) and seqs == list(range(1, len(seqs) + 1))
    for e in log:
        assert e["severity"] in ("info", "ok", "warn", "alert")
        assert e["text"] and "node" in e and "stage" in e


def test_log_is_deterministic():
    h = lambda log: hashlib.sha256(json.dumps(log, sort_keys=True).encode()).hexdigest()
    assert h(scripted()) == h(scripted())


def test_narrates_blackout_courier_and_hq_delivery():
    texts = [e["text"] for e in scripted()]
    assert any("GO DARK" in t for t in texts)
    assert any("picked up" in t and "report" in t for t in texts)
    assert any("reached HQ" in t for t in texts)
    assert any("Backbone restored" in t for t in texts)
    assert any("Operator turned B2" in t for t in texts)


def test_drain_hands_each_event_once_and_caps_at_60():
    e = Engine(7)
    for i in range(100):
        e.emit("x", "", f"event {i}")
    a = e.drain_events()
    b = e.drain_events()
    assert len(a) == 60 and len(b) == 40
    assert [x["seq"] for x in a + b] == list(range(1, 101))
    assert e.drain_events() == []


def test_snapshot_carries_undelivered_events_only():
    p = SimPair(7)
    p.go_dark()
    s1 = p.snapshot()
    s2 = p.snapshot()
    assert [e["seq"] for e in s1["events"]] == [1] and s2["events"] == []
