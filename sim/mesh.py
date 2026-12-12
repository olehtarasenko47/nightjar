"""Contacts, couriers, store-and-forward, hop-chain verification (SPEC 4.3 to 4.5, 8.1)."""
import math
from dataclasses import dataclass

from . import behaviours, trust, world
from . import config as C
from . import crypto
from .models import Bundle, Hop, Packet, bundle_id, label

LEADERS = ("A1", "B1", "C1")


@dataclass
class Courier:
    route: list
    target: int
    pause: int = 0


def make_couriers():
    k1 = world.courier_waypoints()
    k2 = list(reversed(k1))
    # K2 runs the reversed loop starting at HQ, so it is never a mirror image of K1.
    return {"K1": Courier(k1, 1), "K2": Courier(k2, 3)}, {"K1": k1[0], "K2": k2[2]}


def move_couriers(eng):
    for cid, c in eng.couriers.items():
        n = eng.nodes[cid]
        if c.pause > 0:
            c.pause -= 1
            continue
        tx, ty = c.route[c.target]
        d = math.hypot(tx - n.x, ty - n.y)
        if d <= C.COURIER_SPEED:
            n.x, n.y = tx, ty
            c.target = (c.target + 1) % len(c.route)
            c.pause = C.COURIER_PAUSE
        else:
            n.x += (tx - n.x) / d * C.COURIER_SPEED
            n.y += (ty - n.y) / d * C.COURIER_SPEED


def create_bundle(eng, author_id, type_, body, ttl=C.BUNDLE_TTL):
    """Author, sign and store a new bundle at its author."""
    n = eng.nodes[author_id]
    b = Bundle(bundle_id(author_id, type_, body, eng.t), type_, author_id, eng.t, ttl, body, "")
    b.sig = crypto.sign(n.sk, b.signed_text())
    n.store[b.id] = b
    n.seen.add(b.id)
    return b


def radio_pairs(eng):
    ids = sorted(eng.nodes)
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            na, nb = eng.nodes[a], eng.nodes[b]
            if (na.x - nb.x) ** 2 + (na.y - nb.y) ** 2 > C.RADIO_RANGE ** 2:
                continue
            if b in na.revoked or a in nb.revoked:
                continue
            out.append((a, b))
    return out


def contacts(eng):
    """(a, b, kind) for every live link this tick."""
    out = [(a, b, "radio") for a, b in radio_pairs(eng)]
    if not eng.blackout:
        out += [("HQ", ld, "backbone") for ld in LEADERS
                if ld not in eng.nodes["HQ"].revoked and "HQ" not in eng.nodes[ld].revoked]
    return out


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


def _send(eng, src, dst, bw):
    s, d = eng.nodes[src], eng.nodes[dst]
    ids = [bid for bid, b in s.store.items()
           if bid not in d.seen and bid not in d.pending and bid not in s.dropped
           and (bid, src) not in d.rejected and eng.t - b.created <= b.ttl]
    ids.sort(key=lambda i: (s.store[i].created, i))
    sent = 0
    for bid in ids:
        if sent >= bw:
            break
        out = s.store[bid].copy()
        before = out.body_hash()
        if not behaviours.forward(eng, s, out):
            s.dropped.add(bid)
            continue
        h = out.body_hash()
        out.hops.append(Hop(src, h, crypto.sign(s.sk, f"{bid}|{h}|{src}")))
        eng.pkt_n += 1
        pkt = Packet(f"p{eng.pkt_n}", src, dst, out.type, eng.t, eng.t + C.TRANSIT_TICKS, h != before)
        eng.packets.append(pkt)
        eng.inflight.append((pkt, out))
        d.pending.add(bid)
        sent += 1


def exchange(eng):
    for a, b, kind in contacts(eng):
        bw = C.BACKBONE_BW if kind == "backbone" else C.RADIO_BW
        _send(eng, a, b, bw)
        _send(eng, b, a, bw)


STAGE = {"TASKING": "direction", "REPORT": "collection", "ASSESSMENT": "dissemination"}


def describe(b):
    """Short plain-English description of a bundle for the log."""
    if b.type == "REPORT":
        return f"report {label(b)} ({b.body['checkpoint']}: {b.body['value']})"
    if b.type == "TASKING":
        return f"tasking {label(b)} ({b.body['checkpoint']})"
    if b.type == "ASSESSMENT":
        return f"assessment {label(b)} ({b.body['checkpoint']}: {b.body['value']})"
    return f"{b.type.lower()} {label(b)}"


def narrate_arrival(eng, sender, d, b):
    """One line per bundle per first arrival at a new cluster or at HQ (never every radio hop)."""
    place = "HQ" if d.id == "HQ" else d.cluster
    if not place or (b.id, place) in eng.arrived:
        return
    eng.arrived.add((b.id, place))
    home = "HQ" if b.author == "HQ" else eng.nodes[b.author].cluster
    if place == home:
        return
    via = f" via {sender}" if sender != b.author else ""
    where = "HQ" if place == "HQ" else f"cluster {place}"
    checked = (f"author signature and {len(b.hops)} hop signature(s) verified"
               if eng.trust_on else "no verification (trust off)")
    eng.emit("delivery", STAGE.get(b.type, ""),
             f"{describe(b)[0].upper()}{describe(b)[1:]} from {b.author} reached {where}{via} after {eng.t - b.created} s",
             node=d.id, severity="ok" if place == "HQ" else "info", why=checked)


def narrate_handovers(eng, handovers):
    """Courier pickups and deliveries, one line per courier/peer pair per tick."""
    for (src, dst), bundles in handovers.items():
        kinds = {}
        for b in bundles:
            kinds[b.type] = kinds.get(b.type, 0) + 1
        what = ", ".join(f"{n} {k.lower()}{'s' if n > 1 else ''}" for k, n in sorted(kinds.items()))
        if src in eng.couriers:
            text, node = f"{src} delivered {what} to {dst}", src
        else:
            text, node = f"{dst} picked up {what} from {src}", dst
        eng.emit("courier", STAGE.get(bundles[0].type, ""), text, node=node)


def deliver(eng):
    handovers = {}
    due = [f for f in eng.inflight if f[0].arrive <= eng.t]
    eng.inflight = [f for f in eng.inflight if f[0].arrive > eng.t]
    for pkt, b in due:
        d = eng.nodes[pkt.dst]
        d.pending.discard(b.id)
        if receive(eng, pkt.src, d, b) and (pkt.src in eng.couriers or d.id in eng.couriers):
            handovers.setdefault((pkt.src, d.id), []).append(b)
    narrate_handovers(eng, handovers)
    eng.packets = [p for p in eng.packets if p.arrive >= eng.t]


def receive(eng, sender, d, b):
    """Accept or reject a delivered bundle. True if it was stored."""
    if sender in d.revoked or b.author in d.revoked or b.id in d.seen:
        return False
    if eng.trust_on:
        ok, culprit, hop = verify_bundle(eng, b)
        if not ok:
            d.rejected.add((b.id, sender))
            trust.tamper_evidence(eng, d, culprit or sender, b, hop)
            return False
        if sender == b.author:
            eng.nodes[sender].custody[b.id] = d.id      # receipt: first custodian
    d.store[b.id] = b
    d.seen.add(b.id)
    narrate_arrival(eng, sender, d, b)
    eng.on_receive(d, b)
    return True


def expire(eng):
    for n in eng.nodes.values():
        for bid in [i for i, b in n.store.items() if eng.t - b.created > b.ttl]:
            del n.store[bid]
