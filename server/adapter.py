"""Single seam between the server and the simulation engine.

Swapping engines is a one-line change in new_engine().

Engine protocol (what the runner calls):
    step(n)              advance n whole ticks
    snapshot(drain=False) -> dict   section 9 snapshot
    drain_events(limit)  undelivered events as dicts
    go_dark() / restore()
    turn(node, behaviour)
    set_view("on"|"off")
    set_speed(v)         only labels the snapshot; the runner paces the steps
    set_autoplay(flag)
    node_ids()
    finished             True once the scenario length is reached
"""
from sim.engine import SimPair


def new_engine(seed: int | None = None, autoplay: bool = True):
    """A fresh run; the scripted scenario is ON unless autoplay=False."""
    return SimPair(seed, autoplay=autoplay) if seed is not None else SimPair(autoplay=autoplay)


def drain_events(eng) -> list[dict]:
    """All events emitted since the last call, oldest first, as dicts."""
    return eng.drain_events(limit=10**6)


def snapshot(eng) -> dict:
    """Section 9 snapshot; the runner owns event delivery, so skip the engine's drain."""
    return eng.snapshot(drain=False)


# --- section 20 commands (SimPair methods: kill_hq, node_offline, node_online, spoof) ---
def kill_hq(eng) -> None:
    eng.kill_hq()


def set_offline(eng, node, offline: bool) -> bool:
    """Take a node offline (True) or back online (False). False return: nothing changed."""
    return bool(eng.node_offline(node) if offline else eng.node_online(node))


def spoof(eng, kind) -> bool:
    return bool(eng.spoof(kind))


def hq_status(snap) -> str:
    """'up' or 'down' from the latest snapshot's authority.hq."""
    return ((snap or {}).get("authority") or {}).get("hq", "up")
