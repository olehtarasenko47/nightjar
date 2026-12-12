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


def build(eng, metrics, mode="pair", speed=1, events=(), assessments=()):
    """metrics: {"on": {...}, "off": {...}} per section 9."""
    nodes = []
    for n in eng.nodes.values():
        t_hq = round(_trust(eng.nodes[eng.assessor], n.id), 3)
        t_con = round(consensus(eng, n.id), 3)
        nodes.append({
            "id": n.id, "x": round(n.x, 1), "y": round(n.y, 1), "role": n.role,
            "cluster": n.cluster, "leader": n.is_leader, "state": _state(n, t_con),
            "truth_behaviour": n.behaviour, "trust_hq": t_hq, "trust_consensus": t_con,
            "ejected": n.ejected, "store": len(n.store), "online": n.online,
        })
    out = {
        "authority": {"hq": "up" if eng.hq_up else "down", "assessor": eng.assessor},
        "v": 1, "t": eng.t, "speed": speed, "blackout": eng.blackout, "mode": mode,
        "world": {"w": C.MAP_W, "h": C.MAP_H,
                  "checkpoints": [{"id": cp, "x": x, "y": y, "truth": eng.ground.truth(cp, eng.t)}
                                  for cp, (x, y) in world.CHECKPOINTS.items()]},
        "nodes": nodes,
        "links": eng.links(),
        "packets": [p.to_dict() for p in eng.packets[-60:]],
        "events": list(events),
        "cycle": {"stage": eng.cycle_stage, "counts": dict(eng.cycle_counts)},
        "assessments": list(assessments),
        "metrics": metrics,
    }
    if eng.detour:
        out["routes"] = eng.routes()
    return out


def _trust(observer, target):
    if observer.id == target:
        return 1.0
    a, b = observer.trust[target]
    return a / (a + b)


def consensus(eng, target):
    """Mean trust in `target` over non-revoking, non-courier honest-view observers (HQ + cells)."""
    vals = [_trust(o, target) for o in eng.nodes.values()
            if o.id != target and o.role != "courier" and o.online]
    return sum(vals) / len(vals) if vals else 1.0


def assessment_rows(view, on, off):
    """Latest 8 assessments: top-level fields from the viewed engine, both modes' verdicts as badges."""
    rows = []
    ids = set()
    for e in (on, off):
        if e is not None:
            ids |= set(e.assess)
    for tid in sorted(ids, key=lambda i: int(i[1:]))[-8:]:
        rec = view.assess.get(tid) or (on.assess.get(tid) if on else None) or off.assess.get(tid)
        row = {k: rec[k] for k in ("task_id", "checkpoint", "value", "confidence", "grade", "correct", "rev")}
        row["evidence"] = rec["evidence"]
        row["evidence_n"] = rec["evidence_n"]
        row["assessor"] = rec["assessor"]
        for key, e in (("mode_on", on), ("mode_off", off)):
            if e is not None and tid in e.assess:
                row[key] = {"value": e.assess[tid]["value"], "correct": e.assess[tid]["correct"]}
        rows.append(row)
    return rows
