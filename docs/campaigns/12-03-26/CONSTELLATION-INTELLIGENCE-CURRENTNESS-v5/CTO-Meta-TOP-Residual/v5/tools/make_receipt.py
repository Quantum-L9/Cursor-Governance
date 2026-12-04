"""Compile the planner bootstrap and projection-binding receipt from the executed planner_mode output."""

import hashlib
import json
import sys

status = json.load(open(sys.argv[1]))
raw = open(sys.argv[1], "rb").read()
rows = []
for item in status["load"]:
    p = item["provenance"]
    rows.append(
        {
            "projection": item["ref"],
            "status": p["status"],
            "load_status": p["load_status"],
            "bundle_status": p["bundle_status"],
            "authority_repository": p["authority_repository"],
            "authority_revision": p["authority_revision"],
            "authority_main_checked": p["authority_status"]["authority_main"],
            "current_at_authority_main": p["authority_status"]["current_at_authority_main"],
            "admission_decisions": [
                {
                    "candidate_ref": d["candidate_ref"],
                    "admitted_revision": d["admitted_revision"],
                    "candidate_digest": d["candidate_digest"],
                }
                for d in p["authority_status"]["decisions"]
            ],
            "projection_profile": p["projection_profile"],
            "composition_profile": p["composition_profile"],
            "composition_digest": p["composition_digest"],
            "composed_view": item["composed_view"],
            "producer": p["producer"],
            "verifier": p["verifier"],
            "production_attested_by_verifier": p["production_attested_by_verifier"],
            "revision_basis": p["authority_status"]["authority_root"]["revision_basis"],
            "fallback_used": p["fallback_used"],
        }
    )
receipt = {
    "schema": "l9.campaign.planner-bootstrap-receipt/v1",
    "captured_at": status["requested_at"],
    "command": "$HOME/.cursor-governance/.venv/bin/python $HOME/.cursor-governance/ops/autonomy/planner_mode.py status --workspace /home/user (after `on`, exit 0)",
    "governance_ssot_revision": "e8c1bdcdfce333682e3a0b7db44d62fc462c495d",
    "raw_output_sha256": hashlib.sha256(raw).hexdigest(),
    "mode": status["mode"],
    "blockers": status["blockers"],
    "selection_status": status["selection_status"],
    "organization_policy": {
        k: status["organization_policy"][k]
        for k in (
            "status",
            "policy_version",
            "revision",
            "release_status",
            "signature_status",
            "admission",
        )
    },
    "projections": rows,
    "evidence_limits": [
        "authority revision basis caller_pinned_not_authenticated: HEAD pinned and found on local origin tracking ref; content hash-verified; not authenticated against GitHub",
        "producer revision_basis caller_asserted: compiler revision self-reported",
        "production_attested_by_verifier=false is a hard default: consumer verifies bundle bytes, not the compiler run",
        "bundle revision acbd296b differs from .github main 95015fcb; admission resolved at main and content still current there (benign)",
    ],
    "consumer_binding": {
        "ref": "l9.domain-consumer-binding/strategic-planner@1",
        "declared_at": "Quantum-L9/.github@95015fcb semantics/domain_consumer_bindings.yaml:133-166",
        "status": "NOT_SATISFIED",
        "reason": "repository_ref and entrypoint are 'unresolved' with blocks: binding_activation; predecessor migration dispositions open; consumer identity named 'strategic-planner' vs skill 'l9-strategic-plan'",
        "checked_by_planner_mode_on": False,
        "owner": "Quantum-L9/.github",
        "evidence_class": "OBSERVED_SOURCE",
    },
    "strategic_plan_retrieval": {
        "connector": "L9-Memory (package 3.0.0, schema 2.2.0, store postgres healthy, 88 records, projection disabled)",
        "namespaces_searched": [
            "cursor-governance",
            "l9-meta-injector",
            "l9-constellation-topology",
            "l9-graphiti-memory",
        ],
        "namespaces_refused": ["dot-github", "strategic-plan"],
        "result": "NO_STRATEGIC_PLAN_RECORD",
        "graph_intelligence": "disabled (projection 'none'); search/hydrate/get only",
    },
}
json.dump(receipt, open(sys.argv[2], "w"), indent=2)
print("ok", len(rows))
