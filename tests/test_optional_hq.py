"""SPEC section 20: HQ is a convenience, not a dependency."""
import pytest

from sim.engine import Engine, SimPair

ATTACKERS = {"A3", "B2", "C3"}


def run_with_kill(seed, kill_at=380):
    p = SimPair(seed, autoplay=True)
    log, acc = [], []
    while not p.finished:
        p.step(1)
        if p.t == kill_at:
            p.kill_hq()
        log += p.drain_events()
        if p.t > kill_at:
            acc.append(p.on.metrics()["accuracy_total"])
    return p, log, acc


def test_leader_takes_over_after_30s_and_accuracy_holds():
    p, log, acc = run_with_kill(7)
    snap = p.snapshot()
    assert snap["authority"] == {"hq": "down", "assessor": "A1"}
    take = [e for e in log if e["kind"] == "authority" and "takes over" in e["text"]]
    assert len(take) == 1 and take[0]["node"] == "A1" and 380 < take[0]["t"] <= 380 + 45
    silent = int(take[0]["text"].split("for ")[1].split(" s")[0])
    assert silent >= 30, "takeover only after 30 s of silence from the last word heard"
    assert min(acc) >= 0.8 and acc[-1] >= 0.8
    assert set(p.on.ejected) <= ATTACKERS
    post = [a for a in snap["assessments"] if a["assessor"] == "A1"]
    assert post, "the new assessor must publish assessments"
    assert snap["metrics"]["on"]["accuracy_post_hq_loss"] >= 0.8


def test_takeover_is_audited_and_hq_is_offline():
    p, log, _ = run_with_kill(7)
    texts = [e["text"] for e in log if e["kind"] == "authority"]
    assert any("KILL HQ" in t for t in texts) and any("takes over" in t for t in texts)
    hq = next(n for n in p.snapshot()["nodes"] if n["id"] == "HQ")
    assert hq["online"] is False
    links = p.snapshot()["links"]
    assert all(l["tech"] == "LoRa" and l["active"] for l in links if l["kind"] == "backbone")


def test_other_nodes_reverify_the_new_assessor():
    p, log, _ = run_with_kill(7)
    ass = [b for b in p.on.nodes["C1"].store.values() if b.type == "ASSESSMENT" and b.author == "A1"]
    assert ass, "assessments by the new assessor must reach other clusters"
    assert p.on.nodes["C1"].judged


def test_no_takeover_while_hq_is_alive_or_during_blackout():
    p = SimPair(7, autoplay=True)
    log = []
    while not p.finished:
        p.step(1)
        log += p.drain_events()
    assert not [e for e in log if "takes over" in e["text"] and e["t"] < 380]
    q = SimPair(7)
    q.step(30)
    q.go_dark()
    q.step(150)
    assert q.on.assessor == "HQ"


def test_centralised_off_mode_gets_no_assessments_after_hq_loss():
    p, _, _ = run_with_kill(7)
    assert p.off.assessor == "HQ"
    assert p.on.metrics()["accuracy_post_hq_loss"] > p.off.metrics()["accuracy_post_hq_loss"] == 0.0


@pytest.mark.parametrize("seed", range(10))
def test_hq_loss_never_ejects_an_honest_node(seed):
    p, _, acc = run_with_kill(seed)
    assert set(p.on.ejected) <= ATTACKERS
    assert acc[-1] >= 0.8


def test_next_leader_takes_over_if_the_first_is_offline():
    eng = Engine(7, True)
    while eng.t < 100:
        eng.step(1)
    eng.node_offline("A1")
    eng.kill_hq()
    while eng.t < 200:
        eng.step(1)
    assert eng.assessor == "B1"
