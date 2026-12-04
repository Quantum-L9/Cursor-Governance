"""Discriminating probe for G03 against the real reconcile_scope / build_scope_observations.

Run with the exported tree's interpreter. Prints one line per case.
"""

from datetime import UTC, datetime

from l9_constellation_topology.publication.scope_observation import build_scope_observations
from l9_constellation_topology.reconciliation.scope import (
    AcceptedFact,
    ObservedFact,
    PreviousAcceptedVector,
    RemovalStatement,
    ScopeCoverageRecord,
    reconcile_scope,
)

POL = "policy/v1"
T = "sha256:" + "a" * 64


def cov(scope, coverage="complete", policy=POL, exclusions=(), truncations=()):
    return ScopeCoverageRecord(scope, coverage, policy, T, exclusions, truncations)


def disp(result):
    return {d.candidate_id: (d.disposition, d.reason[:40]) for d in result.dispositions}


def case(name, previous, current, coverage, removals=()):
    try:
        r = reconcile_scope(previous, current, coverage, removals)
        out = disp(r)
    except Exception as exc:  # noqa: BLE001
        out = f"RAISED {type(exc).__name__}: {exc}"
    retired = isinstance(out, dict) and any(v[0] == "no-longer-supported" for v in out.values())
    print(f"{name}: retired={retired} -> {out}")
    return out


one_scope = PreviousAcceptedVector(facts=(AcceptedFact("F", "k1", (("repo:A", POL),)),))
two_scope = PreviousAcceptedVector(
    facts=(AcceptedFact("F", "k1", (("repo:A", POL), ("repo:B", POL))),)
)

# (a) wrong-scope removal: removal names an unrelated scope; no coverage at all
case("a1 wrong-scope removal, no coverage", one_scope, (), (), (RemovalStatement("F", "repo:Z"),))
# (a2) wrong-scope removal, only partial coverage of the real scope
case(
    "a2 wrong-scope removal, partial coverage",
    one_scope,
    (),
    (cov("repo:A", "partial"),),
    (RemovalStatement("F", "repo:Z"),),
)
# (b) two supports A and B; removal names A only; B unobserved (no coverage record)
case(
    "b1 two supports, remove A, B unobserved", two_scope, (), (), (RemovalStatement("F", "repo:A"),)
)
# (b2) same, but A observed complete, B unobserved, no removal -> gate must refuse
case("b2 two supports, A complete, B unobserved, no removal", two_scope, (), (cov("repo:A"),))
# (b3) B observed partial
case(
    "b3 two supports, remove A, B partial",
    two_scope,
    (),
    (cov("repo:A"), cov("repo:B", "partial")),
    (RemovalStatement("F", "repo:A"),),
)
# (c) truncated / excluded but labelled complete
case("c1 complete-with-truncations", one_scope, (), (cov("repo:A", truncations=("budget:files",)),))
case("c2 complete-with-exclusions", one_scope, (), (cov("repo:A", exclusions=("vendor/**",)),))
case("c3 partial", one_scope, (), (cov("repo:A", "partial"),))
case("c4 complete, different policy", one_scope, (), (cov("repo:A", policy="policy/v2"),))
# (d) duplicate scope ids: partial first then complete (last wins?)
case("d1 dup scope partial-then-complete", one_scope, (), (cov("repo:A", "partial"), cov("repo:A")))
case("d2 dup scope complete-then-partial", one_scope, (), (cov("repo:A"), cov("repo:A", "partial")))
# (e) controls
case("e1 control: sole scope complete & absent", one_scope, (), (cov("repo:A"),))
case(
    "e2 control: present in other scope while scope A complete",
    two_scope,
    (ObservedFact("F", "k1", "eligible", ("repo:B",)),),
    (cov("repo:A"),),
)
case("e3 control: failed previous", PreviousAcceptedVector(facts=(), scan_status="failed"), (), ())

# Plan-document seam: does a retirement disposition reach the emitted observation?
obs = build_scope_observations(
    previous=two_scope,
    coverage=(cov("repo:A"),),
    current=(),
    removals=(RemovalStatement("F", "repo:Z"),),
    source_topology_semantic_hash=T,
    published_at=datetime(2026, 12, 3, tzinfo=UTC),
)
print(
    "f1 build_scope_observations (wrong-scope removal) emitted:",
    [(o.scope_id, o.coverage, [(x.candidate_id, x.disposition) for x in o.observed]) for o in obs],
)
# Duplicate scope ids at the plan seam: how many observations?
obs2 = build_scope_observations(
    previous=one_scope,
    coverage=(cov("repo:A", "partial"), cov("repo:A")),
    current=(),
    source_topology_semantic_hash=T,
    published_at=datetime(2026, 12, 3, tzinfo=UTC),
)
print("f2 duplicate scope ids -> observations:", [(o.scope_id, o.coverage) for o in obs2])
# published_at sensitivity of observation key
k = [
    build_scope_observations(
        previous=one_scope,
        coverage=(cov("repo:A"),),
        current=(),
        source_topology_semantic_hash=T,
        published_at=datetime(2026, 12, d, tzinfo=UTC),
    )[0].operation_key
    for d in (3, 3, 4)
]
print("g1 observation key same-ts equal:", k[0] == k[1], " later-ts differs:", k[0] != k[2])
