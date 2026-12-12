"""Map layout, checkpoints, ground truth (SPEC 4.1, 4.2, 5)."""
import random

from . import config as C

HQ_POS = (500.0, 350.0)
# Cluster centres: all pairs > 300 apart, none within radio range of HQ.
CLUSTER_CENTRES = {"A": (300.0, 200.0), "B": (700.0, 200.0), "C": (500.0, 560.0)}
# Leader at the centre, three members around it (all within 130 of each other).
MEMBER_OFFSETS = [(0, 0), (-70, 45), (70, 45), (0, -65)]

CHECKPOINTS = {
    "CP1": (500.0, 90.0),
    "CP2": (390.0, 400.0),
    "CP3": (640.0, 210.0),
    "CP4": (610.0, 400.0),
    "CP5": (240.0, 330.0),
    "CP6": (500.0, 480.0),
}
VALUES = ("CLEAR", "PATROL", "CONVOY")


def cell_positions():
    out = {}
    for cl, (cx, cy) in CLUSTER_CENTRES.items():
        for i, (dx, dy) in enumerate(MEMBER_OFFSETS):
            out[f"{cl}{i + 1}"] = (cx + dx, cy + dy)
    return out


def courier_waypoints():
    """K1 loop: A1 -> HQ -> B1 -> HQ -> C1 -> HQ."""
    cells = cell_positions()
    return [cells["A1"], HQ_POS, cells["B1"], HQ_POS, cells["C1"], HQ_POS]


class Ground:
    """Ground truth per checkpoint over time. Overrides come from the scenario."""

    SEG = 90

    def __init__(self, seed):
        rng = random.Random(f"{seed}:world")
        self.table = {cp: [rng.choices(VALUES, weights=(2, 4, 4))[0] for _ in range(10)]
                      for cp in CHECKPOINTS}
        self.overrides = []   # (cp, t0, t1, value)

    def truth(self, cp, t):
        for ocp, t0, t1, val in self.overrides:
            if ocp == cp and t0 <= t < t1:
                return val
        return self.table[cp][min(t // self.SEG, len(self.table[cp]) - 1)]

    def cells_in_range(self, cp, cell_pos):
        x, y = CHECKPOINTS[cp]
        return [n for n, (nx, ny) in cell_pos.items()
                if (nx - x) ** 2 + (ny - y) ** 2 <= C.OBS_RANGE ** 2]
