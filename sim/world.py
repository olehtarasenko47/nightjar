"""Map layout, checkpoints, ground truth (SPEC 4.1, 4.2, 5)."""
import random

from . import config as C

HQ_POS = (500.0, 350.0)
# Cluster centres: all pairs > 300 apart, none within radio range of HQ.
CLUSTER_CENTRES = {"A": (270.0, 160.0), "B": (730.0, 160.0), "C": (500.0, 560.0)}
# Leader at the centre, three members around it (all within 140 of each other).
# Cluster C's fourth member sits south so no cell is inside HQ's radio range.
MEMBER_OFFSETS = {"A": [(0, 0), (-70, 45), (70, 45), (0, -65)],
                  "B": [(0, 0), (-70, 45), (70, 45), (0, -65)],
                  "C": [(0, 0), (-70, 45), (70, 45), (0, 70)]}

# Each checkpoint is seen by 4 or 5 cells from two clusters, so reports can be cross-checked.
CHECKPOINTS = {
    "CP1": (500.0, 190.0),   # A + B
    "CP2": (500.0, 70.0),    # A + B
    "CP3": (510.0, 160.0),   # A + B
    "CP4": (340.0, 390.0),   # A + C
    "CP5": (640.0, 380.0),   # B + C
    "CP6": (670.0, 400.0),   # B + C
}
VALUES = ("CLEAR", "PATROL", "CONVOY")


def cell_positions():
    out = {}
    for cl, (cx, cy) in CLUSTER_CENTRES.items():
        for i, (dx, dy) in enumerate(MEMBER_OFFSETS[cl]):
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
        self.table = {cp: [rng.choices(VALUES, weights=C.TRUTH_WEIGHTS)[0] for _ in range(10)]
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
