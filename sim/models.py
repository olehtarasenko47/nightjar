"""Plain dataclasses shared across the sim (SPEC section 4)."""
import json
from dataclasses import dataclass, field

from . import crypto


@dataclass
class Hop:
    node: str
    body_hash: str
    sig: str

    def to_dict(self):
        return {"node": self.node, "body_hash": self.body_hash, "sig": self.sig}


@dataclass
class Bundle:
    id: str
    type: str          # TASKING | REPORT | ASSESSMENT | RECEIPT | ACK | REVOCATION
    author: str
    created: int
    ttl: int
    body: dict
    sig: str
    hops: list = field(default_factory=list)

    def body_hash(self) -> str:
        return crypto.sha256_hex(crypto.canonical(self.body))

    def signed_text(self) -> str:
        return crypto.canonical([self.id, self.type, self.author, self.created, self.body])

    def to_dict(self):
        return {"id": self.id, "type": self.type, "author": self.author,
                "created": self.created, "ttl": self.ttl, "body": self.body,
                "sig": self.sig, "hops": [h.to_dict() for h in self.hops]}

    @staticmethod
    def from_dict(d):
        return Bundle(d["id"], d["type"], d["author"], d["created"], d["ttl"],
                      d["body"], d["sig"], [Hop(**h) for h in d.get("hops", [])])

    def copy(self):
        """Independent copy so a forwarder can alter body/hops without touching the sender's."""
        return Bundle.from_dict(json.loads(json.dumps(self.to_dict())))


def bundle_id(author: str, type_: str, body: dict, created: int) -> str:
    return crypto.sha256_hex(crypto.canonical([author, type_, body, created]))[:16]


@dataclass
class Event:
    t: int
    kind: str          # evidence | dispute | cycle | eject | courier | blackout ...
    stage: str         # direction|collection|processing|analysis|dissemination|feedback|""
    text: str
    node: str = ""
    severity: str = "info"   # info | ok | warn | alert
    seq: int = 0             # monotonic per run, starting at 1 (Amendment 1)
    why: str = ""            # optional detail line for the activity log

    def to_dict(self):
        d = {"seq": self.seq, "t": self.t, "kind": self.kind, "stage": self.stage,
             "text": self.text, "node": self.node, "severity": self.severity}
        if self.why:
            d["why"] = self.why
        return d


def label(b) -> str:
    """Short human label for a bundle, e.g. r_2f1a for a REPORT."""
    return f"{b.type[0].lower()}_{b.id[:4]}"


@dataclass
class Packet:
    id: str
    src: str
    dst: str
    type: str
    sent: int
    arrive: int
    tampered: bool = False
    encrypted: bool = True

    def to_dict(self):
        return {"id": self.id, "from": self.src, "to": self.dst, "type": self.type,
                "sent": self.sent, "arrive": self.arrive, "tampered": self.tampered,
                "encrypted": self.encrypted}


@dataclass
class Node:
    id: str
    role: str                  # hq | cell | courier
    cluster: str               # "A" | "B" | "C" | "" (HQ, couriers)
    is_leader: bool
    x: float
    y: float
    pk: str = ""
    sk: object = None
    behaviour: str = "honest"  # honest | liar | tamperer | sleeper
    flip_at: int = -1          # sleeper flip time
    active_from: int = 0       # behaviour active from this tick
    store: dict = field(default_factory=dict)      # bundle_id -> Bundle
    seen: set = field(default_factory=set)
    trust: dict = field(default_factory=dict)      # peer -> [a, b]
    revoked: set = field(default_factory=set)
    online: bool = True        # False: radio off, no exchange (operator command or killed HQ)
    last_auth_seen: int = 0    # last tick I accepted a bundle from the current assessor
    ejected: bool = False      # globally known ejected (set when revocation applies at HQ)
    pending: set = field(default_factory=set)      # bundle ids in flight towards this node
    rejected: set = field(default_factory=set)     # (bundle_id, sender) pairs that failed checks
    dropped: set = field(default_factory=set)      # bundle ids a tamperer chose not to forward
    custody: dict = field(default_factory=dict)    # my bundle id -> first custodian (receipts)
    reported: set = field(default_factory=set)     # task ids I already filed a report for
    judged: set = field(default_factory=set)       # (task_id, author) already judged by me
    acked: set = field(default_factory=set)        # report ids seen in an ACK
    miss: dict = field(default_factory=dict)       # custodian -> unacked reports of mine
    checked: set = field(default_factory=set)      # my report ids already drop-checked
    proofs: dict = field(default_factory=dict)     # culprit -> tampered bundle dict I rejected
    revo_sigs: dict = field(default_factory=dict)  # target -> {leader: sig} seen so far
