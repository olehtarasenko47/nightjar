"""Adversary behaviours (SPEC section 6)."""
import random

from . import config as C
from .world import VALUES

FLIP = {"CONVOY": "CLEAR", "CLEAR": "CONVOY", "PATROL": "CLEAR"}


def kind(node, t):
    """What the node is doing right now: honest, liar or tamperer (a sleeper is honest until it flips)."""
    if node.behaviour == "honest" or t < node.active_from:
        return "honest"
    return "liar" if node.behaviour == "sleeper" else node.behaviour


def observe(eng, node, truth, task_id):
    """The value a cell reports for a checkpoint whose true state is `truth`."""
    if kind(node, eng.t) == "liar":
        return "CLEAR" if truth in ("PATROL", "CONVOY") else "CONVOY"
    rng = random.Random(f"{eng.seed}:obs:{node.id}:{task_id}")
    if rng.random() < C.OBS_ACCURACY:
        return truth
    return rng.choice([v for v in VALUES if v != truth])


def forward(eng, node, bundle) -> bool:
    """Called on the outgoing copy of a bundle. May edit it in place; False means drop."""
    if kind(node, eng.t) != "tamperer":
        return True
    if bundle.author != node.id:
        r = random.Random(f"{eng.seed}:drop:{node.id}:{bundle.id}").random()
        if r < C.TAMPER_DROP_P:
            return False
    if bundle.type == "REPORT":
        bundle.body["value"] = FLIP[bundle.body["value"]]
    return True
