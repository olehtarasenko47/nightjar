"""Run loop and command handling. Engine-agnostic: talks to server.adapter."""
import asyncio
import json
import re
from pathlib import Path

from server import adapter

FPS = 20
MAX_EVENTS = 60      # per frame per client (Amendment 1)
FRAME_BUDGET = 28000 # bytes: hold events back (never drop them) to keep frames under 30 KB
LOG_KEEP = 1000      # events retained so late joiners get history
RECORDED = Path(__file__).resolve().parent.parent / "recorded"
SPEEDS = (0.25, 0.5, 1, 3, 6)
SPOOF_KINDS = ("ASSESSMENT", "TASKING")
DEFAULT_SPEED = 6     # the scripted run starts at 6x
BEHAVIOURS = ("liar", "tamperer", "sleeper", "honest")


class CmdError(ValueError):
    pass


class Runner:
    def __init__(self, run="scripted"):
        self.run = run            # "scripted" (launch_scripted) or "user" (launch_user), fixed at launch
        self.engine = adapter.new_engine(None, run == "scripted")
        self.speed = DEFAULT_SPEED
        self.paused = False
        self.acc = 0.0            # fractional ticks carried between frames
        self.replay = None        # list of snapshot dicts while replaying
        self.replay_name = None
        self.replay_pos = 0.0
        self._result = {}
        self.last = None          # most recent live snapshot (for /health)
        self.clients = {}         # websocket -> last event seq delivered
        self.log = []             # events with seq, oldest first
        self.seq = 0
        self.seen = set()         # replay dedup keys

    # --- frame production ---
    def frame(self) -> dict:
        """Advance one frame; the snapshot's events are filled per client in loop()."""
        step = self.speed * 10 / FPS
        if self.replay is not None:
            old = int(self.replay_pos)
            if not self.paused:
                self.replay_pos = min(self.replay_pos + step, len(self.replay) - 1)
            for rec in self.replay[old + 1:int(self.replay_pos) + 1]:
                self._ingest(rec.get("events") or [], dedup=True)
            snap = dict(self.replay[int(self.replay_pos)])
            snap["t"] = round(snap.get("t", 0) + self.replay_pos % 1, 2)
            snap["speed"] = self.speed
            self.last = snap
            return snap
        if self.engine.finished:      # end of scenario: hold the final snapshot until reset
            self.acc = 0.0
        elif not self.paused and (self.run != "scripted" or self.clients):
            # the scripted run waits for a viewer, so the story starts at t=0 on screen
            self.acc += step
            n = int(self.acc)
            self.acc -= n
            if n:
                self.engine.step(n)
        self._ingest(adapter.drain_events(self.engine))   # also command-made events
        snap = adapter.snapshot(self.engine)
        snap["t"] = round(snap["t"] + self.acc, 2)
        snap["speed"] = self.speed
        self.last = snap
        return snap

    def _ingest(self, events, dedup=False):
        """Give events a seq (keep the engine's if present) and append to the log."""
        for e in events:
            if dedup:
                key = e.get("seq") or (e.get("t"), e.get("kind"), e.get("text"), e.get("node"))
                if key in self.seen:
                    continue
                self.seen.add(key)
            e = dict(e)
            seq = e.get("seq")
            if not isinstance(seq, int) or seq <= self.seq:
                seq = self.seq + 1
            e["seq"] = self.seq = seq
            self.log.append(e)
        del self.log[:-LOG_KEEP]

    def _pending(self, ws, room=10**9) -> list:
        """Up to MAX_EVENTS events this client has not been sent, within `room` bytes;
        advances its cursor. Unsent events stay in the log for the next frame."""
        if not self.log:
            return []
        first = self.log[0]["seq"]
        i = max(self.clients[ws] + 1 - first, 0)
        out = []
        for e in self.log[i:i + MAX_EVENTS]:
            room -= len(json.dumps(e, separators=(",", ":"))) + 1
            if room < 0 and out:      # always send at least one so events never starve
                break
            out.append(e)
        if out:
            self.clients[ws] = out[-1]["seq"]
        return out

    def _clear_log(self):
        self.log, self.seq, self.seen = [], 0, set()
        for ws in self.clients:
            self.clients[ws] = 0

    def health(self) -> dict:
        replaying = self.replay is not None
        t = self.replay[int(self.replay_pos)].get("t", 0) if replaying else self.engine.t
        return {"ok": True, "t": t, "speed": self.speed,
                "mode": "replay" if replaying else "live",
                "run": self.run,
                "autoplay": bool(self.engine.autoplay),
                "hq": adapter.hq_status(self.last)}

    async def loop(self):
        loop = asyncio.get_running_loop()
        nxt = loop.time()
        while True:
            snap = self.frame()
            if self.clients:
                texts = []
                snap["events"] = []
                room = FRAME_BUDGET - len(json.dumps(snap, separators=(",", ":")))
                for ws in list(self.clients):
                    snap["events"] = self._pending(ws, room)
                    texts.append((ws, json.dumps(snap, separators=(",", ":"))))
                await asyncio.gather(*(self._send(ws, t) for ws, t in texts))
            nxt += 1 / FPS
            delay = nxt - loop.time()
            if delay < -1:            # fell far behind: resync, don't burst
                nxt = loop.time()
            await asyncio.sleep(max(delay, 0))

    async def _send(self, ws, text):
        try:
            await ws.send_text(text)
        except Exception:
            self.clients.pop(ws, None)

    # --- commands (section 10) ---
    def command(self, body: dict) -> dict:
        cmd = body.get("cmd")
        fn = getattr(self, f"_cmd_{cmd}", None) if isinstance(cmd, str) else None
        if fn is None:
            raise CmdError(f"unknown cmd: {cmd!r}")
        self._result = {}
        fn(body)
        return {"ok": True, "cmd": cmd, **self._result}

    def _cmd_go_dark(self, b):
        self.engine.go_dark()

    def _cmd_restore(self, b):
        self.engine.restore()

    def _cmd_turn(self, b):
        node, beh = b.get("node"), b.get("behaviour")
        if node == "HQ":
            raise CmdError("HQ cannot be turned; use kill_hq")
        if beh not in BEHAVIOURS:
            raise CmdError(f"behaviour must be one of {BEHAVIOURS}")
        if not isinstance(node, str) or node not in self.engine.node_ids():
            raise CmdError(f"unknown node: {node!r}")
        self.engine.turn(node, beh)

    def _cmd_kill_hq(self, b):
        adapter.kill_hq(self.engine)

    def _cmd_spoof(self, b):
        """Forged TASKING or ASSESSMENT injected at a leader; no node argument."""
        if "node" in b:
            raise CmdError("spoof takes no node argument, only kind: ASSESSMENT or TASKING")
        kind = b.get("kind", "ASSESSMENT")
        if not isinstance(kind, str) or kind.upper() not in SPOOF_KINDS:
            raise CmdError(f"spoof kind must be one of {SPOOF_KINDS}")
        self._result = {"injected": adapter.spoof(self.engine, kind.upper())}

    def _cmd_offline(self, b):
        node, value = b.get("node"), b.get("value")
        if node == "HQ":
            raise CmdError("HQ cannot be taken offline per node; use kill_hq")
        if not isinstance(node, str) or node not in self.engine.node_ids():
            raise CmdError(f"unknown node: {node!r}")
        if not isinstance(value, bool):
            raise CmdError("offline value must be true (take offline) or false (bring back)")
        self._result = {"changed": adapter.set_offline(self.engine, node, value)}

    def _cmd_speed(self, b):
        v = b.get("value")
        if v not in SPEEDS or isinstance(v, bool):
            raise CmdError(f"speed value must be one of {SPEEDS}")
        self.speed = v      # runner owns it: SimPair.set_speed truncates to int

    def _cmd_view(self, b):
        if b.get("value") not in ("on", "off"):
            raise CmdError('view value must be "on" or "off"')
        self.engine.set_view(b["value"])

    def _cmd_pause(self, b):
        v = b.get("value")
        if v is not None and not isinstance(v, bool):
            raise CmdError("pause value must be true or false")
        self.paused = (not self.paused) if v is None else v

    def _restart(self, seed, autoplay, speed=None):
        """New run at t=0, live mode, event log cleared; speed kept unless given."""
        self.engine = adapter.new_engine(seed, autoplay)
        if speed is not None:
            self.speed = speed
        self.acc = 0.0
        self.paused = False
        self.replay = None
        self.replay_name = None
        self._clear_log()

    def _cmd_reset(self, b):
        seed = b.get("seed")
        if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool)):
            raise CmdError("seed must be an integer")
        self._restart(seed, self.run == "scripted", DEFAULT_SPEED)

    def _cmd_replay(self, b):
        name = b.get("name")
        if name in (None, "", "live"):
            self.replay, self.replay_name = None, None
            self._clear_log()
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
        self.speed = DEFAULT_SPEED
        self._clear_log()
        self._ingest(frames[0].get("events") or [], dedup=True)
