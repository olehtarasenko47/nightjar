"""Scripted demo timeline, driven by the server while autoplay is on.

Times are sim ticks. Attackers follow SPEC section 6; go dark / restore bracket
the courier beat of section 17. Manual commands still work at any time.
"""
SCRIPT = [
    (40, "go_dark", None, None),
    (100, "turn", "A3", "tamperer"),
    (150, "turn", "B2", "liar"),
    (250, "restore", None, None),
    (330, "turn", "C3", "sleeper"),
]


def first_due_index(t) -> int:
    """Index of the first entry not yet in the past (used when autoplay is switched on)."""
    return next((i for i, e in enumerate(SCRIPT) if e[0] >= t), len(SCRIPT))


def run_due(engine, i) -> int:
    """Fire every entry whose time has come; returns the new script index."""
    while i < len(SCRIPT) and engine.t >= SCRIPT[i][0]:
        _, cmd, node, beh = SCRIPT[i]
        if cmd == "turn":
            engine.turn(node, beh)
        else:
            getattr(engine, cmd)()
        i += 1
    return i
