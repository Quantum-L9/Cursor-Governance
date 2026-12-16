#!/usr/bin/env python3
"""Strategic Plan revision check against the bound Plan Keeper context (FP-1 S3a, MC-A330).

``check`` validates one retrieved Strategic Plan revision against
``l9.source/strategic-plan-graph-schema@1`` as projected into
``generated/governance/strategic_planning_context`` (profile
``l9.projection/strategic-planning-context@2``). Every rule is read from that projection's
payload at run time; none is restated here, so the semantics stay owned by
Quantum-L9/.github (L9-OWNER-001, L9-PROJECTION-001).

Validation is observational (L9-VALIDATION-001): it mutates nothing, retrieves nothing and
admits nothing. A revision candidate (``l9.strategic-plan-revision-candidate/v1``) presented as
the Plan is refused: a candidate is ``none_until_admitted``. ``graph_digest`` is checked for
its ``semantic_digest`` form only. The projection does not declare which content the digest
binds, so its binding to the revision content stays ``UNVERIFIED`` and the verdict is never
``PASS`` (L9-UNKNOWN-001); it is ``STRUCTURE_VALID`` at best.

Usage: strategic_plan.py check --file REVISION.json
Exit codes: 0 STRUCTURE_VALID, 1 REJECTED, 2 the projection itself is unreadable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
PROJECTIONS = REPO / "generated/governance/strategic_planning_context/projections"
GRAPH_SCHEMA = "strategic_plan_graph_schema"
CANDIDATE_SCHEMA = "strategic_plan_revision_candidate_schema"
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


class ProjectionUnreadable(Exception):
    """The bound projection cannot be read; nothing can be judged against it."""


def load_schema(name: str, root: Path = PROJECTIONS) -> dict[str, Any]:
    """The ``payload`` of ``<root>/<name>.projection.json``."""
    path = root / f"{name}.projection.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))["payload"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ProjectionUnreadable(f"{path}: {exc}") from exc
    if not isinstance(payload, dict) or "properties" not in payload:
        raise ProjectionUnreadable(f"{path}: payload has no properties")
    return payload


def _const(schema: dict[str, Any]) -> Any:
    return (schema.get("properties", {}).get("schema") or {}).get("const")


def _is_ref(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_value(where: str, value: Any, spec: dict[str, Any], findings: list[str]) -> None:
    """One value against one property spec of the schema-definition subset the schema uses."""
    if "const" in spec and value != spec["const"]:
        findings.append(f"{where}: must be {spec['const']!r}")
        return
    if "enum" in spec and value not in spec["enum"]:
        findings.append(f"{where}: {value!r} is not one of {spec['enum']}")
        return
    kind = spec.get("type")
    if kind == "semantic_ref" and not _is_ref(value):
        findings.append(f"{where}: must be a non-empty semantic reference")
    elif kind == "semantic_ref_or_string" and not _is_ref(value):
        findings.append(f"{where}: must be a non-empty reference or string")
    elif kind == "string" and not isinstance(value, str):
        findings.append(f"{where}: must be a string")
    elif kind == "object" and not isinstance(value, dict):
        findings.append(f"{where}: must be an object")
    elif kind == "semantic_digest" and not (isinstance(value, str) and DIGEST.match(value)):
        findings.append(f"{where}: must be sha256:<64 hex>")
    elif kind == "semantic_ref_list":
        if not isinstance(value, list) or not all(_is_ref(item) for item in value):
            findings.append(f"{where}: must be a list of non-empty semantic references")
        elif len(value) < spec.get("min_items", 0):
            findings.append(f"{where}: needs at least {spec['min_items']} item(s)")
    elif kind == "array":
        if not isinstance(value, list):
            findings.append(f"{where}: must be a list")
            return
        if len(value) < spec.get("min_items", 0):
            findings.append(f"{where}: needs at least {spec['min_items']} item(s)")
        items = spec.get("items") or {}
        if items.get("type") != "object" or "fields" not in items:
            # Only object items with declared fields are understood; anything else in the
            # projected schema fails closed rather than passing unexamined.
            findings.append(f"{where}: item schema {items.get('type')!r} is not understood")
            return
        for index, item in enumerate(value):
            _check_record(f"{where}[{index}]", item, items, findings)
    elif kind is not None and kind not in {
        "semantic_ref",
        "semantic_ref_or_string",
        "string",
        "object",
        "semantic_digest",
        "semantic_ref_list",
        "array",
    }:
        # unknown_semantic_type_fails_closed (binding_catalog.yaml rules).
        findings.append(f"{where}: schema type {kind!r} is not understood; cannot judge it")


def _check_record(where: str, record: Any, spec: dict[str, Any], findings: list[str]) -> None:
    """An object against ``fields`` / ``required``; an undeclared key is refused."""
    if not isinstance(record, dict):
        findings.append(f"{where}: must be an object")
        return
    fields = spec.get("fields") or {}
    for key in spec.get("required", []):
        if key not in record:
            findings.append(f"{where}: missing required {key!r}")
    for key, value in record.items():
        if key not in fields:
            findings.append(f"{where}: {key!r} is not a declared field")
            continue
        _check_value(f"{where}.{key}", value, fields[key], findings)


def check_graph(doc: Any, schema: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Judge *doc* as one Strategic Plan revision. Never raises on a malformed *doc*."""
    findings: list[str] = []
    if not isinstance(doc, dict):
        return _verdict(["revision: must be a JSON object"])
    if doc.get("schema") == _const(candidate):
        # instance_semantics.authority_effect: none_until_admitted.
        return _verdict(["revision: is a revision candidate, never the admitted Plan"])
    properties = schema["properties"]
    for key in schema.get("required", []):
        if key not in doc:
            findings.append(f"revision: missing required {key!r}")
    for key, value in doc.items():
        if key not in properties:
            # Fields the schema does not admit (confidence, priority, schedule, ...) are refused.
            findings.append(f"revision: {key!r} is not an admitted Plan graph field")
            continue
        _check_value(key, value, properties[key], findings)
    if not findings:
        _check_relations(doc, schema.get("relation_constraints") or {}, findings)
    return _verdict(findings)


def _check_relations(doc: dict[str, Any], constraints: dict[str, Any], findings: list[str]) -> None:
    kinds: dict[str, str] = {}
    for node in doc["nodes"]:
        if node["ref"] in kinds:
            findings.append(f"nodes: duplicate ref {node['ref']!r}")
        kinds[node["ref"]] = node["kind"]
    every = constraints.get("all") or {}
    for index, rel in enumerate(doc["relations"]):
        where = f"relations[{index}]"
        local = [end in kinds for end in (rel["source_ref"], rel["target_ref"])]
        if every.get("at_least_one_endpoint_must_resolve_to_local_plan_node") and not any(local):
            findings.append(f"{where}: neither endpoint is a node of this revision")
        rule = constraints.get(rel["relation"]) or {}
        if rule.get("hypothesis_ref_required") and "hypothesis_ref" not in rel:
            findings.append(f"{where}: {rel['relation']} requires hypothesis_ref")
        expected = rule.get("hypothesis_ref_must_resolve_to_local_kind")
        if expected and "hypothesis_ref" in rel and kinds.get(rel["hypothesis_ref"]) != expected:
            findings.append(f"{where}: hypothesis_ref must be a local {expected}")
        if rule.get("source_must_resolve_to_local_plan_node") and not local[0]:
            findings.append(f"{where}: source must be a node of this revision")
        same_kind = rule.get("target_must_resolve_to_same_primitive_kind")
        if same_kind and local[1] and kinds[rel["target_ref"]] != kinds.get(rel["source_ref"]):
            findings.append(f"{where}: {rel['relation']} target must be the source's kind")


def _verdict(findings: list[str]) -> dict[str, Any]:
    return {
        "schema": "l9.strategic-plan-check/v1",
        "status": "REJECTED" if findings else "STRUCTURE_VALID",
        "findings": findings,
        "graph_digest_binding": "UNVERIFIED",
        "claim": (
            "Structure only, against the bound strategic_plan_graph_schema projection. The "
            "graph_digest's binding to content is not declared there and is not verified. "
            "This check admits nothing and confers no Strategic Authority."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_plan.py")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="validate one Strategic Plan revision")
    check.add_argument("--file", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        schema, candidate = load_schema(GRAPH_SCHEMA), load_schema(CANDIDATE_SCHEMA)
    except ProjectionUnreadable as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
    try:
        doc = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        verdict = _verdict([f"revision: unreadable ({exc.__class__.__name__})"])
    else:
        verdict = check_graph(doc, schema, candidate)
    print(json.dumps(verdict, indent=2, sort_keys=True))
    return 0 if verdict["status"] == "STRUCTURE_VALID" else 1


if __name__ == "__main__":
    sys.exit(main())
