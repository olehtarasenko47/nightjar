"""Scripted timeline (SPEC section 6 and 20). All times and ids live here or in config.py."""
from . import config as C

# (node, behaviour, active_from)
ATTACKERS = [("A3", "tamperer", 100), ("B2", "liar", 150), ("C3", "sleeper", 330)]
# (checkpoint, from, to, forced truth)
TRUTH_OVERRIDES = [("CP3", 200, 320, "CONVOY")]


def apply(eng):
    """Install the scripted attackers and truth overrides on an engine."""
    for node, behaviour, t0 in ATTACKERS:
        n = eng.nodes[node]
        n.behaviour, n.active_from = behaviour, t0
    for ov in TRUTH_OVERRIDES:
        if ov not in eng.ground.overrides:
            eng.ground.overrides.append(ov)
    eng.scripted = True


def clear(eng):
    """Remove scripted attackers that have not activated yet."""
    for node, _, t0 in ATTACKERS:
        n = eng.nodes[node]
        if n.active_from == t0 and eng.t < t0:
            n.behaviour, n.active_from = "honest", 0
    for ov in TRUTH_OVERRIDES:
        if ov in eng.ground.overrides and eng.t < ov[1]:
            eng.ground.overrides.remove(ov)
    eng.scripted = False


def tick(eng):
    """Fire the scripted blackout and HQ loss, and narrate each scripted behaviour turning on."""
    if not eng.scripted:
        return
    if eng.t == C.SCRIPT_DARK[0]:
        eng.go_dark()
    elif eng.t == C.SCRIPT_DARK[1]:
        eng.restore()
    elif eng.t == C.SCRIPT_KILL_HQ:
        eng.kill_hq()
    if eng.t == C.SCRIPT_SPOOF:
        eng.spoof("ASSESSMENT")
    for node, behaviour, t0 in ATTACKERS:
        n = eng.nodes[node]
        if t0 == eng.t and n.behaviour == behaviour and n.active_from == t0:
            what = {"tamperer": "starts altering reports it forwards and dropping some",
                    "liar": "starts reporting the most harmful false value",
                    "sleeper": "wakes up and starts lying"}[behaviour]
            eng.emit("turn", "", f"{node} ({behaviour}) {what}", node=node, severity="warn",
                     why="scripted scenario; hidden from the normal view")
