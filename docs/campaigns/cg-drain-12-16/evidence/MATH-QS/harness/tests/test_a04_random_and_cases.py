"""A04: MILP agrees with exhaustive enumeration on every seed; pack-04 cases."""

import pytest

from milpqs import cases, generator
from milpqs.exhaustive import enumerate_all
from milpqs.solve import INFEASIBLE, OBJ_ABS_TOL, OPTIMAL, OPTIMAL_NO_ACTION, SUCCESS, solve
from milpqs.validate import validate


@pytest.mark.parametrize("seed", list(generator.SEEDS))
def test_milp_matches_exhaustive(seed):
    raw = generator.instance(seed)
    res = solve(raw)
    ex = enumerate_all(validate(raw))
    if not ex["feasible"]:
        assert res["status"] == INFEASIBLE
        assert res["selection"] is None and res["success"] is False
        return
    assert res["status"] in SUCCESS
    assert abs(res["objective"] - ex["value"]) <= OBJ_ABS_TOL * max(1.0, abs(ex["value"]))
    assert res["check"]["feasible"] and res["reconciled"]
    assert res["optima_complete"] is True
    assert [tuple(s) for s in res["optima"]] == ex["optima"]


def test_complement_lost_by_precut():
    res = solve(cases.complement_precut())
    assert res["selection"] == ["B", "C"] and res["objective"] == 25.0


def test_negative_interaction():
    res = solve(cases.negative_interaction())
    assert res["selection"] == ["A", "C"] and res["objective"] == 16.0


def test_prerequisite_c_wins_and_forcing_a_infeasible():
    res = solve(cases.prerequisite())
    assert res["status"] == OPTIMAL and res["selection"] == ["C"] and res["objective"] == 8.0
    forced = solve(cases.prerequisite(force_a=True))
    assert forced["status"] == INFEASIBLE and forced["selection"] is None and not forced["success"]


@pytest.mark.parametrize("reverse", [False, True])
def test_ties_both_preserved(reverse):
    res = solve(cases.ties(reverse=reverse))
    assert res["optima"] == [["A"], ["B"]]
    assert res["objective"] == 5.0


def test_all_negative_gives_empty_set():
    res = solve(cases.all_negative())
    assert res["status"] == OPTIMAL_NO_ACTION and res["selection"] == [] and res["objective"] == 0.0


@pytest.mark.parametrize("interval,classification", [
    ((1.0, 4.0), "KNOWN_ONLY_ROBUST_TIE_AT_UPPER"),
    ((4.0, 6.0), "FLIP_WEAK_TIE_AT_LOWER"),
    (None, "UNBOUNDED_THRESHOLD_ONLY"),
])
def test_unknown_x(interval, classification):
    res = solve(cases.unknown_x(interval))
    assert res["selection"] == ["A"] and res["objective"] == 4.0
    assert res["knownness"] == "CONDITIONAL"
    (f,) = res["frontier"]
    assert f["id"] == "X" and f["flip_threshold"] == 4.0
    assert f["classification"] == classification
    assert f["selection_if_included"] == ["X"]
