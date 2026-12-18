"""Seeded random instance generator (numpy.random.default_rng(seed))."""

from __future__ import annotations

import numpy as np

SEEDS = range(20261221, 20261321)  # 20261221 .. 20261320 inclusive, 100 seeds


def instance(seed: int, n: int | None = None, *, pair_density: float = 0.3,
             with_side_constraints: bool = True) -> dict:
    rng = np.random.default_rng(seed)
    n = int(rng.integers(6, 15)) if n is None else n
    ids = list(range(n))
    u = np.round(rng.normal(3.0, 3.0, n), 6)
    res = {"budget": "usd", "hours": "h"}
    cost = {r: np.round(rng.uniform(0.5, 5.0, n), 4) for r in res}
    limits = {r: float(np.round(cost[r].sum() * rng.uniform(0.25, 0.6), 4)) for r in res}
    eligible = [True] * n
    excl, pre, forced = [], [], []
    if with_side_constraints:
        for i in rng.choice(n, size=int(rng.integers(0, 2)), replace=False):
            eligible[int(i)] = False
        for _ in range(int(rng.integers(0, 3))):
            g = sorted(int(v) for v in rng.choice(n, size=2, replace=False))
            if g not in excl:
                excl.append(g)
        for _ in range(int(rng.integers(0, 3))):
            i, j = (int(v) for v in rng.choice(n, size=2, replace=False))
            if (i, j) not in pre and (j, i) not in pre:
                pre.append((i, j))
        if rng.random() < 0.15:
            forced.append(int(rng.integers(0, n)))
    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < pair_density:
                pairs.append({"a": i, "b": j, "J": float(np.round(rng.normal(0.0, 3.0), 6))})
    cmax = int(rng.integers(2, n + 1))
    cmin = int(rng.integers(0, min(3, cmax) + 1))
    return {
        "utility_unit": "pts",
        "candidates": [
            {"id": i, "utility": float(u[i]), "eligible": eligible[i],
             "cost": {r: {"value": float(cost[r][i]), "unit": res[r]} for r in res}}
            for i in ids
        ],
        "interactions": pairs,
        "resources": [{"name": r, "unit": res[r], "limit": limits[r]} for r in res],
        "cardinality": {"min": cmin, "max": cmax},
        "exclusions": excl,
        "prerequisites": [{"item": i, "requires": j} for i, j in pre],
        "forced": forced,
    }
