"""Operator commands in odd orders must not crash or eject honest nodes (scenario off)."""
import json

import pytest

from sim.engine import Engine, SimPair


def run_to(e, t):
    while e.t < t and not e.finished:
        e.step(1)


@pytest.mark.parametrize("node", ["A1", "A2", "B3", "B4", "C1", "C4", "K1", "K2"])
@pytest.mark.parametrize("behaviour", ["liar", "tamperer", "sleeper"])
def test_turning_any_node_never_ejects_an_honest_one(node, behaviour):
    eng = Engine(7, True, end=900)
    run_to(eng, 100)
    eng.turn(node, behaviour)
    run_to(eng, 330)
    assert set(eng.ejected) <= {node}, f"honest nodes ejected: {eng.ejected}"
    json.dumps(eng.snapshot())


def test_courier_as_liar_and_tamperer_is_harmless_to_accuracy():
    for behaviour in ("liar", "tamperer"):
        p = SimPair(7)
        p.step(50)
        p.turn("K1", behaviour)
        p.step(490)
        assert set(p.on.ejected) <= {"K1"}
        assert p.on.metrics()["accuracy_total"] >= 0.8


def test_restore_without_go_dark_and_double_go_dark_are_noops():
    p = SimPair(7)
    p.restore()
    p.go_dark()
    p.go_dark()
    p.step(30)
    p.restore()
    p.restore()
    p.step(30)
    kinds = [e["text"] for e in p.drain_events() if e["kind"] == "blackout"]
    assert kinds == ["GO DARK: backbone links down, radio and couriers only", "Backbone restored"]
    assert not p.snapshot()["blackout"]


def test_restore_mid_run_resumes_backbone_delivery():
    p = SimPair(7)
    p.step(20)
    p.go_dark()
    p.step(60)
    p.restore()
    n = p.on.metrics()["delivery_ratio"]
    p.step(120)
    assert p.on.metrics()["delivery_ratio"] >= n and p.on.metrics()["delivery_ratio"] > 0.9


def test_reset_mid_run_starts_clean_and_keeps_settings():
    p = SimPair(7, autoplay=True)
    p.set_speed(6)
    p.set_view("off")
    p.step(300)
    p.drain_events()
    p.command({"cmd": "reset", "seed": 9})
    assert p.t == 0 and p.seed == 9 and not p.finished
    assert p.speed == 6 and p.view_mode == "off" and p.autoplay
    snap = p.snapshot()
    assert snap["t"] == 0 and snap["events"] == [] and snap["assessments"] == []
    p.step(5)
    assert [e["seq"] for e in p.drain_events()][:1] == [1]
    p.reset()
    assert p.seed == 9 and p.t == 0


def test_reset_after_run_finished_allows_a_new_run():
    p = SimPair(7, autoplay=True)
    p.step(600)
    assert p.finished
    p.reset()
    p.step(10)
    assert p.t == 10 and not p.finished


def test_go_dark_during_an_ejection_still_completes_it():
    eng = Engine(7, True, end=900)
    run_to(eng, 150)
    eng.turn("B2", "liar")
    while "B2" not in eng.nodes["C1"].revo_sigs and eng.t < 500:
        eng.step(1)
    assert eng.t < 500, "no ejection was proposed"
    eng.go_dark()
    run_to(eng, eng.t + 150)
    assert "B2" in eng.ejected
    assert all("B2" in n.revoked for n in eng.nodes.values() if n.id != "B2")
    assert set(eng.ejected) == {"B2"}


def test_blackout_causes_no_false_ejections_from_drop_checks():
    eng = Engine(7, True, end=900)
    run_to(eng, 40)
    eng.go_dark()
    run_to(eng, 300)
    eng.restore()
    run_to(eng, 500)
    assert eng.ejected == {}


def test_bad_commands_are_rejected_not_crashed():
    p = SimPair(7)
    assert p.command({"cmd": "turn", "node": "ZZ", "behaviour": "liar"})["ok"] is False
    assert p.command({"cmd": "turn", "node": "HQ", "behaviour": "liar"})["ok"] is False
    assert p.command({"cmd": "turn", "node": "B2", "behaviour": "wizard"})["ok"] is False
    assert p.command({"cmd": "nope"})["ok"] is False
    assert p.command({"cmd": "turn", "node": "B2", "behaviour": "liar"})["ok"] is True
