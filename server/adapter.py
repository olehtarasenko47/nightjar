"""Single seam between the server and the simulation engine.

Swapping the stub for the real sim is a one-line change in new_engine().

Engine protocol (what the runner calls):
    step(n)              advance n whole ticks
    snapshot() -> dict   section 9 snapshot
    go_dark() / restore()
    turn(node, behaviour)
    set_view("on"|"off")
    set_speed(v)         only labels the snapshot; the runner paces the steps
    set_autoplay(flag)
"""
from server.stub_engine import StubEngine


def new_engine(seed: int | None = None):
    return StubEngine(seed)
