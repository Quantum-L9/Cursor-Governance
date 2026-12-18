"""A09: the lower conjunction inequality is load-bearing for negative J.
A10: top-n pruning by individual score loses the dominated complement."""

from milpqs import baselines, cases
from milpqs.checker import check
from milpqs.solve import CHECKER_REJECTED, OPTIMAL, solve


def test_a09_without_lower_conjunction_solver_evades_negative_interaction():
    raw = cases.negative_interaction()
    abl = solve(raw, ablate_lower_conjunction=True)
    # the ablated model sets y_AB = 0 while x_A = x_B = 1 and books 10 + 9 = 19
    assert abl["solver_selection"] == ["A", "B"]
    assert abs(abl["solver"]["objective_incumbent"] - 19.0) < 1e-9
    # the independent checker prices the real penalty and refuses the claim
    assert check(raw, ["A", "B"])["objective_known"] == 11.0
    assert abl["status"] == CHECKER_REJECTED and abl["success"] is False


def test_a09_full_model_does_not_evade():
    res = solve(cases.negative_interaction())
    assert res["status"] == OPTIMAL and res["reconciled"]
    assert res["selection"] == ["A", "C"] and res["objective"] == 16.0


def test_a10_top_n_precut_loses_complement():
    raw = cases.complement_precut()
    pruned = baselines.top_n_precut(raw, 2, solve)
    assert pruned["selection"] == ["A", "B"] and pruned["check"]["objective_known"] == 20.0
    full = solve(raw)
    assert full["selection"] == ["B", "C"] and full["objective"] == 25.0


def test_a10_naive_and_greedy_also_miss_it():
    raw = cases.complement_precut()
    assert baselines.naive_top_k(raw)["check"]["objective_known"] == 20.0
    assert baselines.feasible_greedy(raw)["check"]["objective_known"] == 20.0
