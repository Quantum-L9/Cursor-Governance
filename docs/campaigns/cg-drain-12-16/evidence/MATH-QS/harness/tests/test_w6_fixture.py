"""A03 and A05 on the relayed MC-A56 W6 fixture. Every figure is produced by this
harness and its independent checker / exhaustive enumeration; the replay's
numbers (replay/portfolio.py, brief) are only the expected values."""

import copy

import pytest

from milpqs import baselines, w6
from milpqs.checker import check
from milpqs.exhaustive import enumerate_all
from milpqs.solve import OPTIMAL, solve
from milpqs.validate import validate

V_W6 = 21.70744929334598
TOP3_W6 = 5.834718092596049
FLIP_W6 = 4.64120445108119


def _raw(seed=w6.W6_SEED, u=None):
    return w6.strip_meta(w6.instance(seed, unknown_utility=u))


def _unknown_id(seed):
    return w6.instance(seed)["_meta"]["unknown_id"]


def _forced_zero(seed):
    """The unresolved alternatives: unknown forced in, its utility excluded (0)."""
    r = _raw(seed, u=0.0)
    r["forced"] = [_unknown_id(seed)]
    return r


def test_a03_w6_known_only_solve():
    raw = _raw()
    res = solve(raw)
    assert res["status"] == OPTIMAL and res["knownness"] == "CONDITIONAL"
    assert res["selection"] == [0, 2, 10]
    assert abs(res["objective"] - V_W6) <= 1e-9
    assert check(raw, [0, 2, 10])["feasible"]
    assert [u["id"] for u in res["unknowns"]] == [9]


def test_a03_w6_counts_known_77_unresolved_34():
    known = enumerate_all(validate(_raw()))
    unresolved = enumerate_all(validate(_forced_zero(w6.W6_SEED)))
    assert known["n_feasible"] == 77
    assert unresolved["n_feasible"] == 34
    assert known["optima"] == [(0, 2, 10)] and abs(known["value"] - V_W6) <= 1e-9


def test_a03_w6_independent_top_three():
    raw = _raw()
    top = baselines.naive_top_k(raw, 3)
    assert top["check"]["feasible"]
    assert abs(top["check"]["objective_known"] - TOP3_W6) <= 1e-9
    assert sorted(top["selection"]) == sorted(w6.instance()["_meta"]["order"][:3])


def _flip(seed):
    res = solve(_raw(seed))
    (f,) = [x for x in res["frontier"] if x["kind"] == "utility"]
    return res, f


def test_a05_w6_flip_value_is_V_minus_B():
    res, f = _flip(w6.W6_SEED)
    assert abs(f["flip_threshold"] - FLIP_W6) <= 1e-8
    b = enumerate_all(validate(_forced_zero(w6.W6_SEED)))["value"]
    assert abs((V_W6 - b) - FLIP_W6) <= 1e-8
    assert abs(f["value_with_forced_zero_utility"] - b) <= 1e-9
    assert f["classification"] == "UNBOUNDED_THRESHOLD_ONLY"


@pytest.mark.parametrize("seed", list(w6.SEEDS))
def test_a05_below_at_above(seed):
    base, f = _flip(seed)
    t = f["flip_threshold"]
    v0 = base["objective"]
    known_sel = base["selection"]
    unk = _unknown_id(seed)
    # threshold agrees with exhaustive enumeration, not just with the solver
    ex_known = enumerate_all(validate(_raw(seed)))["value"]
    ex_forced = enumerate_all(validate(_forced_zero(seed)))["value"]
    assert abs(t - (ex_known - ex_forced)) <= 1e-8
    for delta in (-0.01, 0.0, 0.01):
        raw = _raw(seed, u=t + delta)
        res = solve(raw, baseline=known_sel)
        assert res["status"] == OPTIMAL
        chk = check(raw, res["selection"])
        assert chk["feasible"] and abs(chk["objective_known"] - (v0 + max(0.0, delta))) <= 1e-8
        if delta < 0:
            assert res["selection"] == known_sel and unk not in res["selection"]
        elif delta == 0:
            # tie: both kinds of alternative are optimal and enumerated; status quo retained
            assert known_sel in res["optima"]
            assert any(unk in s for s in res["optima"])
            assert res["selection"] == known_sel
        else:
            assert unk in res["selection"]
    if seed == w6.W6_SEED:
        assert abs(t - FLIP_W6) <= 1e-8


def test_a05_fixture_is_not_mutated():
    a = w6.instance()
    b = copy.deepcopy(a)
    solve(w6.strip_meta(a))
    assert a == b
