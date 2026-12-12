"""The intelligence cycle: tasking, collection, processing, analysis, dissemination (SPEC 5)."""
import statistics
from dataclasses import dataclass, field

from . import behaviours, fusion, trust, world
from . import config as C
from .bundles import create_bundle
from .models import label

CPS = sorted(world.CHECKPOINTS)


@dataclass
class Task:
    id: str
    cp: str
    t0: int
    reports: dict = field(default_factory=dict)   # author -> REPORT bundle held by HQ
    rx: dict = field(default_factory=dict)        # author -> tick HQ accepted it
    rev: int = 0
    last_n: int = 0
    last_pub: int = -999


def count(eng, stage, n=1):
    eng.cycle_counts[stage] += n


def tick(eng):
    if eng.t >= C.TASK_FIRST and (eng.t - C.TASK_FIRST) % C.TASK_EVERY == 0:
        issue_tasking(eng)
    collect(eng)
    analyse(eng)
    if eng.t % C.ACK_EVERY == 0:
        issue_ack(eng)


def issue_tasking(eng):
    n = len(eng.tasks)
    cp = CPS[(n + C.TASK_CP_OFFSET) % len(CPS)]
    tid = f"T{n + 1}"
    b = create_bundle(eng, "HQ", "TASKING", {"task_id": tid, "checkpoint": cp})
    eng.tasks[tid] = Task(tid, cp, eng.t)
    count(eng, "direction")
    eng.emit("tasking", "direction", f"HQ tasked the network to observe {cp} ({tid})",
             node="HQ", why=f"tasking {label(b)} flooded over the backbone and radio; "
                            f"cells within {C.OBS_RANGE} units of {cp} will report")


def collect(eng):
    for n in eng.nodes.values():
        if n.role != "cell":
            continue
        for b in sorted(n.store.values(), key=lambda x: x.id):
            if b.type != "TASKING" or b.body["task_id"] in n.reported:
                continue
            cp = b.body["checkpoint"]
            x, y = world.CHECKPOINTS[cp]
            if (n.x - x) ** 2 + (n.y - y) ** 2 > C.OBS_RANGE ** 2:
                continue
            tid = b.body["task_id"]
            n.reported.add(tid)
            value = behaviours.observe(eng, n, eng.ground.truth(cp, b.created), tid)
            body = {"task_id": tid, "checkpoint": cp, "value": value,
                    "grid": f"SJ{int(x) // 10:03d}{int(y) // 10:03d}"}
            r = create_bundle(eng, n.id, "REPORT", body)
            eng.reports_created += 1
            count(eng, "collection")
            eng.emit("report", "collection", f"{n.id} observed {cp}: {value} (report {label(r)})",
                     node=n.id, why=f"signed with {n.id}'s key and flooded to neighbours")


def on_receive(eng, node, b):
    """A node just accepted a bundle."""
    if b.type == "REPORT" and node.id == "HQ":
        process_report(eng, b)
    elif b.type == "ASSESSMENT":
        count(eng, "dissemination")
        if eng.trust_on and node.id != "HQ":
            trust.evaluate(eng, node, b)
    elif b.type == "ACK":
        node.acked.update(b.body["ids"])
    elif b.type == "REVOCATION":
        trust.register_revocation(eng, node, b.body)


def process_report(eng, b):
    task = eng.tasks.get(b.body["task_id"])
    if task is None or b.author in task.reports:
        return
    task.reports[b.author] = b
    task.rx[b.author] = eng.t
    eng.report_delays.append(eng.t - b.created)
    count(eng, "processing")
    t_own = trust.hq_score(eng, b.author)
    chk = "signature and hop chain valid" if eng.trust_on else "accepted unchecked"
    eng.emit("processing", "processing",
             f"HQ processed report {label(b)} from {b.author} for {task.id} ({task.cp}): "
             f"{b.body['value']}, source reliability {fusion.reliability(t_own)}",
             node="HQ", severity="ok", why=f"{chk}; trust in {b.author} is {t_own:.2f}; "
             f"{len(task.reports)} report(s) held for {task.id}")


def analyse(eng):
    for task in eng.tasks.values():
        n = len([a for a in task.reports if a not in eng.nodes["HQ"].revoked])
        if task.rev == 0:
            # 4 reports, or every cell that can still report (ejected ones cannot), or the wait is over
            can = len([c for c in eng.ground.cells_in_range(task.cp, eng.cell_pos)
                       if c not in eng.nodes["HQ"].revoked])
            ready = n >= min(4, can) or (eng.t - task.t0 >= C.ANALYSIS_MAX_WAIT and n >= 1)
        else:
            ready = (task.rev < C.MAX_REV and n > task.last_n
                     and eng.t - task.last_pub >= C.REVISE_GAP)
        if ready:
            publish(eng, task)


def publish(eng, task):
    hq = eng.nodes["HQ"]
    held = [task.reports[a] for a in sorted(task.reports) if a not in hq.revoked]
    entries = [(b.author, eng.nodes[b.author].cluster, b.body["value"]) for b in held]
    t_of = lambda a: trust.hq_score(eng, a)
    res = fusion.fuse(entries, t_of, eng.trust_on)
    grade = fusion.assessment_grade(res, entries, t_of)
    grades = fusion.report_grades(entries, t_of)
    rev = task.rev + 1
    body = {"task_id": task.id, "checkpoint": task.cp, "value": res["value"],
            "confidence": round(res["confidence"], 3), "grade": grade, "rev": rev,
            "reports": [b.to_dict() for b in held]}
    ab = create_bundle(eng, "HQ", "ASSESSMENT", body)
    task.rev, task.last_n, task.last_pub = rev, len(held), eng.t
    truth = eng.ground.truth(task.cp, task.t0)
    eng.assess[task.id] = {"task_id": task.id, "checkpoint": task.cp, "value": res["value"],
                           "confidence": body["confidence"], "grade": grade, "rev": rev,
                           "correct": res["value"] == truth, "pub_t": eng.t, "n": len(held)}
    count(eng, "analysis")
    glist = ", ".join(f"{a} {g}" for a, g in sorted(grades.items()))
    eng.emit("assessment", "analysis",
             f"HQ assessment {task.id} rev {rev}: {task.cp} = {res['value']}, confidence "
             f"{res['confidence']:.2f}, grade {grade}, {len(held)} report(s)",
             node="HQ", severity="ok", why=f"{fusion.explain(res)}. Report grades: {glist}")
    if eng.trust_on:
        trust.evaluate(eng, hq, ab)


def issue_ack(eng):
    hq = eng.nodes["HQ"]
    ids = sorted(b.id for b in hq.store.values() if b.type == "REPORT")[-60:]
    if not ids:
        return
    create_bundle(eng, "HQ", "ACK", {"ids": ids})
    eng.emit("ack", "processing", f"HQ acknowledged {len(ids)} report(s) it holds", node="HQ",
             why="authors compare ACKs with their receipts to spot silent drops")


def metrics(eng):
    done = sorted(eng.assess.values(), key=lambda a: int(a["task_id"][1:]))
    right = [a["correct"] for a in done]
    delays = eng.report_delays
    return {"accuracy_rolling": round(sum(right[-5:]) / len(right[-5:]), 3) if right else 0.0,
            "accuracy_total": round(sum(right) / len(right), 3) if right else 0.0,
            "delivery_ratio": round(len(delays) / eng.reports_created, 3) if eng.reports_created else 0.0,
            "median_delay_s": int(statistics.median(delays)) if delays else 0,
            "ejected": sorted(eng.ejected),
            "time_to_eject": {n: t - eng.nodes[n].active_from for n, t in sorted(eng.ejected.items())}}
