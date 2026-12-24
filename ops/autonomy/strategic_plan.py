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
its ``semantic_digest`` form, and its binding to content is rule-driven: it is computed only
when the projected schema declares the coverage rule for that digest (:data:`DIGEST_RULES`,
Foundation obligation F-2, proposed and not yet admitted). Until then the binding stays
``UNVERIFIED`` (L9-UNKNOWN-001). The verdict is never ``PASS``; it is ``STRUCTURE_VALID`` at
best.

Revision candidates (FP-1 S4a). ``candidate`` validates one
``l9.strategic-plan-revision-candidate/v1`` against ``strategic_plan_revision_candidate_schema``
from the same projection and, given ``--proposed-graph``, checks that graph with ``check`` and
applies the candidate rules (same ``plan_ref``; the graph's predecessor binds the candidate's;
the graph's declared ``graph_digest`` equals the candidate's ``proposed_graph.digest``). A
candidate whose proposed revision is its own predecessor is refused. Digest bindings to content
stay ``UNVERIFIED`` until the coverage rule is declared.

Retrieval (ADR-0064). ``retrieve-verify`` takes the Memory read bundle a session assembled
from the Memory connector's results (``l9.strategic-plan-memory-read/v1``) and returns one
``l9.strategic-plan-retrieval/v1`` document. It selects manifests by tag and idempotency-key
shape, recomputes every record's ``original_digest`` (Memory takes it over the stored
content: l9-graphiti-memory ``admission/normalization.py:252``,
``services/memory_service.py:664``), finds the head as the one admitted manifest that no
admitted manifest names as predecessor, walks the lineage to the first revision, reassembles
the head from its parts and runs ``check`` on it. ``PROVEN_ABSENT`` needs an empty and
complete listing; an empty incomplete one is ``RETRIEVAL_FAILED``. A manifest's admission is
``RECORDED`` when its block is complete, and ``VERIFIED`` only when ``--verify-admission``
resolves the cited operator instruction in this account's store.

Admission (ADR-0064, founder decision 2026-12-24). ``strategic_authority_ref`` does not itself
prove authorization and admission is external to the candidate artifact. The grant is the
operator's own typed instruction for the exact subject (plan ref, candidate digest,
proposed-graph digest) in a session where planner mode is ACTIVE. ``admit`` prints the Memory
arguments (``parts``, ``phase_lock``, ``write_governed``) only when all of these hold: the
candidate and proposed graph pass ``candidate``; their digests are ``VERIFIED`` under a
declared rule; planner mode is ACTIVE in this workspace and session; the predecessor is the
current head of a ``VERIFIED`` retrieval, or the projection declares initialization (F-1:
the candidate's predecessor equals the projected absent revision) and absence is proven; and
a live operator instruction names exactly this subject. Otherwise it is ``REFUSED`` with every
reason. ``admit`` never writes Memory and never calls a tool.

Usage: strategic_plan.py check --file REVISION.json
       strategic_plan.py candidate --file CANDIDATE.json [--proposed-graph REVISION.json]
       strategic_plan.py retrieve-verify --bundle FILE [--mode-contract MODE.yaml]
                                         [--plan-ref REF] [--verify-admission]
       strategic_plan.py admit --file CANDIDATE.json --proposed-graph REVISION.json
                               [--predecessor-retrieval FILE] --workspace DIR [--session-id ID]
Exit codes: check / candidate: 0 STRUCTURE_VALID, 1 REJECTED. retrieve-verify: 0 VERIFIED,
4 PROVEN_ABSENT, 1 REJECTED or PLAN_HEAD_AMBIGUOUS, 3 RETRIEVAL_FAILED, PERMISSION_DENIED or
SERVICE_UNAVAILABLE. admit: 0 ADMISSIBLE, 1 REFUSED. Every command: 2 when the projection
itself is unreadable.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
PROJECTIONS = REPO / "generated/governance/strategic_planning_context/projections"
GRAPH_SCHEMA = "strategic_plan_graph_schema"
CANDIDATE_SCHEMA = "strategic_plan_revision_candidate_schema"
EPISODE_SCHEMA = "strategic_planning_episode_schema"
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
VERIFIED = "VERIFIED"
UNVERIFIED = "UNVERIFIED"
MISMATCH = "MISMATCH"

# --- Foundation rule ids (obligations F-1 and F-2) ------------------------------------
#
# Each id below is proposed in Quantum-L9/.github candidate v3.68.0 and is NOT admitted yet.
# None of them is in the bound projection today, so every path that depends on one stays
# fail-closed. Each string MUST equal the id Quantum-L9/.github admits: the code looks it up
# in the projected schema at run time and never assumes it.

#: F-2, ``semantic_rules`` of strategic_plan_graph: the digest is the ``semantic_digest`` of
#: the document with that one field removed.
GRAPH_DIGEST_RULE = (
    "graph_digest_is_semantic_digest_of_this_document_without_its_graph_digest_field"
)
#: F-2, ``semantic_rules`` of strategic_plan_revision_candidate.
CANDIDATE_DIGEST_RULE = (
    "candidate_digest_is_semantic_digest_of_this_document_without_its_candidate_digest_field"
)
#: F-2, ``semantic_rules`` of strategic_planning_episode.
EPISODE_DIGEST_RULE = (
    "episode_digest_is_semantic_digest_of_this_document_without_its_episode_digest_field"
)
#: F-2, ``semantic_rules`` of affected_strategic_closure.
CLOSURE_DIGEST_RULE = (
    "closure_digest_is_semantic_digest_of_this_document_without_its_closure_digest_field"
)
#: Declared digest field -> the rule that says what it covers.
DIGEST_RULES = {
    "graph_digest": GRAPH_DIGEST_RULE,
    "candidate_digest": CANDIDATE_DIGEST_RULE,
    "episode_digest": EPISODE_DIGEST_RULE,
    "closure_digest": CLOSURE_DIGEST_RULE,
}
#: F-1, ``revision_rules`` of strategic_plan_graph: the mapping that names the absent
#: revision (``revision_ref`` and ``graph_digest``). Its values are read from the projection.
ABSENT_REVISION_KEY = "absent_revision"
#: F-1, ``revision_rules``: a Plan lineage has at most one revision without a predecessor.
ONE_INITIAL_REVISION_RULE = "plan_lineage_admits_at_most_one_initial_revision"
#: F-1, ``revision_rules``: the absent revision is never a revision or a graph's predecessor.
ABSENT_NOT_A_REVISION_RULE = (
    "absent_revision_may_not_appear_as_revision_ref_or_predecessor_revision_ref"
)
#: F-1, ``candidate_rules`` of strategic_plan_revision_candidate.
INITIAL_CANDIDATE_RULE = (
    "candidate_whose_predecessor_equals_absent_revision_is_initial_revision_candidate"
)
#: F-1, ``candidate_rules``.
INITIAL_GRAPH_OMITS_PREDECESSOR_RULE = (
    "initial_revision_candidate_proposed_graph_must_omit_predecessor_revision_ref"
)
#: F-1, ``candidate_rules``.
NO_PREDECESSOR_REQUIRES_ABSENT_RULE = (
    "proposed_graph_without_predecessor_revision_ref_requires_absent_revision_predecessor"
)
#: F-1, ``candidate_rules``: when an initial candidate's base is current.
ABSENT_CURRENT_RULE = (
    "absent_revision_predecessor_is_current_only_while_plan_lineage_has_no_admitted_revision"
)


def _plan_write() -> Any:
    """``ops.memory.plan_write`` from this file's repository (canonical JSON, records)."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    import importlib  # noqa: PLC0415

    return importlib.import_module("ops.memory.plan_write")


def rule_listed(schema: dict[str, Any], rule_id: str) -> bool:
    """Whether *schema* lists *rule_id* in its ``semantic_rules``."""
    listed = schema.get("semantic_rules")
    return isinstance(listed, list) and rule_id in listed


def rule_enabled(schema: dict[str, Any], block: str, rule_id: str) -> bool:
    """Whether *schema*'s *block* mapping (``revision_rules``, ``candidate_rules``) sets
    *rule_id* to ``true``. Any other value, or no such key, is not a declaration."""
    rules = schema.get(block)
    return isinstance(rules, dict) and rules.get(rule_id) is True


def absent_revision(graph_schema: dict[str, Any]) -> dict[str, str] | None:
    """The absent revision the projected graph schema names, or None when it names none.

    ``{"revision_ref", "graph_digest"}`` read from ``revision_rules.absent_revision``. It
    stands for "no revision of the plan lineage has been admitted" and is never a revision.
    """
    rules = graph_schema.get("revision_rules")
    declared = rules.get(ABSENT_REVISION_KEY) if isinstance(rules, dict) else None
    if not isinstance(declared, dict):
        return None
    ref, digest = declared.get("revision_ref"), declared.get("graph_digest")
    if not (isinstance(ref, str) and ref.strip() and isinstance(digest, str)):
        return None
    if not DIGEST.match(digest):
        return None
    return {"revision_ref": ref, "graph_digest": digest}


def initial_candidate(
    doc: dict[str, Any], candidate_schema: dict[str, Any], graph_schema: dict[str, Any]
) -> bool:
    """Whether *doc* is an initial-revision candidate under the projected rules.

    True only when the candidate schema enables :data:`INITIAL_CANDIDATE_RULE`, the graph
    schema names the absent revision, and the candidate's predecessor equals it exactly.
    """
    absent = absent_revision(graph_schema)
    return (
        absent is not None
        and rule_enabled(candidate_schema, "candidate_rules", INITIAL_CANDIDATE_RULE)
        and doc.get("predecessor") == absent
    )


def initialization_declared(candidate_schema: dict[str, Any], graph_schema: dict[str, Any]) -> bool:
    """Whether the bound projection declares how a first revision is expressed and admitted."""
    return (
        absent_revision(graph_schema) is not None
        and rule_enabled(candidate_schema, "candidate_rules", INITIAL_CANDIDATE_RULE)
        and rule_enabled(candidate_schema, "candidate_rules", ABSENT_CURRENT_RULE)
    )


def digest_binding(doc: dict[str, Any], schema: dict[str, Any], field: str) -> str:
    """``VERIFIED``, ``UNVERIFIED`` or ``MISMATCH`` for the declared digest *field* of *doc*.

    ``UNVERIFIED`` whenever *schema* does not list that field's rule (:data:`DIGEST_RULES`):
    a digest is never computed, and never trusted, under an undeclared rule.
    """
    rule = DIGEST_RULES.get(field)
    if rule is None or not rule_listed(schema, rule):
        return UNVERIFIED
    body = {key: value for key, value in doc.items() if key != field}
    try:
        computed = _plan_write().semantic_digest(body)
    except ValueError:
        return MISMATCH
    return VERIFIED if computed == doc.get(field) else MISMATCH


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
    elif kind == "semantic_ref_or_null" and not (value is None or _is_ref(value)):
        # The projection names the type and does not define it further. This is the reading
        # of the org's own validator: null, or a non-empty reference
        # (l9-semantic-compiler-engine passes/validate.py:184-185).
        findings.append(f"{where}: must be null or a non-empty semantic reference")
    elif kind == "unknown_list" and not (
        isinstance(value, list) and all(_is_ref(item) or isinstance(item, dict) for item in value)
    ):
        # Same source (passes/validate.py:197-201): a list whose items are recorded unknowns,
        # each a non-empty string or an object. An empty list is a valid record of none.
        findings.append(f"{where}: must be a list of recorded unknowns (string or object)")
    elif kind == "string" and not isinstance(value, str):
        findings.append(f"{where}: must be a string")
    elif kind == "object" and "fields" in spec:
        _check_record(where, value, spec, findings)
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
        "semantic_ref_or_null",
        "unknown_list",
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
    absent = absent_revision(schema)
    if (
        not findings
        and absent is not None
        and rule_enabled(schema, "revision_rules", ABSENT_NOT_A_REVISION_RULE)
    ):
        for field in ("revision_ref", "predecessor_revision_ref"):
            if doc.get(field) == absent["revision_ref"]:
                findings.append(f"{field}: the absent revision is never a Plan revision")
    binding = UNVERIFIED
    if not findings:
        binding = digest_binding(doc, schema, "graph_digest")
        if binding == MISMATCH:
            findings.append(
                f"graph_digest: does not bind the revision content under {GRAPH_DIGEST_RULE}"
            )
            binding = UNVERIFIED
    return _verdict(findings, binding)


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


def _verdict(findings: list[str], binding: str = UNVERIFIED) -> dict[str, Any]:
    if binding == VERIFIED and not findings:
        claim = (
            "Structure, against the bound strategic_plan_graph_schema projection, and the "
            f"graph_digest binds the revision content under the declared rule "
            f"{GRAPH_DIGEST_RULE}. This check admits nothing and confers no Strategic "
            "Authority."
        )
    else:
        binding = UNVERIFIED
        claim = (
            "Structure only, against the bound strategic_plan_graph_schema projection. The "
            "graph_digest's binding to content is not declared there and is not verified. "
            "This check admits nothing and confers no Strategic Authority."
        )
    return {
        "schema": "l9.strategic-plan-check/v1",
        "status": "REJECTED" if findings else "STRUCTURE_VALID",
        "findings": findings,
        "graph_digest_binding": binding,
        "claim": claim,
    }


def check_episode(doc: Any, schema: dict[str, Any]) -> dict[str, Any]:
    """Judge *doc* as one planning episode against the projected episode schema.

    Structure only: it does not decide whether the episode's inputs are current, and an
    episode has no authority (``instance_semantics.authority_effect: none``).
    """
    if not isinstance(doc, dict):
        findings = ["episode: must be a JSON object"]
    else:
        findings = []
        properties = schema["properties"]
        for key in schema.get("required", []):
            if key not in doc:
                findings.append(f"episode: missing required {key!r}")
        for key, value in doc.items():
            if key not in properties:
                findings.append(f"episode: {key!r} is not a declared episode field")
                continue
            _check_value(key, value, properties[key], findings)
    binding = UNVERIFIED
    if not findings:
        binding = digest_binding(doc, schema, "episode_digest")
        if binding == MISMATCH:
            findings.append(
                f"episode_digest: does not bind the episode content under {EPISODE_DIGEST_RULE}"
            )
            binding = UNVERIFIED
    return {
        "schema": "l9.strategic-planning-episode-check/v1",
        "status": "REJECTED" if findings else "STRUCTURE_VALID",
        "findings": findings,
        "episode_digest_binding": binding,
        "authority_effect": "none",
        "claim": (
            "Structure only, against the bound strategic_planning_episode_schema projection. "
            "An episode is a non-authoritative reasoning record and this check admits nothing."
        ),
    }


#: ``check_candidate`` was given no proposed graph. Distinct from a graph that is JSON ``null``,
#: which is a supplied, malformed graph and must be judged (and rejected), not skipped.
OMITTED: Any = object()

#: Candidate ``semantic_rules`` entry: two declared digests that disagree cannot both be bound.
#: Only value equality is judged; which content a digest binds stays ``UNVERIFIED``.
DIGEST_BINDING_RULE = "authorization_must_bind_exact_candidate_and_proposed_graph_digests"


def check_candidate(
    doc: Any,
    candidate: dict[str, Any],
    graph: dict[str, Any],
    proposed_graph: Any = OMITTED,
) -> dict[str, Any]:
    """Judge *doc* as one revision candidate; with *proposed_graph*, apply the candidate rules.

    Never admits. Rules come from the projected candidate schema (``candidate_rules``).
    """
    if not isinstance(doc, dict):
        return _candidate_verdict(["candidate: must be a JSON object"])
    findings: list[str] = []
    properties = candidate["properties"]
    for key in candidate.get("required", []):
        if key not in doc:
            findings.append(f"candidate: missing required {key!r}")
    for key, value in doc.items():
        if key not in properties:
            findings.append(f"candidate: {key!r} is not a declared candidate field")
            continue
        _check_value(key, value, properties[key], findings)
    revision_rules = graph.get("revision_rules") or {}
    predecessor_ref = doc["predecessor"]["revision_ref"] if not findings else None
    # F-1: an initial-revision candidate names the projected absent revision as its
    # predecessor. Without those rules in the projection no candidate is ever initial.
    initial = not findings and initial_candidate(doc, candidate, graph)
    absent = absent_revision(graph)
    if (
        not findings
        and not initial
        and absent is not None
        and predecessor_ref == absent["revision_ref"]
    ):
        findings.append("candidate: predecessor names the absent revision with another digest")
    if (
        not findings
        and revision_rules.get(
            "predecessor_when_present_must_reference_prior_revision_same_plan_lineage"
        )
        and doc["proposed_graph"]["ref"] == predecessor_ref
    ):
        findings.append("candidate: proposed_graph.ref equals predecessor.revision_ref")
    detail = {"candidate_digest": UNVERIFIED, "proposed_graph.digest": UNVERIFIED}
    if not findings:
        detail["candidate_digest"] = digest_binding(doc, candidate, "candidate_digest")
        if detail["candidate_digest"] == MISMATCH:
            findings.append(
                f"candidate_digest: does not bind the candidate content under "
                f"{CANDIDATE_DIGEST_RULE}"
            )
    if proposed_graph is not OMITTED and not findings:
        rules = candidate.get("candidate_rules") or {}
        graph_verdict = check_graph(proposed_graph, graph, candidate)
        if rules.get("proposed_graph_must_conform_to_strategic_plan_graph_schema"):
            findings += [f"proposed_graph: {item}" for item in graph_verdict["findings"]]
        if not graph_verdict["findings"]:
            if rules.get("proposed_graph_plan_ref_must_equal_candidate_plan_ref") and (
                proposed_graph.get("plan_ref") != doc["plan_ref"]
            ):
                findings.append("proposed_graph: plan_ref differs from the candidate's")
            graph_predecessor = proposed_graph.get("predecessor_revision_ref")
            if initial:
                if (
                    rules.get(INITIAL_GRAPH_OMITS_PREDECESSOR_RULE) is True
                    and graph_predecessor is not None
                ):
                    findings.append(
                        "proposed_graph: an initial revision must omit predecessor_revision_ref"
                    )
            elif (
                rules.get(NO_PREDECESSOR_REQUIRES_ABSENT_RULE) is True and graph_predecessor is None
            ):
                findings.append(
                    "proposed_graph: no predecessor_revision_ref, so the candidate's "
                    "predecessor must be the absent revision"
                )
            elif rules.get("proposed_graph_predecessor_must_bind_exact_predecessor") and (
                graph_predecessor != predecessor_ref
            ):
                findings.append("proposed_graph: predecessor_revision_ref differs from predecessor")
            if proposed_graph.get("revision_ref") != doc["proposed_graph"]["ref"]:
                findings.append("proposed_graph: revision_ref differs from proposed_graph.ref")
            if (
                DIGEST_BINDING_RULE in (candidate.get("semantic_rules") or [])
                and proposed_graph.get("graph_digest") != doc["proposed_graph"]["digest"]
            ):
                findings.append("proposed_graph: graph_digest differs from proposed_graph.digest")
            if not findings:
                detail["proposed_graph.digest"] = graph_verdict["graph_digest_binding"]
    return _candidate_verdict(findings, detail)


def _candidate_verdict(findings: list[str], detail: dict[str, str] | None = None) -> dict[str, Any]:
    """The candidate verdict. ``digest_bindings`` is ``VERIFIED`` only when the candidate's
    own digest and the proposed graph's digest were both computed under a declared rule and
    matched; the predecessor's and the reasoning episode's digests are not judged here."""
    detail = dict(detail or {"candidate_digest": UNVERIFIED, "proposed_graph.digest": UNVERIFIED})
    for name, value in detail.items():
        if value != VERIFIED:
            detail[name] = UNVERIFIED
    bound = not findings and all(value == VERIFIED for value in detail.values())
    return {
        "schema": "l9.strategic-plan-candidate-check/v1",
        "status": "REJECTED" if findings else "STRUCTURE_VALID",
        "findings": findings,
        "digest_bindings": VERIFIED if bound else UNVERIFIED,
        "digest_binding_detail": detail,
        "authority_effect": "none_until_admitted",
        "claim": (
            "Structure and candidate rules only, against the bound projection. A candidate "
            "never self-admits and this check admits nothing."
        ),
    }


GRANT_UNRESOLVED = (
    "GRANT_UNRESOLVED: strategic_authority_ref does not itself prove authorization and "
    "admission is external to the candidate artifact (candidate schema semantic_rules); no "
    "Strategic Authority grant source is declared to verify against. The grant is "
    "Founder-reserved."
)


def admit_refusal() -> dict[str, Any]:
    """The unconditional refusal ``admit`` returned before a grant source existed.

    Superseded 2026-12-24 by :func:`admit` (ADR-0064): the grant source is now the operator's
    own typed instruction, so ``admit`` no longer calls this. Kept, not deleted, for any
    caller that still imports it; it writes nothing and emits no write arguments.
    """
    return {
        "schema": "l9.strategic-plan-admission/v1",
        "status": "REFUSED",
        "reason": GRANT_UNRESOLVED,
    }


# --- retrieval from Memory (ADR-0064) -------------------------------------------------

READ_SCHEMA = "l9.strategic-plan-memory-read/v1"
RETRIEVAL_SCHEMA = "l9.strategic-plan-retrieval/v1"
READ_OUTCOMES = ("RECORDS", "EMPTY", "ERROR", "DENIED", "UNAVAILABLE")
#: The lifecycle state of a record Memory serves as current truth (MemoryState.ACTIVE).
ACTIVE_STATUS = "active"
RECORD_FIELDS = ("record_id", "content", "original_digest", "idempotency_key", "tags", "status")
RETRIEVAL_EXIT = {
    "VERIFIED": 0,
    "PROVEN_ABSENT": 4,
    "REJECTED": 1,
    "PLAN_HEAD_AMBIGUOUS": 1,
    "RETRIEVAL_FAILED": 3,
    "PERMISSION_DENIED": 3,
    "SERVICE_UNAVAILABLE": 3,
}
RETRIEVAL_CLAIM = (
    "What the supplied Memory records prove: identity, stored-content digests, a single head, "
    "lineage and structure. A retrieved revision is read-only context. Memory write "
    "permission is never Strategic Authority, and an admission that is only RECORDED cites an "
    "operator instruction without proving it."
)

#: ``(subject, record_ref, session_id) -> verdict``: resolves a manifest's cited instruction.
InstructionCheck = Callable[[dict[str, str], str, str], dict[str, Any]]


def _retrieval(status: str, reasons: list[str], **fields: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "schema": RETRIEVAL_SCHEMA,
        "status": status,
        "reasons": reasons,
        "plan_ref": None,
        "revision_ref": None,
        "graph_digest": None,
        "graph_digest_binding": UNVERIFIED,
        "manifest_record": None,
        "admission": None,
        "lineage": [],
        "revision": None,
        "notes": [],
        "authority_effect": "none",
        "claim": RETRIEVAL_CLAIM,
    }
    document.update(fields)
    return document


def _bundle_refusal(bundle: Any, key: Any) -> dict[str, Any] | None:
    """The retrieval document for a bundle that carries no usable record set, else None."""
    if not isinstance(bundle, dict) or bundle.get("schema") != READ_SCHEMA:
        return _retrieval("RETRIEVAL_FAILED", [f"BUNDLE_MALFORMED: schema is not {READ_SCHEMA}"])
    outcome, records = bundle.get("outcome"), bundle.get("records")
    complete = bundle.get("complete")
    if outcome not in READ_OUTCOMES or not isinstance(complete, bool):
        return _retrieval(
            "RETRIEVAL_FAILED", ["BUNDLE_MALFORMED: outcome or complete is not declared"]
        )
    detail = str(bundle.get("error") or "no detail supplied")
    if outcome == "DENIED":
        return _retrieval("PERMISSION_DENIED", [f"PERMISSION_DENIED: {detail}"])
    if outcome == "UNAVAILABLE":
        return _retrieval("SERVICE_UNAVAILABLE", [f"SERVICE_UNAVAILABLE: {detail}"])
    if outcome == "ERROR":
        return _retrieval("RETRIEVAL_FAILED", [f"RETRIEVAL_ERROR: {detail}"])
    query = bundle.get("query")
    if (
        not isinstance(query, dict)
        or query.get("namespace") != key.namespace
        or query.get("repository") != key.repository
    ):
        return _retrieval(
            "RETRIEVAL_FAILED",
            [
                "QUERY_KEY_MISMATCH: the bundle was not read with the retrieval key "
                f"({key.namespace}, {key.repository})"
            ],
        )
    if not isinstance(records, list):
        return _retrieval("RETRIEVAL_FAILED", ["BUNDLE_MALFORMED: records is not a list"])
    if outcome == "EMPTY":
        if records:
            return _retrieval("RETRIEVAL_FAILED", ["BUNDLE_MALFORMED: EMPTY with records"])
        if not complete:
            return _retrieval(
                "RETRIEVAL_FAILED",
                ["EMPTY_BUT_INCOMPLETE: an incomplete listing does not prove absence"],
            )
        return _retrieval("PROVEN_ABSENT", [])
    if not records:
        return _retrieval("RETRIEVAL_FAILED", ["BUNDLE_MALFORMED: RECORDS with no record"])
    if not complete:
        return _retrieval(
            "RETRIEVAL_FAILED",
            ["RECORDS_INCOMPLETE: the head cannot be proven from a partial listing"],
        )
    for index, record in enumerate(records):
        if not isinstance(record, dict) or any(field not in record for field in RECORD_FIELDS):
            return _retrieval(
                "RETRIEVAL_FAILED",
                [f"BUNDLE_MALFORMED: records[{index}] lacks one of {', '.join(RECORD_FIELDS)}"],
            )
        if not isinstance(record["content"], str) or not isinstance(record["tags"], list):
            return _retrieval(
                "RETRIEVAL_FAILED", [f"BUNDLE_MALFORMED: records[{index}] content or tags"]
            )
    return None


def _record_repository(record: dict[str, Any]) -> Any:
    provenance = record.get("provenance")
    return provenance.get("repository") if isinstance(provenance, dict) else None


def _parse_object(content: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(content)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _admission_subject(manifest: dict[str, Any]) -> dict[str, str]:
    admission = manifest["admission"]
    return {
        "plan_ref": manifest["plan_ref"],
        "candidate_digest": admission["candidate_digest"],
        "proposed_graph_digest": admission["proposed_graph_digest"],
    }


def _select(
    bundle: dict[str, Any], key: Any, plan_ref: str | None
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], list[str], list[str]]:
    """``(manifests, parts_by_digest, rejections, notes)`` from the bundle's live records.

    A manifest is selected by its tag and its key shape, a part by its tag and its
    content-addressed key. A selected manifest that cannot be trusted is a rejection, because
    it might be the head; an unusable part is a rejection only if the head names it.
    """
    pw = _plan_write()
    manifests: list[dict[str, Any]] = []
    parts: dict[str, dict[str, Any]] = {}
    rejections: list[str] = []
    notes: list[str] = []
    for record in bundle["records"]:
        rid, tags, key_text = record["record_id"], record["tags"], str(record["idempotency_key"])
        if str(record["status"]).lower() != ACTIVE_STATUS:
            notes.append(f"record {rid}: status {record['status']!r} is not active; ignored")
            continue
        if _record_repository(record) != key.repository:
            notes.append(f"record {rid}: provenance.repository is not {key.repository}; ignored")
            continue
        digest_ok = pw.stored_digest(record["content"]) == record["original_digest"]
        if pw.TAG_PART in tags and key_text.startswith(pw.PART_KEY_PREFIX):
            # The key names the part's digest. A record whose stored content no longer
            # hashes to it is kept as unusable, so a head that names it says which part.
            named = "sha256:" + key_text.removeprefix(pw.PART_KEY_PREFIX)
            parsed = _parse_object(record["content"]) if digest_ok else None
            usable = (
                parsed is not None
                and parsed.get("schema") == pw.PART_SCHEMA
                and pw.semantic_digest(parsed) == named
            )
            if usable:
                parts[named] = {"record_id": rid, "part": parsed}
            else:
                parts.setdefault(named, {"record_id": rid, "part": None})
            continue
        if pw.TAG_MANIFEST not in tags or not key_text.startswith(pw.MANIFEST_KEY_PREFIX):
            notes.append(f"record {rid}: not a Plan manifest or part by tag and key; ignored")
            continue
        if not digest_ok:
            rejections.append(f"MANIFEST_DIGEST_MISMATCH: record {rid}")
            continue
        manifest = _parse_object(record["content"])
        if manifest is None or manifest.get("schema") != pw.MANIFEST_SCHEMA:
            rejections.append(f"MANIFEST_MALFORMED: record {rid}")
            continue
        required = ("plan_ref", "revision_ref", "graph_digest", "header", "parts", "admission")
        if any(field not in manifest for field in (*required, "predecessor_revision_ref")):
            rejections.append(f"MANIFEST_MALFORMED: record {rid}")
            continue
        if not _is_ref(manifest["plan_ref"]) or not _is_ref(manifest["revision_ref"]):
            rejections.append(f"MANIFEST_MALFORMED: record {rid}")
            continue
        if key_text != pw.manifest_key(manifest["plan_ref"], manifest["revision_ref"]):
            rejections.append(f"MANIFEST_KEY_MISMATCH: record {rid}")
            continue
        if plan_ref is not None and manifest["plan_ref"] != plan_ref:
            notes.append(f"record {rid}: manifest of plan {manifest['plan_ref']}; ignored")
            continue
        try:
            pw.require_admission(manifest["admission"], manifest["graph_digest"])
        except pw.PlanWriteError as exc:
            notes.append(
                f"record {rid}: manifest {manifest['revision_ref']} carries no complete "
                f"admission block ({exc}); it is inert"
            )
            continue
        manifests.append({"record": record, "manifest": manifest})
    return manifests, parts, rejections, notes


def _lineage(
    head: dict[str, Any], by_revision: dict[str, dict[str, Any]]
) -> tuple[list[dict[str, Any]], str | None]:
    """The head's ancestry, oldest first, or the reason it does not reach a first revision."""
    chain = [head]
    seen = {head["manifest"]["revision_ref"]}
    current = head
    while current["manifest"]["predecessor_revision_ref"] is not None:
        predecessor_ref = current["manifest"]["predecessor_revision_ref"]
        if predecessor_ref in seen:
            return chain, f"LINEAGE_CYCLE: {predecessor_ref}"
        predecessor = by_revision.get(predecessor_ref)
        if predecessor is None:
            return chain, (
                f"LINEAGE_BROKEN: {current['manifest']['revision_ref']} names predecessor "
                f"{predecessor_ref}, which no admitted manifest records"
            )
        references = current["record"].get("references") or []
        if str(predecessor["record"]["record_id"]) not in [str(item) for item in references]:
            return chain, (
                f"LINEAGE_REFERENCE_MISSING: record {current['record']['record_id']} does not "
                f"reference its predecessor's record {predecessor['record']['record_id']}"
            )
        chain.append(predecessor)
        seen.add(predecessor_ref)
        current = predecessor
    return list(reversed(chain)), None


def retrieve_verify(
    bundle: Any,
    *,
    key: Any,
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
    plan_ref: str | None = None,
    instruction_check: InstructionCheck | None = None,
) -> dict[str, Any]:
    """One ``l9.strategic-plan-retrieval/v1`` document for a Memory read *bundle*.

    *key* is the retrieval key (``ops.memory.plan_write.RetrievalKey``). Never raises on a
    malformed bundle and never returns ``VERIFIED`` on partial evidence. The lineage is
    listed oldest first; ancestor manifests are verified as records, and only the head is
    reassembled.
    """
    refusal = _bundle_refusal(bundle, key)
    if refusal is not None:
        return refusal
    pw = _plan_write()
    manifests, parts, rejections, notes = _select(bundle, key, plan_ref)
    if rejections:
        return _retrieval("REJECTED", rejections, notes=notes)
    if not manifests:
        return _retrieval(
            "REJECTED",
            ["NO_ADMITTED_MANIFEST: records exist under the key, none is an admitted manifest"],
            notes=notes,
        )
    plans = sorted({item["manifest"]["plan_ref"] for item in manifests})
    if len(plans) > 1:
        return _retrieval(
            "PLAN_HEAD_AMBIGUOUS",
            [f"PLAN_HEAD_AMBIGUOUS: manifests of {len(plans)} plans ({', '.join(plans)})"],
            notes=notes,
        )
    by_revision: dict[str, dict[str, Any]] = {}
    for item in manifests:
        revision = item["manifest"]["revision_ref"]
        if revision in by_revision:
            return _retrieval(
                "PLAN_HEAD_AMBIGUOUS",
                [f"PLAN_HEAD_AMBIGUOUS: two manifests record revision {revision}"],
                plan_ref=plans[0],
                notes=notes,
            )
        by_revision[revision] = item
    initials = sorted(
        revision
        for revision, item in by_revision.items()
        if item["manifest"]["predecessor_revision_ref"] is None
    )
    if len(initials) > 1 and rule_enabled(
        graph_schema, "revision_rules", ONE_INITIAL_REVISION_RULE
    ):
        return _retrieval(
            "REJECTED",
            [f"MULTIPLE_INITIAL_REVISIONS: {ONE_INITIAL_REVISION_RULE}: {', '.join(initials)}"],
            plan_ref=plans[0],
            notes=notes,
        )
    named = {item["manifest"]["predecessor_revision_ref"] for item in manifests}
    heads = [item for revision, item in sorted(by_revision.items()) if revision not in named]
    if len(heads) != 1:
        listed = ", ".join(item["manifest"]["revision_ref"] for item in heads) or "none (a cycle)"
        return _retrieval(
            "PLAN_HEAD_AMBIGUOUS" if heads else "REJECTED",
            [f"{'PLAN_HEAD_AMBIGUOUS' if heads else 'LINEAGE_CYCLE'}: heads: {listed}"],
            plan_ref=plans[0],
            notes=notes,
        )
    head = heads[0]
    manifest, record = head["manifest"], head["record"]
    fields: dict[str, Any] = {
        "plan_ref": manifest["plan_ref"],
        "revision_ref": manifest["revision_ref"],
        "graph_digest": manifest["graph_digest"],
        "manifest_record": {
            field: record[field] for field in ("record_id", "original_digest", "idempotency_key")
        },
        "notes": notes,
    }
    chain, broken = _lineage(head, by_revision)
    if broken is not None:
        return _retrieval("REJECTED", [broken], **fields)
    fields["lineage"] = [
        {"revision_ref": item["manifest"]["revision_ref"], "record_id": item["record"]["record_id"]}
        for item in chain
    ]
    reasons: list[str] = []
    for entry in manifest["parts"] if isinstance(manifest["parts"], list) else []:
        digest = entry.get("digest") if isinstance(entry, dict) else None
        found = parts.get(str(digest))
        if found is None:
            reasons.append(f"PART_MISSING: node_ref={entry.get('node_ref')!r} digest={digest}")
        elif found["part"] is None:
            reasons.append(
                f"PART_DIGEST_MISMATCH: node_ref={entry.get('node_ref')!r} digest={digest} "
                f"record {found['record_id']}"
            )
    if reasons:
        return _retrieval("REJECTED", reasons, **fields)
    try:
        graph = pw.reassemble(
            manifest, [item["part"] for item in parts.values() if item["part"] is not None]
        )
    except pw.PlanWriteError as exc:
        return _retrieval("REJECTED", [str(exc)], **fields)
    for field, expected in (
        ("plan_ref", manifest["plan_ref"]),
        ("revision_ref", manifest["revision_ref"]),
        ("graph_digest", manifest["graph_digest"]),
        ("predecessor_revision_ref", manifest["predecessor_revision_ref"]),
    ):
        if graph.get(field) != expected:
            reasons.append(f"MANIFEST_HEADER_MISMATCH: {field}")
    verdict = check_graph(graph, graph_schema, candidate_schema)
    reasons += [f"REVISION_REJECTED: {finding}" for finding in verdict["findings"]]
    if reasons:
        return _retrieval("REJECTED", reasons, **fields)
    admission = {"status": "RECORDED", **manifest["admission"]}
    if instruction_check is not None:
        cited = manifest["admission"]["operator_instruction"]
        resolved = instruction_check(
            _admission_subject(manifest), cited["record_ref"], cited["session_id"]
        )
        receipt = resolved.get("receipt") or {}
        if resolved.get("ok") and receipt.get("host") == cited["host"]:
            admission["status"] = VERIFIED
        else:
            admission["verification"] = str(
                resolved.get("reason") or "INSTRUCTION_NOT_RESOLVED: cited host differs"
            )
    return _retrieval(
        "VERIFIED",
        [],
        graph_digest_binding=verdict["graph_digest_binding"],
        admission=admission,
        revision=graph,
        **fields,
    )


# --- admission (ADR-0064, founder decision 2026-12-24) --------------------------------

ADMISSION_SCHEMA = "l9.strategic-plan-admission/v1"
ADMISSION_EFFECT = "memory_admission_arguments_for_this_exact_subject_only"
#: ``(workspace, session_id) -> the planner mode status report``.
ModeStatus = Callable[[Path, str | None], dict[str, Any]]
#: ``(subject, session_id) -> verdict``: the operator instruction for exactly this subject.
Instruction = Callable[[dict[str, str], str | None], dict[str, Any]]


def planner_mode_status(workspace: Path, session_id: str | None) -> dict[str, Any]:
    """The planner mode report ``planner_mode.py status`` prints for this workspace and session.

    The same evaluation: the session's own request, the contract digest and every required
    binding's verifier. It reads state and writes none.
    """
    import planner_mode  # noqa: PLC0415 - only an admission evaluates the mode
    import projection_mode  # noqa: PLC0415

    return planner_mode.MODE.evaluate(
        workspace,
        session_id=session_id,
        verdict_store=projection_mode._verdict_store(),
        parallel=True,
    )


def operator_instruction(subject: dict[str, str], session_id: str | None) -> dict[str, Any]:
    """The verdict of the operator-instruction store for *subject* in *session_id*."""
    import operator_merge_instruction as omi  # noqa: PLC0415 - sibling, loaded when used

    return omi.plan_admission_instruction(subject, session_id=session_id)


def _refused(reasons: list[str], subject: dict[str, str] | None = None) -> dict[str, Any]:
    return {
        "schema": ADMISSION_SCHEMA,
        "status": "REFUSED",
        "reasons": reasons,
        "subject": subject,
        "authority_effect": "none",
        "claim": "Nothing was admitted and no write arguments were emitted.",
    }


def _predecessor(
    candidate: dict[str, Any],
    candidate_schema: dict[str, Any],
    graph_schema: dict[str, Any],
    retrieval: Any,
) -> tuple[list[str], str | None]:
    """``(reasons, predecessor manifest record id)`` for the candidate's base.

    An initial-revision candidate's base is the absent revision, which is current only while
    the plan lineage has no admitted revision (:data:`ABSENT_CURRENT_RULE`): the retrieval
    must be ``PROVEN_ABSENT``. Any other candidate's base must be the head of a ``VERIFIED``
    retrieval.
    """
    reasons: list[str] = []
    named = candidate.get("predecessor")
    initial = initial_candidate(candidate, candidate_schema, graph_schema)
    if initial and not rule_enabled(candidate_schema, "candidate_rules", ABSENT_CURRENT_RULE):
        reasons.append(
            f"INITIALIZATION_UNDECLARED: the bound candidate schema does not declare "
            f"{ABSENT_CURRENT_RULE}; a first revision cannot be admitted yet"
        )
    if retrieval is OMITTED:
        reasons.append(
            "PREDECESSOR_NOT_CURRENT: no retrieval document was supplied "
            "(--predecessor-retrieval, the output of retrieve-verify)"
        )
        return reasons, None
    if (
        not isinstance(retrieval, dict)
        or retrieval.get("schema") != RETRIEVAL_SCHEMA
        or retrieval.get("authority_effect") != "none"
    ):
        reasons.append(f"PREDECESSOR_NOT_CURRENT: the supplied file is not a {RETRIEVAL_SCHEMA}")
        return reasons, None
    status = retrieval.get("status")
    if initial:
        if status != "PROVEN_ABSENT":
            reasons.append(
                "PREDECESSOR_NOT_CURRENT: a first revision needs proven absence of any Plan "
                f"revision; the retrieval is {status}"
            )
        return reasons, None
    base: dict[str, Any] = named if isinstance(named, dict) else {}
    if status != "VERIFIED":
        reasons.append(
            f"PREDECESSOR_NOT_CURRENT: the candidate names predecessor "
            f"{base.get('revision_ref')}, and the retrieval is {status}"
        )
        return reasons, None
    revision = retrieval.get("revision")
    current = {
        "plan_ref": retrieval.get("plan_ref"),
        "revision_ref": retrieval.get("revision_ref"),
        "graph_digest": retrieval.get("graph_digest"),
    }
    wanted = {
        "plan_ref": candidate.get("plan_ref"),
        "revision_ref": base.get("revision_ref"),
        "graph_digest": base.get("graph_digest"),
    }
    if current != wanted or not isinstance(revision, dict):
        reasons.append(
            f"PREDECESSOR_NOT_CURRENT: the current head is {current['revision_ref']} "
            f"({current['graph_digest']}), not the candidate's predecessor "
            f"{wanted['revision_ref']} ({wanted['graph_digest']})"
        )
        return reasons, None
    if revision.get("graph_digest") != current["graph_digest"]:
        reasons.append("PREDECESSOR_NOT_CURRENT: the retrieval's revision is not its head digest")
    if (
        rule_listed(graph_schema, GRAPH_DIGEST_RULE)
        and retrieval.get("graph_digest_binding") != VERIFIED
    ):
        reasons.append("PREDECESSOR_NOT_CURRENT: the retrieval does not verify the head's digest")
    record_id = (retrieval.get("manifest_record") or {}).get("record_id")
    try:
        uuid.UUID(str(record_id))
    except ValueError:
        reasons.append("PREDECESSOR_NOT_CURRENT: the retrieval names no manifest record id")
        return reasons, None
    return reasons, str(record_id)


def admit(
    candidate: Any,
    proposed_graph: Any,
    *,
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
    workspace: Path,
    session_id: str | None,
    retrieval: Any = OMITTED,
    key: Any = None,
    agent_id: str = "",
    mode_status: ModeStatus | None = None,
    instruction: Instruction | None = None,
) -> dict[str, Any]:
    """Verify the grant for one revision candidate and, only then, emit Memory arguments.

    ``ADMISSIBLE`` carries ``parts`` (``memory.write_agent`` arguments), ``phase_lock`` and
    ``write_governed`` (the manifest), all built by ``ops.memory.plan_write``. Anything short
    of every condition is ``REFUSED`` with every reason. This function writes nothing and
    calls no tool; *key* is the retrieval key (``plan_write.RetrievalKey``) or the
    ``PlanWriteError`` that says why there is none. *mode_status* and *instruction* default
    to :func:`planner_mode_status` and :func:`operator_instruction`.
    """
    pw = _plan_write()
    mode_status = mode_status or planner_mode_status
    instruction = instruction or operator_instruction
    reasons: list[str] = []
    if proposed_graph is OMITTED:
        reasons.append("PROPOSED_GRAPH_NOT_SUPPLIED: admission binds the exact proposed graph")
    first_by_shape = (
        isinstance(proposed_graph, dict) and proposed_graph.get("predecessor_revision_ref") is None
    )
    if first_by_shape and not initialization_declared(candidate_schema, graph_schema):
        reasons.append(
            "INITIALIZATION_UNDECLARED: the proposed graph names no predecessor, and the bound "
            f"projection does not declare a first revision (revision_rules.{ABSENT_REVISION_KEY}"
            f", candidate_rules.{INITIAL_CANDIDATE_RULE}, candidate_rules.{ABSENT_CURRENT_RULE})"
        )
    verdict = check_candidate(candidate, candidate_schema, graph_schema, proposed_graph)
    reasons += [f"CANDIDATE_REJECTED: {finding}" for finding in verdict["findings"]]
    structural = not verdict["findings"] and proposed_graph is not OMITTED
    subject: dict[str, str] | None = None
    if structural:
        subject = {
            "plan_ref": candidate["plan_ref"],
            "candidate_digest": candidate["candidate_digest"],
            "proposed_graph_digest": candidate["proposed_graph"]["digest"],
        }
        for schema, name, rule in (
            (graph_schema, GRAPH_SCHEMA, GRAPH_DIGEST_RULE),
            (candidate_schema, CANDIDATE_SCHEMA, CANDIDATE_DIGEST_RULE),
        ):
            if not rule_listed(schema, rule):
                reasons.append(
                    f"DIGEST_RULE_UNDECLARED: the bound {name} does not declare {rule}; that "
                    "digest's binding to content cannot be verified"
                )
        if not reasons and verdict["digest_bindings"] != VERIFIED:
            reasons.append("DIGEST_BINDING_UNVERIFIED: the declared digests were not verified")
    current = resolve_session(session_id)
    report = mode_status(workspace, current)
    if report.get("mode") != "ACTIVE":
        reasons.append(
            f"MODE_NOT_ACTIVE: planner mode is {report.get('mode')} in this workspace and "
            f"session ({report.get('reason') or 'see planner_mode.py status'})"
        )
    record_id: str | None = None
    if structural:
        found, record_id = _predecessor(candidate, candidate_schema, graph_schema, retrieval)
        reasons += found
    receipt: dict[str, Any] = {}
    if subject is None:
        reasons.append("NO_OPERATOR_INSTRUCTION: the candidate does not yield a subject")
    else:
        granted = instruction(subject, current)
        if granted.get("ok"):
            receipt = granted.get("receipt") or {}
        else:
            reasons.append(str(granted.get("reason") or "NO_OPERATOR_INSTRUCTION"))
    if isinstance(key, Exception):
        reasons.append(str(key))
    elif key is None:
        reasons.append("RETRIEVAL_KEY_UNDECLARED: no retrieval key was supplied")
    if not agent_id:
        reasons.append("AGENT_IDENTITY_UNRESOLVED: no memory identity for this process")
    if reasons or subject is None:
        return _refused(reasons, subject)
    recorded_at = _dt.datetime.fromtimestamp(float(receipt["recorded_at"]), _dt.UTC)
    admission = {
        "candidate_ref": candidate["candidate_ref"],
        "candidate_digest": subject["candidate_digest"],
        "proposed_graph_digest": subject["proposed_graph_digest"],
        "operator_instruction": {
            "host": str(receipt["host"]),
            "session_id": str(receipt["session_id"]),
            "record_ref": str(receipt["id"]),
            "recorded_at": recorded_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }
    try:
        parts = pw.part_arguments(proposed_graph, key=key, agent_id=agent_id)
        manifest = pw.manifest_arguments(
            proposed_graph, admission, key=key, agent_id=agent_id, predecessor_record_id=record_id
        )
    except pw.PlanWriteError as exc:
        return _refused([f"PLAN_WRITE_REFUSED: {exc}"], subject)
    return {
        "schema": ADMISSION_SCHEMA,
        "status": "ADMISSIBLE",
        "reasons": [],
        "subject": subject,
        "admission": admission,
        "parts": parts,
        "phase_lock": manifest["phase_lock"],
        "write_governed": manifest["write_governed"],
        "authority_effect": ADMISSION_EFFECT,
        "claim": (
            "The operator's typed instruction admits exactly this subject. These are arguments "
            "only: write the parts with memory.write_agent, then take memory.phase_lock and "
            "call memory.write_governed. Nothing was written here, and MemoryService still "
            "decides admission."
        ),
    }


def resolve_session(explicit: str | None) -> str | None:
    """The host session this command runs in, as planner mode resolves it."""
    import projection_mode  # noqa: PLC0415 - sibling, loaded when used

    return projection_mode.resolve_session_id(explicit)


def _read_json(path: Path, label: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except (OSError, ValueError) as exc:
        return None, [f"{label}: unreadable ({exc.__class__.__name__})"]


def _retrieval_key(path: Path | None) -> Any:
    """The mode contract's retrieval key, or the error that says why there is none."""
    pw = _plan_write()
    try:
        return pw.load_retrieval_key(path) if path is not None else pw.load_retrieval_key()
    except pw.PlanWriteError as exc:
        return exc


def _account_instruction_check(
    subject: dict[str, str], record_ref: str, session_id: str
) -> dict[str, Any]:
    import operator_merge_instruction as omi  # noqa: PLC0415 - sibling, loaded when used

    return omi.plan_admission_instruction(subject, session_id=session_id, record_ref=record_ref)


def _retrieve_main(args: argparse.Namespace, schema: Any, candidate: Any) -> int:
    key = _retrieval_key(args.mode_contract)
    bundle, errors = _read_json(args.bundle, "bundle")
    if isinstance(key, Exception):
        document = _retrieval("RETRIEVAL_FAILED", [str(key)])
    elif errors:
        document = _retrieval("RETRIEVAL_FAILED", [f"BUNDLE_MALFORMED: {errors[0]}"])
    else:
        document = retrieve_verify(
            bundle,
            key=key,
            graph_schema=schema,
            candidate_schema=candidate,
            plan_ref=args.plan_ref,
            instruction_check=_account_instruction_check if args.verify_admission else None,
        )
    print(json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False))
    return RETRIEVAL_EXIT[document["status"]]


def _admit_main(args: argparse.Namespace, schema: Any, candidate: Any) -> int:
    doc, errors = _read_json(args.file, "candidate")
    graph: Any = OMITTED
    if args.proposed_graph is not None and not errors:
        graph, errors = _read_json(args.proposed_graph, "proposed_graph")
    retrieval: Any = OMITTED
    if args.predecessor_retrieval is not None and not errors:
        retrieval, errors = _read_json(args.predecessor_retrieval, "predecessor_retrieval")
    if errors:
        result = _refused([f"INPUT_UNREADABLE: {error}" for error in errors])
    else:
        result = admit(
            doc,
            graph,
            graph_schema=schema,
            candidate_schema=candidate,
            workspace=args.workspace.resolve(),
            session_id=args.session_id,
            retrieval=retrieval,
            key=_retrieval_key(None),
            agent_id=_plan_write().resolve_agent_id(),
        )
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if result["status"] == "ADMISSIBLE" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_plan.py")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="validate one Strategic Plan revision")
    check.add_argument("--file", type=Path, required=True)
    cand = sub.add_parser("candidate", help="validate one Plan revision candidate")
    cand.add_argument("--file", type=Path, required=True)
    cand.add_argument("--proposed-graph", type=Path, default=None)
    retrieve = sub.add_parser(
        "retrieve-verify", help="verify a Memory read bundle and return the current revision"
    )
    retrieve.add_argument("--bundle", type=Path, required=True)
    retrieve.add_argument("--mode-contract", type=Path, default=None)
    retrieve.add_argument("--plan-ref", default=None)
    retrieve.add_argument(
        "--verify-admission",
        action="store_true",
        help="resolve the head's cited operator instruction in this account's store",
    )
    admit_parser = sub.add_parser(
        "admit", help="verify the operator's grant and print the Memory admission arguments"
    )
    admit_parser.add_argument("--file", type=Path, required=True)
    admit_parser.add_argument("--proposed-graph", type=Path, default=None)
    admit_parser.add_argument("--predecessor-retrieval", type=Path, default=None)
    admit_parser.add_argument("--workspace", type=Path, default=Path.cwd())
    admit_parser.add_argument("--session-id", default=None)
    args = parser.parse_args(argv)
    try:
        schema, candidate = load_schema(GRAPH_SCHEMA), load_schema(CANDIDATE_SCHEMA)
    except ProjectionUnreadable as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
    if args.command == "retrieve-verify":
        return _retrieve_main(args, schema, candidate)
    if args.command == "admit":
        return _admit_main(args, schema, candidate)
    if args.command == "check":
        doc, errors = _read_json(args.file, "revision")
        verdict = _verdict(errors) if errors else check_graph(doc, schema, candidate)
    else:
        doc, errors = _read_json(args.file, "candidate")
        graph = OMITTED
        if args.proposed_graph is not None and not errors:
            graph, errors = _read_json(args.proposed_graph, "proposed_graph")
        verdict = (
            _candidate_verdict(errors) if errors else check_candidate(doc, candidate, schema, graph)
        )
    print(json.dumps(verdict, indent=2, sort_keys=True))
    return 0 if verdict["status"] == "STRUCTURE_VALID" else 1


if __name__ == "__main__":
    sys.exit(main())
