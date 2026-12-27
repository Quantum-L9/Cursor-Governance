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
F-2, admitted in Quantum-L9/.github v3.64.0). While the bundle lacks it the binding stays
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
``l9.strategic-plan-retrieval/v1`` document. Records are selected by tag and by content,
never by idempotency key; every record's ``original_digest`` is recomputed (Memory takes it
over the stored content: l9-graphiti-memory ``admission/normalization.py:252``,
``services/memory_service.py:664``). Memory write permission is never Strategic Authority,
so what a manifest claims is decided when it is read:

* An admission resolves by the operator's event the manifest cites, read from this host
  session's own transcript: the recorded ``get_event`` call names the session and the event,
  and the host's recorded answer is the event (:func:`session_events`, the mechanism that
  binds a CTO commission). A manifest that cites no event resolves only by a live local
  receipt. No envelope file is accepted.
* A typed admit line is not a permanent grant. A revocation record in the same bundle whose
  cited event is the operator's revoke line for that candidate digest withdraws it
  (``ADMISSION_REVOKED``). A revocation whose event was not read leaves the admission
  unverified until it is; one whose event is not that line withdraws nothing.
* The projected rules ``admit`` evaluates are evaluated again: digest coverage (F-2), the
  resolution of ``strategic_authority_ref``, initialization for a first revision (F-1), and
  the declared revocation tag (:func:`admission_rule_reasons`).
* ``VERIFIED`` (exit 0) only when the head passes all of that, its graph digest binds the
  reassembled content, and no manifest that may be newer was left unchecked.
* ``HEAD_UNCERTAIN`` (exit 6): a verified head, and a claim outside its ancestry whose event
  was not read. The verified revision is carried and may be stale.
* ``ADMISSION_UNVERIFIED`` (exit 5): manifests exist and none verifies. The claimed revision
  and the session and event to fetch are carried.
* A withdrawn head falls back to the verified revision beneath it and says so: the status
  is ``VERIFIED`` for that revision, with ``withdrawn`` and a ``HEAD_ADMISSION_WITHDRAWN``
  warning. ``ADMISSION_REVOKED`` (exit 7) means nothing verified stands: a revocation whose
  operator event was read and matches withdrew the admission, and the withdrawn revision
  is carried. An unread or unverifiable revocation never gives either.
* The head is the verified, non-withdrawn manifest with no verified, non-withdrawn
  descendant, where descent runs through every admitted manifest, withdrawn or not.
  Revoking an ancestor does not withdraw its descendants: each admission is withdrawn only
  by its own revoke line (``REVOKED_ANCESTOR`` names such an ancestor).
* Copies of a manifest are harmless: records that stand for the same revision are one item
  with the union of their references, whatever their record ids or timestamps, and a
  reference to a junk record neither satisfies nor breaks the lineage. Ancestry and descent
  are judged by record and content, never by ``revision_ref`` alone.
* A manifest that contradicts itself (malformed, header against fields, content that does
  not have the admitted graph digest) is junk: named under ``warnings`` and ignored. A
  manifest with a resolved admission and a missing part may be the real head, damaged, and
  is ``REJECTED`` unless it is an ancestor or a twin of a good one.
* ``PROVEN_ABSENT`` (exit 4) only for an EMPTY and complete listing read with exactly the
  retrieval key (namespace, repository, the manifest tag). It carries the ``query`` proven
  empty and ``absence_scope``: ``plan_lineage`` with ``--plan-ref``, else ``retrieval_key``.

Admission (ADR-0064, founder decision 2026-12-24). ``strategic_authority_ref`` does not itself
prove authorization and admission is external to the candidate artifact. The grant is the
operator's own typed instruction for the exact subject (plan ref, candidate digest,
proposed-graph digest) in the session that acts. ``admit`` prints the Memory arguments
(``parts``, ``phase_lock``, ``write_governed``) only when all of these hold:

* the session is the host session (``--session-id`` may only repeat it);
* the candidate and proposed graph pass ``candidate``, and their digests are ``VERIFIED``
  under declared rules;
* ``strategic_authority_ref`` resolves under the bound rule: the bound authority model
  declares ``l9.authority/strategic``, and the candidate and the proposed graph both name
  exactly that (else ``STRATEGIC_AUTHORITY_REF_UNRESOLVED``);
* planner mode is ACTIVE in this workspace and session;
* the predecessor is the ``VERIFIED`` head of the raw Memory bundle judged in this run, or
  the candidate is an initial-revision candidate (F-1) and absence is proven;
* no revocation in that bundle names the candidate;
* a live operator instruction names exactly this subject and is, alone, one human turn of
  the host's own transcript for this session;
* on a hosted session, the host transcript records a ``get_event`` call for this session's
  own operator event, and that event is the line. The manifest then cites it.

Otherwise it is ``REFUSED`` with every reason. ``admit`` never writes Memory and never calls a
tool. Every check ``admit`` makes is local, and local evidence is a tripwire, not proof: an
agent with a shell can fabricate local files. The check that does not depend on the acting
process is another reader's own fetch of the operator's event the manifest cites.

Usage: strategic_plan.py check --file REVISION.json
       strategic_plan.py candidate --file CANDIDATE.json [--proposed-graph REVISION.json]
       strategic_plan.py retrieve-verify --bundle FILE [--mode-contract MODE.yaml]
                                         [--plan-ref REF]
       strategic_plan.py admit --file CANDIDATE.json --proposed-graph REVISION.json
                               --predecessor-bundle FILE --workspace DIR [--session-id ID]
                               [--key-salt SALT]
Before ``retrieve-verify`` or ``admit``, call ``get_event`` in this session for every event
the bundle's manifests and revocations cite (and, for ``admit``, for the typed line).
Exit codes: check / candidate: 0 STRUCTURE_VALID, 1 REJECTED. retrieve-verify: 0 VERIFIED,
4 PROVEN_ABSENT, 5 ADMISSION_UNVERIFIED, 6 HEAD_UNCERTAIN, 7 ADMISSION_REVOKED, 1 REJECTED or
PLAN_HEAD_AMBIGUOUS, 3 RETRIEVAL_FAILED, PERMISSION_DENIED or SERVICE_UNAVAILABLE. admit:
0 ADMISSIBLE, 1 REFUSED.
Every command: 2 when the projection itself is unreadable.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
PROJECTIONS = REPO / "generated/governance/strategic_planning_context/projections"
GRAPH_SCHEMA = "strategic_plan_graph_schema"
CANDIDATE_SCHEMA = "strategic_plan_revision_candidate_schema"
EPISODE_SCHEMA = "strategic_planning_episode_schema"
AUTHORITY_MODEL = "authority_model"
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
VERIFIED = "VERIFIED"
UNVERIFIED = "UNVERIFIED"
MISMATCH = "MISMATCH"

# --- Foundation rule ids (obligations F-1 and F-2) ------------------------------------
#
# Admitted in Quantum-L9/.github v3.64.0. A committed bundle that predates it lacks them, and
# every path that depends on one then stays fail-closed: the code looks each id up in the
# projected schema at run time and never assumes it.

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
EVENT_SCHEMA = "l9.operator-instruction-event/v1"
READ_OUTCOMES = ("RECORDS", "EMPTY", "ERROR", "DENIED", "UNAVAILABLE")
#: The lifecycle state of a record Memory serves as current truth (MemoryState.ACTIVE).
ACTIVE_STATUS = "active"
RECORD_FIELDS = ("record_id", "content", "original_digest", "idempotency_key", "tags")
#: A record's lifecycle state under the name Memory's listing uses, then the earlier one.
STATUS_FIELDS = ("state", "status")
ADMISSION_UNVERIFIED = "ADMISSION_UNVERIFIED"
#: A verified head exists, and a manifest that may be a newer admitted revision was not
#: checked. The verified revision is carried; it may be stale, so this is never exit 0.
HEAD_UNCERTAIN = "HEAD_UNCERTAIN"
#: A revocation record whose cited event was not read in this run.
REVOCATION_UNCHECKED = "UNCHECKED"
#: Where an event envelope's session and event came from: the recorded tool call.
EVENT_SOURCE_TRANSCRIPT = "host_transcript"
#: A revocation whose operator event was read and matches withdrew an admission, and no
#: verified revision stands beneath it. The withdrawn revision is carried. With a verified
#: revision beneath, the status is ``VERIFIED`` for that revision, and ``withdrawn`` and the
#: ``HEAD_ADMISSION_WITHDRAWN`` warning say what was withdrawn. An unread or unverifiable
#: revocation is never this status.
ADMISSION_REVOKED = "ADMISSION_REVOKED"
RETRIEVAL_EXIT = {
    "VERIFIED": 0,
    "PROVEN_ABSENT": 4,
    ADMISSION_UNVERIFIED: 5,
    HEAD_UNCERTAIN: 6,
    ADMISSION_REVOKED: 7,
    "REJECTED": 1,
    "PLAN_HEAD_AMBIGUOUS": 1,
    "RETRIEVAL_FAILED": 3,
    "PERMISSION_DENIED": 3,
    "SERVICE_UNAVAILABLE": 3,
}
NO_UNCHECKED_CLAIMS = "NO_UNCHECKED_CLAIMS"
UNCHECKED_CLAIMS = "UNCHECKED_CLAIMS"
#: What a ``PROVEN_ABSENT`` document says is absent. With a plan named: no record of that
#: plan's lineage under the key (the listing was empty, so no other plan was seen either,
#: and the document makes no claim about one). Without: no Plan record at all under the key.
ABSENCE_PLAN_LINEAGE = "plan_lineage"
ABSENCE_RETRIEVAL_KEY = "retrieval_key"
RETRIEVAL_CLAIM = (
    "What the supplied Memory records and the operator evidence read in this run prove. "
    "VERIFIED means: the head manifest cites an operator instruction that resolved here (the "
    "operator's event in the cited session, or a live local receipt for a manifest that "
    "cites no event), no verified revocation withdraws it, the bound projection's rules let "
    "a reader call it admitted, the graph's digest binds the reassembled content, and no "
    "manifest that may be newer was left unchecked. Memory write permission is never "
    "Strategic Authority: a manifest whose citation did not resolve is listed under "
    "unverified_claims and is never the head. HEAD_UNCERTAIN carries a verified revision "
    "that may be stale. The bundle and its complete flag are what the assembling session "
    "says it read; a record it left out cannot be seen here. A retrieved revision is "
    "read-only context and confers no authority."
)

#: ``(subject, session_id) -> verdict``: a live local instruction record for that subject.
LocalInstruction = Callable[[dict[str, str], str], dict[str, Any]]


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
        "unverified_claims": [],
        "revocations": [],
        "withdrawn": [],
        "head_currency": None,
        "absence_scope": None,
        "query": None,
        "warnings": [],
        "notes": [],
        "authority_effect": "none",
        "claim": RETRIEVAL_CLAIM,
    }
    document.update(fields)
    return document


def _query_refusal(query: Any, key: Any, *, empty: bool) -> str | None:
    """Why the bundle's query is not a read with the retrieval key, else None.

    An EMPTY listing proves absence only for the exact key: the namespace, the repository
    and the manifest tag, nothing else. A listing with records may also have read the parts,
    and must have read the admission revocations once the key declares their tag.
    """
    pw = _plan_write()
    if not isinstance(query, dict) or set(query) != {"namespace", "repository", "tags"}:
        return "the query does not name exactly a namespace, a repository and tags"
    if query["namespace"] != key.namespace or query["repository"] != key.repository:
        return f"the query was not read with ({key.namespace}, {key.repository})"
    tags = query["tags"]
    if not isinstance(tags, list) or pw.TAG_MANIFEST not in tags:
        return f"the query did not read the manifest tag {pw.TAG_MANIFEST}"
    allowed = [pw.TAG_MANIFEST] if empty else [pw.TAG_MANIFEST, pw.TAG_PART, pw.TAG_REVOCATION]
    if (empty and tags != allowed) or any(tag not in allowed for tag in tags):
        return f"the query read tags {tags}; only {allowed} proves anything here"
    declared = getattr(key, "revocation_declared", False)
    if not empty and declared and pw.TAG_REVOCATION not in tags:
        return (
            f"the query did not read the revocation tag {pw.TAG_REVOCATION}, so a withdrawal "
            "would not have been seen"
        )
    return None


def _bundle_refusal(bundle: Any, key: Any, plan_ref: str | None) -> dict[str, Any] | None:
    """The retrieval document for a bundle that carries no usable record set, else None.

    ``PROVEN_ABSENT`` is returned only for an EMPTY and complete listing read with exactly
    the retrieval key. It carries the ``query`` that was proven empty and its
    ``absence_scope``. A listing that holds records is never absence, whatever they are.
    """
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
    mismatch = _query_refusal(bundle.get("query"), key, empty=outcome == "EMPTY")
    if mismatch:
        return _retrieval("RETRIEVAL_FAILED", [f"QUERY_KEY_MISMATCH: {mismatch}"])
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
        return _retrieval(
            "PROVEN_ABSENT",
            [],
            plan_ref=plan_ref,
            absence_scope=ABSENCE_PLAN_LINEAGE if plan_ref else ABSENCE_RETRIEVAL_KEY,
            query=bundle["query"],
        )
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
        if record_status(record) is None:
            return _retrieval(
                "RETRIEVAL_FAILED",
                [
                    f"BUNDLE_MALFORMED: records[{index}] does not state exactly one lifecycle "
                    f"value under {' or '.join(STATUS_FIELDS)}"
                ],
            )
        if not isinstance(record["content"], str) or not isinstance(record["tags"], list):
            return _retrieval(
                "RETRIEVAL_FAILED", [f"BUNDLE_MALFORMED: records[{index}] content or tags"]
            )
    return None


def record_status(record: dict[str, Any]) -> str | None:
    """The record's one lifecycle state, or None when it states none or two that differ."""
    stated = {str(record[field]).lower() for field in STATUS_FIELDS if field in record}
    return stated.pop() if len(stated) == 1 else None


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


def _subject_key(manifest: dict[str, Any]) -> str:
    return json.dumps(_admission_subject(manifest), sort_keys=True)


def _event_flag(event: Any, names: tuple[str, ...]) -> bool:
    """Whether a get_event result marks its event with any of *names*, at any depth."""
    if isinstance(event, str):
        try:
            event = json.loads(event)
        except ValueError:
            return False
    if isinstance(event, dict):
        return any(
            (key in names and bool(value)) or _event_flag(value, names)
            for key, value in event.items()
        )
    if isinstance(event, list):
        return any(_event_flag(item, names) for item in event)
    return False


def _one_text(event: Any) -> bool:
    """Whether the event's message is one string or exactly one text block.

    ``session_role``'s evidence check joins every text block. A line followed by a second
    block is more than the line, so it is not the instruction.
    """
    import session_role  # noqa: PLC0415 - sibling, loaded when used

    response = session_role._as_json(event)
    ccr = response.get("ccr") if isinstance(response, dict) else None
    ccr = ccr if isinstance(ccr, dict) else response
    data: Any = ccr.get("data") if isinstance(ccr, dict) else None
    try:
        content = data[0]["user"]["internal_anthropic_catchall"]["message"]["content"]
    except (TypeError, KeyError, IndexError):
        return False
    return isinstance(content, str) or (isinstance(content, list) and len(content) == 1)


def read_instruction_event(envelope: Any) -> dict[str, Any]:
    """What one operator-instruction event envelope proves.

    The envelope is ``{schema, session_id, event_uuid, event}``: the session and event a
    session asked its host for (``get_event``), and the result it got. ``event`` may be null
    with a ``fetch_error`` when the host returned none; that is a checked, failed citation.
    The result is ``{"ok", "typed", "reason", "session_id", "event_ref", "subject",
    "revokes"}`` and, when typed, the exact ``line`` and its ``instruction_digest``.

    ``typed`` only when the event is one operator-typed message (``session_role``'s evidence
    check: a user event with that uuid, typed, no machine origin, not a tool result, carrying
    the operator client evidence), not marked synthetic, of one text block. ``ok`` when that
    text is exactly the admission line; ``subject`` is what it admits. ``revokes`` is the
    candidate digest when the text is exactly the revoke line.

    The session and event of an envelope are taken from the recorded ``get_event`` call in
    the host transcript (:func:`session_events`); the observed response carries neither. A
    reader trusts its own fetch, never an envelope someone else wrote.
    """
    result: dict[str, Any] = {
        "ok": False,
        "typed": False,
        "reason": "",
        "session_id": None,
        "event_ref": None,
        "subject": None,
        "revokes": None,
    }
    if not isinstance(envelope, dict) or envelope.get("schema") != EVENT_SCHEMA:
        return {**result, "reason": f"EVENT_MALFORMED: not a {EVENT_SCHEMA} envelope"}
    session, event_uuid = envelope.get("session_id"), envelope.get("event_uuid")
    if not (_is_ref(session) and _is_ref(event_uuid)):
        return {**result, "reason": "EVENT_MALFORMED: session_id and event_uuid are required"}
    result.update(session_id=session, event_ref=event_uuid)
    event = envelope.get("event")
    if event is None:
        detail = str(envelope.get("fetch_error") or "the host returned no event")
        return {**result, "reason": f"EVENT_NOT_FETCHED: {detail}"}
    import operator_merge_instruction as omi  # noqa: PLC0415 - sibling, loaded when used
    import session_role  # noqa: PLC0415

    try:
        text, refusal = session_role._operator_typed_text(event, str(event_uuid))
        synthetic = _event_flag(event, ("isSynthetic", "is_synthetic"))
        one_text = _one_text(event)
    except (AttributeError, TypeError, ValueError) as exc:
        return {**result, "reason": f"EVENT_MALFORMED: {exc.__class__.__name__}"}
    if refusal:
        return {**result, "reason": f"EVENT_NOT_OPERATOR_TYPED: {refusal}"}
    if synthetic:
        return {**result, "reason": "EVENT_NOT_OPERATOR_TYPED: the event is marked synthetic"}
    if not one_text or text is None:
        return {
            **result,
            "reason": "EVENT_NOT_AN_ADMISSION: the event is not one block of typed text",
        }
    line = text.strip()
    typed = {
        **result,
        "typed": True,
        "line": line,
        "instruction_digest": omi.instruction_digest(line),
    }
    subject = omi.plan_admission_subject(text)
    if subject is not None:
        return {**typed, "ok": True, "subject": subject}
    return {
        **typed,
        "revokes": omi.plan_revocation_subject(text),
        "reason": "EVENT_NOT_AN_ADMISSION: the event is not exactly the admission line",
    }


def _failed_event_calls(transcript: Path, tool_name: str) -> list[Any]:
    """The input of every *tool_name* call the host transcript records as answered with an
    error. ``session_role._transcript_tool_calls`` returns only the answered ones; a fetch the
    host refused is still a citation that was looked up, and it failed."""
    uses: dict[str, Any] = {}
    failed: list[str] = []
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        message = record.get("message") if isinstance(record, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if record.get("type") == "assistant" and block.get("type") == "tool_use":
                if block.get("name") == tool_name and isinstance(block.get("id"), str):
                    uses[block["id"]] = block.get("input")
            elif (
                record.get("type") == "user"
                and block.get("type") == "tool_result"
                and block.get("is_error")
                and isinstance(block.get("tool_use_id"), str)
            ):
                failed.append(block["tool_use_id"])
    return [uses[use] for use in failed if use in uses]


def session_events(transcript: Path) -> list[dict[str, Any]]:
    """One event envelope per ``get_event`` call the host transcript at *transcript* records.

    The same mechanism that binds a CTO commission (``session_role.commission_reasons``):
    the session and the event are the INPUT of the recorded tool call, and the event is the
    host's recorded answer. Nothing is taken from a file the acting agent wrote for the
    purpose. It is tripwire strength, not proof: the transcript is a local file.
    """
    import session_role  # noqa: PLC0415 - sibling, loaded when used

    tool = session_role.ASSIGNMENT_TOOL
    envelopes: list[dict[str, Any]] = []
    for tool_input, content in session_role._transcript_tool_calls(transcript, tool):
        if isinstance(tool_input, dict):
            envelopes.append(
                {
                    "schema": EVENT_SCHEMA,
                    "session_id": tool_input.get("session_id"),
                    "event_uuid": tool_input.get("event_uuid"),
                    "event": content,
                    "source": EVENT_SOURCE_TRANSCRIPT,
                }
            )
    for tool_input in _failed_event_calls(transcript, tool):
        if isinstance(tool_input, dict):
            envelopes.append(
                {
                    "schema": EVENT_SCHEMA,
                    "session_id": tool_input.get("session_id"),
                    "event_uuid": tool_input.get("event_uuid"),
                    "event": None,
                    "fetch_error": "the host answered the get_event call with an error",
                    "source": EVENT_SOURCE_TRANSCRIPT,
                }
            )
    return envelopes


def _home() -> Path | None:
    """The home whose ``.claude/projects`` holds the host transcript: the account's own.

    From the password database, like every merge-authority store (``account_home``): ``$HOME``
    belongs to whoever started this process, and must not choose which transcript is read.
    """
    import account_home  # noqa: PLC0415 - sibling, loaded when used

    return account_home.account_home()


def host_events(host: Host) -> tuple[list[dict[str, Any]], str]:
    """``(envelopes, note)``: the ``get_event`` calls this host session's transcript records.

    The transcript is found by the host's convention for the host session
    (``session_role.host_transcript``). No transcript (a host that keeps none, a subagent
    whose calls are recorded elsewhere, two files for one session) means no operator event
    can be read, and every admission that cites one stays unverified.
    """
    import session_role  # noqa: PLC0415 - sibling, loaded when used

    transcript = session_role.host_transcript(host.session, _home()) if host.session else None
    if transcript is None:
        return [], (
            "operator events: none read; the host holds no single transcript for this "
            "session, so an admission that cites an event cannot be verified here"
        )
    envelopes = session_events(transcript)
    return envelopes, (
        f"operator events: {len(envelopes)} get_event call(s) read from the host transcript "
        "of this session (tripwire strength)"
    )


MANIFEST_FIELDS = (
    "plan_ref",
    "revision_ref",
    "predecessor_revision_ref",
    "graph_digest",
    "header",
    "parts",
    "admission",
)


@dataclass
class _Selected:
    """The live Plan records of one bundle, by kind."""

    manifests: list[dict[str, Any]]
    parts: dict[str, dict[str, Any]]
    key_claims: dict[str, str]
    revocations: list[dict[str, Any]]
    warnings: list[str]
    notes: list[str]


def _select(bundle: dict[str, Any], key: Any, plan_ref: str | None) -> _Selected:
    """The manifests, parts and admission revocations among the live records.

    Records are selected by their tag and by what their content IS, never by their
    idempotency key: a part is whatever tagged record parses as a part, under the digest
    recomputed from its content, and a manifest is whatever tagged record parses as one. A
    tagged record that is neither (junk, or a key someone squatted) is a warning and fails
    nothing by itself. ``key_claims`` maps a part digest that some unusable record's key
    names to that record, only to say which record a missing part was supposed to be.
    """
    pw = _plan_write()
    found = _Selected([], {}, {}, [], [], [])
    kinds = (pw.TAG_PART, pw.TAG_MANIFEST, pw.TAG_REVOCATION)
    for record in bundle["records"]:
        rid, tags, key_text = record["record_id"], record["tags"], str(record["idempotency_key"])
        status = record_status(record)
        active = status == ACTIVE_STATUS
        if not active and pw.TAG_REVOCATION in tags:
            # A withdrawal the operator typed stays a withdrawal when its record is archived
            # or superseded: retiring the record must not re-admit the candidate.
            found.notes.append(
                f"record {rid}: status {status!r} is not active; a revocation is "
                "judged whatever its status"
            )
        elif not active:
            found.notes.append(f"record {rid}: status {status!r} is not active; ignored")
            continue
        if _record_repository(record) != key.repository:
            found.notes.append(
                f"record {rid}: provenance.repository is not {key.repository}; ignored"
            )
            continue
        if not any(kind in tags for kind in kinds):
            found.notes.append(
                f"record {rid}: carries no Plan manifest, part or revocation tag; ignored"
            )
            continue
        digest_ok = pw.stored_digest(record["content"]) == record["original_digest"]
        parsed = _parse_object(record["content"]) if digest_ok else None
        if pw.TAG_PART in tags:
            if parsed is not None and parsed.get("schema") == pw.PART_SCHEMA:
                found.parts.setdefault(
                    pw.semantic_digest(parsed), {"record_id": rid, "part": parsed}
                )
                continue
            if key_text.startswith(pw.PART_KEY_PREFIX):
                named = key_text.removeprefix(pw.PART_KEY_PREFIX).split(":", 1)[0]
                found.key_claims.setdefault("sha256:" + named, str(rid))
            found.warnings.append(
                f"SQUATTED_OR_JUNK_RECORD: record {rid} is tagged a part and is not one"
            )
            continue
        if pw.TAG_REVOCATION in tags:
            try:
                revocation = pw.require_revocation(parsed)
            except pw.PlanWriteError:
                found.warnings.append(
                    f"SQUATTED_OR_JUNK_RECORD: record {rid} is tagged a revocation and is not one"
                )
                continue
            found.revocations.append({"record": record, "revocation": revocation})
            continue
        if (
            parsed is None
            or parsed.get("schema") != pw.MANIFEST_SCHEMA
            or any(field not in parsed for field in MANIFEST_FIELDS)
            or not _is_ref(parsed["plan_ref"])
            or not _is_ref(parsed["revision_ref"])
        ):
            found.warnings.append(
                f"SQUATTED_OR_JUNK_RECORD: record {rid} is tagged a manifest and is not one"
            )
            continue
        if plan_ref is not None and parsed["plan_ref"] != plan_ref:
            found.notes.append(f"record {rid}: manifest of plan {parsed['plan_ref']}; ignored")
            continue
        try:
            pw.require_admission(parsed["admission"], parsed["graph_digest"])
        except pw.PlanWriteError as exc:
            found.notes.append(
                f"record {rid}: manifest {parsed['revision_ref']} carries no complete "
                f"admission block ({exc}); it is inert"
            )
            continue
        found.manifests.append({"record": record, "manifest": parsed})
    found.manifests.sort(key=lambda item: str(item["record"]["record_id"]))
    return found


def _merge_copies(manifests: list[dict[str, Any]], warnings: list[str]) -> list[dict[str, Any]]:
    """One item per stored revision, whatever copies exist, their order or their timestamps.

    *manifests* are classified and hold no junk. Anyone can store a copy of a manifest and
    give the copy any ``references``. So records with the same content are one item, and so
    are verified manifests of the same revision with the same graph digest. The item
    carries ``twin_ids`` (every record that stands for it: a reference to any of them is a
    reference to it) and ``references`` (the union of what those records reference). The
    lineage is resolved against that union, so a copy that references nothing, or a junk
    record, can neither satisfy nor break it. The record reported is one that itself
    references a record of its predecessor whose own admission verified, when there is one.
    Each other record is named ``DUPLICATE_MANIFEST``.
    """
    verified_ids: dict[str, set[str]] = {}
    for item in manifests:
        if item["state"] == "GOOD" or (item["state"] == "REVOKED" and item["withdrawn"]):
            revision = str(item["manifest"]["revision_ref"])
            verified_ids.setdefault(revision, set()).add(str(item["record"]["record_id"]))
    for item in manifests:
        predecessor = item["manifest"]["predecessor_revision_ref"]
        item["references"] = {str(ref) for ref in item["record"].get("references") or []}
        item["twin_ids"] = {str(item["record"]["record_id"])}
        item["refs_predecessor"] = predecessor is None or bool(
            item["references"] & verified_ids.get(str(predecessor), set())
        )
    merged = _one_per(manifests, lambda item: str(item["record"]["original_digest"]), warnings)
    good = [item for item in merged if item["state"] == "GOOD"]
    rest = [item for item in merged if item["state"] != "GOOD"]
    good = _one_per(
        good,
        lambda item: f"{item['manifest']['revision_ref']} {item['manifest']['graph_digest']}",
        warnings,
    )
    return sorted([*rest, *good], key=lambda item: str(item["record"]["record_id"]))


def _one_per(
    items: list[dict[str, Any]], key: Callable[[dict[str, Any]], str], warnings: list[str]
) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        groups.setdefault(key(item), []).append(item)
    kept: list[dict[str, Any]] = []
    for group in groups.values():
        best = min(group, key=_preference)
        for item in group:
            if item is best:
                continue
            best["twin_ids"] |= item["twin_ids"]
            best["references"] |= item["references"]
            warnings.append(
                f"DUPLICATE_MANIFEST: record {item['record']['record_id']} repeats revision "
                f"{best['manifest']['revision_ref']}; record {best['record']['record_id']} "
                "is used"
            )
        kept.append(best)
    return kept


def _preference(item: dict[str, Any]) -> tuple[bool, str]:
    """Sort key among records that stand for the same revision: one that itself references
    an admitted record of its predecessor first. The record id only makes the choice
    deterministic."""
    return (not item["refs_predecessor"], str(item["record"]["record_id"]))


def _is_child(
    child: dict[str, Any], parent: dict[str, Any], manifests: list[dict[str, Any]]
) -> bool:
    """Whether *child* was stored on top of *parent*: it names the parent's revision as its
    predecessor and references a record of it. A child whose references resolve to no
    manifest of that revision at all is matched by name alone, so a missing reference is
    reported by the lineage walk and not hidden here."""
    predecessor = child["manifest"]["predecessor_revision_ref"]
    if child is parent or predecessor != parent["manifest"]["revision_ref"]:
        return False
    if child["references"] & parent["twin_ids"]:
        return True
    return not any(
        child["references"] & other["twin_ids"]
        for other in manifests
        if other["manifest"]["revision_ref"] == predecessor
    )


def _descendants(
    root: dict[str, Any], through: list[dict[str, Any]], manifests: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Every item of *through* stored on top of *root*, directly or through one another."""
    found: list[dict[str, Any]] = []
    frontier = [root]
    while frontier:
        parent = frontier.pop()
        for item in through:
            if not any(item is seen for seen in found) and _is_child(item, parent, manifests):
                found.append(item)
                frontier.append(item)
    return found


def _fetch_hint(session: Any, event_ref: Any) -> str:
    return (
        f"fetch event {event_ref} of session {session} (get_event, in this session) and read again"
    )


def _revocation_verdicts(
    records: list[dict[str, Any]], events: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """What each admission-revocation record proves in this run.

    ``VERIFIED``: the event it cites was read, is one operator-typed message that is exactly
    the revoke line for that candidate digest, and hashes to the cited digest. ``UNVERIFIED``:
    the cited event was read and is not that; the record withdraws nothing (a writer cannot
    revoke by assertion). ``UNCHECKED``: the cited event was not read in this run, so whether
    the operator withdrew that admission is not known.
    """
    verdicts: list[dict[str, Any]] = []
    for item in records:
        revocation = item["revocation"]
        cited = revocation["operator_instruction"]
        wanted = (cited["session_id"], cited["event_ref"])
        status, tried = REVOCATION_UNCHECKED, []
        for event in events:
            if (event["session_id"], event["event_ref"]) != wanted:
                continue
            if not event["typed"]:
                tried.append(str(event["reason"]))
            elif event["revokes"] != revocation["candidate_digest"]:
                tried.append(
                    "EVENT_NOT_A_REVOCATION: the cited event is not the revoke line for this "
                    "candidate"
                )
            elif event["instruction_digest"] != cited["instruction_digest"]:
                tried.append("EVENT_DIGEST_MISMATCH: the cited event is not the cited line")
            else:
                status = VERIFIED
                break
        if status != VERIFIED and tried:
            status = UNVERIFIED
        reason = None
        if status == UNVERIFIED:
            reason = "; ".join(tried)
        elif status == REVOCATION_UNCHECKED:
            reason = f"EVENT_NOT_SUPPLIED: {_fetch_hint(*wanted)}"
        verdicts.append(
            {
                "candidate_digest": revocation["candidate_digest"],
                "record_id": item["record"]["record_id"],
                "session_id": cited["session_id"],
                "event_ref": cited["event_ref"],
                "status": status,
                "reason": reason,
            }
        )
    return verdicts


def _admission_verdict(
    manifest: dict[str, Any],
    events: list[dict[str, Any]],
    local_instruction: LocalInstruction | None,
) -> dict[str, Any]:
    """Whether the operator instruction a manifest cites resolves in this run.

    ``{"verified", "verified_by", "checked", "reason"}``. A manifest that cites an event is
    verified only by that event: read for the cited session and event, operator-typed,
    admitting exactly this manifest's subject and hashing to the cited instruction digest. A
    manifest that cites no event is verified only by a live local receipt for that subject
    in the cited session, which a later local revoke ends. ``checked`` says the citation was
    looked up and failed, as opposed to never looked up.
    """
    cited = manifest["admission"]["operator_instruction"]
    subject = _admission_subject(manifest)
    if cited["event_ref"] is None:
        if local_instruction is None:
            return {
                "verified": False,
                "verified_by": None,
                "checked": False,
                "reason": "LOCAL_RECEIPT_NOT_CONSULTED: no local store was read",
            }
        verdict = local_instruction(subject, str(cited["session_id"]))
        receipt = verdict.get("receipt") or {}
        if (
            verdict.get("ok")
            and receipt.get("host") == cited["host"]
            and receipt.get("instruction_digest") == cited["instruction_digest"]
        ):
            return {
                "verified": True,
                "verified_by": "local_receipt",
                "checked": True,
                "reason": None,
            }
        return {
            "verified": False,
            "verified_by": None,
            "checked": True,
            "reason": str(verdict.get("reason") or "LOCAL_RECEIPT_MISMATCH: host or line differs"),
        }
    tried: list[str] = []
    wanted = (cited["session_id"], cited["event_ref"])
    for event in events:
        if (event["session_id"], event["event_ref"]) != wanted:
            continue
        if not event["ok"]:
            tried.append(str(event["reason"]))
        elif event["subject"] != subject:
            tried.append(
                "EVENT_SUBJECT_MISMATCH: the cited event admits another plan, candidate or graph"
            )
        elif event["instruction_digest"] != cited["instruction_digest"]:
            tried.append("EVENT_DIGEST_MISMATCH: the cited event is not the cited line")
        else:
            return {
                "verified": True,
                "verified_by": "operator_event",
                "checked": True,
                "reason": None,
            }
    return {
        "verified": False,
        "verified_by": None,
        "checked": bool(tried),
        "reason": "; ".join(tried) or f"EVENT_NOT_SUPPLIED: {_fetch_hint(*wanted)}",
    }


def admission_rule_reasons(
    manifest: dict[str, Any],
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
    authority_model: dict[str, Any] | None,
    key: Any,
) -> list[str]:
    """Why the bound projection does not let a reader call this manifest's admission verified.

    The same projected rules ``admit`` evaluates before it emits, read again when the
    manifest is read, because anyone can store a manifest ``admit`` refused: the digest
    coverage rules (F-2), the resolution of ``strategic_authority_ref`` under the bound rule,
    the initialization rules for a first revision (F-1), and the declared revocation tag,
    without which a withdrawal could not have been read.
    """
    reasons: list[str] = []
    if not rule_listed(graph_schema, GRAPH_DIGEST_RULE):
        reasons.append(
            "GRAPH_DIGEST_UNBOUND: the instruction resolves, and the bound projection does "
            f"not declare {GRAPH_DIGEST_RULE}, so nothing ties graph digest "
            f"{manifest['graph_digest']} to this content"
        )
    if not rule_listed(candidate_schema, CANDIDATE_DIGEST_RULE):
        reasons.append(
            f"DIGEST_RULE_UNDECLARED: the bound {CANDIDATE_SCHEMA} does not declare "
            f"{CANDIDATE_DIGEST_RULE}; the admitted candidate digest binds nothing"
        )
    unresolved = _authority_resolution_reason(graph_schema, authority_model)
    if unresolved:
        reasons.append(unresolved)
    initial = manifest["predecessor_revision_ref"] is None
    if initial and not initialization_declared(candidate_schema, graph_schema):
        reasons.append(
            "INITIALIZATION_UNDECLARED: this is a first revision, and the bound projection "
            f"does not declare one (revision_rules.{ABSENT_REVISION_KEY}, candidate_rules."
            f"{INITIAL_CANDIDATE_RULE}, candidate_rules.{ABSENT_CURRENT_RULE})"
        )
    if not getattr(key, "revocation_declared", False):
        reasons.append(
            "REVOCATION_TAG_UNDECLARED: the retrieval key does not declare "
            "tags.admission_revocation, so a withdrawal of this admission could not have "
            "been read"
        )
    return reasons


SHAPE_OK, SHAPE_UNUSABLE, SHAPE_INCONSISTENT = "OK", "UNUSABLE", "INCONSISTENT"


def _assemble(
    item: dict[str, Any],
    parts: dict[str, dict[str, Any]],
    key_claims: dict[str, str],
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
) -> tuple[dict[str, Any] | None, list[str], str, str]:
    """``(graph, reasons, graph_digest_binding, shape)`` for one manifest and the parts read.

    ``INCONSISTENT``: the manifest contradicts itself whatever else is stored. It is
    malformed, its header disagrees with its own fields, or its content, fully reassembled,
    does not have the graph digest its admission block names. Such a record can never be the
    admitted revision. ``UNUSABLE``: a named part is missing, or the content is what was
    admitted and is not a valid Plan graph. That may be the real head, damaged.
    """
    pw = _plan_write()
    manifest = item["manifest"]
    reasons: list[str] = []
    for entry in manifest["parts"] if isinstance(manifest["parts"], list) else []:
        digest = entry.get("digest") if isinstance(entry, dict) else None
        if str(digest) in parts:
            continue
        node_ref = entry.get("node_ref") if isinstance(entry, dict) else None
        squatter = key_claims.get(str(digest))
        if squatter:
            reasons.append(
                f"PART_DIGEST_MISMATCH: node_ref={node_ref!r} digest={digest} record {squatter} "
                "holds that part's key with other content"
            )
        else:
            reasons.append(f"PART_MISSING: node_ref={node_ref!r} digest={digest}")
    if reasons:
        return None, reasons, UNVERIFIED, SHAPE_UNUSABLE
    try:
        graph = pw.reassemble(manifest, [found["part"] for found in parts.values()])
    except pw.PlanWriteError as exc:
        return None, [f"MANIFEST_MALFORMED: {exc}"], UNVERIFIED, SHAPE_INCONSISTENT
    inconsistent = False
    for field, expected in (
        ("plan_ref", manifest["plan_ref"]),
        ("revision_ref", manifest["revision_ref"]),
        ("graph_digest", manifest["graph_digest"]),
        ("predecessor_revision_ref", manifest["predecessor_revision_ref"]),
    ):
        if graph.get(field) != expected:
            reasons.append(f"MANIFEST_HEADER_MISMATCH: {field}")
            inconsistent = True
    if digest_binding(graph, graph_schema, "graph_digest") == MISMATCH:
        inconsistent = True
    verdict = check_graph(graph, graph_schema, candidate_schema)
    reasons += [f"REVISION_REJECTED: {finding}" for finding in verdict["findings"]]
    shape = SHAPE_INCONSISTENT if inconsistent else SHAPE_UNUSABLE if reasons else SHAPE_OK
    return (None if reasons else graph), reasons, verdict["graph_digest_binding"], shape


def _claim(item: dict[str, Any], *, in_lineage: bool = False) -> dict[str, Any]:
    manifest, cited = item["manifest"], item["manifest"]["admission"]["operator_instruction"]
    return {
        "revision_ref": manifest["revision_ref"],
        "predecessor_revision_ref": manifest["predecessor_revision_ref"],
        "record_id": item["record"]["record_id"],
        "session_id": cited["session_id"],
        "event_ref": cited["event_ref"],
        "evidence": "operator_event" if cited["event_ref"] else "local_receipt_only",
        "checked": item["checked"],
        "reason": item["reason"],
        "in_lineage": in_lineage,
    }


def _head_fields(item: dict[str, Any]) -> dict[str, Any]:
    manifest, record = item["manifest"], item["record"]
    return {
        "plan_ref": manifest["plan_ref"],
        "revision_ref": manifest["revision_ref"],
        "graph_digest": manifest["graph_digest"],
        "manifest_record": {
            field: record[field] for field in ("record_id", "original_digest", "idempotency_key")
        },
    }


LINEAGE_ADMISSION = {"GOOD": VERIFIED, "REVOKED": "ADMISSION_REVOKED"}


def _lineage(
    head: dict[str, Any], manifests: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], str | None]:
    """The head's ancestry, oldest first, or the reason it does not reach a first revision.

    An ancestor is found by the ``predecessor_revision_ref`` the graph itself carries, and
    the successor must reference a record of that revision (any of its copies may carry the
    reference: :func:`_merge_copies`). Among the referenced ones a verified one is
    preferred; otherwise it is listed as not verified in this run, or as revoked.
    """
    chain = [head]
    seen = {head["manifest"]["revision_ref"]}
    current = head
    while current["manifest"]["predecessor_revision_ref"] is not None:
        predecessor_ref = current["manifest"]["predecessor_revision_ref"]
        if predecessor_ref in seen:
            return chain, f"LINEAGE_CYCLE: {predecessor_ref}"
        candidates = [m for m in manifests if m["manifest"]["revision_ref"] == predecessor_ref]
        if not candidates:
            return chain, (
                f"LINEAGE_BROKEN: {current['manifest']['revision_ref']} names predecessor "
                f"{predecessor_ref}, which no manifest records"
            )
        named = [m for m in candidates if current["references"] & m["twin_ids"]]
        if not named:
            return chain, (
                f"LINEAGE_REFERENCE_MISSING: record {current['record']['record_id']} does not "
                f"reference a record of its predecessor {predecessor_ref}"
            )
        current = min([m for m in named if m["state"] == "GOOD"] or named, key=_preference)
        chain.append(current)
        seen.add(predecessor_ref)
    return list(reversed(chain)), None


def _classify(
    manifests: list[dict[str, Any]],
    found: _Selected,
    events: list[dict[str, Any]],
    revocations: list[dict[str, Any]],
    local_instruction: LocalInstruction | None,
    rules: Callable[[dict[str, Any]], list[str]],
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
) -> None:
    """Set ``state``, ``reason`` and ``checked`` on every manifest.

    * ``JUNK``: the record contradicts itself (:func:`_assemble`). It is excluded.
    * ``REVOKED``: a verified revocation names its candidate digest. Never verified, never a
      head, never a base. ``withdrawn`` says it would otherwise have been ``GOOD``: only
      such a manifest can make the read ``ADMISSION_REVOKED``, so a writer cannot force that
      status by storing a manifest that names a withdrawn candidate.
    * ``CLAIM``: its cited instruction did not resolve, or a revocation that names its
      candidate was not looked up.
    * ``UNBOUND``: the instruction resolved and the bound projection does not let a reader
      call it verified (:func:`admission_rule_reasons`).
    * ``BROKEN``: the instruction resolved and the content is unusable.
    * ``GOOD``: the instruction resolved, the rules hold, and the parts reassemble to a
      valid graph whose digest is the admitted one.
    """
    revoked = {r["candidate_digest"]: r for r in revocations if r["status"] == VERIFIED}
    unchecked = {
        r["candidate_digest"]: r for r in revocations if r["status"] == REVOCATION_UNCHECKED
    }
    for item in manifests:
        manifest = item["manifest"]
        candidate_digest = manifest["admission"]["candidate_digest"]
        item["verdict"] = _admission_verdict(manifest, events, local_instruction)
        item["graph"], item["content"], item["binding"], shape = _assemble(
            item, found.parts, found.key_claims, graph_schema, candidate_schema
        )
        item["reason"], item["checked"] = item["verdict"]["reason"], item["verdict"]["checked"]
        item["withdrawn"] = False
        rule_reasons = rules(manifest)
        if rule_listed(graph_schema, AUTHORITY_REF_RULE) and item["graph"] is not None:
            # Anyone can store a manifest admit refused, so the stored graph is held to it too.
            named = _authority_ref_reason("stored graph", item["graph"])
            rule_reasons = [*rule_reasons, *([named] if named else [])]
        if shape == SHAPE_INCONSISTENT:
            item["state"] = "JUNK"
            continue
        if not item["verdict"]["verified"]:
            item["state"] = "CLAIM"
        elif rule_reasons:
            item["state"], item["reason"] = "UNBOUND", "; ".join(rule_reasons)
        elif item["content"]:
            item["state"] = "BROKEN"
        else:
            item["state"] = "GOOD"
        if candidate_digest in revoked:
            cited = revoked[candidate_digest]
            item["withdrawn"], item["revocation"] = item["state"] == "GOOD", cited
            item["state"], item["checked"] = "REVOKED", True
            item["reason"] = (
                f"ADMISSION_REVOKED: the operator withdrew the admission of candidate "
                f"{candidate_digest} (event {cited['event_ref']} of session "
                f"{cited['session_id']}, record {cited['record_id']})"
            )
        elif candidate_digest in unchecked and (item["verdict"]["verified"] or not item["checked"]):
            # A citation that was looked up and failed is not admitted whatever the
            # revocation says, so an unread revocation costs the reader nothing there.
            cited = unchecked[candidate_digest]
            item["state"], item["checked"] = "CLAIM", False
            item["reason"] = (
                f"REVOCATION_UNCHECKED: record {cited['record_id']} says the operator withdrew "
                f"this admission; {_fetch_hint(cited['session_id'], cited['event_ref'])}"
            )


def _broken_reasons(items: list[dict[str, Any]]) -> list[str]:
    return [
        f"{reason} (revision {item['manifest']['revision_ref']}, admission verified)"
        for item in items
        for reason in item["content"]
    ]


def _one_per_candidate(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One withdrawn manifest per candidate digest: a manifest whose own admission verified
    first, so near-copies of a withdrawn revision are one withdrawal."""
    kept: dict[str, dict[str, Any]] = {}
    for item in sorted(items, key=lambda i: (not i["withdrawn"], str(i["record"]["record_id"]))):
        kept.setdefault(item["manifest"]["admission"]["candidate_digest"], item)
    return list(kept.values())


def _withdrawn_over(
    head: dict[str, Any] | None, manifests: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The manifests stored on top of *head* whose candidate a verified revocation names.

    Matched by record, like ancestry, and listed whether or not their own admit event was
    read: the operator withdrew that candidate either way, and the reader must be told. With
    no head, only those whose own admission verified: nothing else was ever admitted.
    """
    revoked = [item for item in manifests if item["state"] == "REVOKED"]
    if head is None:
        return _one_per_candidate([item for item in revoked if item["withdrawn"]])
    return _one_per_candidate(_descendants(head, revoked, manifests))


def _withdrawal(item: dict[str, Any]) -> dict[str, Any]:
    """One entry of ``withdrawn``: a manifest whose candidate the operator withdrew, with the
    revocation record and the operator event it cites. ``admission`` says whether the
    manifest's own admit event was read and matched in this run."""
    cited = item["revocation"]
    return {
        "revision_ref": item["manifest"]["revision_ref"],
        "predecessor_revision_ref": item["manifest"]["predecessor_revision_ref"],
        "record_id": item["record"]["record_id"],
        "candidate_digest": item["manifest"]["admission"]["candidate_digest"],
        "admission": VERIFIED if item["withdrawn"] else "UNVERIFIED_IN_THIS_RUN",
        "revocation_record_id": cited["record_id"],
        "session_id": cited["session_id"],
        "event_ref": cited["event_ref"],
    }


def _revoked_document(
    over: list[dict[str, Any]], listed: list[dict[str, Any]], **fields: Any
) -> dict[str, Any]:
    """``ADMISSION_REVOKED``: the operator withdrew what was admitted, and no verified
    revision stands beneath it.

    The withdrawn revision is carried as ``revision`` when it is one; it is a claim that was
    withdrawn, never the Plan.
    """
    over = _one_per_candidate(over)
    fields["withdrawn"] = [_withdrawal(item) for item in over]
    named = {item["manifest"]["predecessor_revision_ref"] for item in over}
    tips = [item for item in over if item["manifest"]["revision_ref"] not in named]
    reasons = [
        f"{item['reason']} (revision {item['manifest']['revision_ref']}, record "
        f"{item['record']['record_id']})"
        for item in over
    ]
    if len(tips) == 1:
        tip = tips[0]
        fields = {
            **fields,
            **_head_fields(tip),
            "revision": tip["graph"],
            "admission": {"status": ADMISSION_REVOKED, **tip["manifest"]["admission"]},
        }
    return _retrieval(ADMISSION_REVOKED, reasons, unverified_claims=listed, **fields)


def _no_verified_head(
    good: dict[str, dict[str, Any]],
    broken: list[dict[str, Any]],
    claims: list[dict[str, Any]],
    extra: dict[str, Any],
) -> dict[str, Any]:
    """The document when no verified, reassembled manifest can be the head."""
    listed = [_claim(item) for item in claims]
    if good:
        return _retrieval(
            "REJECTED",
            ["LINEAGE_CYCLE: every verified manifest is named as a predecessor"],
            unverified_claims=listed,
            **extra,
        )
    if broken:
        return _retrieval(
            "REJECTED",
            _broken_reasons(broken),
            **_head_fields(broken[0]),
            unverified_claims=listed,
            **extra,
        )
    standing = [item for item in claims if item["state"] != "REVOKED"]
    withdrawn = _withdrawn_over(None, claims)
    if withdrawn and all(item["checked"] for item in standing):
        # Nothing left under the key can verify by reading one more event, and what would
        # have been the head was withdrawn.
        return _revoked_document(withdrawn, listed, **extra)
    named = {item["manifest"]["predecessor_revision_ref"] for item in standing}
    tips = [item for item in standing if item["manifest"]["revision_ref"] not in named]
    reasons = [
        f"{ADMISSION_UNVERIFIED}: revision {item['manifest']['revision_ref']} "
        f"(record {item['record']['record_id']}): {item['reason']}"
        for item in claims
    ]
    fields: dict[str, Any] = {}
    if len(tips) == 1:
        tip = tips[0]
        fields = {
            **_head_fields(tip),
            "revision": tip["graph"],
            "admission": {"status": UNVERIFIED, **tip["manifest"]["admission"]},
        }
    return _retrieval(ADMISSION_UNVERIFIED, reasons, unverified_claims=listed, **fields, **extra)


def retrieve_verify(
    bundle: Any,
    *,
    key: Any,
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
    authority_model: dict[str, Any] | None = None,
    plan_ref: str | None = None,
    admission_events: list[Any] | tuple[Any, ...] = (),
    local_instruction: LocalInstruction | None = None,
) -> dict[str, Any]:
    """One ``l9.strategic-plan-retrieval/v1`` document for a Memory read *bundle*.

    *key* is the retrieval key (``ops.memory.plan_write.RetrievalKey``). *authority_model* is
    the projected authority model (None reads as one that declares nothing).
    *admission_events* are operator event envelopes (:func:`session_events`);
    *local_instruction* resolves a live local receipt. Never raises on a malformed bundle.

    ``VERIFIED`` only when exactly one manifest is named by no other such manifest as its
    predecessor, among those whose cited operator instruction resolved in this run, whose
    admission no verified revocation withdraws, that the bound projection's rules let a
    reader call admitted, and whose graph digest binds the reassembled content; and no claim
    that may be a newer revision was left unchecked. With such a head and an unchecked claim
    the status is ``HEAD_UNCERTAIN``. A manifest whose citation did not resolve is a claim:
    it is listed, it is never the head, and it never makes the lineage ambiguous. With no
    verified manifest and at least one claim the status is ``ADMISSION_UNVERIFIED``. A
    manifest that contradicts itself is junk: it is named under ``warnings`` and ignored.
    """
    refusal = _bundle_refusal(bundle, key, plan_ref)
    if refusal is not None:
        return refusal
    found = _select(bundle, key, plan_ref)
    warnings, notes = found.warnings, found.notes
    events = [read_instruction_event(envelope) for envelope in admission_events]
    revocations = _revocation_verdicts(found.revocations, events)
    for verdict in revocations:
        if verdict["status"] == UNVERIFIED:
            warnings.append(
                f"REVOCATION_UNVERIFIED: record {verdict['record_id']} cites an event that is "
                f"not the operator's revoke line for {verdict['candidate_digest']} "
                f"({verdict['reason']}); it withdraws nothing"
            )
    extra: dict[str, Any] = {"warnings": warnings, "notes": notes, "revocations": revocations}
    none_admitted = (
        "NO_ADMITTED_MANIFEST: records exist under the key, none is an admitted manifest"
    )
    if not found.manifests:
        return _retrieval("REJECTED", [none_admitted], **extra)

    def rules(manifest: dict[str, Any]) -> list[str]:
        return admission_rule_reasons(
            manifest, graph_schema, candidate_schema, authority_model, key
        )

    _classify(
        found.manifests,
        found,
        events,
        revocations,
        local_instruction,
        rules,
        graph_schema,
        candidate_schema,
    )
    manifests: list[dict[str, Any]] = []
    for item in found.manifests:
        if item["state"] != "JUNK":
            manifests.append(item)
            continue
        warnings.append(
            f"SQUATTED_OR_JUNK_RECORD: record {item['record']['record_id']} (revision "
            f"{item['manifest']['revision_ref']}) contradicts the admission it cites: "
            + "; ".join(item["content"] or ["its content does not have the admitted digest"])
            + "; ignored"
        )
    if not manifests:
        return _retrieval("REJECTED", [none_admitted], **extra)
    manifests = _merge_copies(manifests, warnings)
    good_all = [item for item in manifests if item["state"] == "GOOD"]
    good_subjects = {_subject_key(item["manifest"]) for item in good_all}
    broken: list[dict[str, Any]] = []
    for item in manifests:
        if item["state"] != "BROKEN":
            continue
        if _subject_key(item["manifest"]) in good_subjects:
            warnings.append(
                f"SQUATTED_OR_JUNK_RECORD: record {item['record']['record_id']} repeats an "
                "admitted subject and does not reassemble to it; ignored"
            )
        else:
            broken.append(item)
    claims = [item for item in manifests if item["state"] in ("CLAIM", "UNBOUND", "REVOKED")]
    listed = [_claim(item) for item in claims]
    good: dict[str, dict[str, Any]] = {}
    for item in good_all:
        revision = item["manifest"]["revision_ref"]
        if revision not in good:
            good[revision] = item
        else:
            return _retrieval(
                "PLAN_HEAD_AMBIGUOUS",
                [f"PLAN_HEAD_AMBIGUOUS: two verified manifests record revision {revision}"],
                plan_ref=item["manifest"]["plan_ref"],
                unverified_claims=listed,
                **extra,
            )
    plans = sorted({item["manifest"]["plan_ref"] for item in [*good.values(), *broken]})
    if len(plans) > 1:
        return _retrieval(
            "PLAN_HEAD_AMBIGUOUS",
            [f"PLAN_HEAD_AMBIGUOUS: verified manifests of {len(plans)} plans ({', '.join(plans)})"],
            unverified_claims=listed,
            **extra,
        )
    initials = sorted(
        revision
        for revision, item in good.items()
        if item["manifest"]["predecessor_revision_ref"] is None
    )
    if len(initials) > 1 and rule_enabled(
        graph_schema, "revision_rules", ONE_INITIAL_REVISION_RULE
    ):
        return _retrieval(
            "REJECTED",
            [f"MULTIPLE_INITIAL_REVISIONS: {ONE_INITIAL_REVISION_RULE}: {', '.join(initials)}"],
            plan_ref=plans[0],
            unverified_claims=listed,
            **extra,
        )
    # The head is the verified, non-withdrawn manifest with no verified, non-withdrawn
    # descendant. Descent runs through every admitted manifest, withdrawn or not: revoking
    # an ancestor does not withdraw what the operator admitted on top of it.
    admitted = [
        *good.values(),
        *(item for item in manifests if item["state"] == "REVOKED" and item["withdrawn"]),
    ]
    heads = [
        item
        for _revision, item in sorted(good.items())
        if not any(d["state"] == "GOOD" for d in _descendants(item, admitted, manifests))
    ]
    if len(heads) > 1:
        refs = ", ".join(item["manifest"]["revision_ref"] for item in heads)
        return _retrieval(
            "PLAN_HEAD_AMBIGUOUS",
            [f"PLAN_HEAD_AMBIGUOUS: heads: {refs}"],
            plan_ref=plans[0],
            unverified_claims=listed,
            **extra,
        )
    if not heads:
        return _no_verified_head(good, broken, claims, extra)
    head = heads[0]
    chain, broken_lineage = _lineage(head, manifests)
    fields = {**_head_fields(head), **extra}
    if broken_lineage is not None:
        return _retrieval("REJECTED", [broken_lineage], unverified_claims=listed, **fields)
    outside = [item for item in broken if not _in_ancestry(item, chain)]
    if outside:
        return _retrieval("REJECTED", _broken_reasons(outside), unverified_claims=listed, **fields)
    for item in broken:
        warnings.append(
            f"ANCESTOR_NOT_REASSEMBLED: revision {item['manifest']['revision_ref']}: "
            + "; ".join(item["content"])
        )
    for item in chain:
        if item["state"] == "REVOKED":
            warnings.append(
                f"REVOKED_ANCESTOR: revision {item['manifest']['revision_ref']} is in the "
                "head's ancestry and its admission was withdrawn; the head stands on its own "
                "admission, which only its own revoke line withdraws"
            )
    listed = [_claim(item, in_lineage=_in_ancestry(item, chain)) for item in claims]
    unchecked = [claim for claim in listed if not claim["in_lineage"] and not claim["checked"]]
    lineage = [
        {
            "revision_ref": item["manifest"]["revision_ref"],
            "record_id": item["record"]["record_id"],
            "admission": LINEAGE_ADMISSION.get(item["state"], "UNVERIFIED_IN_THIS_RUN"),
        }
        for item in chain
    ]
    # A verified revocation withdraws ONE admission. The revision beneath it was admitted
    # and never withdrawn, so it is the head; the document says what was withdrawn on top.
    over = _withdrawn_over(head, manifests)
    for item in over:
        warnings.append(
            f"HEAD_ADMISSION_WITHDRAWN: revision {item['manifest']['revision_ref']} (record "
            f"{item['record']['record_id']}) was stored over this head and the operator "
            f"withdrew its candidate (event {item['revocation']['event_ref']} of session "
            f"{item['revocation']['session_id']}); the verified revision beneath it is current"
        )
    return _retrieval(
        HEAD_UNCERTAIN if unchecked else "VERIFIED",
        [
            f"{HEAD_UNCERTAIN}: revision {claim['revision_ref']} (record {claim['record_id']}) "
            f"may be a newer admitted revision and was not checked: {claim['reason']}"
            for claim in unchecked
        ],
        graph_digest_binding=VERIFIED,
        admission={
            "status": VERIFIED,
            "verified_by": head["verdict"]["verified_by"],
            **head["manifest"]["admission"],
        },
        lineage=lineage,
        revision=head["graph"],
        unverified_claims=listed,
        withdrawn=[_withdrawal(item) for item in over],
        head_currency=UNCHECKED_CLAIMS if unchecked else NO_UNCHECKED_CLAIMS,
        **fields,
    )


def _in_ancestry(item: dict[str, Any], chain: list[dict[str, Any]]) -> bool:
    """Whether *item* is one of the head's ancestors, by record and by content.

    A record of the chain, a copy of one, or another manifest of the same revision with the
    same graph digest. A manifest that only reuses an ancestor's ``revision_ref`` with other
    content is not an ancestor: it is a claim that may be something else.
    """
    record_id = str(item["record"]["record_id"])
    manifest = item["manifest"]
    for step in chain:
        if record_id in step["twin_ids"]:
            return True
        same_revision = step["manifest"]["revision_ref"] == manifest["revision_ref"]
        if same_revision and step["manifest"]["graph_digest"] == manifest["graph_digest"]:
            return True
    return False


# --- admission (ADR-0064, founder decision 2026-12-24) --------------------------------

ADMISSION_SCHEMA = "l9.strategic-plan-admission/v1"
ADMISSION_EFFECT = "memory_admission_arguments_for_this_exact_subject_only"
#: Bound today in the graph schema's ``semantic_rules``.
AUTHORITY_REF_RULE = (
    "strategic_authority_ref_must_resolve_before_authoritative_plan_revision_mutation"
)
#: What a ``strategic_authority_ref`` resolves to, as Quantum-L9/.github admitted it in v3.64.0
#: (``authority_model.yaml#strategic_authority``): the authority itself, never a grant, a
#: decision or a holder. The candidate and graph digests cover the ref and the operator's
#: instruction names those digests, so the ref cannot name the instruction. Resolving it is
#: necessary and proves nothing: the grant is the exact-subject instruction, checked apart.
AUTHORITY_RESOLUTION_KEY = "strategic_authority_ref_resolves_to"
STRATEGIC_AUTHORITY_ID = "l9.authority/strategic"
#: ``(workspace, session_id) -> the planner mode status report``.
ModeStatus = Callable[[Path, str | None], dict[str, Any]]
#: ``(subject, session_id) -> verdict``: the operator instruction for exactly this subject.
Instruction = Callable[[dict[str, str], str | None], dict[str, Any]]


@dataclass(frozen=True)
class Host:
    """The host session this process runs in, as the host itself says.

    ``session`` is the id the prompt hook's payload carries (the recorder's session), read
    from the host's session environment. ``hosted`` is a hosted Claude Code session, which
    has a server-side record of every event; ``remote_session`` is its address there
    (``session_<suffix>``), empty on a local host.
    """

    session: str | None
    hosted: bool
    remote_session: str


def host_binding() -> Host:
    """The host binding of this process, from the host's own environment."""
    import projection_mode  # noqa: PLC0415 - sibling, loaded when used
    import session_role  # noqa: PLC0415

    return Host(
        session=projection_mode.resolve_session_id(None),
        hosted=os.environ.get("CLAUDE_CODE_REMOTE", "").strip().lower() == "true",
        remote_session=session_role.remote_session_id(),
    )


def load_payload(name: str, root: Path = PROJECTIONS) -> dict[str, Any]:
    """The ``payload`` of a projection that is not a schema definition (a model)."""
    path = root / f"{name}.projection.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))["payload"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ProjectionUnreadable(f"{path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ProjectionUnreadable(f"{path}: payload is not an object")
    return payload


def _authority_resolution_reason(
    graph_schema: dict[str, Any], authority_model: dict[str, Any] | None
) -> str | None:
    """Why the bound projection resolves no ``strategic_authority_ref``, else None.

    Evaluated by ``admit`` and again by the reader, so a manifest ``admit`` would have
    refused does not read as admitted. None when the graph schema does not bind the rule.
    """
    if not rule_listed(graph_schema, AUTHORITY_REF_RULE):
        return None
    model = (
        authority_model.get("strategic_authority") if isinstance(authority_model, dict) else None
    )
    declared = model.get(AUTHORITY_RESOLUTION_KEY) if isinstance(model, dict) else None
    if declared == STRATEGIC_AUTHORITY_ID:
        return None
    return (
        f"STRATEGIC_AUTHORITY_REF_UNRESOLVED: the graph schema binds {AUTHORITY_REF_RULE}, "
        f"and the bound authority model does not declare {STRATEGIC_AUTHORITY_ID} as what a "
        f"strategic_authority_ref resolves to (authority_model.strategic_authority."
        f"{AUTHORITY_RESOLUTION_KEY} is {declared!r})"
    )


def _authority_ref_reason(owner: str, document: Any) -> str | None:
    """Why *document*'s ``strategic_authority_ref`` does not resolve, else None."""
    ref = document.get("strategic_authority_ref") if isinstance(document, dict) else None
    if ref == STRATEGIC_AUTHORITY_ID:
        return None
    return (
        f"STRATEGIC_AUTHORITY_REF_UNRESOLVED: the {owner}'s strategic_authority_ref is {ref!r}; "
        f"only {STRATEGIC_AUTHORITY_ID} resolves"
    )


def strategic_authority_reasons(
    candidate: dict[str, Any],
    proposed_graph: dict[str, Any],
    graph_schema: dict[str, Any],
    authority_model: dict[str, Any],
) -> list[str]:
    """Why ``strategic_authority_ref`` does not resolve, under the bound rule.

    The graph schema lists :data:`AUTHORITY_REF_RULE`; the authority model must declare what
    such a ref resolves to, and both documents must name exactly that. Equal refs are not
    enough: two documents can agree on a value nothing resolves. No reason here means the
    ref resolves, never that the revision is authorized.
    """
    if not rule_listed(graph_schema, AUTHORITY_REF_RULE):
        return []
    unresolved = _authority_resolution_reason(graph_schema, authority_model)
    if unresolved:
        return [unresolved]
    named = (("candidate", candidate), ("proposed graph", proposed_graph))
    found = [_authority_ref_reason(owner, document) for owner, document in named]
    return [reason for reason in found if reason]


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
    """The verdict of the operator-instruction store for *subject* in *session_id*.

    The receipt is corroborated against the host's own transcript for that session, located
    by the host's convention and never by a path the receipt names.
    """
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
    retrieval: dict[str, Any] | None,
) -> tuple[list[str], str | None]:
    """``(reasons, predecessor manifest record id)`` for the candidate's base.

    *retrieval* is what :func:`retrieve_verify` returned for the raw bundle in THIS run, or
    None when no bundle could be judged. An initial-revision candidate's base is the absent
    revision, current only while the lineage has no admitted revision
    (:data:`ABSENT_CURRENT_RULE`): the retrieval must be ``PROVEN_ABSENT``. Any other
    candidate's base must be the verified head. ``HEAD_UNCERTAIN`` is not that: a manifest
    that may be newer was left unchecked. After the operator withdraws the newest admission
    the verified revision beneath it is the ``VERIFIED`` head again, so a new candidate
    names it like any other; the withdrawn manifest is never a base.
    """
    reasons: list[str] = []
    named = candidate.get("predecessor")
    initial = initial_candidate(candidate, candidate_schema, graph_schema)
    if initial and not rule_enabled(candidate_schema, "candidate_rules", ABSENT_CURRENT_RULE):
        reasons.append(
            f"INITIALIZATION_UNDECLARED: the bound candidate schema does not declare "
            f"{ABSENT_CURRENT_RULE}; a first revision cannot be admitted yet"
        )
    if retrieval is None:
        reasons.append(
            "PREDECESSOR_NOT_CURRENT: no Memory read bundle was judged "
            "(--predecessor-bundle, the raw records read with the retrieval key)"
        )
        return reasons, None
    status = retrieval.get("status")
    detail = "; ".join(str(reason) for reason in retrieval.get("reasons") or []) or "no detail"
    if initial:
        if status != "PROVEN_ABSENT":
            reasons.append(
                "PREDECESSOR_NOT_CURRENT: a first revision needs proven absence of any Plan "
                f"record under the key; the retrieval is {status} ({detail})"
            )
        return reasons, None
    base: dict[str, Any] = named if isinstance(named, dict) else {}
    if status != "VERIFIED":
        reasons.append(
            f"PREDECESSOR_NOT_CURRENT: the candidate names predecessor "
            f"{base.get('revision_ref')}, and the retrieval is {status} ({detail})"
        )
        return reasons, None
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
    if current != wanted:
        reasons.append(
            f"PREDECESSOR_NOT_CURRENT: the current head is {current['revision_ref']} "
            f"({current['graph_digest']}), not the candidate's predecessor "
            f"{wanted['revision_ref']} ({wanted['graph_digest']})"
        )
        return reasons, None
    return reasons, str((retrieval.get("manifest_record") or {}).get("record_id"))


def _revocation_reasons(retrieval: dict[str, Any] | None, candidate_digest: str) -> list[str]:
    """Why this candidate cannot be admitted given the revocations the bundle holds."""
    reasons: list[str] = []
    for verdict in (retrieval or {}).get("revocations") or []:
        if verdict["candidate_digest"] != candidate_digest:
            continue
        if verdict["status"] == VERIFIED:
            reasons.append(
                f"ADMISSION_REVOKED: the operator withdrew the admission of candidate "
                f"{candidate_digest} (event {verdict['event_ref']} of session "
                f"{verdict['session_id']}); a withdrawn candidate is never admitted again"
            )
        elif verdict["status"] == REVOCATION_UNCHECKED:
            hint = _fetch_hint(verdict["session_id"], verdict["event_ref"])
            reasons.append(
                f"REVOCATION_UNCHECKED: record {verdict['record_id']} says the operator "
                f"withdrew this admission; {hint}"
            )
    return reasons


def own_instruction_event(
    envelopes: list[Any] | tuple[Any, ...], host: Host, subject: dict[str, str]
) -> Any:
    """The envelope, among *envelopes*, of this host session's own operator event that admits
    exactly *subject*; ``OMITTED`` when there is none."""
    for envelope in envelopes:
        event = read_instruction_event(envelope)
        if (
            event["ok"]
            and event["session_id"] == host.remote_session
            and event["subject"] == subject
        ):
            return envelope
    return OMITTED


def _instruction_event_reasons(
    envelope: Any, host: Host, subject: dict[str, str]
) -> tuple[list[str], dict[str, Any] | None]:
    """``(reasons, event)`` for the operator's event of this admission."""
    if envelope is OMITTED:
        if host.hosted:
            return [
                "INSTRUCTION_EVENT_REQUIRED: a hosted session admits only with the operator's "
                "event from its own record: call get_event for the typed line in this session "
                f"({host.remote_session or 'session unknown'}), then run admit again"
            ], None
        return [], None
    event = read_instruction_event(envelope)
    if not event["ok"]:
        return [f"INSTRUCTION_EVENT_REJECTED: {event['reason']}"], None
    if not host.remote_session or event["session_id"] != host.remote_session:
        return [
            f"INSTRUCTION_EVENT_REJECTED: the event is of session {event['session_id']}, and "
            f"this host session's record is {host.remote_session or 'not a hosted session'}"
        ], None
    if event["subject"] != subject:
        return [
            "INSTRUCTION_EVENT_REJECTED: the event admits another plan, candidate or graph"
        ], None
    return [], event


def admit(
    candidate: Any,
    proposed_graph: Any,
    *,
    graph_schema: dict[str, Any],
    candidate_schema: dict[str, Any],
    authority_model: dict[str, Any],
    workspace: Path,
    session_id: str | None = None,
    predecessor_bundle: Any = OMITTED,
    predecessor_events: list[Any] | tuple[Any, ...] = (),
    instruction_event: Any = OMITTED,
    key: Any = None,
    agent_id: str = "",
    host: Host | None = None,
    mode_status: ModeStatus | None = None,
    instruction: Instruction | None = None,
    key_salt: str | None = None,
    session_events: list[Any] | tuple[Any, ...] | None = None,
) -> dict[str, Any]:
    """Verify the grant for one revision candidate and, only then, emit Memory arguments.

    ``ADMISSIBLE`` carries ``parts`` (``memory.write_agent`` arguments), ``phase_lock`` and
    ``write_governed`` (the manifest), all built by ``ops.memory.plan_write``. Anything short
    of every condition is ``REFUSED`` with every reason. This function writes nothing and
    calls no tool.

    * The session is the HOST session (*host*, default :func:`host_binding`). *session_id*
      may only repeat it.
    * The predecessor is judged here, from the raw Memory read *predecessor_bundle* and the
      operator events of the manifests it holds (*predecessor_events*); no verdict file is
      accepted.
    * *instruction_event* is the operator's event of this admission. A hosted session
      requires it, and the manifest then cites it. A local host has none; the emission is
      stamped ``evidence: local_receipt_only``.
    * *key* is the retrieval key (``plan_write.RetrievalKey``) or the ``PlanWriteError`` that
      says why there is none. *mode_status* and *instruction* default to
      :func:`planner_mode_status` and :func:`operator_instruction`.

    Everything checked here is local and can be fabricated by an agent with a shell. The
    check that does not depend on this process is the reader's: the manifest cites the
    operator's event, and anyone can fetch it.
    """
    pw = _plan_write()
    host = host or host_binding()
    mode_status = mode_status or planner_mode_status
    instruction = instruction or operator_instruction
    reasons: list[str] = []
    if not host.session:
        reasons.append(
            "SESSION_NOT_HOST_SESSION: the host session cannot be resolved from the host's "
            "session environment"
        )
    elif session_id is not None and session_id != host.session:
        reasons.append(
            f"SESSION_NOT_HOST_SESSION: --session-id {session_id} is not this host session "
            f"({host.session}); an admission is bound to the session that acts"
        )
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
        undeclared = False
        for schema, name, rule in (
            (graph_schema, GRAPH_SCHEMA, GRAPH_DIGEST_RULE),
            (candidate_schema, CANDIDATE_SCHEMA, CANDIDATE_DIGEST_RULE),
        ):
            if not rule_listed(schema, rule):
                undeclared = True
                reasons.append(
                    f"DIGEST_RULE_UNDECLARED: the bound {name} does not declare {rule}; that "
                    "digest's binding to content cannot be verified"
                )
        if not undeclared and verdict["digest_bindings"] != VERIFIED:
            reasons.append("DIGEST_BINDING_UNVERIFIED: the declared digests were not verified")
        reasons += strategic_authority_reasons(
            candidate, proposed_graph, graph_schema, authority_model
        )
    report = mode_status(workspace, host.session)
    if report.get("mode") != "ACTIVE":
        reasons.append(
            f"MODE_NOT_ACTIVE: planner mode is {report.get('mode')} in this workspace and "
            f"session ({report.get('reason') or 'see planner_mode.py status'})"
        )
    elif report.get("rebind_pending"):
        # Planning may continue on the earlier release; a durable admission may not rest on it.
        behind = ", ".join(str(item.get("ref")) for item in report["rebind_pending"])
        reasons.append(
            "PROJECTIONS_NOT_CURRENT: admitting a Plan needs every planner projection at the "
            f"newest admitted release; rebuild first: {behind}"
        )
    if isinstance(key, Exception):
        reasons.append(str(key))
    elif key is None:
        reasons.append("RETRIEVAL_KEY_UNDECLARED: no retrieval key was supplied")
    usable_key = key is not None and not isinstance(key, Exception)
    record_id: str | None = None
    if structural:
        retrieval = None
        if usable_key and predecessor_bundle is not OMITTED:
            retrieval = retrieve_verify(
                predecessor_bundle,
                key=key,
                graph_schema=graph_schema,
                candidate_schema=candidate_schema,
                authority_model=authority_model,
                plan_ref=candidate["plan_ref"],
                admission_events=[*predecessor_events, *(session_events or ())],
                local_instruction=instruction,
            )
        found, record_id = _predecessor(candidate, candidate_schema, graph_schema, retrieval)
        reasons += found
        reasons += _revocation_reasons(retrieval, candidate["candidate_digest"])
    receipt: dict[str, Any] = {}
    event: dict[str, Any] | None = None
    if subject is None:
        reasons.append("NO_OPERATOR_INSTRUCTION: the candidate does not yield a subject")
    else:
        granted = instruction(subject, host.session)
        if granted.get("ok"):
            receipt = granted.get("receipt") or {}
        else:
            reasons.append(str(granted.get("reason") or "NO_OPERATOR_INSTRUCTION"))
        if instruction_event is OMITTED and session_events is not None:
            instruction_event = own_instruction_event(session_events, host, subject)
        event_reasons, event = _instruction_event_reasons(instruction_event, host, subject)
        reasons += event_reasons
        if event and receipt and event["instruction_digest"] != receipt.get("instruction_digest"):
            reasons.append("INSTRUCTION_EVENT_REJECTED: the event is not the recorded line")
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
            "session_id": event["session_id"] if event else str(receipt["session_id"]),
            "event_ref": event["event_ref"] if event else None,
            "recorded_at": recorded_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "instruction_digest": str(receipt["instruction_digest"]),
        },
    }
    try:
        parts = pw.part_arguments(proposed_graph, key=key, agent_id=agent_id, key_salt=key_salt)
        manifest = pw.manifest_arguments(
            proposed_graph,
            admission,
            key=key,
            agent_id=agent_id,
            predecessor_record_id=record_id,
            key_salt=key_salt,
        )
    except pw.PlanWriteError as exc:
        return _refused([f"PLAN_WRITE_REFUSED: {exc}"], subject)
    return {
        "schema": ADMISSION_SCHEMA,
        "status": "ADMISSIBLE",
        "reasons": [],
        "subject": subject,
        "evidence": "operator_event" if event else "local_receipt_only",
        "admission": admission,
        "parts": parts,
        "phase_lock": manifest["phase_lock"],
        "write_governed": manifest["write_governed"],
        "authority_effect": ADMISSION_EFFECT,
        "claim": (
            "The operator's typed instruction admits exactly this subject. These are arguments "
            "only: write the parts with memory.write_agent, then take memory.phase_lock and "
            "call memory.write_governed. Nothing was written here, and MemoryService still "
            "decides admission. A reader accepts the stored manifest only by resolving the "
            "operator instruction it cites: with evidence local_receipt_only that is possible "
            "only on this machine while the receipt is live."
        ),
    }


def _read_json(path: Path, label: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except (OSError, ValueError, RecursionError) as exc:
        return None, [f"{label}: unreadable ({exc.__class__.__name__})"]


def _retrieval_key(path: Path | None) -> Any:
    """The mode contract's retrieval key, or the error that says why there is none."""
    pw = _plan_write()
    try:
        return pw.load_retrieval_key(path) if path is not None else pw.load_retrieval_key()
    except pw.PlanWriteError as exc:
        return exc


def _account_local_instruction(subject: dict[str, str], session_id: str) -> dict[str, Any]:
    return operator_instruction(subject, session_id)


def _retrieve_document(
    bundle_path: Path,
    mode_contract: Path | None,
    plan_ref: str | None,
    schema: Any,
    candidate: Any,
) -> dict[str, Any]:
    key = _retrieval_key(mode_contract)
    bundle, errors = _read_json(bundle_path, "bundle")
    if isinstance(key, Exception):
        return _retrieval("RETRIEVAL_FAILED", [str(key)])
    if errors:
        return _retrieval("RETRIEVAL_FAILED", [f"BUNDLE_MALFORMED: {error}" for error in errors])
    events, note = host_events(host_binding())
    authority = load_payload(AUTHORITY_MODEL)
    try:
        document = retrieve_verify(
            bundle,
            key=key,
            graph_schema=schema,
            candidate_schema=candidate,
            authority_model=authority,
            plan_ref=plan_ref,
            admission_events=events,
            local_instruction=_account_local_instruction,
        )
    except (RecursionError, TypeError, ValueError) as exc:
        # A record field of a type the reader cannot walk, or text with no UTF-8 form. An
        # unreadable record proves nothing: a failed read, never absence and never a Plan.
        return _retrieval("RETRIEVAL_FAILED", [f"BUNDLE_MALFORMED: {exc.__class__.__name__}"])
    document["notes"] = [*document["notes"], note]
    return document


def retrieve_verify_file(
    bundle_path: Path,
    *,
    mode_contract: Path | None = None,
    plan_ref: str | None = None,
) -> dict[str, Any]:
    """The retrieval document for the Memory read bundle at *bundle_path*, verified here.

    The one entry for a tool that needs the current Plan revision in-process. It is the
    ``retrieve-verify`` command without the printing: the retrieval key comes from the mode
    contract, the rules from the bound projection, and operator events only from this host's
    own transcript (:func:`host_events`). No argument supplies an event, an instruction or
    an admission, so a caller-written document cannot verify. Only ``VERIFIED`` means there
    is a current revision; every other status is its own answer (``RETRIEVAL_EXIT``).

    Raises :class:`ProjectionUnreadable` when the bound projection cannot be read.
    """
    return _retrieve_document(
        bundle_path,
        mode_contract,
        plan_ref,
        load_schema(GRAPH_SCHEMA),
        load_schema(CANDIDATE_SCHEMA),
    )


def _retrieve_main(args: argparse.Namespace, schema: Any, candidate: Any) -> int:
    document = _retrieve_document(args.bundle, args.mode_contract, args.plan_ref, schema, candidate)
    # Escaped: a record may carry text with no UTF-8 form, and the verdict must still print.
    print(json.dumps(document, indent=2, sort_keys=True))
    return RETRIEVAL_EXIT[document["status"]]


def _admit_main(args: argparse.Namespace, schema: Any, candidate: Any) -> int:
    doc, errors = _read_json(args.file, "candidate")
    graph: Any = OMITTED
    if args.proposed_graph is not None and not errors:
        graph, errors = _read_json(args.proposed_graph, "proposed_graph")
    bundle: Any = OMITTED
    if args.predecessor_bundle is not None and not errors:
        bundle, errors = _read_json(args.predecessor_bundle, "predecessor_bundle")
    if errors:
        result = _refused([f"INPUT_UNREADABLE: {error}" for error in errors])
    else:
        host = host_binding()
        events, _note = host_events(host)
        result = admit(
            doc,
            graph,
            graph_schema=schema,
            candidate_schema=candidate,
            authority_model=load_payload(AUTHORITY_MODEL),
            workspace=args.workspace.resolve(),
            session_id=args.session_id,
            predecessor_bundle=bundle,
            session_events=events,
            key=_retrieval_key(None),
            agent_id=_plan_write().resolve_agent_id(),
            host=host,
            key_salt=args.key_salt,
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
        help="kept for callers: admission is always verified, and unverified is never exit 0",
    )
    admit_parser = sub.add_parser(
        "admit", help="verify the operator's grant and print the Memory admission arguments"
    )
    admit_parser.add_argument("--file", type=Path, required=True)
    admit_parser.add_argument("--proposed-graph", type=Path, default=None)
    admit_parser.add_argument("--predecessor-bundle", type=Path, default=None)
    admit_parser.add_argument("--workspace", type=Path, default=Path.cwd())
    admit_parser.add_argument("--session-id", default=None)
    admit_parser.add_argument(
        "--key-salt",
        default=None,
        help="re-emit under salted idempotency keys after Memory answered DUPLICATE for a key "
        "another record holds; readers ignore keys",
    )
    args = parser.parse_args(argv)
    try:
        schema, candidate = load_schema(GRAPH_SCHEMA), load_schema(CANDIDATE_SCHEMA)
        if args.command == "admit":
            return _admit_main(args, schema, candidate)
        if args.command == "retrieve-verify":
            return _retrieve_main(args, schema, candidate)
    except ProjectionUnreadable as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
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


# Qualification run; removed before this merges (see #2410).
