"""G07 probe: does plan_id (documented as time-independent) move with published_at once
scope observations are non-empty? Uses the real compiled Topology Packet bundle."""

import sys
from datetime import UTC, datetime
from pathlib import Path

from l9_constellation_topology.packets.loader import load_topology_bundle
from l9_constellation_topology.publication import build_scope_observations
from l9_constellation_topology.publication.plan import build_publication_plan
from l9_constellation_topology.publication.policy import load_publication_policy
from l9_constellation_topology.reconciliation.scope import (
    ObservedFact,
    PreviousAcceptedVector,
    ScopeCoverageRecord,
)

repo_root, bundle = Path(sys.argv[1]), Path(sys.argv[2])
materialized, _ = load_topology_bundle(bundle)
policy = load_publication_policy(repo_root)


def plan_at(day: int, with_scope: bool):
    ts = datetime(2026, 12, day, tzinfo=UTC)
    base = build_publication_plan(materialized, policy, published_at=ts)
    if not with_scope:
        return base
    current = tuple(
        ObservedFact(
            c.candidate_id,
            c.memory_intent.request.idempotency_key,
            c.eligibility.status,
            ("repo:sample-repo",),
        )
        for c in base.candidates
        if c.eligibility.status != "rejected"
    )
    obs = build_scope_observations(
        previous=PreviousAcceptedVector(facts=()),
        coverage=(
            ScopeCoverageRecord("repo:sample-repo", "complete", "p/v1", "sha256:" + "0" * 64),
        ),
        current=current,
        source_topology_semantic_hash=materialized.packet.semantic_hash,
        published_at=ts,
    )
    return build_publication_plan(materialized, policy, published_at=ts, scope_observations=obs)


for with_scope in (False, True):
    a, b, c = plan_at(3, with_scope), plan_at(3, with_scope), plan_at(4, with_scope)
    keys_a = {x.candidate_id: x.memory_intent.request.idempotency_key for x in a.candidates}
    keys_c = {x.candidate_id: x.memory_intent.request.idempotency_key for x in c.candidates}
    print(
        f"with_scope={with_scope}: same-ts plan_id equal={a.plan_id == b.plan_id}; "
        f"later-ts plan_id equal={a.plan_id == c.plan_id}; effect keys equal across ts={keys_a == keys_c}; "
        f"observations={len(a.scope_observations)}"
    )
