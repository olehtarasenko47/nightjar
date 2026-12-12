"""Optional HQ (SPEC section 20): when the assessor goes silent the lowest live leader takes over."""
from . import config as C
from .mesh import LEADERS
from .models import label


def kill_hq(eng):
    """Operator command: HQ goes offline for good. Nothing else is told."""
    if not eng.hq_up:
        return
    eng.hq_up = False
    eng.kill_t = eng.t
    eng.nodes["HQ"].online = False
    eng.emit("authority", "", "KILL HQ: HQ is offline; nodes keep fusing from the reports they hold",
             node="HQ", severity="alert",
             why="no node is told; leaders notice only that HQ's heartbeat has stopped")


def live_leaders(eng):
    return [eng.nodes[x] for x in LEADERS if eng.nodes[x].online and x not in eng.ejected]


def tick(eng):
    """The lowest-id live leader that hears nothing from the assessor for HQ_SILENCE takes over."""
    if not eng.trust_on or eng.blackout:
        return
    if eng.assessor_up():
        return
    for lead in sorted(live_leaders(eng), key=lambda n: n.id):
        if eng.t - lead.last_auth_seen > C.HQ_SILENCE:
            takeover(eng, lead)
        return


def takeover(eng, lead):
    old = eng.assessor
    silent = eng.t - lead.last_auth_seen
    eng.assessor = lead.id
    eng.authorities.add(lead.id)
    held = adopt_reports(eng, lead)
    for n in eng.nodes.values():
        n.last_auth_seen = eng.t
    eng.emit("authority", "direction",
             f"{lead.id} takes over tasking and assessments: nothing heard from {old} for {silent} s",
             node=lead.id, severity="alert",
             why=f"{lead.id} is the lowest-id live leader; it rebuilt its task table from the {held} report(s) "
                 f"in its own store. Every node re-verifies its assessments from the embedded signed reports")


def adopt_reports(eng, lead):
    """The new assessor fuses only what it holds itself."""
    for task in eng.tasks.values():
        task.reports, task.rx = {}, {}
    n = 0
    for b in sorted(lead.store.values(), key=lambda x: x.id):
        task = eng.tasks.get(b.body.get("task_id")) if b.type == "REPORT" else None
        if task and b.author not in lead.revoked and b.author not in task.reports:
            task.reports[b.author] = b
            task.rx[b.author] = eng.t
            n += 1
    for task in eng.tasks.values():
        task.last_n = len(task.reports) if task.rev else 0
    return n
