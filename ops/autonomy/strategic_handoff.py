#!/usr/bin/env python3
"""Scoped downstream execution projection: one Plan node -> a bounded handoff (FP-1 S5a).

FP-1 outcome 5 (MC-A330, MC-A444). Coding agents get a "bounded handoff only (goal, scope,
acceptance criteria, authority ceiling)" (``governance/planner-mode/MODE.yaml``
``plan_access.coding_agents``). Strategy flows down through scoped projections; authority does
not flow up (founder-promotion 07:83-91).

``_assemble_handoff`` assembles that handoff for one node of a Strategic Plan revision:

- from the Plan: ``goal`` (the node's statement), ``scope`` (the revision's scope) and
  ``causal_context`` (every relation touching the node, with the statement of each local end so
  the receiver knows why, 07:91; an external end stays a reference);
- from the issuer, explicitly: ``acceptance_criteria`` and ``authority_ceiling``. The admitted
  Plan graph schema carries neither (nodes have ref, kind, statement, evidence_refs only), so
  they are never inferred from the Plan and the handoff refuses without them.

The revision must be ``STRUCTURE_VALID`` under ``strategic_plan.check_graph`` (a revision
candidate is refused there).

Admission evidence (campaign SPA-01, PR-4). A handoff is cut only from an admitted revision, and
the only admission evidence is the ``l9.strategic-plan-retrieval/v1`` document that
``strategic_plan.py retrieve-verify`` produces (``--retrieval``). ``build_handoff`` cuts a
handoff when all of these hold, and otherwise refuses with ``REVISION_ADMISSION_UNVERIFIABLE``
followed by each specific sub-reason:

- the document's status is ``VERIFIED`` (``PROVEN_ABSENT``, a failed, denied or ambiguous
  retrieval, and a rejected one all refuse);
- its ``admission`` block is ``VERIFIED``. A retrieval is assembled from Memory records alone,
  and a manifest cites the operator instruction that admitted it by host, session and record
  reference, so a session that cannot resolve that record can report the admission only as
  ``RECORDED``. That is accepted only with an explicit ``--accept-recorded-admission``, and the
  handoff is then stamped ``admission_evidence: RECORDED_NOT_REVERIFIED``;
- the document names its manifest record and agrees with its revision on plan, revision and
  graph digest.

A bare revision file (``--revision``, no retrieval evidence) and a revision candidate still
refuse. Every reason is named and nothing is written: the admission, revision,
acceptance-criteria and authority-ceiling checks are judged independently, and the node is
looked up only in a ``STRUCTURE_VALID`` revision (an invalid one has no trusted node set). An
unreadable input (including JSON nested too deeply to decode) is an ``UNREADABLE`` reason, and
an unreadable bound projection a ``PROJECTION_UNRESOLVED`` reason, inside the same REFUSED
envelope.

Authority ceiling. The ceiling is the issuer's statement of the most the receiver may do. It
confers nothing (``authority_effect: none``): the receiver's own authority can only be narrower.
No authority-ceiling vocabulary is declared for the planner handoff (MODE ``plan_access`` says
only "authority ceiling"), so a stated ceiling is carried as text and stamped
``authority_ceiling_check: UNVERIFIED_NO_DECLARED_VOCABULARY``. The check turns on by
declaration, not by a code change: when ``governance/planner-mode/MODE.yaml`` declares
``plan_access.handoff_authority_ceiling`` with a ``vocabulary_ref`` and a list of ``actions``,
the ceiling must be a JSON object mapping exactly those actions to booleans, and a ceiling
outside that vocabulary refuses (``AUTHORITY_CEILING_NOT_IN_VOCABULARY``).

What the handoff carries, for one node and nothing else from the graph: the node's statement
(``goal``) and what it advances (``advances_toward``), ``scope``, the issuer's acceptance
criteria and authority ceiling, the causal context above, the transitive ``depends_on`` closure
by ref only (``dependency_closure``), and its source (plan, revision, graph digest, manifest
record). It dispatches nothing, starts no session and activates no other mode.

Usage: strategic_handoff.py handoff --retrieval VERIFIED_REVISION.json --node REF \
           --acceptance-criteria AC.json --authority-ceiling TEXT [--accept-recorded-admission]
       strategic_handoff.py handoff --revision R.json ...   (always refused: no admission evidence)
Exit codes: 0 handoff assembled, 1 refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - interpreter without PyYAML
    print(json.dumps({"status": "REFUSED", "reasons": ["INTERPRETER_UNRESOLVED: PyYAML"]}))
    sys.exit(1)

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MODE_PATH = REPO / "governance/planner-mode/MODE.yaml"
RETRIEVAL_SCHEMA = "l9.strategic-plan-retrieval/v1"

REVISION_ADMISSION_UNVERIFIABLE = (
    "REVISION_ADMISSION_UNVERIFIABLE: a handoff is cut only from an admitted Plan revision, and "
    "the only admission evidence is a VERIFIED l9.strategic-plan-retrieval/v1 document with a "
    "verified admission (strategic_plan.py retrieve-verify)"
)
CEILING_UNVERIFIED = "UNVERIFIED_NO_DECLARED_VOCABULARY"
CEILING_CHECKED = "CHECKED_AGAINST_DECLARED_VOCABULARY"
ADMISSION_VERIFIED = "VERIFIED"
ADMISSION_RECORDED = "RECORDED_NOT_REVERIFIED"
RECEIVER_AUTHORITY = (
    "This handoff confers no authority. The ceiling is an upper bound stated by the issuer; the "
    "receiver acts only under its own authority, which can only be narrower."
)
#: ``build_handoff`` reads the declared ceiling vocabulary from MODE unless one is passed.
FROM_MODE: Any = object()


class HandoffRefused(Exception):
    """The handoff cannot be built; ``reasons`` names every reason, the message joins them."""

    def __init__(self, *reasons: str) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


def _acceptance_valid(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, str) and item.strip() for item in value)
    )


def _assemble_handoff(
    revision: Any,
    node_ref: str,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    *,
    graph: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The bounded handoff for *node_ref*, without the admission check. Never writes.

    Private: it does not verify that *revision* is admitted. Use ``build_handoff``.
    Raises one HandoffRefused naming every structural reason found; the node is looked up only
    when the revision is ``STRUCTURE_VALID``.
    """
    graph = graph or strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
    candidate = candidate or strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
    verdict = strategic_plan.check_graph(revision, graph, candidate)
    revision_valid = verdict["status"] == "STRUCTURE_VALID"
    reasons: list[str] = []
    if not revision_valid:
        reasons.append("REVISION_INVALID: " + "; ".join(verdict["findings"]))
    if not _acceptance_valid(acceptance_criteria):
        reasons.append("ACCEPTANCE_CRITERIA_MISSING: a non-empty list of non-empty strings")
    if not isinstance(authority_ceiling, str) or not authority_ceiling.strip():
        reasons.append("AUTHORITY_CEILING_MISSING: the issuer must state it explicitly")
    nodes = {node["ref"]: node for node in revision["nodes"]} if revision_valid else {}
    if revision_valid and node_ref not in nodes:
        reasons.append(f"NODE_NOT_FOUND: {node_ref!r} is not a node of this revision")
    if reasons:
        raise HandoffRefused(*reasons)
    criteria = list(acceptance_criteria)
    node = nodes[node_ref]
    context = []
    for rel in revision["relations"]:
        ends = (rel["source_ref"], rel["target_ref"], rel.get("hypothesis_ref"))
        if node_ref not in ends:
            continue
        item: dict[str, Any] = {
            "relation": rel["relation"],
            "source_ref": rel["source_ref"],
            "target_ref": rel["target_ref"],
        }
        if "hypothesis_ref" in rel:
            item["hypothesis_ref"] = rel["hypothesis_ref"]
        item["statements"] = {
            ref: nodes[ref]["statement"]
            for ref in ends
            if ref is not None and ref != node_ref and ref in nodes
        }
        context.append(item)
    return {
        "schema": "l9.planner-bounded-handoff/v1",
        "goal": node["statement"],
        "scope": revision["scope"],
        "acceptance_criteria": criteria,
        "authority_ceiling": authority_ceiling,
        "causal_context": context,
        "source": {
            "plan_ref": revision["plan_ref"],
            "revision_ref": revision["revision_ref"],
            "graph_digest": revision["graph_digest"],
            "node_ref": node_ref,
            "node_kind": node["kind"],
        },
        "authority_effect": "none",
        "claim": (
            "A read-only projection of one Plan node. Acceptance criteria and authority ceiling "
            "were supplied by the issuer, not derived from the Plan. Confers no Strategic "
            "Authority and no permission: the stated ceiling is an upper bound, not a grant."
        ),
    }


def declared_ceiling_vocabulary(path: Path | None = None) -> dict[str, Any] | None:
    """MODE ``plan_access.handoff_authority_ceiling``, or None when MODE declares none.

    A declaration that is present but malformed, or a MODE that cannot be read, is refused: a
    declared vocabulary never silently degrades to an unchecked ceiling.
    """
    try:
        mode = yaml.safe_load((path or MODE_PATH).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise HandoffRefused(f"MODE_CONTRACT_UNREADABLE: {exc.__class__.__name__}") from exc
    access = mode.get("plan_access") if isinstance(mode, dict) else None
    if not isinstance(access, dict):
        raise HandoffRefused("MODE_CONTRACT_UNREADABLE: plan_access is not a mapping")
    declared = access.get("handoff_authority_ceiling")
    if declared is None:
        return None
    actions = declared.get("actions") if isinstance(declared, dict) else None
    if (
        not isinstance(declared, dict)
        or not isinstance(declared.get("vocabulary_ref"), str)
        or not declared["vocabulary_ref"].strip()
        or not isinstance(actions, list)
        or not actions
        or not all(isinstance(item, str) and item.strip() for item in actions)
        or len(set(actions)) != len(actions)
    ):
        raise HandoffRefused(
            "AUTHORITY_CEILING_VOCABULARY_UNREADABLE: MODE plan_access.handoff_authority_ceiling "
            "needs a vocabulary_ref and a non-empty list of distinct actions"
        )
    return {"vocabulary_ref": declared["vocabulary_ref"], "actions": list(actions)}


def _check_ceiling(
    authority_ceiling: Any, vocabulary: dict[str, Any] | None
) -> tuple[Any, str, list[str]]:
    """``(ceiling to carry, check stamp, reasons)`` for a stated ceiling."""
    if vocabulary is None or not isinstance(authority_ceiling, str):
        # A missing ceiling is named by the structural check (AUTHORITY_CEILING_MISSING).
        return authority_ceiling, CEILING_UNVERIFIED, []
    try:
        stated = json.loads(authority_ceiling)
    except (ValueError, RecursionError):
        stated = None
    actions = vocabulary["actions"]
    if (
        not isinstance(stated, dict)
        or sorted(stated) != sorted(actions)
        or not all(isinstance(value, bool) for value in stated.values())
    ):
        return (
            authority_ceiling,
            CEILING_UNVERIFIED,
            [
                f"AUTHORITY_CEILING_NOT_IN_VOCABULARY: {vocabulary['vocabulary_ref']} needs a "
                f"JSON object mapping exactly {', '.join(actions)} to true or false"
            ],
        )
    return {action: stated[action] for action in actions}, CEILING_CHECKED, []


def _admission_evidence(
    retrieval: Any, revision: Any, accept_recorded_admission: bool
) -> tuple[list[str], str | None]:
    """``(sub-reasons, admission evidence stamp)``; no sub-reason means admission is shown."""
    if retrieval is None:
        return [
            "RETRIEVAL_EVIDENCE_ABSENT: a bare revision carries no admission evidence; pass the "
            f"{RETRIEVAL_SCHEMA} document"
        ], None
    reasons: list[str] = []
    if revision is not None:
        reasons.append(
            "REVISION_SOURCE_AMBIGUOUS: with retrieval evidence the revision is the one inside "
            "it; a second revision is not accepted"
        )
    if not isinstance(retrieval, dict) or retrieval.get("schema") != RETRIEVAL_SCHEMA:
        return [*reasons, f"RETRIEVAL_DOCUMENT_INVALID: not a {RETRIEVAL_SCHEMA} document"], None
    status = retrieval.get("status")
    if status != "VERIFIED":
        reasons.append(f"RETRIEVAL_NOT_VERIFIED: retrieval status is {status!r}")
    admission = retrieval.get("admission")
    admitted = admission.get("status") if isinstance(admission, dict) else None
    stamp: str | None = None
    if admitted == "VERIFIED":
        stamp = ADMISSION_VERIFIED
    elif admitted == "RECORDED" and accept_recorded_admission:
        stamp = ADMISSION_RECORDED
    elif admitted == "RECORDED":
        reasons.append(
            "ADMISSION_RECORDED_NOT_REVERIFIED: the manifest cites an operator instruction that "
            "this retrieval did not resolve; verify it (retrieve-verify --verify-admission) or "
            "pass --accept-recorded-admission to cut a handoff stamped RECORDED_NOT_REVERIFIED"
        )
    else:
        reasons.append(f"ADMISSION_NOT_VERIFIED: admission status is {admitted!r}")
    record = retrieval.get("manifest_record")
    record_id = record.get("record_id") if isinstance(record, dict) else None
    if not isinstance(record_id, str) or not record_id.strip():
        reasons.append("MANIFEST_RECORD_MISSING: the retrieval names no manifest record")
    inner = retrieval.get("revision")
    if isinstance(inner, dict):
        differs = [
            key
            for key in ("plan_ref", "revision_ref", "graph_digest")
            if retrieval.get(key) != inner.get(key)
        ]
        if differs:
            reasons.append(
                "RETRIEVAL_IDENTITY_MISMATCH: the document and its revision disagree on "
                + ", ".join(differs)
            )
    return reasons, stamp


def _walk(revision: dict[str, Any], start: str, relation: str) -> list[str]:
    """Refs reached from *start* along *relation* (source to target), transitively, sorted."""
    reached: set[str] = set()
    frontier = [start]
    while frontier:
        at = frontier.pop()
        for rel in revision["relations"]:
            found = rel["target_ref"]
            if rel["relation"] == relation and rel["source_ref"] == at and found not in reached:
                reached.add(found)
                frontier.append(found)
    reached.discard(start)
    return sorted(reached)


def build_handoff(
    revision: Any,
    node_ref: str,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    *,
    retrieval: Any = None,
    accept_recorded_admission: bool = False,
    ceiling_vocabulary: Any = FROM_MODE,
    graph: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The bounded handoff for *node_ref* from an admitted revision. Never writes.

    *retrieval* is the ``l9.strategic-plan-retrieval/v1`` document; the revision is the one
    inside it and *revision* must then be None. Without *retrieval* this always raises: a bare
    revision proves no admission. Raises one HandoffRefused naming every reason:
    REVISION_ADMISSION_UNVERIFIABLE and its sub-reasons first when admission is not shown, then
    every structural reason, an authority ceiling outside a declared vocabulary, or
    PROJECTION_UNRESOLVED when the bound projection cannot be read. No other exception escapes
    for a projection fault.
    """
    sub_reasons, stamp = _admission_evidence(retrieval, revision, accept_recorded_admission)
    reasons = [REVISION_ADMISSION_UNVERIFIABLE, *sub_reasons] if sub_reasons else []
    subject = retrieval.get("revision") if isinstance(retrieval, dict) else revision
    handoff: dict[str, Any] | None = None
    try:
        handoff = _assemble_handoff(
            subject,
            node_ref,
            acceptance_criteria,
            authority_ceiling,
            graph=graph,
            candidate=candidate,
        )
    except HandoffRefused as exc:
        reasons.extend(exc.reasons)
    except strategic_plan.ProjectionUnreadable as exc:
        reasons.append(f"PROJECTION_UNRESOLVED: {exc}")
    carried, check, vocabulary = authority_ceiling, CEILING_UNVERIFIED, None
    try:
        vocabulary = (
            declared_ceiling_vocabulary() if ceiling_vocabulary is FROM_MODE else ceiling_vocabulary
        )
        carried, check, ceiling_reasons = _check_ceiling(authority_ceiling, vocabulary)
        reasons.extend(ceiling_reasons)
    except HandoffRefused as exc:
        reasons.extend(exc.reasons)
    if (
        reasons
        or handoff is None
        or not isinstance(retrieval, dict)
        or not isinstance(subject, dict)
    ):
        raise HandoffRefused(*reasons)
    nodes = {node["ref"]: node for node in subject["nodes"]}
    handoff["advances_toward"] = [
        {"ref": ref, "kind": nodes[ref]["kind"], "statement": nodes[ref]["statement"]}
        if ref in nodes
        else {"ref": ref, "kind": "external_reference"}
        for ref in _walk(subject, node_ref, "advances")
    ]
    handoff["dependency_closure"] = _walk(subject, node_ref, "depends_on")
    handoff["authority_ceiling"] = carried
    handoff["authority_ceiling_check"] = check
    handoff["authority_ceiling_vocabulary"] = vocabulary["vocabulary_ref"] if vocabulary else None
    handoff["admission_evidence"] = stamp
    handoff["receiver_authority"] = RECEIVER_AUTHORITY
    handoff["source"]["manifest_record_id"] = retrieval["manifest_record"]["record_id"]
    handoff["source"]["graph_digest_binding"] = retrieval.get("graph_digest_binding", "UNVERIFIED")
    return handoff


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_handoff.py")
    sub = parser.add_subparsers(dest="command", required=True)
    cut = sub.add_parser("handoff", help="bounded handoff for one node of an admitted revision")
    source = cut.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--retrieval", type=Path, help="the retrieve-verify document (admission evidence)"
    )
    source.add_argument(
        "--revision", type=Path, help="a bare revision: always refused, it proves no admission"
    )
    cut.add_argument("--node", required=True)
    cut.add_argument("--acceptance-criteria", type=Path, required=True)
    cut.add_argument("--authority-ceiling", required=True)
    cut.add_argument("--accept-recorded-admission", action="store_true")
    args = parser.parse_args(argv)
    try:
        criteria = json.loads(args.acceptance_criteria.read_text(encoding="utf-8"))
        path = args.retrieval or args.revision
        document = json.loads(path.read_text(encoding="utf-8"))
        handoff = build_handoff(
            None if args.retrieval else document,
            args.node,
            criteria,
            args.authority_ceiling,
            retrieval=document if args.retrieval else None,
            accept_recorded_admission=args.accept_recorded_admission,
        )
    except HandoffRefused as exc:
        reasons = exc.reasons
    except (OSError, ValueError, RecursionError) as exc:
        # RecursionError: JSON nested too deeply to decode is unreadable, not a crash. An input
        # that cannot be read proves no admission either.
        reasons = [REVISION_ADMISSION_UNVERIFIABLE, f"UNREADABLE: {exc.__class__.__name__}"]
    else:
        print(
            json.dumps(
                {"status": "ASSEMBLED", "handoff": handoff, "authority_effect": "none"},
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    print(json.dumps({"status": "REFUSED", "reasons": reasons}, indent=2, sort_keys=True))
    return 1


if __name__ == "__main__":
    sys.exit(main())
