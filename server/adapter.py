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


# --- section 20 commands. SimPair methods are expected as kill_hq(), spoof(node=None),
# offline(node, value). Until SIM lands them the adapter records the state on the engine
# object (so /health can report it) and the command result says "stub": true.
def _stub(eng) -> dict:
    if not hasattr(eng, "_stub"):
        eng._stub = {"hq": "up", "offline": set(), "spoofs": 0}
    return eng._stub


def kill_hq(eng) -> bool:
    """Take HQ offline. Returns True if the engine did it, False if only stubbed."""
    if hasattr(eng, "kill_hq"):
        eng.kill_hq()
        return True
    _stub(eng)["hq"] = "down"
    return False


def spoof(eng, node=None) -> bool:
    """Inject a forged message (optionally claiming to come from `node`)."""
    if hasattr(eng, "spoof"):
        eng.spoof(node) if node else eng.spoof()
        return True
    _stub(eng)["spoofs"] += 1
    return False


def offline(eng, node, value) -> bool:
    """Take a node offline (value True) or bring it back (False)."""
    if hasattr(eng, "offline"):
        eng.offline(node, value)
        return True
    (_stub(eng)["offline"].add if value else _stub(eng)["offline"].discard)(node)
    return False


def hq_status(eng, snap=None) -> str:
    """'up' or 'down': the snapshot's authority.hq if SIM provides it, else the stub."""
    hq = ((snap or {}).get("authority") or {}).get("hq")
    return hq if hq in ("up", "down") else _stub(eng)["hq"]
