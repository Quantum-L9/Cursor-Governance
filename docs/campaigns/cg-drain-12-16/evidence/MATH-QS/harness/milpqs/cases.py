"""Hand-checkable adversarial cases (pack 04) and a compact input builder.

The pack-04 text was not available to this lane; each case below is constructed
to produce exactly the answer the lane brief states, and its arithmetic is in
its docstring so a reviewer can check it by hand.
"""

from __future__ import annotations


def make(utilities: dict, *, pairs=None, costs=None, limits=None, card=None,
         exclusions=None, prereqs=None, forced=None, eligible=None, unit="pts") -> dict:
    """utilities: id -> float | None | (lo, hi) interval for an unknown.
    pairs: {(a, b): J | None | (lo, hi)}; costs: {id: {res: value}};
    limits: {res: limit}; prereqs: [(item, requires)]."""
    limits = limits or {}

    def unk(v):
        if isinstance(v, tuple):
            return {"unknown": True, "interval": list(v)}
        return v

    cands = []
    for cid, u in utilities.items():
        c = {"id": cid, "utility": unk(u), "eligible": (eligible or {}).get(cid, True),
             "cost": {r: {"value": (costs or {}).get(cid, {}).get(r, 0.0), "unit": "u_" + r} for r in limits}}
        cands.append(c)
    raw = {
        "utility_unit": unit,
        "candidates": cands,
        "interactions": [{"a": a, "b": b, "J": unk(J)} for (a, b), J in (pairs or {}).items()],
        "resources": [{"name": r, "unit": "u_" + r, "limit": lim} for r, lim in limits.items()],
        "exclusions": [list(g) for g in (exclusions or [])],
        "prerequisites": [{"item": i, "requires": j} for i, j in (prereqs or [])],
        "forced": list(forced or []),
    }
    if card is not None:
        raw["cardinality"] = {"min": card[0], "max": card[1]}
    return raw


def complement_precut():
    """A=12, B=8, C=7, J(B,C)=+10, pick at most 2.
    A+B=20, A+C=19, B+C=8+7+10=25 -> optimum B+C=25.
    Top-2 pre-cut by individual score keeps {A,B} and can reach only 20."""
    return make({"A": 12.0, "B": 8.0, "C": 7.0}, pairs={("B", "C"): 10.0}, card=(0, 2))


def negative_interaction():
    """A=10, B=9, C=6, J(A,B)=-8, pick at most 2.
    A+B=11, A+C=16, B+C=15 -> optimum A+C=16."""
    return make({"A": 10.0, "B": 9.0, "C": 6.0}, pairs={("A", "B"): -8.0}, card=(0, 2))


def prerequisite(force_a: bool = False):
    """A=10 requires B; B=1; C=8. Costs A=6, B=6, C=5; budget 10.
    {A} violates the prerequisite, {A,B} costs 12 > 10, {B,C} costs 11 > 10.
    Feasible: {}, {B}=1, {C}=8 -> C wins. Forcing A is infeasible."""
    return make({"A": 10.0, "B": 1.0, "C": 8.0},
                costs={"A": {"budget": 6.0}, "B": {"budget": 6.0}, "C": {"budget": 5.0}},
                limits={"budget": 10.0}, prereqs=[("A", "B")],
                forced=["A"] if force_a else None)


def ties(reverse: bool = False):
    """A=B=5, pick at most 1: {A} and {B} are both optimal (value 5)."""
    u = {"A": 5.0, "B": 5.0}
    raw = make(u, card=(0, 1))
    if reverse:
        raw["candidates"].reverse()
    return raw


def all_negative():
    """A=-1, B=-2, J(A,B)=-1: every non-empty set loses value -> empty set, value 0."""
    return make({"A": -1.0, "B": -2.0}, pairs={("A", "B"): -1.0})


def unknown_x(interval):
    """Known A=4, unknown X, pick at most 1. Known-only optimum {A}=4.
    Forcing X with zero utility gives 0, so the flip threshold is 4 - 0 = 4.
    X in [1,4]: never strictly better; ties only at 4 -> known-only robust.
    X in [4,6]: never worse; strictly better above 4 -> flip (weak at 4).
    X unbounded: threshold only."""
    return make({"A": 4.0, "X": interval}, card=(0, 1))


# ---- pack 04 instances, verbatim from the pack text relayed by the CTO ----

def pack_complement_precut():
    """At most two, equal costs, A=10, B=9, C=6, J(B,C)=10, other pair terms known zero.
    B+C=25 beats A+B=19 (A+C=16). Cutting to two by individual score keeps {A,B}."""
    return make({"A": 10.0, "B": 9.0, "C": 6.0},
                pairs={("A", "B"): 0.0, ("A", "C"): 0.0, ("B", "C"): 10.0},
                costs={k: {"cap": 1.0} for k in "ABC"}, limits={"cap": 2.0}, card=(0, 2))


def pack_negative_interaction():
    """Same utilities, J(A,B)=-12 only, at most two. A+C=16 > B+C=15 > A+B=7."""
    return make({"A": 10.0, "B": 9.0, "C": 6.0}, pairs={("A", "B"): -12.0},
                costs={k: {"cap": 1.0} for k in "ABC"}, limits={"cap": 2.0}, card=(0, 2))


def pack_prerequisite(force_a: bool = False):
    """A=10 requires B (utility 1), capacity one (unit costs, limit 1), C=7.
    A needs A+B, which does not fit -> C wins; forcing A is infeasible."""
    return make({"A": 10.0, "B": 1.0, "C": 7.0},
                costs={k: {"cap": 1.0} for k in "ABC"}, limits={"cap": 1.0},
                prereqs=[("A", "B")], forced=["A"] if force_a else None)


def pack_ties(reverse: bool = False):
    """At most one, A=B=5: both valid maximizers; reversed order must not matter."""
    raw = make({"A": 5.0, "B": 5.0}, card=(0, 1))
    if reverse:
        raw["candidates"].reverse()
    return raw


def pack_all_negative():
    """All values negative, no minimum -> the empty set wins."""
    return make({"A": -1.0, "B": -2.0, "C": -3.0})


def pack_unknown_x(interval):
    """Unknown X competes with known A=5 for one slot. Flip threshold = 5 - 0 = 5.
    [1,4]: cannot displace A. [4,6]: conditional. No upper bound: no unconditional winner."""
    return make({"A": 5.0, "X": interval}, card=(0, 1))


# A06: three distinct non-portfolio outcomes
def empty_input():
    return make({})


def optional_no_action():
    return make({"A": -3.0, "B": -1.0})


def mandatory_infeasible():
    """A forced, but A costs 5 against a budget of 4."""
    return make({"A": 2.0, "B": 1.0}, costs={"A": {"budget": 5.0}}, limits={"budget": 4.0}, forced=["A"])
