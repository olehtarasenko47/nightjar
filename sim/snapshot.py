"""Engine -> JSON-able dict, exactly SPEC section 9 (frozen contract)."""
from . import config as C
from . import world


def _state(node, trust):
    if node.ejected:
        return "ejected"
    if trust >= C.STATE_OK:
        return "ok"
    if trust >= C.STATE_DOUBT:
        return "doubt"
    return "hostile"


def build(eng, metrics, mode="pair", speed=1):
    """metrics: {"on": {...}, "off": {...}} per section 9."""
    nodes = []
    for n in eng.nodes.values():
        t_hq = round(_trust(eng.nodes["HQ"], n.id), 3)
        t_con = round(consensus(eng, n.id), 3)
        nodes.append({
            "id": n.id, "x": round(n.x, 1), "y": round(n.y, 1), "role": n.role,
            "cluster": n.cluster, "leader": n.is_leader, "state": _state(n, t_con),
            "truth_behaviour": n.behaviour, "trust_hq": t_hq, "trust_consensus": t_con,
            "ejected": n.ejected, "store": len(n.store),
        })
    return {
        "v": 1, "t": eng.t, "speed": speed, "blackout": eng.blackout, "mode": mode,
        "world": {"w": C.MAP_W, "h": C.MAP_H,
                  "checkpoints": [{"id": cp, "x": x, "y": y, "truth": eng.ground.truth(cp, eng.t)}
                                  for cp, (x, y) in world.CHECKPOINTS.items()]},
        "nodes": nodes,
        "links": eng.links(),
        "packets": [p.to_dict() for p in eng.packets],
        "events": [e.to_dict() for e in eng.events[-12:]],
        "cycle": {"stage": eng.cycle_stage, "counts": dict(eng.cycle_counts)},
        "assessments": eng.assessments[-8:],
        "metrics": metrics,
    }


def _trust(observer, target):
    if observer.id == target:
        return 1.0
    a, b = observer.trust[target]
    return a / (a + b)


def consensus(eng, target):
    """Mean trust in `target` over non-revoking, non-courier honest-view observers (HQ + cells)."""
    vals = [_trust(o, target) for o in eng.nodes.values()
            if o.id != target and o.role != "courier"]
    return sum(vals) / len(vals) if vals else 1.0
