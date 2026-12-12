"""Trust evidence, scores, ejection (SPEC 7). Every change is narrated via eng.emit."""
from . import config as C
from .models import label

NARRATED = ("HQ", "A1", "B1", "C1")   # observers whose trust changes reach the log


def score(node, target):
    a, b = node.trust[target]
    return a / (a + b)


def band(x):
    return "ok" if x >= C.STATE_OK else "doubt" if x >= C.STATE_DOUBT else "hostile"


def apply(eng, observer, target, da, db, reason):
    """Update observer's [a, b] for target; log when HQ or a leader changes band or moves 0.15+."""
    before = score(observer, target)
    pair = observer.trust[target]
    pair[0] = min(pair[0] + da, C.A_CAP) if da else pair[0]
    pair[1] += db
    after = score(observer, target)
    if observer.id in NARRATED and (band(before) != band(after) or abs(after - before) >= 0.15):
        eng.emit("trust", "feedback",
                 f"{observer.id} now trusts {target} at {after:.2f} (was {before:.2f}): {reason}",
                 node=target, severity="ok" if after > before else "warn" if band(after) == "doubt" else "alert")


def tamper_evidence(eng, observer, culprit, bundle, hop):
    """Blame `culprit` for a failed signature or hop-hash check at `observer`."""
    apply(eng, observer, culprit, 0, C.TAMPER_PENALTY, "altered a bundle in transit")
    key = (culprit, bundle.id)
    if key in eng.evidence_seen:
        return
    eng.evidence_seen.add(key)
    where = f"hop {hop + 1} of {len(bundle.hops)}" if hop >= 0 else "the sender"
    eng.emit("evidence", "processing",
             f"{observer.id} rejected {label(bundle)} by {bundle.author}: {culprit} altered it in transit",
             node=culprit, severity="alert",
             why=f"author signature failed; {culprit} is the first forwarder to declare the altered "
                 f"body hash ({where}); trust penalty {C.TAMPER_PENALTY} applied")
