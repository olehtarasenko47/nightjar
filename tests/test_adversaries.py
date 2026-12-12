"""SPEC section 11 tests 4 to 8. Thresholds are tuned in sim/config.py, never here."""
import pytest

from sim.engine import Engine, SimPair
from sim import trust

DEMO_SEED = 7


def run_until(eng, t):
    while eng.t < t and not eng.finished:
        eng.step(1)


def tamper_events(eng):
    return [e for e in eng.events if e.kind == "evidence" and "altered" in e.text]


def test_tamper_detected():
    eng = Engine(DEMO_SEED, True, scripted=True)
    run_until(eng, 100)
    first = None
    while eng.t < 100 + 200 and first is None:
        eng.step(1)
        ev = tamper_events(eng)
        if ev:
            first = ev[0].t
    assert first is not None, "A3 never altered anything"
    assert all(e.node == "A3" for e in tamper_events(eng)), "evidence must name the tamperer"
    run_until(eng, first + 90)
    honest = [n for n in eng.nodes.values() if n.id not in ("A3",) and n.role != "courier"]
    assert any(trust.score(n, "A3") < 0.35 for n in honest)


def test_liar_ejected():
    eng = Engine(DEMO_SEED, True, end=900)
    run_until(eng, 150)
    eng.turn("B2", "liar")
    run_until(eng, 150 + 120)
    assert "B2" in eng.ejected and eng.ejected["B2"] <= 270
    others = [n for n in eng.nodes.values() if n.id != "B2"]
    assert all("B2" in n.revoked for n in others), "revocation must reach every node"
    sigs = eng.nodes["HQ"].revo_sigs["B2"]
    assert len(sigs) >= 2 and "B2" not in sigs


def test_sleeper_ejected():
    eng = Engine(DEMO_SEED, True, scripted=True, end=900)
    run_until(eng, 329)
    before = [trust.score(n, "C3") for n in eng.nodes.values() if n.role == "cell" and n.id != "C3"]
    assert sum(before) / len(before) > 0.7
    run_until(eng, 330 + 240)
    assert "C3" in eng.ejected and eng.ejected["C3"] <= 570
    assert "C3" in eng.nodes[eng.assessor].revoked      # HQ itself is dead by t=380 in the script


@pytest.mark.parametrize("seed", range(20))
def test_no_false_ejection(seed):
    eng = Engine(seed, True)
    run_until(eng, 540)
    assert eng.ejected == {}, f"seed {seed} ejected honest nodes {eng.ejected}"


def accuracy(seed):
    p = SimPair(seed, autoplay=True)
    while not p.finished:
        p.step(1)
    return p.on.metrics()["accuracy_total"], p.off.metrics()["accuracy_total"]


def test_on_beats_off_demo_seed():
    on, off = accuracy(DEMO_SEED)
    assert on >= 0.8 and off <= 0.65, (on, off)


def test_on_beats_off_across_seeds():
    wins = 0
    for seed in range(20):
        on, off = accuracy(seed)
        wins += on - off >= 0.15
    assert wins >= 15, wins


TURNED_AT = {"A3": 100, "B2": 150, "C3": 330}


@pytest.mark.parametrize("seed", [7, 3, 11])
def test_every_scripted_attacker_is_ejected_within_120s_of_turning(seed):
    """Autoplay run with the scripted blackout (200-320) and HQ loss (380) in it."""
    p = SimPair(seed, autoplay=True, end=700)
    run_until(p.on, 700)
    run_until(p.off, 700)
    times = p.on.metrics()["time_to_eject"]
    assert set(times) == set(TURNED_AT), f"honest node ejected or attacker missed: {times}"
    for node, took in times.items():
        assert took <= 120, f"{node} took {took} s"
    assert sum(times.values()) / len(times) <= 120
