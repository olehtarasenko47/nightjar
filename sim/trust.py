"""Trust evidence, scores, ejection (SPEC 7, 8.2, 8.3). Every change is narrated via eng.emit."""
from . import config as C
from . import crypto, fusion
from .bundles import create_bundle, verify_bundle
from .models import Bundle, bundle_id, label

NARRATED = ("HQ", "A1", "B1", "C1")  # leaders and the original HQ   # observers whose trust changes reach the log
LEADERS = ("A1", "B1", "C1")


def score(node, target):
    a, b = node.trust[target]
    return a / (a + b)


def hq_score(eng, author):
    """T_eff at the assessor. trust_digest peer term is cut (SPEC 7): T_eff = T_own."""
    if not eng.trust_on or author == eng.assessor:
        return 1.0
    return score(eng.nodes[eng.assessor], author)


def band(x):
    return "ok" if x >= C.STATE_OK else "doubt" if x >= C.STATE_DOUBT else "hostile"


def apply(eng, observer, target, da, db, reason):
    """Update observer's [a, b] for target; log when HQ or a leader changes band or moves 0.15+."""
    if target not in observer.trust:
        return
    before = score(observer, target)
    pair = observer.trust[target]
    if da:
        pair[0] = min(pair[0] + da, C.A_CAP)
    pair[1] += db
    after = score(observer, target)
    if observer.id in NARRATED and after < before and (band(before) != band(after) or before - after >= 0.15):
        eng.emit("trust", "feedback",
                 f"{observer.id} now trusts {target} at {after:.2f} (was {before:.2f}): {reason}",
                 node=target, severity="warn" if band(after) == "doubt" else "alert")


def tamper_evidence(eng, observer, culprit, bundle, hop):
    """Blame `culprit` for a failed signature or hop-hash check at `observer`."""
    apply(eng, observer, culprit, 0, C.TAMPER_PENALTY, "altered a bundle in transit")
    observer.proofs.setdefault(culprit, bundle.to_dict())
    if bundle.type == "REPORT":
        eng.flagged.add((bundle.body["task_id"], bundle.author))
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


def forged_evidence(eng, observer, sender, bundle, signed=False):
    """A bundle claiming an authority role was rejected: bad signature or not an assessor."""
    eng.forged_rejected += 1
    eng.flagged.add(("forged", bundle.id))
    if signed:
        why = (f"{bundle.author} signed it correctly but is not an assessor; only HQ or a leader that "
               f"took over may issue {bundle.type.lower()}s")
        what = f"{observer.id} rejected a {bundle.type} from {bundle.author}: not an authorised assessor"
    else:
        why = (f"the signature does not match {bundle.author}'s public key and the source ({sender}) is "
               f"not a node in the mesh; no trust score was touched")
        what = f"{observer.id} rejected a forged {bundle.type} claiming to be {bundle.author}"
    eng.emit("forged", "processing", what, node=observer.id, severity="alert", why=why)


def spoof(eng, kind):
    """Inject a forged bundle, signed with a key nobody knows, at a leader (round-robin)."""
    victim = eng.nodes[LEADERS[eng.spoof_n % len(LEADERS)]]
    eng.spoof_n += 1
    sk, _ = crypto.make_keypair(eng.seed, "OUTSIDER")
    if kind == "TASKING":
        body = {"task_id": f"T{900 + eng.spoof_n}", "checkpoint": "CP1"}
    else:
        body = {"task_id": f"T{900 + eng.spoof_n}", "checkpoint": "CP1", "value": "CLEAR",
                "confidence": 0.99, "grade": "A1", "rev": 1, "reports": []}
    b = Bundle(bundle_id("HQ", kind, body, eng.t), kind, "HQ", eng.t, C.BUNDLE_TTL, body, "")
    b.sig = crypto.sign(sk, b.signed_text())
    eng.emit("spoof", "", f"An outsider injects a forged {kind} claiming to be HQ at {victim.id}",
             node=victim.id, severity="warn")
    from . import mesh
    return not mesh.receive(eng, "OUTSIDER", victim, b)


def evaluate(eng, node, ab):
    """Verifiable analysis (SPEC 8.3): re-check an ASSESSMENT with this node's own trust table."""
    body = ab.body
    eng.cycle_counts["feedback"] += 1
    valid = []
    for rd in body["reports"]:
        rb = Bundle.from_dict(rd)
        ok, culprit, hop = verify_bundle(eng, rb)
        if not ok:
            tamper_evidence(eng, node, culprit or rb.author, rb, hop)
        elif rb.author not in node.revoked:
            valid.append(rb)
    entries = [(rb.author, eng.nodes[rb.author].cluster, rb.body["value"]) for rb in valid]
    res = fusion.fuse(entries, lambda a: score(node, a) if a != node.id else 1.0, True)
    if res is None:
        return
    if res["value"] != body["value"] and ("dispute", body["task_id"], body["rev"]) not in eng.evidence_seen:
        eng.evidence_seen.add(("dispute", body["task_id"], body["rev"]))
        eng.emit("dispute", "feedback",
                 f"{node.id} disputes {body['task_id']} rev {body['rev']}: it computes {res['value']}, "
                 f"{ab.author} said {body['value']}", node=node.id, severity="warn", why=fusion.explain(res))
    judge(eng, node, body["task_id"], body["checkpoint"], valid, res)


def judge(eng, node, task_id, checkpoint, reports, res):
    """Score each report against a quorum verdict (2+ clusters, enough confidence), once per node."""
    if res["clusters"] < 2 or res["confidence"] < C.QUORUM_CONF:
        return
    for rb in reports:
        key = (task_id, rb.author)
        if key in node.judged or rb.author == node.id:
            continue
        node.judged.add(key)
        if rb.body["value"] != res["value"]:
            apply(eng, node, rb.author, 0, C.LIE_PENALTY,
                  f"{checkpoint} report said {rb.body['value']}, quorum verdict {res['value']}")
        else:
            apply(eng, node, rb.author, 1, 0, "report corroborated by independent clusters")


def local_fusion(eng):
    """SPEC section 20: every node fuses locally from the reports it holds, without waiting for an
    assessment. A node needs 3+ reports on a task before it forms a view."""
    for node in eng.nodes.values():
        if node.role == "courier" or not node.online:
            continue
        by_task = {}
        for b in node.store.values():
            if b.type == "REPORT" and b.author not in node.revoked:
                by_task.setdefault(b.body["task_id"], []).append(b)
        for tid, reports in sorted(by_task.items()):
            if len(reports) < C.LOCAL_MIN_REPORTS or all((tid, b.author) in node.judged or b.author == node.id
                                                         for b in reports):
                continue
            entries = [(b.author, eng.nodes[b.author].cluster, b.body["value"]) for b in reports]
            res = fusion.fuse(entries, lambda a: score(node, a) if a != node.id else 1.0, True)
            judge(eng, node, tid, reports[0].body["checkpoint"], reports, res)


def tick(eng):
    if eng.t % C.LOCAL_EVERY == 0:
        local_fusion(eng)
    if eng.t % C.DECAY_EVERY == 0:
        for n in eng.nodes.values():
            for pair in n.trust.values():
                pair[0] = 1 + (pair[0] - 1) * C.DECAY
                pair[1] = 1 + (pair[1] - 1) * C.DECAY
        check_drops(eng)
        for lead in LEADERS:
            leader_round(eng, eng.nodes[lead])


def check_drops(eng):
    """SPEC 8.2: a report missing from every ACK 90 s after creation blames its first custodian."""
    quiet = eng.blackout or eng.t < eng.dark_until
    for n in eng.nodes.values():
        for bid, cust in sorted(n.custody.items()):
            b = n.store.get(bid)
            if b is None or b.type != "REPORT" or bid in n.checked or eng.t < b.created + C.DROP_CHECK_AFTER:
                continue
            n.checked.add(bid)
            if bid in n.acked or quiet or cust in n.revoked:
                continue
            n.miss[cust] = n.miss.get(cust, 0) + 1
            if n.miss[cust] >= 2:
                apply(eng, n, cust, 0, C.DROP_PENALTY, "reports it held never reached HQ")
                if n.id in NARRATED:
                    eng.emit("evidence", "processing",
                             f"{n.id} suspects {cust} dropped report {label(b)}: no HQ ACK after "
                             f"{C.DROP_CHECK_AFTER} s", node=cust, severity="warn",
                             why=f"{cust} was first custodian of {n.miss[cust]} of {n.id}'s reports that HQ never acknowledged")


def sign_text(target):
    return f"revoke|{target}"


def leader_round(eng, lead):
    """Propose or co-sign revocations (SPEC 7.1)."""
    for target in sorted(lead.trust):
        if target == "HQ" or target in lead.revoked:
            continue
        sigs = lead.revo_sigs.get(target, {})
        if lead.id in sigs:
            continue
        a, b = lead.trust[target]
        t = score(lead, target)
        propose = t < C.EJECT_T and (a + b - 2) >= C.MIN_EVIDENCE
        cosign = bool({k for k in sigs if k != target}) and t < C.COSIGN_T
        if not (propose or cosign):
            continue
        signers = dict(sigs)
        signers[lead.id] = crypto.sign(lead.sk, sign_text(target))
        body = {"target": target, "reason": "trust below threshold with enough evidence",
                "signers": [{"leader": k, "sig": v} for k, v in sorted(signers.items())]}
        if target in lead.proofs:          # a tampered bundle: any leader can re-verify it
            body["proof"] = lead.proofs[target]
        create_bundle(eng, lead.id, "REVOCATION", body)
        verb = "proposes ejecting" if propose and not sigs else "co-signs ejection of"
        eng.emit("eject", "feedback", f"{lead.id} {verb} {target} (trust {t:.2f}, evidence {a + b - 2:.0f})",
                 node=target, severity="alert",
                 why=f"{len(signers)} leader signature(s) so far; 2 are needed")
        register_revocation(eng, lead, body)


def register_revocation(eng, node, body):
    """Merge valid leader signatures; at 2 (excluding the target) the node revokes it."""
    target = body["target"]
    if target in node.revoked or target == "HQ" or target == node.id:
        return
    sigs = node.revo_sigs.setdefault(target, {})
    proof = body.get("proof")
    if proof and target not in node.proofs:
        pb = Bundle.from_dict(proof)
        ok, culprit, hop = verify_bundle(eng, pb)
        if not ok and culprit == target:   # checked for myself, not taken on trust
            tamper_evidence(eng, node, target, pb, hop)
    for s in body["signers"]:
        lead = s["leader"]
        if lead in LEADERS and lead != target and crypto.verify(eng.nodes[lead].pk, sign_text(target), s["sig"]):
            sigs[lead] = s["sig"]
    if len(sigs) >= 2:
        node.revoked.add(target)
        for bid in [i for i, b in node.store.items() if b.author == target]:
            del node.store[bid]
        if target not in eng.ejected:
            eng.ejected[target] = eng.t
            eng.nodes[target].ejected = True
            eng.emit("eject", "feedback",
                     f"{target} EJECTED: revocation signed by {' and '.join(sorted(sigs))}, now spreading to all nodes",
                     node=target, severity="alert",
                     why=f"first applied at {node.id}; honest nodes stop exchanging with {target} and discard its bundles")
