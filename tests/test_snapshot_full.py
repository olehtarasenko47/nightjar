"""Test 9: every key of SPEC section 9 (plus Amendment 1) on frames from a full scripted run."""
import json

from sim.engine import SimPair

NODE = {"id": str, "x": (int, float), "y": (int, float), "role": str, "cluster": str, "leader": bool,
        "state": str, "truth_behaviour": str, "trust_hq": (int, float), "trust_consensus": (int, float),
        "ejected": bool, "store": int, "online": bool}
PACKET = {"id": str, "from": str, "to": str, "type": str, "sent": int, "arrive": int, "tampered": bool,
          "encrypted": bool}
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
        assert lk["tech"] in ("BLE / Wi-Fi Direct", "LoRa", "sneakernet")
    for p in snap["packets"]:
        typed(p, PACKET)
        assert p["from"] in ids and p["to"] in ids and p["arrive"] >= p["sent"]
        assert p["type"] in ("TASKING", "REPORT", "ASSESSMENT", "RECEIPT", "ACK", "REVOCATION")
    assert len(snap["events"]) <= 60
    for e in snap["events"]:
        typed(e, EVENT)
        assert e["severity"] in ("info", "ok", "warn", "alert") and e["seq"] >= 1
    assert snap["cycle"]["stage"] in STAGES and set(snap["cycle"]["counts"]) == STAGES
    assert snap["authority"]["hq"] in ("up", "down") and snap["authority"]["assessor"] in ids
    assert len(snap["assessments"]) <= 8
    for a in snap["assessments"]:
        typed(a, ASSESS)
        assert a["assessor"] in ids and a["evidence"]
        for ev in a["evidence"]:
            typed(ev, {"author": str, "value": str, "weight": (int, float), "grade": str, "note": str})
            assert ev["author"] in ids and ev["value"] in ("CLEAR", "PATROL", "CONVOY")
            assert len(ev["grade"]) == 2 and ev["grade"][0] in "ABCDEF" and ev["grade"][1] in "123456"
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


def test_frames_stay_valid_through_hq_loss_offline_and_spoof():
    p = SimPair(7, autoplay=True)
    for i in range(540):
        p.step(1)
        if i == 50:
            p.node_offline("C2")
        if i == 90:
            p.spoof("ASSESSMENT")
        if i == 150:
            p.node_online("C2")
        if i == 380:
            p.kill_hq()
        check(p.snapshot())
    snap = p.snapshot()
    assert snap["authority"] == {"hq": "down", "assessor": "A1"}


def test_evidence_weights_reflect_trust_and_caps():
    p = SimPair(7, autoplay=True)
    p.step(300)
    rows = p.snapshot()["assessments"]
    on = [a for a in rows if a["task_id"] == "T6"][0]
    liar = [ev for ev in on["evidence"] if ev["author"] == "B2"]
    if liar:
        assert liar[0]["value"] != on["value"] and "contradicts" in liar[0]["note"]
    for a in rows:
        ev = a["evidence"]
        total = sum(e["weight"] for e in ev)
        for cl in {e["author"][0] for e in ev}:
            assert sum(e["weight"] for e in ev if e["author"][0] == cl) <= 1.0 + 5e-3, "cluster cap"
        if len(ev) > 2:
            # SPEC 5.1 clips at 40% of the pre-clip total and renormalises once, so allow a little more
            assert max(e["weight"] for e in ev) <= 0.5 * total, "author share cap"
