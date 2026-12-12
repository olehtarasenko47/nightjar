"""Test 9: every key of SPEC section 9 (plus Amendment 1) on frames from a full scripted run."""
import json

from sim.engine import SimPair

NODE = {"id": str, "x": (int, float), "y": (int, float), "role": str, "cluster": str, "leader": bool,
        "state": str, "truth_behaviour": str, "trust_hq": (int, float), "trust_consensus": (int, float),
        "ejected": bool, "store": int}
PACKET = {"id": str, "from": str, "to": str, "type": str, "sent": int, "arrive": int, "tampered": bool}
EVENT = {"seq": int, "t": int, "kind": str, "stage": str, "text": str, "node": str, "severity": str}
ASSESS = {"task_id": str, "checkpoint": str, "value": str, "confidence": (int, float), "grade": str,
          "correct": bool, "rev": int}
METRIC = {"accuracy_rolling": (int, float), "accuracy_total": (int, float),
          "delivery_ratio": (int, float), "median_delay_s": (int, float), "ejected": list,
          "time_to_eject": dict}
STAGES = {"direction", "collection", "processing", "analysis", "dissemination", "feedback"}


def typed(d, spec):
    for k, t in spec.items():
        assert k in d, f"missing key {k}"
        assert isinstance(d[k], t) and not (t is int and isinstance(d[k], bool)), f"{k}: {d[k]!r}"


def check(snap):
    assert snap["v"] == 1 and isinstance(snap["t"], int) and snap["speed"] in (1, 3, 6)
    assert isinstance(snap["blackout"], bool) and snap["mode"] in ("pair", "single")
    assert snap["world"]["w"] == 1000 and snap["world"]["h"] == 700
    assert len(snap["world"]["checkpoints"]) == 6
    for cp in snap["world"]["checkpoints"]:
        assert cp["truth"] in ("CLEAR", "PATROL", "CONVOY") and {"id", "x", "y"} <= set(cp)
    assert len(snap["nodes"]) == 15
    for n in snap["nodes"]:
        typed(n, NODE)
        assert n["state"] in ("ok", "doubt", "hostile", "ejected")
        assert n["truth_behaviour"] in ("honest", "liar", "tamperer", "sleeper")
        assert 0 <= n["trust_hq"] <= 1 and 0 <= n["trust_consensus"] <= 1
    ids = {n["id"] for n in snap["nodes"]}
    for lk in snap["links"]:
        assert lk["kind"] in ("radio", "backbone") and isinstance(lk["active"], bool)
        assert lk["a"] in ids and lk["b"] in ids
    for p in snap["packets"]:
        typed(p, PACKET)
        assert p["from"] in ids and p["to"] in ids and p["arrive"] >= p["sent"]
        assert p["type"] in ("TASKING", "REPORT", "ASSESSMENT", "RECEIPT", "ACK", "REVOCATION")
    assert len(snap["events"]) <= 60
    for e in snap["events"]:
        typed(e, EVENT)
        assert e["severity"] in ("info", "ok", "warn", "alert") and e["seq"] >= 1
    assert snap["cycle"]["stage"] in STAGES and set(snap["cycle"]["counts"]) == STAGES
    assert len(snap["assessments"]) <= 8
    for a in snap["assessments"]:
        typed(a, ASSESS)
        for badge in ("mode_on", "mode_off"):
            if badge in a:
                assert set(a[badge]) == {"value", "correct"}
    for side in ("on", "off"):
        typed(snap["metrics"][side], METRIC)
    assert len(json.dumps(snap)) < 30_000


def test_every_frame_of_a_scripted_run_validates():
    p = SimPair(7, autoplay=True)
    seen_packets = seen_events = seen_badges = tampered = 0
    seqs = []
    for i in range(540):
        p.step(1)
        if i == 60:
            p.go_dark()
        if i == 200:
            p.restore()
        snap = p.snapshot()
        check(snap)
        seen_packets += len(snap["packets"])
        seen_events += len(snap["events"])
        seen_badges += sum("mode_on" in a and "mode_off" in a for a in snap["assessments"])
        tampered += sum(x["tampered"] for x in snap["packets"])
        seqs += [e["seq"] for e in snap["events"]]
        assert snap["blackout"] == (60 <= i < 200)
    assert seen_packets and seen_events and seen_badges and tampered
    assert seqs == list(range(1, len(seqs) + 1))


def test_pair_view_switch_keeps_schema():
    p = SimPair(7, autoplay=True)
    p.step(250)
    p.set_view("off")
    check(p.snapshot())
    p.set_view("on")
    check(p.snapshot())
