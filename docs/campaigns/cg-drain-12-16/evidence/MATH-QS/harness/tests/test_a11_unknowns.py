"""A11: unknown utility / interaction / eligibility are distinguishable from known zero."""

from milpqs.cases import make
from milpqs.solve import solve


def test_unknown_utility_vs_known_zero():
    known = solve(make({"A": 1.0, "X": 0.0}, pairs={("A", "X"): 5.0}))
    unk = solve(make({"A": 1.0, "X": None}, pairs={("A", "X"): 5.0}))
    assert known["knownness"] == "KNOWN" and known["frontier"] == []
    assert known["selection"] == ["A", "X"] and known["objective"] == 6.0
    assert unk["knownness"] == "CONDITIONAL"
    assert unk["selection"] == ["A"] and unk["objective"] == 1.0  # known-only solve
    (f,) = unk["frontier"]
    assert f["kind"] == "utility" and f["id"] == "X"
    assert f["flip_threshold"] == 1.0 - 6.0  # V - B: include X iff u_X > -5
    assert f["classification"] == "UNBOUNDED_THRESHOLD_ONLY"


def test_unknown_interaction_vs_known_zero():
    known = solve(make({"A": 3.0, "B": 2.0}, pairs={("A", "B"): 0.0}))
    unk = solve(make({"A": 3.0, "B": 2.0}, pairs={("A", "B"): None}))
    assert known["selection"] == ["A", "B"] and known["objective"] == 5.0 and known["knownness"] == "KNOWN"
    assert unk["knownness"] == "CONDITIONAL"
    assert unk["selection"] == ["A"] and unk["objective"] == 3.0
    (f,) = unk["frontier"]
    assert f["kind"] == "interaction" and f["flip_threshold"] == 3.0 - 5.0
    assert f["selection_if_pair"] == ["A", "B"]


def test_unknown_eligibility_vs_known_true_and_false():
    t = solve(make({"A": 3.0, "B": 1.0}, eligible={"A": True}))
    f = solve(make({"A": 3.0, "B": 1.0}, eligible={"A": False}))
    u = solve(make({"A": 3.0, "B": 1.0}, eligible={"A": None}))
    assert t["selection"] == ["A", "B"] and t["knownness"] == "KNOWN"
    assert f["selection"] == ["B"] and f["knownness"] == "KNOWN" and f["frontier"] == []
    assert u["selection"] == ["B"] and u["knownness"] == "CONDITIONAL"
    (fr,) = u["frontier"]
    assert fr["kind"] == "eligibility" and fr["gain_if_eligible"] == 3.0
    assert fr["classification"] == "SELECTION_CHANGES_IF_ELIGIBLE"
    assert u != f  # same selection, distinguishable result
