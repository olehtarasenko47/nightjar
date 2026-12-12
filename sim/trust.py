"""Trust evidence, scores, ejection (SPEC 7). M1 carries tamper evidence only."""
from . import config as C


def score(node, target):
    a, b = node.trust[target]
    return a / (a + b)


def tamper_evidence(eng, observer, culprit, bundle, hop):
    """Blame `culprit` for a failed signature or hop-hash check at `observer`."""
    observer.trust[culprit][1] += C.TAMPER_PENALTY
    key = (culprit, bundle.id)
    if key in eng.evidence_seen:
        return
    eng.evidence_seen.add(key)
    where = f"hop {hop + 1}" if hop >= 0 else "sender"
    eng.emit("evidence", "processing",
             f"{culprit} altered {bundle.type.lower()} {bundle.id[:6]} in transit (hash mismatch, {where})",
             node=culprit, severity="alert")
