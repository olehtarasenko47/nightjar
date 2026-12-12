"""Optional-HQ edge cases: odd command orders must not crash or eject honest nodes."""
import json

import pytest

from sim.engine import Engine, SimPair

ATTACKERS = {"A3", "B2", "C3"}


def run_to(e, t):
    while e.t < t and not e.finished:
        e.step(1)


def clean(p):
    json.dumps(p.snapshot(drain=False))
    assert set(p.on.ejected) <= ATTACKERS, p.on.ejected


def test_kill_hq_twice_is_one_event():
    p = SimPair(7, autoplay=True)
    p.step(100)
    p.kill_hq()
    p.kill_hq()
    p.step(60)
    texts = [e.text for e in p.on.events]
    assert sum("KILL HQ" in t for t in texts) == 1
    assert sum("takes over" in t for t in texts) == 1
    assert p.snapshot()["authority"]["assessor"] == "A1"
    clean(p)


def test_kill_hq_twice_with_a_takeover_between():
    p = SimPair(7, autoplay=True)
    p.step(100)
    p.kill_hq()
    p.step(60)
    p.kill_hq()
    p.step(100)
    assert p.on.assessor == "A1" and p.on.kill_t == 100
    clean(p)


def test_spoof_while_hq_is_down_is_still_rejected():
    p = SimPair(7, autoplay=True)
    p.step(100)
    p.kill_hq()
    p.step(60)
    before = p.on.forged_rejected
    for kind in ("ASSESSMENT", "TASKING", "ASSESSMENT"):
        p.spoof(kind)
        p.step(5)
    assert p.on.forged_rejected == before + 3
    assert p.on.assessor == "A1"
    assert not [b for n in p.on.nodes.values() for b in n.store.values() if b.body.get("task_id", "").startswith("T9")]
    clean(p)


def test_spoof_claiming_to_be_the_new_assessor_is_rejected_too():
    from sim import crypto, mesh
    from sim.models import Bundle, bundle_id
    eng = Engine(7, True)
    run_to(eng, 100)
    eng.kill_hq()
    run_to(eng, 160)
    sk, _ = crypto.make_keypair(7, "OUTSIDER")
    body = {"task_id": "T901", "checkpoint": "CP1"}
    b = Bundle(bundle_id("A1", "TASKING", body, eng.t), "TASKING", "A1", eng.t, 240, body, "")
    b.sig = crypto.sign(sk, b.signed_text())
    assert mesh.receive(eng, "OUTSIDER", eng.nodes["B1"], b) is False
    assert eng.forged_rejected == 1


@pytest.mark.parametrize("node", ["HQ", "A1", "B1", "C1", "K1", "K2"])
def test_offline_then_online_for_hq_leaders_and_couriers(node):
    eng = Engine(7, True, scripted=True, end=700)
    run_to(eng, 60)
    assert eng.node_offline(node)
    run_to(eng, 150)
    assert eng.node_online(node)
    run_to(eng, 700)
    assert set(eng.ejected) <= ATTACKERS, eng.ejected
    json.dumps(eng.snapshot())


def test_hq_offline_briefly_hands_over_and_hq_returns_as_a_plain_node():
    eng = Engine(7, True, end=700)
    run_to(eng, 60)
    eng.node_offline("HQ")
    run_to(eng, 120)
    assert eng.assessor == "A1"
    eng.node_online("HQ")
    run_to(eng, 300)
    assert eng.assessor == "A1" and eng.nodes["HQ"].online
    assert eng.ejected == {}
    assert len({b.id for b in eng.nodes["HQ"].store.values() if b.type == "ASSESSMENT" and b.author == "A1"}) >= 2


def test_killed_hq_cannot_be_brought_back():
    eng = Engine(7, True)
    run_to(eng, 20)
    eng.kill_hq()
    assert eng.node_online("HQ") is False and eng.nodes["HQ"].online is False


def test_reset_during_takeover_restarts_cleanly():
    p = SimPair(7, autoplay=True)
    p.step(150)
    p.kill_hq()
    p.step(20)                                   # silent, takeover not yet happened
    p.reset()
    assert p.t == 0 and p.on.hq_up and p.on.assessor == "HQ" and not p.on.authorities - {"HQ"}
    p.step(200)
    assert p.on.assessor == "HQ" and set(p.on.ejected) <= ATTACKERS
    p.kill_hq()
    p.step(40)
    p.reset(5)
    assert p.seed == 5 and p.snapshot()["authority"] == {"hq": "up", "assessor": "HQ"}


def test_reset_right_after_takeover():
    p = SimPair(7, autoplay=True)
    p.step(100)
    p.kill_hq()
    p.step(45)
    assert p.on.assessor == "A1"
    p.reset()
    snap = p.snapshot()
    assert snap["authority"] == {"hq": "up", "assessor": "HQ"} and snap["t"] == 0
    assert all(n["online"] for n in snap["nodes"])


def test_go_dark_during_takeover_defers_it_until_restore_and_never_double_assesses():
    eng = Engine(7, True, end=900)
    run_to(eng, 100)
    eng.kill_hq()
    run_to(eng, 115)                              # 15 s of silence
    eng.go_dark()
    run_to(eng, 300)
    assert eng.assessor == "HQ", "no takeover while the leaders cannot tell blackout from HQ loss"
    eng.restore()
    run_to(eng, 420)
    assert eng.assessor == "A1"
    take = [e for e in eng.events if "takes over" in e.text]
    assert len(take) == 1
    assert eng.ejected == {} or set(eng.ejected) <= ATTACKERS


def test_go_dark_just_after_takeover_keeps_the_new_assessor_working():
    eng = Engine(7, True, scripted=False, end=900)
    run_to(eng, 100)
    eng.kill_hq()
    run_to(eng, 140)
    assert eng.assessor == "A1"
    eng.go_dark()
    run_to(eng, 260)
    eng.restore()
    run_to(eng, 420)
    assert eng.assessor == "A1" and eng.ejected == {}
    assert any(a["assessor"] == "A1" for a in eng.assess.values())


def test_go_dark_and_restore_around_a_scripted_kill():
    p = SimPair(7, autoplay=True)
    p.step(370)
    p.go_dark()
    p.step(40)                                    # HQ dies at 380 inside this new blackout
    p.restore()
    p.step(160)
    assert p.on.assessor == "A1"
    clean(p)
