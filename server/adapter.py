"""Single seam between the server and the simulation engine.

Swapping engines is a one-line change in new_engine().

Engine protocol (what the runner calls):
    step(n)              advance n whole ticks
    snapshot() -> dict   section 9 snapshot
    go_dark() / restore()
    turn(node, behaviour)
    set_view("on"|"off")
    set_speed(v)         only labels the snapshot; the runner paces the steps
    set_autoplay(flag)
    node_ids()
"""
from sim.engine import SimPair


def new_engine(seed: int | None = None):
    return SimPair(seed) if seed is not None else SimPair()


def drain_events(eng) -> list[dict]:
    """Events emitted since the last call, oldest first, as dicts.

    Uses the engine's own drain method when SIM provides one; until then reads
    the trust-ON engine's capped event list and remembers the last Event seen.
    """
    fn = getattr(eng, "drain_events", None)
    if fn:
        return [e if isinstance(e, dict) else e.to_dict() for e in fn()]
    evs = eng.on.events
    last = getattr(eng, "_last_event", None)
    idx = next((i for i in range(len(evs) - 1, -1, -1) if evs[i] is last), -1)
    new = evs[idx + 1:]
    if new:
        eng._last_event = new[-1]
    return [e.to_dict() for e in new]
