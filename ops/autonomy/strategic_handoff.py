#!/usr/bin/env python3
"""Scoped downstream execution projection: one Plan node -> a bounded handoff (FP-1 S5a).

FP-1 outcome 5 (MC-A330, MC-A444). Coding agents get a "bounded handoff only (goal, scope,
acceptance criteria, authority ceiling)" (``governance/planner-mode/MODE.yaml``
``plan_access.coding_agents``). Strategy flows down through scoped projections; authority does
not flow up (founder-promotion 07:83-91).

``_assemble_handoff`` assembles that handoff for one node of the verified Plan revision:

- from the Plan: ``goal`` (the node's statement), ``scope`` (the revision's scope) and
  ``causal_context`` (every relation touching the node, with the statement of each local end so
  the receiver knows why, 07:91; an external end stays a reference);
- from the issuer, explicitly: ``acceptance_criteria`` and ``authority_ceiling``. The admitted
  Plan graph schema carries neither (nodes have ref, kind, statement, evidence_refs only), so
  they are never inferred from the Plan and the handoff refuses without them.

The revision must be a structurally valid Plan graph (``strategic_plan.check_graph``; a revision
candidate is refused there).

Admission (campaign SPA-01, PR-4). A handoff is cut only from a revision whose admission was
verified in this process. A file is never proof: a retrieval document, a bare revision or a
candidate that a caller wrote is not admission evidence, and no path here prints an admission
as verified from one. ``strategic_views.verified_revision`` verifies the Memory read bundle with
``strategic_plan.retrieve_verify_file`` and mints a private result only when the retrieval is
``VERIFIED``; ``build_handoff`` and ``_assemble_handoff`` take that result and nothing else (a
caller-built status, revision and admission are refused, ``VERIFIER_RESULT_NOT_MINTED``). They
also require an admission object that is ``VERIFIED`` and names its manifest record, and a
revision that is the content of the graph digest the retrieval names
(``GRAPH_DIGEST_MISMATCH``). Otherwise the refusal is ``REVISION_ADMISSION_UNVERIFIABLE``
followed by each specific sub-reason; a retrieval status other than ``VERIFIED`` is carried
verbatim with the retrieval's own reasons.

A handoff cut from a revision under a withdrawn one says so: ``plan_reading`` carries the
retrieval's ``withdrawn`` and ``warnings`` as emitted, not interpreted.

A bare revision (``--revision``) always refuses. Every reason is named and nothing is written.
An unreadable input (including JSON nested too deeply to decode) is an ``UNREADABLE`` reason
inside the same REFUSED envelope. Nothing reads ``VERIFIED``, so no handoff is cut, until
Quantum-L9/.github declares the rules ``strategic_plan.admission_rule_reasons`` names.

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
graph digest, manifest record) with its ``plan_reading``. ``--node`` given more than once is
refused. It dispatches nothing, starts no session and activates no other mode.

Campaign. ``--campaign ID`` names the campaign the node is handed to, and adds one decision line
that ties that campaign to this node (``planner_state.plan_ref_line``). The commissioned session
records it in its own State record with ``session_state.py note --decision``, and
``planner_state.py snapshot`` reads it back as ``plan_refs``. Nothing is written here and State
is not read, so whether the campaign exists is not checked (``check: NOT_READ_FROM_STATE``).

Usage: strategic_handoff.py handoff --bundle MEMORY_READ.json --node REF \\
           --acceptance-criteria AC.json --authority-ceiling TEXT [--campaign ID]
       strategic_handoff.py handoff --revision R.json ...   (always refused: no admission evidence)
An option given twice is refused and options cannot be abbreviated.

Exit codes:
  0   handoff assembled, admission VERIFIED in-process only.
  1   refused: a REFUSED envelope names every reason.
  2   the bound projection is unreadable, so no bundle can be verified (status UNRESOLVED).
  64  usage error (unknown, missing or abbreviated option); argparse prints usage to stderr.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import planner_state  # noqa: E402
import strategic_plan  # noqa: E402
import strategic_views  # noqa: E402

REVISION_ADMISSION_UNVERIFIABLE = (
    "REVISION_ADMISSION_UNVERIFIABLE: a handoff is cut only from an admitted Plan revision, and "
    "admission is shown only by verifying it in this process "
    "(strategic_plan.retrieve_verify_file on a Memory read bundle). A file that states an "
    "admission proves none"
)
ADMISSION_EVIDENCE_ABSENT = (
    "ADMISSION_EVIDENCE_ABSENT: a bare revision carries no admission evidence"
)
CEILING_UNVERIFIED = "UNVERIFIED_NO_DECLARED_VOCABULARY"
ADMISSION_VERIFIED = "VERIFIED_IN_PROCESS"
CAMPAIGN_UNCHECKED = "NOT_READ_FROM_STATE"
#: The campaign ids State's participants bind (session_state.py ``_CAMPAIGN_ID``).
_CAMPAIGN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,149}")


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


def _campaign(campaign: Any, source: dict[str, Any]) -> dict[str, str]:
    """The campaign a node is handed to, with the line that records which node it serves."""
    if (
        not isinstance(campaign, str)
        or not _CAMPAIGN_ID.fullmatch(campaign)
        or ".." in campaign  # as session_state.py refuses it
    ):
        raise HandoffRefused("CAMPAIGN_INVALID: not a campaign id")
    try:
        line = planner_state.plan_ref_line(
            source["revision_ref"],
            source["node_ref"],
            source["graph_digest"],
            f"planner handoff, Memory manifest {source['manifest_record_id']}",
        )
    except ValueError as exc:
        raise HandoffRefused(f"CAMPAIGN_LINK_UNREADABLE: {exc}") from exc
    return {"campaign": campaign, "check": CAMPAIGN_UNCHECKED, "decision_line": line}


def _structural_reasons(
    revision: Any,
    node_ref: Any,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    graph: dict[str, Any],
    candidate: dict[str, Any],
) -> list[str]:
    """Every structural reason these inputs would be refused for. Builds nothing.

    The node is looked up only when the revision is a structurally valid Plan graph.
    """
    findings = strategic_views.check_structure(revision, graph, candidate)
    revision_valid = not findings
    reasons: list[str] = []
    if findings:
        reasons.append("REVISION_INVALID: " + "; ".join(findings))
    reasons += _issuer_reasons(acceptance_criteria, authority_ceiling)
    refs = {node["ref"] for node in revision["nodes"]} if revision_valid else set()
    if revision_valid and not (isinstance(node_ref, str) and node_ref in refs):
        reasons.append(f"NODE_NOT_FOUND: {node_ref!r} is not a node of this revision")
    return reasons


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


def _assemble_handoff(
    verification: Any,
    node_ref: Any,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    *,
    campaign: Any = None,
    graph: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The bounded handoff for *node_ref* of the verified revision. Never writes.

    The only function here that builds a handoff, and it builds one only from *verification*,
    the result ``strategic_views.verified_revision`` returned in this process: a bare revision
    or a caller-built result is refused before anything is assembled, so the
    ``VERIFIED_IN_PROCESS`` stamp is written from that type and nothing else. Raises one
    HandoffRefused naming every reason: REVISION_ADMISSION_UNVERIFIABLE and its sub-reasons
    first when admission is not shown, then every structural reason, or PROJECTION_UNRESOLVED
    when the bound projection cannot be read.
    """
    sub_reasons: list[str] = []
    reasons: list[str] = []
    subject: dict[str, Any] | None = None
    admitted: dict[str, Any] | None = None
    try:
        graph = graph or strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
        candidate = candidate or strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
        try:
            subject, admitted = strategic_views.require_verified(
                verification, {"graph": graph, "candidate": candidate}
            )
        except strategic_views.ViewsRefused as exc:
            sub_reasons.extend(exc.reasons)
        if admitted is not None and admitted["manifest_record_id"] is None:
            sub_reasons.append("MANIFEST_RECORD_MISSING: the admission names no manifest record")
        if subject is not None:
            reasons = _structural_reasons(
                subject, node_ref, acceptance_criteria, authority_ceiling, graph, candidate
            )
        else:
            # Admission was not shown. A revision that came back with the refusal is still
            # judged structurally so every reason is named; nothing is assembled from it.
            claimed = strategic_views.claimed_revision(verification)
            named = (
                _structural_reasons(
                    claimed, node_ref, acceptance_criteria, authority_ceiling, graph, candidate
                )
                if claimed is not None
                else _issuer_reasons(acceptance_criteria, authority_ceiling)
            )
            reasons = [reason for reason in named if reason not in sub_reasons]
    except strategic_plan.ProjectionUnreadable as exc:
        reasons.append(f"PROJECTION_UNRESOLVED: {exc}")
    if sub_reasons:
        raise HandoffRefused(REVISION_ADMISSION_UNVERIFIABLE, *sub_reasons, *reasons)
    if reasons or subject is None or admitted is None:
        raise HandoffRefused(*reasons)
    nodes = {node["ref"]: node for node in subject["nodes"]}
    node = nodes[node_ref]
    context = []
    for rel in subject["relations"]:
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
    source = {
        "plan_ref": subject["plan_ref"],
        "revision_ref": subject["revision_ref"],
        "graph_digest": subject["graph_digest"],
        "graph_digest_binding": strategic_views.VERIFIED,
        "manifest_record_id": admitted["manifest_record_id"],
        "node_ref": node_ref,
        "node_kind": node["kind"],
    }
    return {
        "schema": "l9.planner-bounded-handoff/v1",
        "goal": node["statement"],
        "advances_toward": [
            {"ref": ref, "kind": nodes[ref]["kind"], "statement": nodes[ref]["statement"]}
            if ref in nodes
            else {"ref": ref, "kind": "external_reference"}
            for ref in _walk(subject, node_ref, "advances")
        ],
        "scope": subject["scope"],
        "acceptance_criteria": list(acceptance_criteria),
        # One object: the issuer's text never travels apart from the fact that nothing checked it.
        "authority_ceiling": {"stated_by_issuer": authority_ceiling, "check": CEILING_UNVERIFIED},
        "causal_context": context,
        "dependency_closure": _walk(subject, node_ref, "depends_on"),
        "admission_evidence": ADMISSION_VERIFIED,
        "plan_reading": admitted["plan_reading"],
        "source": source,
        **({} if campaign is None else {"campaign": _campaign(campaign, source)}),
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


def build_handoff(
    revision: Any,
    node_ref: Any,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    *,
    verification: Any = None,
    campaign: Any = None,
    graph: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The bounded handoff for *node_ref* from an admitted revision. Never writes.

    *verification* is the result ``strategic_views.verified_revision`` returned in this
    process; the revision is the one inside it and *revision* must then be None. Without it
    this always raises: a bare revision proves no admission, whatever it says. Raises one
    HandoffRefused naming every reason (see ``_assemble_handoff``). No other exception escapes
    for a projection fault.
    """
    if verification is not None and revision is None:
        return _assemble_handoff(
            verification,
            node_ref,
            acceptance_criteria,
            authority_ceiling,
            campaign=campaign,
            graph=graph,
            candidate=candidate,
        )
    sub_reason = (
        ADMISSION_EVIDENCE_ABSENT
        if verification is None
        else "REVISION_SOURCE_AMBIGUOUS: with a verifier result the revision is the one inside "
        "it; a second revision is not accepted"
    )
    try:
        reasons = _structural_reasons(
            revision,
            node_ref,
            acceptance_criteria,
            authority_ceiling,
            graph or strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
            candidate or strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
        )
    except strategic_plan.ProjectionUnreadable as exc:
        reasons = [f"PROJECTION_UNRESOLVED: {exc}"]
    raise HandoffRefused(REVISION_ADMISSION_UNVERIFIABLE, sub_reason, *reasons)


def _exactly_one(values: list[Any], flag: str) -> list[str]:
    if flag == "--node" and len(values) != 1:
        return [
            f"NODE_AMBIGUOUS: --node was given {len(values)} times; a handoff is for exactly "
            "one node"
        ]
    return strategic_views.given_once(values, flag)


def main(argv: list[str] | None = None) -> int:
    parser = strategic_views.UsageParser(prog="strategic_handoff.py")
    sub = parser.add_subparsers(dest="command", required=True)
    cut = sub.add_parser("handoff", help="bounded handoff for one node of an admitted revision")
    source = cut.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--bundle",
        type=Path,
        action="append",
        help="Memory read bundle; admission is verified in-process",
    )
    source.add_argument(
        "--revision",
        type=Path,
        action="append",
        help="a bare revision: always refused, it proves no admission",
    )
    cut.add_argument("--node", action="append", required=True)
    cut.add_argument("--acceptance-criteria", type=Path, action="append", required=True)
    cut.add_argument("--authority-ceiling", action="append", required=True)
    cut.add_argument("--campaign", action="append", help="the campaign this node is handed to")
    args = parser.parse_args(argv)
    reasons = [
        *strategic_views.given_once(args.bundle, "--bundle"),
        *strategic_views.given_once(args.revision, "--revision"),
        *_exactly_one(args.node, "--node"),
        *_exactly_one(args.acceptance_criteria, "--acceptance-criteria"),
        *_exactly_one(args.authority_ceiling, "--authority-ceiling"),
        *strategic_views.given_once(args.campaign, "--campaign"),
    ]
    handoff: dict[str, Any] | None = None
    try:
        if not reasons:
            criteria = json.loads(args.acceptance_criteria[0].read_text(encoding="utf-8"))
            revision, verification = None, None
            if args.bundle is not None:
                try:
                    verification = strategic_views.verified_revision(
                        args.bundle[0], strategic_views.MODE_PATH
                    )
                except strategic_views.ViewsRefused as exc:
                    raise HandoffRefused(
                        REVISION_ADMISSION_UNVERIFIABLE,
                        *exc.reasons,
                        *_issuer_reasons(criteria, args.authority_ceiling[0]),
                    ) from exc
            else:
                revision = json.loads(args.revision[0].read_text(encoding="utf-8"))
            handoff = build_handoff(
                revision,
                args.node[0],
                criteria,
                args.authority_ceiling[0],
                verification=verification,
                campaign=args.campaign[0] if args.campaign else None,
            )
    except HandoffRefused as exc:
        reasons = exc.reasons
    except strategic_plan.ProjectionUnreadable as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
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
