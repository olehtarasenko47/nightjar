"""Run loop and command handling. Engine-agnostic: talks to server.adapter."""
import asyncio
import json
import re
from pathlib import Path

from server import adapter

FPS = 20
RECORDED = Path(__file__).resolve().parent.parent / "recorded"
BEHAVIOURS = ("liar", "tamperer", "sleeper", "honest")


class CmdError(ValueError):
    pass


class Runner:
    def __init__(self):
        self.engine = adapter.new_engine()
        self.speed = 1
        self.paused = False
        self.acc = 0.0            # fractional ticks carried between frames
        self.replay = None        # list of snapshot dicts while replaying
        self.replay_name = None
        self.replay_pos = 0.0
        self.clients = set()

    # --- frame production ---
    def frame(self) -> dict:
        step = self.speed * 10 / FPS
        if self.replay is not None:
            if not self.paused:
                self.replay_pos = min(self.replay_pos + step, len(self.replay) - 1)
            snap = dict(self.replay[int(self.replay_pos)])
            snap["t"] = round(snap.get("t", 0) + self.replay_pos % 1, 2)
            snap["speed"] = self.speed
            return snap
        if not self.paused:
            self.acc += step
            n = int(self.acc)
            self.acc -= n
            if n:
                self.engine.step(n)
        snap = self.engine.snapshot()
        snap["t"] = round(snap["t"] + self.acc, 2)
        return snap

    async def loop(self):
        loop = asyncio.get_running_loop()
        nxt = loop.time()
        while True:
            text = json.dumps(self.frame(), separators=(",", ":"))
            if self.clients:
                await asyncio.gather(*(self._send(ws, text) for ws in list(self.clients)))
            nxt += 1 / FPS
            delay = nxt - loop.time()
            if delay < -1:            # fell far behind: resync, don't burst
                nxt = loop.time()
            await asyncio.sleep(max(delay, 0))

    async def _send(self, ws, text):
        try:
            await ws.send_text(text)
        except Exception:
            self.clients.discard(ws)

    # --- commands (section 10) ---
    def command(self, body: dict) -> dict:
        cmd = body.get("cmd")
        fn = getattr(self, f"_cmd_{cmd}", None) if isinstance(cmd, str) else None
        if fn is None:
            raise CmdError(f"unknown cmd: {cmd!r}")
        fn(body)
        return {"ok": True, "cmd": cmd}

    def _cmd_go_dark(self, b):
        self.engine.go_dark()

    def _cmd_restore(self, b):
        self.engine.restore()

    def _cmd_turn(self, b):
        node, beh = b.get("node"), b.get("behaviour")
        if beh not in BEHAVIOURS:
            raise CmdError(f"behaviour must be one of {BEHAVIOURS}")
        if not isinstance(node, str) or node not in self.engine.node_ids():
            raise CmdError(f"unknown node: {node!r}")
        self.engine.turn(node, beh)

    def _cmd_speed(self, b):
        v = b.get("value")
        if v not in (1, 3, 6) or isinstance(v, bool):
            raise CmdError("speed value must be 1, 3 or 6")
        self.speed = v
        self.engine.set_speed(v)

    def _cmd_view(self, b):
        if b.get("value") not in ("on", "off"):
            raise CmdError('view value must be "on" or "off"')
        self.engine.set_view(b["value"])

    def _cmd_pause(self, b):
        v = b.get("value")
        self.paused = (not self.paused) if v is None else bool(v)

    def _cmd_reset(self, b):
        seed = b.get("seed")
        if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool)):
            raise CmdError("seed must be an integer")
        self.engine = adapter.new_engine(seed)
        self.engine.set_speed(self.speed)
        self.acc = 0.0
        self.paused = False
        self.replay = None
        self.replay_name = None

    def _cmd_autoplay(self, b):
        v = b.get("value", b.get("on", True))
        if not isinstance(v, bool):
            raise CmdError("autoplay value must be true or false")
        self.engine.set_autoplay(v)

    def _cmd_replay(self, b):
        name = b.get("name")
        if name in (None, "", "live"):
            self.replay, self.replay_name = None, None
            return
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise CmdError("bad replay name")
        path = RECORDED / f"{name}.jsonl"
        if not path.is_file():
            raise CmdError(f"no such recording: {name}")
        frames = [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]
        if not frames:
            raise CmdError(f"empty recording: {name}")
        self.replay, self.replay_name, self.replay_pos = frames, name, 0.0
