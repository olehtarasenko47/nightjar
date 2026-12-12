"""Stretch: couriers steer around checkpoints a CONVOY assessment flags (flag off by default)."""
import math

from sim import config as C
from sim import world
from sim.engine import Engine, SimPair
from sim.routing import closest


def test_flag_is_off_by_default_and_changes_nothing():
    assert C.COURIER_DETOUR is False
    p = SimPair(7, autoplay=True)
    p.step(300)
    assert "routes" not in p.snapshot()
    a, b = SimPair(7, autoplay=True), SimPair(7, autoplay=True)
    b.set_detour(False)
    a.step(300); b.step(300)
    assert a.snapshot(drain=False) == b.snapshot(drain=False)


def run_detouring(seed=7, until=540):
    p = SimPair(seed, autoplay=True)
    p.set_detour(True)
    frames = []
    while p.t < until:
        p.step(1)
        frames.append((p.t, p.snapshot(drain=False)))
    return p, frames


def test_routes_in_snapshot_and_they_stay_clear_of_flagged_checkpoints():
    p, frames = run_detouring()
    detours = [(t, r) for t, s in frames for r in s["routes"] if r["detour"]]
    assert detours, "a CONVOY assessment should have steered at least one courier"
    for t, r in detours:
        assert r["avoiding"] and len(r["points"]) >= 3
        for cp in r["avoiding"]:
            c = world.CHECKPOINTS[cp]
            for a, b in zip(r["points"][1:], r["points"][2:]):     # legs after the current position
                q = closest(a, b, c)
                assert math.hypot(q[0] - c[0], q[1] - c[1]) >= C.DETOUR_R - 1, (t, r)
    texts = [e.text for e in p.on.events if "detours around" in e.text]
    assert texts and all("CONVOY" in t for t in texts)


def test_a_detouring_courier_still_arrives_and_blackout_delivery_survives():
    eng = Engine(7, True)
    eng.detour = True
    eng.step(15)
    eng.go_dark()
    from sim import mesh
    b = mesh.create_bundle(eng, "A4", "REPORT", {"task_id": "T1", "checkpoint": "CP1", "value": "PATROL", "grid": "x"})
    while b.id not in eng.nodes["HQ"].store and eng.t < 200:
        eng.step(1)
    assert b.id in eng.nodes["HQ"].store, "detouring must not strand reports"


def test_detouring_does_not_hurt_the_story():
    p, _ = run_detouring()
    m = p.on.metrics()
    assert m["accuracy_total"] >= 0.8 and set(m["ejected"]) <= {"A3", "B2", "C3"}
    assert p.off.metrics()["accuracy_total"] <= 0.65


def test_command_toggles_the_flag():
    p = SimPair(7)
    assert p.command({"cmd": "detour", "value": True})["ok"] and p.on.detour and p.off.detour
    p.step(2)
    assert "routes" in p.snapshot()
    p.command({"cmd": "detour", "value": False})
    assert "routes" not in p.snapshot()
