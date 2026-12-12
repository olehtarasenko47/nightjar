"""Scripted timeline (SPEC section 6 and 20). All times and ids live here or in config.py."""
from . import config as C

# (node, behaviour, active_from)
ATTACKERS = [("A3", "tamperer", 100), ("B2", "liar", 150), ("C3", "sleeper", 330)]
# (checkpoint, from, to, forced truth)
TRUTH_OVERRIDES = [("CP3", 200, 320, "CONVOY")]

# Second, the whole scripted story as one table: tick -> (engine method, args).
# Every event that matters to the judging criteria is here, and nothing else scripts the engine.
TIMELINE = {
    C.SCRIPT_SPOOF: ("spoof", ("ASSESSMENT",)),           # 60: outsider forges an HQ assessment
    C.SCRIPT_DARK[0]: ("go_dark", ()),                     # 200: backbone cut
    230: ("node_offline", ("K1",)),                        # courier K1 drops out
    250: ("node_online", ("K1",)),                         # ...and rejoins
    C.SCRIPT_CELL_OFFLINE[0]: ("node_offline", ("A2",)),   # 260: a cell drops out
    C.SCRIPT_CELL_OFFLINE[1]: ("node_online", ("A2",)),    # 290: and rejoins
    C.SCRIPT_DARK[1]: ("restore", ()),                     # 320: backbone back
    C.SCRIPT_KILL_HQ: ("kill_hq", ()),                     # 380: HQ killed, leader takes over
    C.SCRIPT_KILL_LEADER: ("node_offline", ("A1",)),       # 420: the takeover leader dies too
    470: ("node_offline", ("C2",)),                        # 470: a second cell drops out
    490: ("node_online", ("C2",)),                         # 490: and rejoins
    510: ("spoof", ("TASKING",)),                          # 510: a forged tasking this time
}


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
    act = TIMELINE.get(eng.t)
    if act is not None:
        name, args = act
        getattr(eng, name)(*args)
    for node, behaviour, t0 in ATTACKERS:
        n = eng.nodes[node]
        if t0 == eng.t and n.behaviour == behaviour and n.active_from == t0:
            what = {"tamperer": "starts altering reports it forwards and dropping some",
                    "liar": "starts reporting the most harmful false value",
                    "sleeper": "wakes up and starts lying"}[behaviour]
            eng.emit("turn", "", f"{node} ({behaviour}) {what}", node=node, severity="warn",
                     why="scripted scenario; hidden from the normal view")
