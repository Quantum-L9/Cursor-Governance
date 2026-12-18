"""Pack 04 adversarial instances, verbatim from the pack text (CTO ANSWER).
Kept alongside the lane's own constructions in test_a04_random_and_cases.py."""

import pytest

from milpqs import baselines, cases
from milpqs.checker import check
from milpqs.exhaustive import enumerate_all
from milpqs.solve import CHECKER_REJECTED, INFEASIBLE, OPTIMAL, OPTIMAL_NO_ACTION, solve
from milpqs.validate import validate


def _agrees_with_exhaustive(raw, res):
    ex = enumerate_all(validate(raw))
    assert abs(ex["value"] - res["objective"]) <= 1e-9
    assert [tuple(s) for s in res["optima"]] == ex["optima"]


def test_a04_pack_complement():
    raw = cases.pack_complement_precut()
    res = solve(raw)
    assert res["selection"] == ["B", "C"] and res["objective"] == 25.0
    assert check(raw, ["A", "B"])["objective_known"] == 19.0
    _agrees_with_exhaustive(raw, res)


def test_a04_pack_negative_interaction():
    raw = cases.pack_negative_interaction()
    res = solve(raw)
    assert res["selection"] == ["A", "C"] and res["objective"] == 16.0
    assert check(raw, ["B", "C"])["objective_known"] == 15.0
    assert check(raw, ["A", "B"])["objective_known"] == 7.0
    _agrees_with_exhaustive(raw, res)


def test_a04_pack_prerequisite():
    raw = cases.pack_prerequisite()
    res = solve(raw)
    assert res["status"] == OPTIMAL and res["selection"] == ["C"] and res["objective"] == 7.0
    assert not check(raw, ["A"])["feasible"] and not check(raw, ["A", "B"])["feasible"]
    _agrees_with_exhaustive(raw, res)
    forced = solve(cases.pack_prerequisite(force_a=True))
    assert forced["status"] == INFEASIBLE and forced["success"] is False and forced["selection"] is None


@pytest.mark.parametrize("reverse", [False, True])
def test_a04_pack_ties(reverse):
    res = solve(cases.pack_ties(reverse=reverse))
    assert res["optima"] == [["A"], ["B"]] and res["objective"] == 5.0


def test_a04_pack_all_negative_empty():
    res = solve(cases.pack_all_negative())
    assert res["status"] == OPTIMAL_NO_ACTION and res["selection"] == [] and res["objective"] == 0.0


@pytest.mark.parametrize("interval,classification", [
    ((1.0, 4.0), "KNOWN_ONLY_ROBUST"),          # cannot displace A
    ((4.0, 6.0), "STRADDLES_THRESHOLD"),        # conditional
    ((4.0, None), "STRADDLES_THRESHOLD"),       # missing upper bound: no unconditional winner
    (None, "UNBOUNDED_THRESHOLD_ONLY"),         # fully unbounded
])
def test_a04_pack_unknown_x(interval, classification):
    res = solve(cases.pack_unknown_x(interval))
    assert res["selection"] == ["A"] and res["knownness"] == "CONDITIONAL"
    (f,) = res["frontier"]
    # the tie boundary is X = 5 (= A), not 4: the pack's [1,4]/[4,6] split point is 4
    assert f["flip_threshold"] == 5.0
    assert f["classification"] == classification


def test_a09_pack_without_lower_conjunction_evades_penalty():
    raw = cases.pack_negative_interaction()
    abl = solve(raw, ablate_lower_conjunction=True)
    assert abl["solver_selection"] == ["A", "B"]
    assert abs(abl["solver"]["objective_incumbent"] - 19.0) < 1e-9   # books 10 + 9, penalty evaded
    assert check(raw, ["A", "B"])["objective_known"] == 7.0          # true value
    assert abl["status"] == CHECKER_REJECTED and abl["success"] is False
    full = solve(raw)
    assert full["selection"] == ["A", "C"] and full["objective"] == 16.0 and full["reconciled"]


def test_a10_pack_top2_precut_loses_complement():
    raw = cases.pack_complement_precut()
    pruned = baselines.top_n_precut(raw, 2, solve)
    assert pruned["selection"] == ["A", "B"] and pruned["check"]["objective_known"] == 19.0
    full = solve(raw)
    assert full["selection"] == ["B", "C"] and full["objective"] == 25.0
