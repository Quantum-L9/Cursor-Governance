#!/usr/bin/env python3
"""Build the effective CG-ARC-01 plan and validate its integrity (revision 3.2, R05).

Inputs, all in this pack:
- history/revision-3.yaml: base; the operator's revision 3, verbatim.
- overlay.yaml: the revision 3.1 deltas plus the revision 3.2 corrections.

Outputs:
- CAMPAIGN.yaml: the effective plan, generated (do not hand-edit).
- VALIDATION.json: the checks run and the normalized digest.
- MANIFEST.json: bytes and sha256 per file, following the format of the
  11-18-26 predecessor pack.

Usage: build_and_validate.py [--check]
--check builds in memory and fails if the committed outputs differ.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
GATES = [
    "G0_authority_and_microscope_census",
    "G1_semantic_selection",
    "G2_lawful_compilation_and_candidate_realization",
    "G3_memory_candidate_alignment",
    "G4_independent_verification",
    "G5_admission_publication_and_consumer_cutover",
    "G6_integrated_closure",
]
REQUIRED_FORBIDDEN = {
    "implementation_builder_delegation",
    "canonical_semantic_mutation",
    "trust_root_provisioning",
    "campaign_implementation_PR_publication",
    "production_deployment_change",
    "permission_modification",
    "memory_hook_activation",
}
GRANT_WORDS = {"granted", "authorized", "enabled", "active_production"}


class StrictLoader(yaml.SafeLoader):
    pass


def _no_dup_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise ValueError(
                f"duplicate mapping key {key!r} at line {key_node.start_mark.line + 1}"
            )
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_dup_mapping)


def load(path: Path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=StrictLoader)


def merge(base, over):
    if isinstance(base, dict) and isinstance(over, dict):
        out = dict(base)
        for k, v in over.items():
            out[k] = merge(base.get(k), v) if k in base else strip_append(v)
        return out
    if isinstance(over, dict) and set(over) == {"_append"}:
        seq = list(base or [])
        for item in over["_append"]:
            if item not in seq:
                seq.append(item)
        return seq
    return strip_append(over)


def strip_append(v):
    if isinstance(v, dict):
        if set(v) == {"_append"}:
            return list(v["_append"])
        return {k: strip_append(x) for k, x in v.items()}
    return v


def scalars(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from scalars(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from scalars(v, f"{path}[{i}]")
    else:
        yield path, node


def validate(plan) -> list[str]:
    errors: list[str] = []
    for gate in GATES:
        if gate not in plan:
            errors.append(f"missing gate {gate}")
    deps = plan.get("gate_dependencies", {})
    if set(deps) != set(GATES):
        errors.append("gate_dependencies must name exactly the seven gates")
    for gate, ds in deps.items():
        for d in ds:
            if d not in GATES:
                errors.append(f"{gate} depends on unknown {d}")
    # cycle check (DFS)
    state: dict[str, int] = {}

    def visit(g, stack):
        if state.get(g) == 1:
            errors.append("dependency cycle: " + " -> ".join(stack + [g]))
            return
        if state.get(g) == 2:
            return
        state[g] = 1
        for d in deps.get(g, []):
            visit(d, stack + [g])
        state[g] = 2

    for g in deps:
        visit(g, [])
    es = plan["campaign"]["execution_status"]
    for key, want in (
        ("builder_delegation", "not_authorized"),
        ("policy_admission", "not_granted"),
        ("memory_activation", "not_granted"),
    ):
        if es.get(key) != want:
            errors.append(f"campaign.execution_status.{key} must be {want}")
    if plan["operator_constraints"]["memory"]["hooks"].get("production_activation") != "disabled":
        errors.append("memory hooks production_activation must be disabled")
    auth = plan.get("execution_authorization", {})
    if auth.get("scope") != "G0_only":
        errors.append("execution_authorization.scope must be G0_only")
    missing = REQUIRED_FORBIDDEN - set(auth.get("forbidden", []))
    if missing:
        errors.append(f"execution_authorization.forbidden lacks {sorted(missing)}")
    for name, a in plan["G0_authority_and_microscope_census"].get("assignments", {}).items():
        if name != "independent_assessor" and a.get("execution") != "read_only":
            errors.append(f"G0 assignment {name} is not read_only")
    for path, value in scalars(plan):
        if isinstance(value, str) and value in GRANT_WORDS:
            errors.append(f"unresolved permission expansion at {path}: {value!r}")
    return errors


def digest(obj) -> str:
    canon = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def sha(path: Path) -> dict:
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main() -> int:
    check = "--check" in sys.argv
    sources = ["history/revision-3.yaml", "history/revision-3.2.yaml", "overlay.yaml"]
    parsed = {s: load(ROOT / s) for s in sources}  # strict: rejects duplicate keys
    plan = merge(parsed["history/revision-3.yaml"], parsed["overlay.yaml"])
    errors = validate(plan)
    header = (
        "# GENERATED by scripts/build_and_validate.py from history/revision-3.yaml"
        " + overlay.yaml. Do not edit.\n"
    )
    text = header + yaml.safe_dump(plan, sort_keys=False, allow_unicode=True, width=100)
    reparsed = yaml.load(text, Loader=StrictLoader)
    if reparsed != plan:
        errors.append("CAMPAIGN.yaml does not round-trip")
    result = {
        "campaign_id": "CG-ARC-01",
        "revision": plan["campaign"]["revision"],
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "checks": [
            "strict_yaml_parse_duplicate_keys_rejected",
            "seven_gates_present",
            "gate_dependencies_resolve",
            "gate_dependency_graph_acyclic",
            "execution_status_not_granted",
            "memory_hooks_disabled",
            "execution_authorization_G0_only_with_required_forbidden_set",
            "G0_census_assignments_read_only",
            "no_unresolved_permission_expansion_values",
            "effective_plan_round_trips",
        ],
        "normalized_plan_digest": "sha256:" + digest(plan),
        "source_digests": {s: "sha256:" + sha(ROOT / s)["sha256"] for s in sources},
    }
    outputs = {
        "CAMPAIGN.yaml": text,
        "VALIDATION.json": json.dumps(result, indent=2, sort_keys=True) + "\n",
    }
    if check:
        stale = [
            n
            for n, body in outputs.items()
            if not (ROOT / n).exists() or (ROOT / n).read_text(encoding="utf-8") != body
        ]
        if stale:
            print("stale:", stale)
            return 1
    else:
        for n, body in outputs.items():
            (ROOT / n).write_text(body, encoding="utf-8")
        files = sorted(p for p in ROOT.rglob("*") if p.is_file() and p.name != "MANIFEST.json")
        manifest = {
            "campaign_id": "CG-ARC-01",
            "files": {str(p.relative_to(ROOT)): sha(p) for p in files},
        }
        (ROOT / "MANIFEST.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    print(
        json.dumps({k: result[k] for k in ("status", "errors", "normalized_plan_digest")}, indent=1)
    )
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
