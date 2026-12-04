"""Emit the Strategic Plan revision candidate proposal (not admissible; no predecessor Plan is admitted).

Digest method: sha256 over canonical JSON (sort_keys, separators=(",", ":"), ensure_ascii=False) of
the object with its own digest field omitted. Conformance to the .github schemas is NOT_VERIFIED by
an admitted validator; it is structurally checked here only.
"""

import hashlib
import json
import sys

import yaml

out = sys.argv[1]
P = "l9.strategic-plan/constellation-intelligence-currentness"


def dig(o):
    return (
        "sha256:"
        + hashlib.sha256(
            json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
    )


N = [
    (
        "goal.currentness",
        "strategic_goal",
        "CTO-authorized blast-radius reads over the constellation reflect current, evidence-bound topology: retired facts leave current reads only under verified comparable coverage, with history preserved.",
    ),
    (
        "target.producer-truth",
        "strategic_target",
        "Meta emits verified, revision-exact coverage bindings and TOP emits ADR-0041-conformant facts and scope observations through ordinary CLIs (M2, T3, T7, T8, T2).",
    ),
    (
        "target.consumer-currentness",
        "strategic_target",
        "Memory classifies currentness and evaluates retirement gates atomically for plan 1.1.0 while preserving 1.0.0 (H-MEM, H-MEM-REL).",
    ),
    (
        "target.typed-view",
        "strategic_target",
        "A Memory-backed typed blast-radius view equals the independent TOP oracle (T5, H-GRAPH).",
    ),
    (
        "target.manual-release",
        "strategic_target",
        "Manual qualification S0-S7 passes on candidate and installed artifacts; ordered release Memory -> Meta -> TOP with exact refs (Q1, R0, R1).",
    ),
    (
        "hyp.adr0041-placement",
        "strategic_hypothesis",
        "Placing classification in Memory (ADR-0041) rather than TOP avoids stale-snapshot retirement and keeps plan identity a function of topology truth.",
    ),
    (
        "hyp.manual-sufficient",
        "strategic_hypothesis",
        "The manual carrier and manual compile path are sufficient to prove currentness without new org CI, Core/SDK integration or automated ingress (O10).",
    ),
    (
        "commit.o10",
        "strategic_commitment",
        "No new org CI enrollment, Core/SDK integration, automated metadata maintenance, automated TOP ingress or fleet rollout; Model B parked; existing checks preserved.",
    ),
    (
        "commit.memory-owner",
        "strategic_commitment",
        "Memory changes are delivered by a named Memory owner under a separate workstream (OD-06); the campaign does not write Memory.",
    ),
]
nodes = [
    {
        "ref": f"{P}#{r}",
        "kind": k,
        "statement": s,
        "evidence_refs": [
            "docs/campaigns/12-03-26/CONSTELLATION-INTELLIGENCE-CURRENTNESS-v5/CTO-Meta-TOP-Residual/v5/05-discovery-evidence-register.md"
        ],
    }
    for r, k, s in N
]
R = [
    ("rel.1", "advances", "target.producer-truth", "goal.currentness", None),
    ("rel.2", "advances", "target.consumer-currentness", "goal.currentness", None),
    ("rel.3", "advances", "target.typed-view", "goal.currentness", None),
    ("rel.4", "advances", "target.manual-release", "goal.currentness", None),
    ("rel.5", "depends_on", "target.consumer-currentness", "target.producer-truth", None),
    ("rel.6", "depends_on", "target.typed-view", "target.consumer-currentness", None),
    ("rel.7", "depends_on", "target.manual-release", "target.typed-view", None),
    (
        "rel.8",
        "enables",
        "commit.memory-owner",
        "target.consumer-currentness",
        "hyp.adr0041-placement",
    ),
    ("rel.9", "enables", "commit.o10", "target.manual-release", "hyp.manual-sufficient"),
]
rels = []
for r, rel, s, t, h in R:
    x = {"ref": f"{P}#{r}", "relation": rel, "source_ref": f"{P}#{s}", "target_ref": f"{P}#{t}"}
    if h:
        x["hypothesis_ref"] = f"{P}#{h}"
    rels.append(x)

graph = {
    "schema": "l9.strategic-plan-graph/v1",
    "plan_ref": P,
    "revision_ref": f"{P}@candidate-2026-12-03",
    "strategic_authority_ref": "UNRESOLVED: no Strategic Authority granted to this session (authority_model.yaml#strategic_authority)",
    "scope": "Quantum-L9/l9-meta-injector + Quantum-L9/l9-constellation-topology (implementation); Memory external owner",
    "strategic_intent_refs": [f"{P}#goal.currentness"],
    "objective_refs": ["campaign:CONSTELLATION-INTELLIGENCE-CURRENTNESS#O01..O10"],
    "nodes": nodes,
    "relations": rels,
    "provenance": {
        "producer": "planner-mode session (not plan_keeper)",
        "generated_by": "tools/make_candidate.py",
        "date": "2026-12-03",
    },
}
# structural self-check against the graph schema
local = {n["ref"]: n["kind"] for n in nodes}
for x in rels:
    assert x["source_ref"] in local or x["target_ref"] in local
    if x["relation"] == "enables":
        assert local[x["hypothesis_ref"]] == "strategic_hypothesis"
graph["graph_digest"] = dig(graph)

cand = {
    "schema": "l9.strategic-plan-revision-candidate/v1",
    "candidate_ref": f"{P}#revision-candidate-2026-12-03",
    "plan_ref": P,
    "predecessor": {
        "revision_ref": "UNRESOLVED: no admitted Strategic Plan record retrievable via the Memory connector (01-planner-bootstrap-receipt.json strategic_plan_retrieval)",
        "graph_digest": "UNRESOLVED",
    },
    "proposed_graph": {
        "ref": graph["revision_ref"],
        "schema_ref": "l9.schema/strategic-plan-graph@1",
        "digest": graph["graph_digest"],
    },
    "reasoning_episode": {
        "ref": "docs/campaigns/12-03-26/CONSTELLATION-INTELLIGENCE-CURRENTNESS-v5/CTO-Meta-TOP-Residual/v5/03-original-plan-audit-and-disposition.md",
        "digest": "see SHA256SUMS.json",
    },
    "affected_closure": {"ref": "v5/planning/task-graph.json", "digest": "see SHA256SUMS.json"},
    "strategic_authority_ref": "UNRESOLVED",
    "rationale_refs": [
        "v5/00-READINESS-VERDICT.md",
        "v5/13-predecessor-reconciliation.md",
        "ADR-0041 (l9-constellation-topology, accepted)",
    ],
    "provenance": {
        "status": "PROPOSAL_NOT_ADMISSIBLE",
        "authority_class": "candidate",
        "authoritative": False,
        "authority_effect": "none_until_admitted",
        "why_not_admissible": [
            "predecessor revision unresolved: candidate_rules.proposed_graph_predecessor_must_bind_exact_predecessor",
            "producer is not plan_keeper and holds no Strategic Authority",
            "schema conformance NOT_VERIFIED by an admitted validator",
        ],
        "next_step": "Plan Keeper binds the current admitted Plan revision (or admits an initial Plan), re-derives this candidate against it, and decides.",
    },
    "proposed_graph_body": graph,
}
cand["candidate_digest"] = dig({k: v for k, v in cand.items()})
with open(out, "w") as f:
    f.write("# Strategic Plan revision candidate - PROPOSAL, NOT ADMISSIBLE, NOT SELF-ADMITTED.\n")
    f.write(
        "# Digests: sha256 over canonical JSON with the digest field omitted (see tools/make_candidate.py).\n"
    )
    yaml.safe_dump(cand, f, sort_keys=False, allow_unicode=True, width=120)
print(cand["candidate_digest"], graph["graph_digest"])
