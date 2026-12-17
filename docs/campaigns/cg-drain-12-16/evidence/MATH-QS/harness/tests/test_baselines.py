"""Baselines on identical inputs: no baseline beats the MILP; exhaustive equals it."""

import pytest

from milpqs import baselines, generator
from milpqs.exhaustive import enumerate_all
from milpqs.solve import SUCCESS, solve
from milpqs.validate import validate


@pytest.mark.parametrize("seed", list(generator.SEEDS))
def test_baselines_never_beat_milp(seed):
    raw = generator.instance(seed)
    res = solve(raw, with_frontier=False)
    if res["status"] not in SUCCESS:
        return
    v = res["objective"]
    for b in (baselines.naive_top_k(raw), baselines.feasible_greedy(raw)):
        if b["check"]["feasible"]:
            assert b["check"]["objective_known"] <= v + 1e-6
    assert abs(enumerate_all(validate(raw))["value"] - v) <= 1e-6 * max(1, abs(v))
