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


def pair_hashes(seed):
    out = {}
    p = SimPair(seed, autoplay=True)
    for t in (200, 540):
        p.step(t - p.t)
        for view in ("on", "off"):
            p.set_view(view)
            out[(t, view)] = digest(p.snapshot(drain=False))
    out["events"] = digest([e.to_dict() for e in p.on.events])
    out["offevents"] = digest([e.to_dict() for e in p.off.events])
    return out


def test_scripted_run_identical_at_200_and_540_in_both_modes():
    a, b = pair_hashes(7), pair_hashes(7)
    assert a == b
    assert a[(200, "on")] != a[(200, "off")] and a[(540, "on")] != a[(200, "on")]


def test_recording_is_reproducible(tmp_path):
    from sim.record import record
    record(7, str(tmp_path / "a.jsonl"))
    record(7, str(tmp_path / "b.jsonl"))
    assert (tmp_path / "a.jsonl").read_bytes() == (tmp_path / "b.jsonl").read_bytes()
