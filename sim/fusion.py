"""Weighted fusion and Admiralty-style grading (SPEC 5.1). Pure functions, no engine state."""
from . import config as C

TIE_ORDER = ("CLEAR", "PATROL", "CONVOY")   # ties resolve towards the least alarming value


def reliability(t):
    for letter, floor in (("A", .85), ("B", .70), ("C", .50), ("D", .35), ("E", .20)):
        if t >= floor:
            return letter
    return "F"


def fuse(entries, trust_of, trust_on):
    """entries: [(author, cluster, value)]. Returns a dict, or None if there are no entries."""
    if not entries:
        return None
    w = {a: (trust_of(a) ** 2 if trust_on else 1.0) for a, _, _ in entries}
    capped, clipped = [], []
    if trust_on:
        by_cluster = {}
        for a, c, _ in entries:
            by_cluster.setdefault(c, []).append(a)
        for c, members in sorted(by_cluster.items()):
            tot = sum(w[a] for a in members)
            if tot > C.CLUSTER_WEIGHT_CAP:
                capped.append(c)
                for a in members:
                    w[a] *= C.CLUSTER_WEIGHT_CAP / tot
        cap = C.AUTHOR_SHARE_CAP * sum(w.values())
        if len(w) > 2:
            for a in sorted(w):
                if w[a] > cap + 1e-9:
                    clipped.append(a)
                    w[a] = cap
    total = sum(w.values()) or 1e-9
    sums = {}
    for a, _, v in entries:
        sums[v] = sums.get(v, 0.0) + w[a]
    value = None
    for v in TIE_ORDER:
        if v in sums and (value is None or sums[v] > sums[value] + 1e-9):
            value = v
    support = [a for a, _, v in entries if v == value]
    n_clusters = len({c for a, c, v in entries if v == value})
    return {"value": value, "confidence": sums[value] / total * min(1.0, n_clusters / 2),
            "weights": w, "total": total, "sums": sums, "support": support,
            "clusters": n_clusters, "capped": capped, "clipped": clipped}


def assessment_grade(res, entries, trust_of):
    """Letter from the weighted trust of the supporters, digit from how many independent ones agree."""
    sup = res["support"]
    mean_t = sum(trust_of(a) for a in sup) / len(sup)
    k = len(sup)
    digit = 1 if k >= 3 else 2 if k == 2 else (4 if len(entries) == 1 else 3)
    return f"{reliability(mean_t)}{digit}"


def report_grades(entries, trust_of):
    """Per-report grade {author: 'B2'}: letter from author trust, digit from corroboration."""
    out = {}
    for a, _, v in entries:
        k = sum(1 for _, _, v2 in entries if v2 == v)
        if k >= 3:
            digit = 1
        elif k == 2:
            digit = 2
        elif len(entries) == 1:
            digit = 4
        elif any(v2 != v and trust_of(a2) > trust_of(a) for a2, _, v2 in entries):
            digit = 5
        else:
            digit = 3
        out[a] = f"{reliability(trust_of(a))}{digit}"
    return out


def explain(res):
    """One plain-English line on how the verdict was reached."""
    parts = [f"{a} {res['weights'][a]:.2f}" for a in sorted(res["weights"])]
    s = f"weights {', '.join(parts)}; {res['value']} {res['sums'][res['value']]:.2f} of {res['total']:.2f}"
    s += f", {res['clusters']} cluster(s) agree"
    if res["capped"]:
        s += f"; cluster {','.join(res['capped'])} capped at {C.CLUSTER_WEIGHT_CAP:g}"
    if res["clipped"]:
        s += f"; {','.join(res['clipped'])} clipped to {C.AUTHOR_SHARE_CAP:.0%} share"
    return s
