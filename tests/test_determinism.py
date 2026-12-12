import hashlib
import json

from sim.engine import Engine, SimPair


def digest(snap):
    return hashlib.sha256(json.dumps(snap, sort_keys=True).encode()).hexdigest()


def run(seed):
    e = Engine(seed)
    e.step(200)
    return digest(e.snapshot())


def test_same_seed_same_snapshot():
    assert run(7) == run(7)


def test_different_seed_differs():
    assert run(7) != run(8)


def test_pair_deterministic_with_commands():
    def go():
        p = SimPair(7)
        p.step(60)
        p.command({"cmd": "go_dark"})
        p.step(140)
        return digest(p.snapshot())
    assert go() == go()
