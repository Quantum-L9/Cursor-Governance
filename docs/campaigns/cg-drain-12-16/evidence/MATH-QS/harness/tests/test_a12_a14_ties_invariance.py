"""A12: all optima enumerated under a declared deterministic tie policy, invariant
to input permutation. A14: permutation invariance, model digest, reconciled objective."""

import copy
import random

import pytest

from milpqs import cases, generator
from milpqs.cases import make
from milpqs.exhaustive import enumerate_all
from milpqs.solve import TIE_POLICY, solve
from milpqs.validate import validate


def permute(raw, seed):
    rng = random.Random(seed)
    r = copy.deepcopy(raw)
    rng.shuffle(r["candidates"])
    rng.shuffle(r["interactions"])
    for q in r["interactions"]:
        if rng.random() < 0.5:
            q["a"], q["b"] = q["b"], q["a"]
    for g in r["exclusions"]:
        rng.shuffle(g)
    rng.shuffle(r["exclusions"])
    rng.shuffle(r["prerequisites"])
    rng.shuffle(r["resources"])
    return r


def test_a12_six_way_tie_enumerated_and_matches_exhaustive():
    raw = make({"A": 2.0, "B": 2.0, "C": 2.0, "D": 2.0}, card=(0, 2))
    res = solve(raw)
    ex = enumerate_all(validate(raw))
    assert len(res["optima"]) == 6 and res["optima_complete"] is True
    assert [tuple(s) for s in res["optima"]] == ex["optima"]
    assert res["selection"] == ["A", "B"]  # first in canonical order
    assert "baseline" in TIE_POLICY


@pytest.mark.parametrize("seed", range(5))
def test_a12_tie_result_invariant_to_permutation(seed):
    raw = make({"A": 2.0, "B": 2.0, "C": 2.0, "D": 2.0}, card=(0, 2))
    a, b = solve(raw), solve(permute(raw, seed))
    assert a["optima"] == b["optima"] and a["selection"] == b["selection"]


def test_a12_baseline_retained_at_tie():
    res = solve(cases.ties(), baseline=["B"])
    assert res["optima"] == [["A"], ["B"]] and res["selection"] == ["B"]
    assert solve(cases.ties(reverse=True), baseline=["B"])["selection"] == ["B"]


@pytest.mark.parametrize("seed", list(generator.SEEDS)[:20])
def test_a14_permutation_invariance_digest_reconciliation(seed):
    raw = generator.instance(seed)
    a = solve(raw)
    for k in range(3):
        b = solve(permute(raw, seed * 10 + k))
        assert b["status"] == a["status"]
        assert b.get("model_digest") == a.get("model_digest")
        assert b["selection"] == a["selection"]
        assert b.get("optima") == a.get("optima")
        if a["selection"] is not None:
            assert b["objective"] == a["objective"]
    if a["selection"] is not None:
        assert a["reconciled"] is True
        assert abs(a["objective"] - a["solver"]["objective_incumbent"]) <= 1e-6 * max(1, abs(a["objective"]))


def test_a14_digest_changes_with_model():
    a = solve(cases.negative_interaction())["model_digest"]
    b = solve(cases.complement_precut())["model_digest"]
    assert a.startswith("sha256:") and a != b
