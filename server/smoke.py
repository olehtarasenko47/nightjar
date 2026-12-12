"""Smoke test: start the app, read 20 frames from /ws, post every command.

Run: python server/smoke.py [--full]   (exit code 0 = pass; --full replays golden at 1x and 3x too)
"""
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent.parent
KEYS = {"v", "t", "speed", "blackout", "mode", "world", "nodes", "links", "packets",
        "events", "cycle", "assessments", "metrics"}
fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def post(base, body):
    req = urllib.request.Request(base + "/cmd", json.dumps(body).encode(),
                                 {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def frames(ws, n):
    return [json.loads(ws.recv(timeout=5)) for _ in range(n)]


class Timeline:
    """Tracks when blackout starts/ends and when HQ goes down, in whole sim seconds."""

    def __init__(self):
        self.dark_start = self.dark_end = self.hq_down = None

    def update(self, f):
        t = int(f["t"])
        if f["blackout"] and self.dark_start is None:
            self.dark_start = t
        if not f["blackout"] and self.dark_start is not None and self.dark_end is None:
            self.dark_end = t
        if (f.get("authority") or {}).get("hq") == "down" and self.hq_down is None:
            self.hq_down = t

    def check(self, label):
        def inside(v, lo, hi):
            return v is not None and lo <= v <= hi
        print(f"{label}: blackout {self.dark_start}..{self.dark_end}, HQ down at {self.hq_down}")
        check(inside(self.dark_start, 200, 202), f"{label}: blackout starts t=200..202")
        check(inside(self.dark_end, 318, 322), f"{label}: blackout ends t=318..322")
        check(inside(self.hq_down, 380, 382), f"{label}: HQ down t=380..382")


def restart_frame(ws):
    """First frame of a freshly restarted run (skips frames queued before the restart)."""
    while True:
        f = json.loads(ws.recv(timeout=5))
        if f["t"] < 5:
            return f


def attackers(frame):
    return {n["id"]: n["truth_behaviour"] for n in frame["nodes"] if n["truth_behaviour"] != "honest"}


def manual_mode(ws, cmd, base):
    """autoplay false: restart with no scripted attackers; 200 sim s at 6x stay clean."""
    cmd({"cmd": "speed", "value": 6})
    cmd({"cmd": "replay", "name": "_smoke"})          # autoplay must also clear a replay
    cmd({"cmd": "autoplay", "value": False})
    f = restart_frame(ws)
    check(attackers(f) == {} and f["t"] < 5, "autoplay false restarts at t=0 with no attackers")
    with urllib.request.urlopen(base + "/health", timeout=5) as r:
        h = json.load(r)
    check(h["autoplay"] is False and h["mode"] == "live" and h["speed"] == 6, f"health reports autoplay false {h}")
    ejected, bad, dark = set(), {}, False
    while f["t"] < 200:
        f = json.loads(ws.recv(timeout=5))
        dark = dark or f["blackout"]
        ejected |= set(f["metrics"]["on"]["ejected"]) | set(f["metrics"]["off"]["ejected"])
        ejected |= {n["id"] for n in f["nodes"] if n["ejected"]}
        bad.update(attackers(f))
    print(f"manual: t={f['t']} ejected {sorted(ejected)} attackers {bad}")
    check(not ejected, "autoplay false: nothing ejected by t=200")
    check(not bad, "autoplay false: no attacker active by t=200")
    check(not dark, "autoplay false: no scripted go dark")


def story(ws, cmd, base):
    """Full scripted 540 s run at 6x (about 10 s wall): the section 17 outcome."""
    cmd({"cmd": "speed", "value": 6})
    cmd({"cmd": "autoplay", "value": True})
    f = restart_frame(ws)
    check(attackers(f) == {"A3": "tamperer", "B2": "liar", "C3": "sleeper"}, "autoplay true: the three attackers appear")
    with urllib.request.urlopen(base + "/health", timeout=5) as r:
        check(json.load(r)["autoplay"] is True, "health reports autoplay true")
    biggest, last, tl, forged0 = 0, None, Timeline(), None
    while True:
        raw = ws.recv(timeout=10)
        biggest = max(biggest, len(raw))
        last = json.loads(raw)
        tl.update(last)
        if forged0 is None and last["t"] >= 60:           # forge an ASSESSMENT through /cmd
            forged0 = last["metrics"]["on"].get("forged_rejected") or 0
            cmd({"cmd": "spoof", "kind": "ASSESSMENT"})
        if last["t"] >= 540:
            break
    tl.check("story")
    on, off = last["metrics"]["on"], last["metrics"]["off"]
    caught = sorted(on["ejected"])
    tte = on["time_to_eject"]
    mean_tte = round(sum(tte.values()) / len(tte), 1) if tte else None
    false_ej = [n for n in caught if n not in ("A3", "B2", "C3")]
    ov = on.get("overload") or {}
    board = {
        "accuracy ON / OFF (Analytical value)": f"{on['accuracy_total']} / {off['accuracy_total']}",
        "attackers caught, mean time-to-eject s (Security)": f"{len(caught)}/3, {mean_tte}  {tte}",
        "false ejections (Robustness)": len(false_ej),
        "delivery ratio, median delay s (Works when systems fail)": f"{on['delivery_ratio']}, {on['median_delay_s']}",
        "accuracy after HQ loss (Decentralisation)": on.get("accuracy_post_hq_loss"),
        "reports graded, audit entries (Data handling)": f"{on.get('graded')}, {on.get('audit')}",
        "forged messages rejected (Security)": on.get("forged_rejected"),
        "auto-processed / flagged (Overload)": f"{ov.get('processed')} / {ov.get('flagged')}",
        "max frame bytes": biggest,
    }
    print("SCOREBOARD t=%s" % last["t"])
    for k, v in board.items():
        print(f"  {k}: {v}")
    check(on["accuracy_total"] > off["accuracy_total"], "ON accuracy beats OFF")
    check(caught == ["A3", "B2", "C3"], "all three attackers ejected")
    check(not false_ej and not off["ejected"], "0 false ejections, OFF ejects nobody")
    check((on.get("forged_rejected") or 0) > forged0, f"spoof via /cmd raised forged_rejected ({forged0} -> {on.get('forged_rejected')})")
    pq = on.get("accuracy_post_hq_loss")
    check(pq is not None and pq >= 0.8, f"accuracy_post_hq_loss >= 0.8 (got {pq})")
    check(biggest < 30000, "max frame under 30 KB over the full story")
    check(bool(last["assessments"]), "assessments present")
    check(last.get("authority", {}).get("hq") == "down", "HQ ends the story down (authority.hq)")


def golden_replay(ws, cmd, speeds):
    """Replay recorded/golden.jsonl: blackout and HQ-loss windows, frame sizes."""
    for sp in speeds:
        cmd({"cmd": "replay", "name": "golden"})
        cmd({"cmd": "speed", "value": sp})
        while json.loads(ws.recv(timeout=5))["t"] >= 5:
            pass
        tl, biggest, t0 = Timeline(), 0, time.time()
        while True:
            raw = ws.recv(timeout=10)
            biggest = max(biggest, len(raw))
            f = json.loads(raw)
            tl.update(f)
            if f["t"] >= 540:
                break
        print(f"golden {sp}x: {540 / (time.time() - t0):.0f} ticks/s wall, max frame {biggest} B")
        tl.check(f"golden replay {sp}x")
        check(biggest < 30000, f"golden replay {sp}x: frames under 30 KB")
    cmd({"cmd": "replay", "name": "live"})


def main():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    rec = ROOT / "recorded" / "_smoke.jsonl"
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "server.app:app", "--port", str(port),
                            "--log-level", "warning"], cwd=ROOT)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(base + "/", timeout=1)
                break
            except urllib.error.HTTPError:
                break
            except OSError:
                time.sleep(0.2)
        with urllib.request.urlopen(base + "/", timeout=5) as r:
            check(r.status == 200 and r.headers.get("cache-control") == "no-store", "GET / 200, no-store")
        with urllib.request.urlopen(base + "/health", timeout=5) as r:
            h = json.load(r)
        print("health:", h)
        check(h.get("ok") is True and {"t", "speed", "mode", "autoplay", "hq"} <= set(h), "GET /health")
        with connect(f"ws://127.0.0.1:{port}/ws") as ws:
            fs = frames(ws, 20)
            check(all(KEYS <= set(f) for f in fs), "20 frames carry every section 9 key")
            check(all(len(f["nodes"]) == 15 for f in fs), "15 nodes per frame")
            check(fs[-1]["t"] > fs[0]["t"], f"t advances ({fs[0]['t']} -> {fs[-1]['t']})")
            check(max(len(json.dumps(f)) for f in fs) < 30000, "frames under 30 KB")

            def cmd(body, want=200):
                check(post(base, body) == want, f"/cmd {json.dumps(body)} -> {want}")

            cmd({"cmd": "go_dark"})
            check(any(f["blackout"] for f in frames(ws, 5)), "blackout visible in snapshot")
            cmd({"cmd": "restore"})
            cmd({"cmd": "turn", "node": "B2", "behaviour": "liar"})
            cmd({"cmd": "turn", "node": "ZZ", "behaviour": "liar"}, 400)
            for v in (0.25, 0.5, 1, 3, 6):
                cmd({"cmd": "speed", "value": v})
            cmd({"cmd": "speed", "value": 2}, 400)
            cmd({"cmd": "view", "value": "off"})
            cmd({"cmd": "view", "value": "on"})
            cmd({"cmd": "kill_hq"})
            cmd({"cmd": "spoof"})
            cmd({"cmd": "spoof", "kind": "TASKING"})
            cmd({"cmd": "spoof", "kind": "REPORT"}, 400)
            cmd({"cmd": "spoof", "node": "B3"}, 400)
            cmd({"cmd": "offline", "node": "HQ", "value": True}, 400)
            cmd({"cmd": "offline", "node": "ZZ", "value": True}, 400)
            cmd({"cmd": "offline", "node": "A2", "value": True})
            cmd({"cmd": "offline", "node": "A2", "value": False})
            cmd({"cmd": "offline", "node": "A2", "value": "yes"}, 400)
            cmd({"cmd": "pause"})
            ts = [f["t"] for f in frames(ws, 12)[2:]]
            check(len(set(ts)) == 1, "pause freezes t")
            cmd({"cmd": "pause", "value": False})
            cmd({"cmd": "autoplay", "value": True})
            cmd({"cmd": "autoplay", "value": False})
            cmd({"cmd": "bogus"}, 400)
            rec.write_text("\n".join(json.dumps({**f, "t": i}) for i, f in enumerate(fs)))
            cmd({"cmd": "replay", "name": "_smoke"})
            cmd({"cmd": "replay", "name": "missing"}, 400)
            check(frames(ws, 3)[-1]["t"] < 20, "replay streams the recording")
            cmd({"cmd": "replay", "name": "live"})
            cmd({"cmd": "reset", "seed": 7})
            check(any(f["t"] < 5 for f in frames(ws, 40)), "reset restarts the run")
            manual_mode(ws, cmd, base)
            story(ws, cmd, base)
            golden_replay(ws, cmd, (1, 3, 6) if "--full" in sys.argv else (6,))
    finally:
        rec.unlink(missing_ok=True)
        srv.terminate()
        srv.wait(timeout=10)
    print(f"{len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
