"""Assemble the V5 single-root package: policy, validation receipt, SHA256SUMS.json, deterministic zip.

usage: build_v5.py <pkg_parent_dir> <v4_root_dir> <out_zip> <negctl_out>
"""

import hashlib
import json
import os
import sys
import zipfile

parent, v4root, out_zip, negout = sys.argv[1:5]
ROOT = "CTO-Meta-TOP-Residual"
base = os.path.join(parent, ROOT)


def files(d):
    r = []
    for dp, dn, fn in os.walk(d):
        dn.sort()
        for f in sorted(fn):
            p = os.path.join(dp, f)
            r.append(os.path.relpath(p, d).replace(os.sep, "/"))
    return sorted(r)


v4 = files(v4root)
g = json.load(open(os.path.join(base, "v5/planning/task-graph.json")))
idx = {n["id"]: i for i, n in enumerate(g["nodes"])}
GF = "v5/planning/task-graph.json"
asserts = [
    {"id": f"o10-{k}", "kind": "equals", "file": GF, "pointer": f"/scope_lock/{k}", "value": v}
    for k, v in [
        ("new_org_ci_enrollment", False),
        ("central_integration", False),
        ("activation_scaffolding", False),
        ("fleet_rollout", False),
        ("automatic_ingress_enablement", False),
        ("preserve_existing_required_checks", True),
        ("manual_terminal_task", "R2"),
        ("status", "LOCKED"),
    ]
]
for t, s in [
    ("H-CTRL", "PARKED_OPERATOR_DEFERRED"),
    ("H-CI", "PARKED_OPERATOR_DEFERRED"),
    ("T4", "SUPERSEDED"),
    ("A0", "COMPLETE"),
    ("T6", "COMPLETE"),
]:
    asserts.append(
        {
            "id": f"status-{t}",
            "kind": "equals",
            "file": GF,
            "pointer": f"/nodes/{idx[t]}/status",
            "value": s,
        }
    )
for s, t in [
    ("R1", "R0"),
    ("R2", "R1"),
    ("R0", "H-MEM-REL"),
    ("Q1", "H-ENV"),
    ("T2", "T3"),
    ("T2", "T5"),
]:
    asserts.append(
        {
            "id": f"edge-{s}-{t}",
            "kind": "edge_exists",
            "file": GF,
            "source": s,
            "target": t,
            "relation": "depends_on",
        }
    )
for s, t in [("R1", "H-CTRL"), ("R0", "H-CI"), ("T2", "T4")]:
    asserts.append(
        {"id": f"no-edge-{s}-{t}", "kind": "edge_absent", "file": GF, "source": s, "target": t}
    )
asserts.append(
    {
        "id": "unique-node-ids",
        "kind": "unique_field",
        "file": GF,
        "pointer": "/nodes",
        "field": "id",
    }
)

os.makedirs(os.path.join(base, "v5/policy"), exist_ok=True)
policy_path = os.path.join(base, "v5/policy/v5-scope-policy.json")
# placeholder write so the file list is complete before allowed_changed_paths is computed
open(policy_path, "w").write("{}")
rec_path = os.path.join(base, "v5/15-validation-receipt.json")
open(rec_path, "w").write("{}")
allfiles = [f for f in files(base) if f != "SHA256SUMS.json"]
added = sorted(set(allfiles) - set(v4))
policy = {
    "authority_ref": "Operator assignment 2026-12-03 (CTO campaign bootstrap/readiness, O10 locked intent); local planning scope only",
    "must_remain_unchanged": sorted(p for p in v4 if p != "SHA256SUMS.json"),
    "allowed_changed_paths": sorted(set(added) | {"SHA256SUMS.json"}),
    "assertions": asserts,
}
json.dump(policy, open(policy_path, "w"), indent=2)
open(policy_path, "a").write("\n")

neg = [l.strip() for l in open(negout) if l.startswith("CAUGHT")]
gen = json.load(open(os.path.join(base, "v5/planning/generation-receipt.json")))
receipt = {
    "schema": "l9.campaign-package-validation-receipt/v1 (local)",
    "campaign_id": "CONSTELLATION-INTELLIGENCE-CURRENTNESS",
    "package_root": ROOT,
    "predecessor_v4_zip_sha256": "94081c83313bfe792dcb51e0ed933b96312ec67de19c0adc49ad404e1a225e94",
    "generator_self_checks": gen,
    "negative_controls": {
        "expected": 6,
        "caught": len(neg),
        "results": neg,
        "harness": "v5/tools/neg_controls.py",
        "verdict": "PASS" if len(neg) == 6 else "FAIL",
    },
    "package_validator": {
        "tool": "Cursor-Governance skills/l9-strategic-plan/scripts/validate_working_plan.py @ e8c1bdc",
        "command": "validate_working_plan.py <v5.zip> --predecessor <v4.zip> --graph v5/planning/task-graph.json --allowed-relation depends_on --policy v5/policy/v5-scope-policy.json",
        "result": "recorded outside the zip in VALIDATION-RUN.json beside it (a receipt inside the archive cannot contain the archive's own digest)",
    },
    "policy_assertions": len(asserts),
    "v4_paths_preserved_byte_identical": len(v4) - 1,
    "v4_paths_changed": [
        "SHA256SUMS.json (coverage extended; original preserved as provenance/v4-SHA256SUMS.json)"
    ],
    "added_paths": len(added),
    "limits": [
        "semantic correctness of the plan is not proven by structural validation",
        "Strategic Plan candidate schema conformance NOT_VERIFIED by an admitted validator",
        "no implementation test was executed for wave-1 lanes; all 105 acceptance cases NOT_RUN",
    ],
}
json.dump(receipt, open(rec_path, "w"), indent=2)
open(rec_path, "a").write("\n")

sums = {
    "sha256_by_path": {
        f: hashlib.sha256(open(os.path.join(base, f), "rb").read()).hexdigest() for f in allfiles
    }
}
json.dump(sums, open(os.path.join(base, "SHA256SUMS.json"), "w"), indent=2, sort_keys=True)
open(os.path.join(base, "SHA256SUMS.json"), "a").write("\n")

with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for f in allfiles + ["SHA256SUMS.json"]:
        zi = zipfile.ZipInfo(f"{ROOT}/{f}", date_time=(2026, 12, 3, 0, 0, 0))
        zi.external_attr = 0o644 << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, open(os.path.join(base, f), "rb").read())
print(
    json.dumps(
        {
            "files": len(allfiles) + 1,
            "added": len(added),
            "assertions": len(asserts),
            "neg": len(neg),
        }
    )
)
