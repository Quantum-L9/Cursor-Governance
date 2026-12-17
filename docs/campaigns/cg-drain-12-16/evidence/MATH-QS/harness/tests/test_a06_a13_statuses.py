"""A06 (empty / no-action / mandatory infeasible) and A13 (non-success statuses)."""

import numpy as np
import pytest
from scipy.optimize import OptimizeResult

from milpqs import cases, generator
from milpqs.cases import make
from milpqs.checker import check
from milpqs.solve import (CHECKER_REJECTED, EMPTY_INPUT, INFEASIBLE, LIMIT_NO_INCUMBENT,
                          LIMIT_WITH_INCUMBENT, OPTIMAL_NO_ACTION, SOLVER_ERROR, SUCCESS, solve)


def test_a06_three_distinct_statuses():
    e = solve(cases.empty_input())
    n = solve(cases.optional_no_action())
    m = solve(cases.mandatory_infeasible())
    assert (e["status"], n["status"], m["status"]) == (EMPTY_INPUT, OPTIMAL_NO_ACTION, INFEASIBLE)
    assert e["success"] is False and e["selection"] is None
    assert n["success"] is True and n["selection"] == []
    assert m["success"] is False and m["selection"] is None


@pytest.fixture(scope="module")
def hard():
    return generator.instance(7, n=120, pair_density=0.25, with_side_constraints=False)


def _never_success(res):
    assert res["status"] not in SUCCESS
    assert res["success"] is False and res["selection"] is None


def test_a13_time_limit_without_incumbent(hard):
    res = solve(hard, time_limit=1e-6, enumerate_ties=False)
    assert res["status"] == LIMIT_NO_INCUMBENT
    assert res["solver"]["status_code"] == 1
    _never_success(res)


def test_a13_time_limit_with_incumbent(hard):
    res = solve(hard, time_limit=1.0, enumerate_ties=False)
    assert res["status"] == LIMIT_WITH_INCUMBENT
    assert res["solver"]["status_code"] == 1
    _never_success(res)
    # the incumbent is reported, independently checked, and bounded
    assert res["incumbent"] and res["check"]["feasible"]
    s = res["solver"]
    assert s["objective_upper_bound"] >= s["objective_incumbent"] - 1e-9
    assert abs(res["check"]["objective_known"] - s["objective_incumbent"]) <= 1e-6 * max(1, abs(s["objective_incumbent"]))


@pytest.mark.parametrize("nodes,expected", [(1, LIMIT_WITH_INCUMBENT), (0, LIMIT_NO_INCUMBENT)])
def test_a13_node_limit_deterministic(nodes, expected):
    # Deterministic (node-count, not wall-clock) counterpart of the time-limit pair.
    # SciPy 1.18.1 returns status 4 "HiGHS Status 16: Solution limit reached", not the
    # documented status 1; the mapping must still read it as a limit, never success.
    raw = generator.instance(11, n=40, pair_density=0.3, with_side_constraints=False)
    res = solve(raw, node_limit=nodes, enumerate_ties=False)
    assert res["solver"]["status_code"] == 4 and "HiGHS Status 16" in res["solver"]["message"]
    assert res["status"] == expected
    _never_success(res)
    if expected == LIMIT_WITH_INCUMBENT:
        assert res["check"]["feasible"] and res["reconciled"]


def test_a13_infeasible():
    res = solve(cases.mandatory_infeasible())
    assert res["status"] == INFEASIBLE and "HiGHS Status 8" in res["solver"]["message"]
    _never_success(res)


def test_a13_numerical_model_error_is_not_infeasible():
    # A 1e15 matrix coefficient: SciPy 1.18.1 returns status 2 with
    # "(HiGHS Status 2: Model error)". Read naively that is "infeasible".
    raw = make({"A": 1.0}, costs={"A": {"b": 1e15}}, limits={"b": 2e15})
    res = solve(raw)
    assert res["solver"]["status_code"] == 2
    assert res["status"] == SOLVER_ERROR
    _never_success(res)


def test_a13_status4_other_maps_to_solver_error():
    def fake(**_):
        return OptimizeResult(status=4, success=False, message="(HiGHS Status 4: Numerical error)",
                              x=None, fun=None, mip_node_count=None, mip_dual_bound=None, mip_gap=None)
    res = solve(cases.negative_interaction(), milp_fn=fake)
    assert res["status"] == SOLVER_ERROR
    _never_success(res)


def test_a13_checker_rejects_bad_claim():
    # A solver result that claims optimal for an infeasible x is not accepted.
    def fake(**kw):
        nv = len(kw["c"])
        x = np.ones(nv)
        return OptimizeResult(status=0, success=True, message="claimed optimal", x=x,
                              fun=float(kw["c"] @ x), mip_node_count=1, mip_dual_bound=float(kw["c"] @ x), mip_gap=0.0)
    raw = cases.negative_interaction()
    res = solve(raw, milp_fn=fake)
    assert res["status"] == CHECKER_REJECTED
    assert check(raw, ["A", "B", "C"])["feasible"] is False
    _never_success(res)


def test_a13_statuses_distinct():
    assert len({LIMIT_WITH_INCUMBENT, LIMIT_NO_INCUMBENT, INFEASIBLE, SOLVER_ERROR, CHECKER_REJECTED}) == 5
