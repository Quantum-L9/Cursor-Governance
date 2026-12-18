"""MC-A56 W6 fixture in the harness input schema, rebuilt from its seed.

Recipe as in the relayed pack (mca56/04-experiments/bench_w3_w6_scoring_joint.py
w6(), seed SEED+6 = 20261221; replay/portfolio.py solve(seed)): n=12,
u ~ U(1,10), cost ~ U(1,6), budget 10, choose 1..3; the three highest-utility
candidates are pairwise substitutes J = -0.8*min(u_i, u_j); order[5], order[6]
are complements J = +6; order[3], order[4] are mutually exclusive; order[8] is
ineligible; order[9] has UNKNOWN utility (its generated value is discarded,
never used as evidence).
"""

from __future__ import annotations

import itertools

import numpy as np

W6_SEED = 20261221
SEEDS = range(20261221, 20261321)


def instance(seed: int = W6_SEED, *, unknown_utility=None) -> dict:
    """unknown_utility=None leaves the unknown as missing evidence; a float
    supplies it as known evidence (the below/at/above scenarios)."""
    rng = np.random.default_rng(seed)
    n = 12
    u = rng.uniform(1, 10, n)
    cost = rng.uniform(1, 6, n)
    order = [int(i) for i in np.argsort(-u)]
    pairs = {}
    for a, b in itertools.combinations(order[:3], 2):
        pairs[(a, b)] = float(-0.8 * min(u[a], u[b]))
    pairs[(order[5], order[6])] = 6.0
    banned, unknown = order[8], order[9]
    cands = []
    for i in range(n):
        ui = float(u[i])
        if i == unknown:
            ui = unknown_utility
        cands.append({"id": i, "utility": ui, "eligible": i != banned,
                      "cost": {"budget": {"value": float(cost[i]), "unit": "credits"}}})
    return {
        "utility_unit": "pts",
        "candidates": cands,
        "interactions": [{"a": a, "b": b, "J": J} for (a, b), J in pairs.items()],
        "resources": [{"name": "budget", "unit": "credits", "limit": 10.0}],
        "cardinality": {"min": 1, "max": 3},
        "exclusions": [[order[3], order[4]]],
        "prerequisites": [],
        "forced": [],
        "_meta": {"seed": seed, "unknown_id": unknown, "banned_id": banned, "order": order},
    }


def strip_meta(raw: dict) -> dict:
    return {k: v for k, v in raw.items() if k != "_meta"}
