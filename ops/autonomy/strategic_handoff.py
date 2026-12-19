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
candidate is refused there). Every public entry point -- ``build_handoff`` and ``handoff`` (the
CLI) -- always refuses today: a handoff may only be cut from an admitted revision, and no
admission can be verified while the first Plan revision and the Strategic Authority grant are
Founder-reserved slots left empty (MC-A359 (b)). Each names every reason and writes nothing:
the revision, acceptance-criteria and authority-ceiling checks are judged independently, and the
node is looked up only in a ``STRUCTURE_VALID`` revision (an invalid one has no trusted node set).
An unreadable input (including JSON nested too deeply to decode) is an ``UNREADABLE`` reason, and
an unreadable bound projection a ``PROJECTION_UNRESOLVED`` reason, inside the same REFUSED
envelope.

Usage: strategic_handoff.py handoff --revision R.json --node REF \
           --acceptance-criteria AC.json --authority-ceiling TEXT
Exit codes: 1 refused (always, today).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402

REVISION_ADMISSION_UNVERIFIABLE = (
    "REVISION_ADMISSION_UNVERIFIABLE: a handoff is cut only from an admitted Plan revision; the "
    "first revision and the Strategic Authority grant are Founder-reserved and unset, so no "
    "admission can be verified (strategic_plan.py admit refuses)"
)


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
            "Authority and no permission beyond the stated ceiling."
        ),
    }


def build_handoff(
    revision: Any,
    node_ref: str,
    acceptance_criteria: Any,
    authority_ceiling: Any,
    *,
    graph: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The bounded handoff for *node_ref* from an admitted revision. Never writes.

    Always raises HandoffRefused today: no revision admission can be verified, so
    REVISION_ADMISSION_UNVERIFIABLE is the first reason, followed by every structural reason
    the inputs would also be refused for, or PROJECTION_UNRESOLVED when the bound projection
    cannot be read. No other exception escapes for a projection fault.
    """
    reasons = [REVISION_ADMISSION_UNVERIFIABLE]
    try:
        _assemble_handoff(
            revision,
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
    raise HandoffRefused(*reasons)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_handoff.py")
    sub = parser.add_subparsers(dest="command", required=True)
    cut = sub.add_parser("handoff", help="bounded handoff for one Plan node (refused today)")
    cut.add_argument("--revision", type=Path, required=True)
    cut.add_argument("--node", required=True)
    cut.add_argument("--acceptance-criteria", type=Path, required=True)
    cut.add_argument("--authority-ceiling", required=True)
    args = parser.parse_args(argv)
    reasons = [REVISION_ADMISSION_UNVERIFIABLE]
    try:
        revision = json.loads(args.revision.read_text(encoding="utf-8"))
        criteria = json.loads(args.acceptance_criteria.read_text(encoding="utf-8"))
        build_handoff(revision, args.node, criteria, args.authority_ceiling)
    except HandoffRefused as exc:
        reasons = exc.reasons
    except (OSError, ValueError, RecursionError) as exc:
        # RecursionError: JSON nested too deeply to decode is unreadable, not a crash.
        reasons.append(f"UNREADABLE: {exc.__class__.__name__}")
    print(json.dumps({"status": "REFUSED", "reasons": reasons}, indent=2, sort_keys=True))
    return 1


if __name__ == "__main__":
    sys.exit(main())
