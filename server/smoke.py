"""Smoke test: start the app, read 20 frames from /ws, post every command.

Run: python server/smoke.py   (exit code 0 = pass)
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
        check(h.get("ok") is True and {"t", "speed", "mode"} <= set(h), "GET /health")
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
            cmd({"cmd": "speed", "value": 1})
            check(any(f["t"] < 5 for f in frames(ws, 40)), "reset restarts the run")
    finally:
        rec.unlink(missing_ok=True)
        srv.terminate()
        srv.wait(timeout=10)
    print(f"{len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
