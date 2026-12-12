"""Contacts, couriers, store-and-forward, hop-chain verification (SPEC 4.3 to 4.5, 8.1)."""
import json
import math
from dataclasses import dataclass

from . import behaviours, routing, trust, world
from .bundles import create_bundle, verify_bundle  # noqa: F401  (re-exported)
from . import config as C
from . import crypto
from .models import Bundle, Hop, Packet, label

LEADERS = ("A1", "B1", "C1")
AUTHORITY_TYPES = ("TASKING", "ASSESSMENT", "ACK")   # only an assessor may author these


@dataclass
class Courier:
    route: list
    target: int
    pause: int = 0
    legs: object = None      # detour waypoints before the next stop (None = not planned yet)
    avoid: object = ()       # checkpoints the current leg steers around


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
        if eng.detour and c.legs is None:
            c.legs, c.avoid = routing.plan(eng, cid, (n.x, n.y), c.route[c.target])
            if c.legs:
                eng.emit("courier", "", f"{cid} detours around {', '.join(c.avoid)}: an assessment it carries "
                         "says CONVOY there", node=cid, severity="warn",
                         why=f"route keeps {C.DETOUR_R} units clear of the flagged checkpoint(s)")
        tx, ty = c.legs[0] if c.legs else c.route[c.target]
        d = math.hypot(tx - n.x, ty - n.y)
        if d <= C.COURIER_SPEED:
            n.x, n.y = tx, ty
            if c.legs:
                c.legs.pop(0)
            else:
                c.target = (c.target + 1) % len(c.route)
                c.pause = C.COURIER_PAUSE
                c.legs, c.avoid = None, ()
        else:
            n.x += (tx - n.x) / d * C.COURIER_SPEED
            n.y += (ty - n.y) / d * C.COURIER_SPEED


def radio_pairs(eng):
    ids = sorted(eng.nodes)
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            na, nb = eng.nodes[a], eng.nodes[b]
            if not (na.online and nb.online):
                continue
            if (na.x - nb.x) ** 2 + (na.y - nb.y) ** 2 > C.RADIO_RANGE ** 2:
                continue
            if b in na.revoked or a in nb.revoked:
                continue
            out.append((a, b))
    return out


def contacts(eng):
    """(a, b, kind) for every live link this tick."""
    out = [(a, b, "radio") for a, b in radio_pairs(eng)]
    for a, b in backbone_pairs(eng):
        out.append((a, b, "backbone"))
    return out


def backbone_pairs(eng):
    """HQ to each leader; with HQ gone the leaders fall back to a leader-to-leader LoRa mesh."""
    if eng.blackout:
        return []
    live = [x for x in LEADERS if eng.nodes[x].online]
    if eng.nodes["HQ"].online:
        return [("HQ", x) for x in live if x not in eng.nodes["HQ"].revoked
                and "HQ" not in eng.nodes[x].revoked]
    return [(a, b) for i, a in enumerate(live) for b in live[i + 1:]
            if b not in eng.nodes[a].revoked and a not in eng.nodes[b].revoked]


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
        sealed = crypto.link_seal(eng.box(src, dst), json.dumps(out.to_dict(), sort_keys=True), eng.pkt_n)
        eng.packets.append(pkt)
        eng.inflight.append((pkt, sealed, eng.pkt_n))
        d.pending.add(bid)
        sent += 1


def exchange(eng):
    pairs = contacts(eng)
    eng.rng_mesh.shuffle(pairs)     # no node always wins the race to a courier
    for a, b, kind in pairs:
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
    for pkt, sealed, n in due:
        d = eng.nodes[pkt.dst]
        plain = crypto.link_open(eng.box(pkt.dst, pkt.src), sealed, n)
        if plain is None:
            continue
        b = Bundle.from_dict(json.loads(plain))
        d.pending.discard(b.id)
        if not d.online:
            continue                       # the radio went off while the packet was in the air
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
            if sender not in eng.nodes:
                trust.forged_evidence(eng, d, sender, b)
            else:
                trust.tamper_evidence(eng, d, culprit or sender, b, hop)
            return False
        if b.type in AUTHORITY_TYPES and b.author not in eng.authorities:
            d.rejected.add((b.id, sender))
            trust.forged_evidence(eng, d, sender, b, signed=True)
            return False
        if sender == b.author:
            eng.nodes[sender].custody.setdefault(b.id, d.id)      # receipt: first custodian
    d.store[b.id] = b
    d.seen.add(b.id)
    if b.author == eng.assessor:
        d.last_auth_seen = eng.t
    narrate_arrival(eng, sender, d, b)
    eng.on_receive(d, b)
    return True


def expire(eng):
    for n in eng.nodes.values():
        for bid in [i for i, b in n.store.items() if eng.t - b.created > b.ttl]:
            del n.store[bid]
