"""Write one snapshot per sim second to JSONL: python -m sim.record --seed 7 --out recorded/golden.jsonl"""
import argparse
import json
import os

from .engine import SimPair


def record(seed, out, autoplay=True):
    pair = SimPair(seed, autoplay=autoplay)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    n = 0
    with open(out, "w") as f:
        f.write(json.dumps(pair.snapshot(), separators=(",", ":")) + "\n")
        while not pair.finished:
            pair.step(1)
            f.write(json.dumps(pair.snapshot(), separators=(",", ":")) + "\n")
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="recorded/golden.jsonl")
    ap.add_argument("--manual", action="store_true", help="no scripted attackers")
    a = ap.parse_args()
    n = record(a.seed, a.out, not a.manual)
    print(f"wrote {n + 1} snapshots to {a.out}")


if __name__ == "__main__":
    main()
