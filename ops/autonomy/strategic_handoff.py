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

Admission (campaign SPA-01, PR-4). A handoff is cut only from a revision whose admission was
verified in this process. A file is never proof: a retrieval document, a bare revision or a
candidate that a caller wrote is not admission evidence, and no path here prints an admission
as verified from one. ``build_handoff`` takes the verifier's own result,
``verification = (status, revision, admission)`` as ``strategic_views.verified_revision``
returns it, and cuts a handoff only when the status is ``VERIFIED``, the admission object is
``VERIFIED`` and names its manifest record, the revision is ``STRUCTURE_VALID`` and its graph
digest recomputes under the coverage rule the bound projection declares
(``GRAPH_DIGEST_UNBOUND`` where it declares none). Otherwise it refuses with
``REVISION_ADMISSION_UNVERIFIABLE`` followed by each specific sub-reason; a verifier status
other than ``VERIFIED`` is carried verbatim.

The verifier (``strategic_plan.retrieve_verify``) is not on this branch's base, so
``verified_revision`` returns ``ADMISSION_VERIFIER_UNAVAILABLE`` and the CLI refuses on every
input today. A bare revision (``--revision``) always refuses. Every reason is named and nothing
is written. An unreadable input (including JSON nested too deeply to decode) is an
``UNREADABLE`` reason, and an unreadable bound projection a ``PROJECTION_UNRESOLVED`` reason,
inside the same REFUSED envelope.

Authority ceiling. The ceiling is the issuer's statement of the most the receiver may do. It
grants nothing and cannot raise the recipient's own authority (``authority_effect: none``). No
authority-ceiling vocabulary is declared for the planner handoff (MODE ``plan_access`` says only
"authority ceiling"), and none is invented here, so the ceiling is carried as one object,
``{stated_by_issuer: <text>, check: "UNVERIFIED_NO_DECLARED_VOCABULARY"}``: the text is never
separated from the fact that nothing checked it.

What the handoff carries, for exactly one node and nothing else from the graph: the node's
statement (``goal``) and what it advances (``advances_toward``), ``scope``, the issuer's
acceptance criteria and authority ceiling, the causal context above, the transitive
``depends_on`` closure by ref only (``dependency_closure``), and its source (plan, revision,
graph digest, manifest record). ``--node`` given more than once is refused. It dispatches
nothing, starts no session and activates no other mode.

Usage: strategic_handoff.py handoff --bundle MEMORY_READ.json --node REF \\
           --acceptance-criteria AC.json --authority-ceiling TEXT
       strategic_handoff.py handoff --revision R.json ...   (always refused: no admission evidence)
Exit codes: 0 handoff assembled (admission VERIFIED in-process only), 1 refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402
import strategic_views  # noqa: E402

REVISION_ADMISSION_UNVERIFIABLE = (
    "REVISION_ADMISSION_UNVERIFIABLE: a handoff is cut only from an admitted Plan revision, and "
    "admission is shown only by verifying it in this process (strategic_plan.retrieve_verify "
    "on a Memory read bundle). A file that states an admission proves none"
)
ADMISSION_EVIDENCE_ABSENT = (
    "ADMISSION_EVIDENCE_ABSENT: a bare revision carries no admission evidence"
)
CEILING_UNVERIFIED = "UNVERIFIED_NO_DECLARED_VOCABULARY"
ADMISSION_VERIFIED = "VERIFIED_IN_PROCESS"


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


def _issuer_reasons(acceptance_criteria: Any, authority_ceiling: Any) -> list[str]:
    """What the issuer must supply explicitly; neither is ever inferred from the Plan."""
    reasons: list[str] = []
    if not _acceptance_valid(acceptance_criteria):
        reasons.append("ACCEPTANCE_CRITERIA_MISSING: a non-empty list of non-empty strings")
    if not isinstance(authority_ceiling, str) or not authority_ceiling.strip():
        reasons.append("AUTHORITY_CEILING_MISSING: the issuer must state it explicitly")
    return reasons


def _assemble_handoff(
    revision: Any,
    node_ref: Any,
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
    reasons += _issuer_reasons(acceptance_criteria, authority_ceiling)
    nodes = {node["ref"]: node for node in revision["nodes"]} if revision_valid else {}
    if revision_valid and not (isinstance(node_ref, str) and node_ref in nodes):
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
        # One object: the issuer's text never travels apart from the fact that nothing checked it.
        "authority_ceiling": {"stated_by_issuer": authority_ceiling, "check": CEILING_UNVERIFIED},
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
            "were supplied by the issuer, not derived from the Plan. The authority ceiling is "
            "the issuer's statement, checked against no vocabulary because none is declared. "
            "It grants nothing and cannot raise the recipient's own authority: the recipient "
            "acts only under the authority it already holds, which can only be narrower. This "
            "handoff confers no Strategic Authority and no permission."
        ),
    }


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
    node_ref: Any,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    *,
    verification: Any = None,
    graph: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The bounded handoff for *node_ref* from an admitted revision. Never writes.

    *verification* is ``(status, revision, admission)`` exactly as
    ``strategic_views.verified_revision`` returned it in this process; the revision is the one
    inside it and *revision* must then be None. Without it this always raises: a bare revision
    proves no admission. Raises one HandoffRefused naming every reason:
    REVISION_ADMISSION_UNVERIFIABLE and its sub-reasons first when admission is not shown (a
    verifier status is carried verbatim), then every structural reason, or PROJECTION_UNRESOLVED
    when the bound projection cannot be read. No other exception escapes for a projection fault.
    """
    sub_reasons: list[str] = []
    reasons: list[str] = []
    subject: Any = revision
    admission: Any = None
    status: Any = None
    if verification is None:
        sub_reasons.append(ADMISSION_EVIDENCE_ABSENT)
    elif not (isinstance(verification, tuple) and len(verification) == 3):
        sub_reasons.append("VERIFIER_RESULT_INVALID: not a (status, revision, admission) result")
        subject = None
    else:
        status, subject, admission = verification
        if revision is not None:
            sub_reasons.append(
                "REVISION_SOURCE_AMBIGUOUS: with a verifier result the revision is the one "
                "inside it; a second revision is not accepted"
            )
    admitted: dict[str, Any] | None = None
    handoff: dict[str, Any] | None = None
    try:
        graph = graph or strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
        candidate = candidate or strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
        if isinstance(verification, tuple) and len(verification) == 3:
            try:
                subject, admitted = strategic_views.require_verified(
                    status, subject, admission, {"graph": graph, "candidate": candidate}
                )
            except strategic_views.ViewsRefused as exc:
                sub_reasons.extend(exc.reasons)
            if admitted is not None and admitted["manifest_record_id"] is None:
                sub_reasons.append(
                    "MANIFEST_RECORD_MISSING: the admission names no manifest record"
                )
        if verification is not None and subject is None:
            # No revision came back from the verifier: only the issuer's inputs can be judged.
            reasons.extend(_issuer_reasons(acceptance_criteria, authority_ceiling))
        else:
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
                reasons.extend(reason for reason in exc.reasons if reason not in sub_reasons)
    except strategic_plan.ProjectionUnreadable as exc:
        reasons.append(f"PROJECTION_UNRESOLVED: {exc}")
    if sub_reasons:
        raise HandoffRefused(REVISION_ADMISSION_UNVERIFIABLE, *sub_reasons, *reasons)
    if reasons or handoff is None or admitted is None or not isinstance(subject, dict):
        raise HandoffRefused(*reasons)
    nodes = {node["ref"]: node for node in subject["nodes"]}
    handoff["advances_toward"] = [
        {"ref": ref, "kind": nodes[ref]["kind"], "statement": nodes[ref]["statement"]}
        if ref in nodes
        else {"ref": ref, "kind": "external_reference"}
        for ref in _walk(subject, node_ref, "advances")
    ]
    handoff["dependency_closure"] = _walk(subject, node_ref, "depends_on")
    handoff["admission_evidence"] = ADMISSION_VERIFIED
    handoff["source"]["manifest_record_id"] = admitted["manifest_record_id"]
    handoff["source"]["graph_digest_binding"] = strategic_views.VERIFIED
    return handoff


def _exactly_one(values: list[Any], flag: str) -> list[str]:
    if len(values) == 1:
        return []
    if flag == "--node":
        return [
            f"NODE_AMBIGUOUS: --node was given {len(values)} times; a handoff is for exactly "
            "one node"
        ]
    return [f"ARGUMENT_REPEATED: {flag} was given {len(values)} times; give it once"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_handoff.py")
    sub = parser.add_subparsers(dest="command", required=True)
    cut = sub.add_parser("handoff", help="bounded handoff for one node of an admitted revision")
    source = cut.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--bundle", type=Path, help="Memory read bundle; admission is verified in-process"
    )
    source.add_argument(
        "--revision", type=Path, help="a bare revision: always refused, it proves no admission"
    )
    cut.add_argument("--node", action="append", required=True)
    cut.add_argument("--acceptance-criteria", type=Path, action="append", required=True)
    cut.add_argument("--authority-ceiling", action="append", required=True)
    args = parser.parse_args(argv)
    reasons = [
        *_exactly_one(args.node, "--node"),
        *_exactly_one(args.acceptance_criteria, "--acceptance-criteria"),
        *_exactly_one(args.authority_ceiling, "--authority-ceiling"),
    ]
    handoff: dict[str, Any] | None = None
    try:
        if not reasons:
            criteria = json.loads(args.acceptance_criteria[0].read_text(encoding="utf-8"))
            revision, verification = None, None
            if args.bundle is not None:
                verification = strategic_views.verified_revision(
                    args.bundle, strategic_views.load_mode()
                )
            else:
                revision = json.loads(args.revision.read_text(encoding="utf-8"))
            handoff = build_handoff(
                revision,
                args.node[0],
                criteria,
                args.authority_ceiling[0],
                verification=verification,
            )
    except HandoffRefused as exc:
        reasons = exc.reasons
    except strategic_views.ViewsRefused as exc:
        reasons = [REVISION_ADMISSION_UNVERIFIABLE, *exc.reasons]
    except (OSError, ValueError, RecursionError) as exc:
        # RecursionError: JSON nested too deeply to decode is unreadable, not a crash. An input
        # that cannot be read proves no admission either.
        reasons = [REVISION_ADMISSION_UNVERIFIABLE, f"UNREADABLE: {exc.__class__.__name__}"]
    if handoff is None:
        print(json.dumps({"status": "REFUSED", "reasons": reasons}, indent=2, sort_keys=True))
        return 1
    print(
        json.dumps(
            {"status": "ASSEMBLED", "handoff": handoff, "authority_effect": "none"},
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
