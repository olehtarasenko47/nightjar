import json

from sim import intel, mesh
from sim import config as C
from sim.engine import Engine, SimPair


def seven_report_task():
    eng = Engine(7, True)
    eng.step(5)
    task = intel.Task("T50", "CP1", eng.t)
    eng.tasks["T50"] = task
    values = {"A1": "CONVOY", "A2": "CONVOY", "A3": "CLEAR", "B1": "CONVOY", "B2": "CONVOY",
              "C1": "CONVOY", "C2": "PATROL"}
    for author, v in values.items():
        task.reports[author] = mesh.create_bundle(eng, author, "REPORT",
                                                  {"task_id": "T50", "checkpoint": "CP1", "value": v, "grid": "x"})
    return eng, task


def test_evidence_is_capped_to_top_five_by_weight_but_totals_stay_correct():
    eng, task = seven_report_task()
    intel.publish(eng, task)
    rec = eng.assess["T50"]
    ev = rec["evidence"]
    assert len(ev) == C.EVIDENCE_CAP == 5
    weights = [e["weight"] for e in ev]
    assert weights == sorted(weights, reverse=True)
    assert rec["evidence_n"] == 7 and rec["n"] == 7
    assert len({g for g in eng.graded if g[0] == "T50"}) == 7          # every report was graded
    assert {("T50", "A3"), ("T50", "C2")} <= eng.flagged               # even those not shown


def test_snapshot_row_reports_the_full_count():
    from sim import snapshot
    eng, task = seven_report_task()
    intel.publish(eng, task)
    rows = snapshot.assessment_rows(eng, eng, None)
    assert rows[-1]["evidence_n"] == 7 and len(rows[-1]["evidence"]) == 5


def test_largest_frame_of_the_scripted_run_is_well_under_30kb():
    p = SimPair(7, autoplay=True)
    worst = 0
    while not p.finished:
        p.step(1)
        worst = max(worst, len(json.dumps(p.snapshot())))
    assert worst < 26_000, worst
