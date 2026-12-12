"""Creating and verifying bundles (SPEC 4.4, 8.1). Shared by mesh, intel and trust."""
from . import config as C
from . import crypto
from .models import Bundle, bundle_id


def create_bundle(eng, author_id, type_, body, ttl=C.BUNDLE_TTL):
    """Author, sign and store a new bundle at its author."""
    n = eng.nodes[author_id]
    b = Bundle(bundle_id(author_id, type_, body, eng.t), type_, author_id, eng.t, ttl, body, "")
    b.sig = crypto.sign(n.sk, b.signed_text())
    n.store[b.id] = b
    n.seen.add(b.id)
    return b


def verify_bundle(eng, b):
    """Return (ok, culprit, hop_index). Culprit rules follow SPEC 8.1."""
    h_now = b.body_hash()
    for i, h in enumerate(b.hops):
        if not crypto.verify(eng.nodes[h.node].pk, f"{b.id}|{h.body_hash}|{h.node}", h.sig):
            return False, h.node, i
    author_ok = (b.id == bundle_id(b.author, b.type, b.body, b.created)
                 and crypto.verify(eng.nodes[b.author].pk, b.signed_text(), b.sig))
    if author_ok:
        for i, h in enumerate(b.hops):
            if h.body_hash != h_now:       # a hop declared a hash the body never had
                return False, h.node, i
        return True, None, -1
    if not b.hops:
        return False, None, -1
    if b.hops[-1].body_hash != h_now:      # last forwarder sent other bytes than it declared
        return False, b.hops[-1].node, len(b.hops) - 1
    i = len(b.hops) - 1
    while i > 0 and b.hops[i - 1].body_hash == h_now:
        i -= 1                             # first hop to declare the altered hash
    return False, b.hops[i].node, i
