"""A08: ineligibility, exclusivity, prerequisites and two budgets, verified by the
independent checker. For each constraint the relaxed optimum must violate it,
and the checker must say so; the full optimum must satisfy all of them."""

import copy

import pytest

from milpqs.cases import make
from milpqs.checker import check
from milpqs.exhaustive import enumerate_all
from milpqs.solve import solve
from milpqs.validate import validate


def full():
    return make(
        {"A": 10.0, "B": 9.0, "C": 8.0, "D": 7.0, "E": 0.5, "F": 6.0},
        eligible={"A": False},
        exclusions=[("B", "C")],
        prereqs=[("D", "E")],
        costs={"A": {"b1": 1, "b2": 0}, "B": {"b1": 1, "b2": 2}, "C": {"b1": 1, "b2": 2},
               "D": {"b1": 1, "b2": 3}, "E": {"b1": 1, "b2": 2}, "F": {"b1": 2, "b2": 1}},
        limits={"b1": 3.0, "b2": 6.0},
    )


def drop(kind):
    r = copy.deepcopy(full())
    if kind == "ineligible":
        for c in r["candidates"]:
            c["eligible"] = True
    elif kind == "exclusion":
        r["exclusions"] = []
    elif kind == "prerequisite":
        r["prerequisites"] = []
    else:
        for res in r["resources"]:
            if res["name"] == kind:
                res["limit"] = 1e6
    return r


def test_full_optimum_is_checked_feasible():
    raw = full()
    res = solve(raw)
    ex = enumerate_all(validate(raw))
    assert res["selection"] == ["B", "F"] and res["objective"] == 15.0 == ex["value"]
    chk = check(raw, res["selection"])
    assert chk["feasible"] and chk["resource_use"] == {"b1": 3.0, "b2": 3.0}


@pytest.mark.parametrize("kind,expected_sel,needle", [
    ("ineligible", ["A", "B", "E"], "ineligible"),
    ("exclusion", ["B", "C", "E"], "exclusion"),
    ("prerequisite", ["B", "D"], "requires"),
    ("b1", ["B", "E", "F"], "resource b1"),
    ("b2", ["B", "D", "E"], "resource b2"),
])
def test_each_constraint_binds_and_checker_detects(kind, expected_sel, needle):
    relaxed = drop(kind)
    res = solve(relaxed)
    assert res["selection"] == expected_sel
    assert res["objective"] > 15.0
    assert enumerate_all(validate(relaxed))["value"] == res["objective"]
    chk = check(full(), res["selection"])
    assert not chk["feasible"]
    assert any(needle in v for v in chk["violations"])
