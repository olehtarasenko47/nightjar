"""Stretch: couriers detour around checkpoints that a trusted CONVOY assessment in their own store flags."""
import math

from . import config as C
from . import world


def danger_zones(eng, cid):
    """Checkpoints this courier currently believes are CONVOY, from assessments it carries."""
    latest = {}
    for b in eng.nodes[cid].store.values():
        if b.type != "ASSESSMENT" or eng.t - b.created > C.DETOUR_TTL:
            continue
        cp = b.body["checkpoint"]
        if cp not in latest or (b.created, b.body["rev"]) > (latest[cp].created, latest[cp].body["rev"]):
            latest[cp] = b
    return {cp: b for cp, b in sorted(latest.items())
            if b.body["value"] == "CONVOY" and b.body["confidence"] >= C.DETOUR_CONF}


def closest(a, b, c):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((c[0] - ax) * dx + (c[1] - ay) * dy) / (dx * dx + dy * dy)))
    return ax + t * dx, ay + t * dy


def clamp(p):
    return (min(max(p[0], 20.0), C.MAP_W - 20.0), min(max(p[1], 20.0), C.MAP_H - 20.0))


def _dist(p, c):
    return math.hypot(p[0] - c[0], p[1] - c[1])


TURNS = (0, 20, -20, 40, -40, 70, -70, 110, -110, 180)


def _detour(a, z, zones, depth):
    """Waypoints between a and z (exclusive) that keep every leg clear of every zone, or None."""
    hits = [k for k, c in zones.items() if _dist(closest(a, z, c), c) < C.DETOUR_R]
    if not hits:
        return []
    if depth == 0:
        return None
    k = min(hits, key=lambda h: _dist(a, closest(a, z, zones[h])))
    c = zones[k]
    q = closest(a, z, c)
    vx, vy = q[0] - c[0], q[1] - c[1]
    if math.hypot(vx, vy) < 1e-6:
        vx, vy = -(z[1] - a[1]), z[0] - a[0]
    base = math.atan2(vy, vx)
    for scale in (1.1, 1.4):
        for turn in TURNS:
            ang = base + math.radians(turn)
            pt = clamp((c[0] + math.cos(ang) * C.DETOUR_R * scale, c[1] + math.sin(ang) * C.DETOUR_R * scale))
            if any(_dist(pt, o) < C.DETOUR_R for o in zones.values()):
                continue
            left, right = _detour(a, pt, zones, depth - 1), _detour(pt, z, zones, depth - 1)
            if left is not None and right is not None:
                return left + [pt] + right
    return None


def plan(eng, cid, start, goal):
    """Waypoints to visit between `start` and `goal` so the path stays outside every danger zone.

    Returns (legs, avoided). If no safe detour exists the courier takes the direct route.
    """
    zones = {cp: world.CHECKPOINTS[cp] for cp in danger_zones(eng, cid)}
    legs = _detour(start, goal, zones, 2)
    if not legs:
        return [], []
    direct = [k for k, c in zones.items() if _dist(closest(start, goal, c), c) < C.DETOUR_R]
    return legs, sorted(direct)
