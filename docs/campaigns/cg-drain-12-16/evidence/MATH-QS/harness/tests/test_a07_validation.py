"""A07: bad input is rejected before milp is ever called."""

import copy
import math

import pytest

import milpqs.solve as solve_mod
from milpqs import cases
from milpqs.solve import INVALID_INPUT, solve
from milpqs.validate import InputError, validate


@pytest.fixture
def base():
    return cases.make({"A": 1.0, "B": 2.0, "C": 3.0}, pairs={("A", "B"): 1.0},
                      costs={"A": {"budget": 1.0}}, limits={"budget": 5.0},
                      exclusions=[("A", "C")], prereqs=[("B", "A")], forced=["C"])


@pytest.fixture
def no_milp(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("milp called on invalid input")
    monkeypatch.setattr(solve_mod, "_scipy_milp", boom)


def mutate(raw, fn):
    r = copy.deepcopy(raw)
    fn(r)
    return r


CASES = {
    "nan_utility": (lambda r: r["candidates"][0].__setitem__("utility", math.nan), "NAN"),
    "inf_utility": (lambda r: r["candidates"][0].__setitem__("utility", math.inf), "INFINITE"),
    "nan_J": (lambda r: r["interactions"][0].__setitem__("J", math.nan), "NAN"),
    "inf_cost": (lambda r: r["candidates"][0]["cost"]["budget"].__setitem__("value", math.inf), "INFINITE"),
    "nan_limit": (lambda r: r["resources"][0].__setitem__("limit", math.nan), "NAN"),
    "nan_interval": (lambda r: r["candidates"][0].__setitem__("utility", {"unknown": True, "interval": [math.nan, 1]}), "NAN"),
    "bad_cost_unit": (lambda r: r["candidates"][0]["cost"]["budget"].__setitem__("unit", "eur"), "BAD_UNIT"),
    "bad_utility_unit": (lambda r: r["candidates"][1].__setitem__("utility_unit", "usd"), "BAD_UNIT"),
    "bad_pair_unit": (lambda r: r["interactions"][0].__setitem__("unit", "usd"), "BAD_UNIT"),
    "duplicate_id": (lambda r: r["candidates"].append(copy.deepcopy(r["candidates"][0])), "DUPLICATE_ID"),
    "duplicate_pair_identical": (lambda r: r["interactions"].append({"a": "B", "b": "A", "J": 1.0}), "DUPLICATE_PAIR"),
    "duplicate_pair_contradictory": (lambda r: r["interactions"].append({"a": "B", "b": "A", "J": -1.0}),
                                     "DUPLICATE_PAIR_CONTRADICTORY"),
    "dangling_pair": (lambda r: r["interactions"].append({"a": "A", "b": "Z", "J": 1.0}), "DANGLING_REFERENCE"),
    "dangling_exclusion": (lambda r: r["exclusions"].append(["A", "Z"]), "DANGLING_REFERENCE"),
    "dangling_prereq": (lambda r: r["prerequisites"].append({"item": "A", "requires": "Z"}), "DANGLING_REFERENCE"),
    "dangling_forced": (lambda r: r["forced"].append("Z"), "DANGLING_REFERENCE"),
    "dangling_resource": (lambda r: r["candidates"][0]["cost"].__setitem__("hours", {"value": 1, "unit": "h"}),
                          "DANGLING_REFERENCE"),
    "duplicate_exclusion_member": (lambda r: r["exclusions"].append(["B", "B"]), "DUPLICATE_REFERENCE"),
    "duplicate_exclusion_group": (lambda r: r["exclusions"].append(["C", "A"]), "DUPLICATE_REFERENCE"),
    "duplicate_prereq": (lambda r: r["prerequisites"].append({"item": "B", "requires": "A"}), "DUPLICATE_REFERENCE"),
    "duplicate_forced": (lambda r: r["forced"].append("C"), "DUPLICATE_REFERENCE"),
    "self_pair": (lambda r: r["interactions"].append({"a": "C", "b": "C", "J": 1.0}), "SELF_PAIR"),
    "missing_utility_key": (lambda r: r["candidates"][0].pop("utility"), "MISSING_FIELD"),
    "missing_cost": (lambda r: r["candidates"][1]["cost"].pop("budget"), "MISSING_COST"),
    "bool_as_number": (lambda r: r["candidates"][0].__setitem__("utility", True), "NOT_A_NUMBER"),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_rejected_before_milp(base, no_milp, name):
    fn, code = CASES[name]
    raw = mutate(base, fn)
    with pytest.raises(InputError) as ei:
        validate(raw)
    assert ei.value.code == code
    res = solve(raw)  # no_milp would raise if the solver were reached
    assert res["status"] == INVALID_INPUT and res["error_code"] == code
    assert res["success"] is False and res["selection"] is None


def test_base_is_valid(base):
    assert solve(base)["status"] == "OPTIMAL"
