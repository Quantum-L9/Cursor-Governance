"""Shared fixtures for the Strategic Plan retrieval and admission tests (ADR-0064).

A plain module, imported by name like ``launch_record_fixture``. It builds Plan revisions,
candidates and the Memory records ``ops/memory/plan_write.py`` would store, and a test-only
projection that carries the Foundation rule ids proposed in Quantum-L9/.github candidate
v3.68.0. The bound projection does not carry them: the strings are written out here, not
imported from the code under test, so a constant that drifts from the proposal fails a test.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
for entry in (str(REPO / "ops" / "autonomy"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import operator_merge_instruction as omi  # noqa: E402
import strategic_plan  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

KEY = pw.RetrievalKey("quantum-l9", "Quantum-L9/Cursor-Governance")
AGENT = "claude-code"
SESSION = "11111111-2222-3333-4444-555555555555"
PLAN = "plan:l9"

# --- the proposed Foundation rule ids, verbatim (F-1, F-2) -------------------------------
GRAPH_DIGEST_RULE = (
    "graph_digest_is_semantic_digest_of_this_document_without_its_graph_digest_field"
)
CANDIDATE_DIGEST_RULE = (
    "candidate_digest_is_semantic_digest_of_this_document_without_its_candidate_digest_field"
)
EPISODE_DIGEST_RULE = (
    "episode_digest_is_semantic_digest_of_this_document_without_its_episode_digest_field"
)
GRAPH_REVISION_RULES = (
    "revision_without_predecessor_revision_ref_is_initial_revision_of_its_plan_lineage",
    "plan_lineage_admits_at_most_one_initial_revision",
    "absent_revision_may_not_appear_as_revision_ref_or_predecessor_revision_ref",
)
CANDIDATE_RULES = (
    "candidate_whose_predecessor_equals_absent_revision_is_initial_revision_candidate",
    "initial_revision_candidate_proposed_graph_must_omit_predecessor_revision_ref",
    "proposed_graph_without_predecessor_revision_ref_requires_absent_revision_predecessor",
    "absent_revision_predecessor_is_current_only_while_plan_lineage_has_no_admitted_revision",
)
ABSENT = {
    "revision_ref": "l9.strategic-plan-revision/absent@1",
    "graph_digest": "sha256:74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b",
}

REAL_GRAPH = strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
REAL_CANDIDATE = strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)


def ruled_schemas(
    *, digests: bool = True, initialization: bool = True
) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(graph_schema, candidate_schema)``: the bound projection plus the proposed rules."""
    graph_schema, candidate_schema = copy.deepcopy(REAL_GRAPH), copy.deepcopy(REAL_CANDIDATE)
    if digests:
        graph_schema["semantic_rules"].append(GRAPH_DIGEST_RULE)
        candidate_schema["semantic_rules"].append(CANDIDATE_DIGEST_RULE)
    if initialization:
        for rule in GRAPH_REVISION_RULES:
            graph_schema["revision_rules"][rule] = True
        graph_schema["revision_rules"]["absent_revision"] = {
            "meaning": "no_revision_of_the_plan_lineage_has_been_admitted",
            **ABSENT,
            "graph_digest_basis": "semantic_digest_of_the_json_value_null",
            "is_strategic_plan_revision": False,
            "may_be_serialized_or_admitted_as_strategic_plan_graph": False,
        }
        for rule in CANDIDATE_RULES:
            candidate_schema["candidate_rules"][rule] = True
    return graph_schema, candidate_schema


def digest_without(doc: dict[str, Any], field: str) -> str:
    """The digest the proposed F-2 rule assigns to *field*: the document without it."""
    body = {key: value for key, value in doc.items() if key != field}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def graph(revision: str = "r1", predecessor: str | None = None, nodes: int = 4) -> dict[str, Any]:
    """A small well-formed revision in normal form, its digest bound under the F-2 rule."""
    kinds = ("strategic_goal", "strategic_hypothesis", "strategic_commitment", "strategic_target")
    doc: dict[str, Any] = {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": PLAN,
        "revision_ref": f"{PLAN}@{revision}",
        "strategic_authority_ref": "grant:founder-strategic",
        "scope": "organization",
        "strategic_intent_refs": ["intent:promotion"],
        "objective_refs": ["objective:planner-operational"],
        "nodes": [
            {
                "ref": f"n:{index:02d}",
                "kind": kinds[index % 4],
                "statement": f"Node {index} of revision {revision}",
            }
            for index in range(nodes)
        ],
        "relations": [
            {
                "ref": "r:01",
                "relation": "advances",
                "source_ref": "n:02",
                "target_ref": "n:00",
            },
            {
                "ref": "r:02",
                "relation": "enables",
                "source_ref": "n:02",
                "target_ref": "n:00",
                "hypothesis_ref": "n:01",
            },
            {
                "ref": "r:03",
                "relation": "depends_on",
                "source_ref": "capability:external",
                "target_ref": "n:00",
            },
        ],
        "provenance": {"source": "fixture"},
    }
    if predecessor is not None:
        doc["predecessor_revision_ref"] = f"{PLAN}@{predecessor}"
    doc["graph_digest"] = digest_without(doc, "graph_digest")
    return doc


def candidate_for(
    proposed: dict[str, Any], predecessor: dict[str, Any] | None, ref: str = "cand:1"
) -> dict[str, Any]:
    """The candidate that proposes *proposed* over *predecessor* (a graph, or ``ABSENT``)."""
    base = predecessor if predecessor is not None else ABSENT
    doc: dict[str, Any] = {
        "schema": "l9.strategic-plan-revision-candidate/v1",
        "candidate_ref": ref,
        "plan_ref": proposed["plan_ref"],
        "predecessor": {
            "revision_ref": base["revision_ref"],
            "graph_digest": base["graph_digest"],
        },
        "proposed_graph": {
            "ref": proposed["revision_ref"],
            "schema_ref": "l9.schema/strategic-plan-graph@1",
            "digest": proposed["graph_digest"],
        },
        "reasoning_episode": {"ref": "episode:1", "digest": "sha256:" + "e" * 64},
        "strategic_authority_ref": "grant:founder-strategic",
        "rationale_refs": ["pr:2338"],
        "provenance": {"source": "fixture"},
    }
    doc["candidate_digest"] = digest_without(doc, "candidate_digest")
    return doc


def admission_block(candidate: dict[str, Any], record_ref: str = "0123456789abcdef") -> dict:
    return {
        "candidate_ref": candidate["candidate_ref"],
        "candidate_digest": candidate["candidate_digest"],
        "proposed_graph_digest": candidate["proposed_graph"]["digest"],
        "operator_instruction": {
            "host": "claude-code",
            "session_id": SESSION,
            "record_ref": record_ref,
            "recorded_at": "2026-12-24T10:00:00Z",
        },
    }


def record(arguments: dict[str, Any], record_id: str | None = None, **over: Any) -> dict[str, Any]:
    """The Memory record a write with *arguments* becomes, as a read bundle carries it."""
    content = arguments["content"]
    entry = {
        "record_id": record_id or str(uuid.uuid4()),
        "content": content,
        "original_digest": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "idempotency_key": arguments["idempotency_key"],
        "tags": list(arguments["tags"]),
        "created_by": "claude-code-memory-client",
        "provenance": {"repository": arguments["repository"], "source_agent_id": AGENT},
        "references": list(arguments.get("references", [])),
        "created_at": "2026-12-24T10:00:05Z",
        "status": "active",
    }
    entry.update(over)
    return entry


def stored(
    doc: dict[str, Any],
    predecessor: dict[str, Any] | None = None,
    *,
    manifest_id: str,
    predecessor_id: str | None = None,
    admission: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Every record of one admitted revision: its parts, then its manifest (last)."""
    block = admission or admission_block(candidate_for(doc, predecessor))
    parts = pw.part_arguments(doc, key=KEY, agent_id=AGENT)
    manifest = pw.manifest_arguments(
        doc, block, key=KEY, agent_id=AGENT, predecessor_record_id=predecessor_id
    )["write_governed"]
    return [*(record(item) for item in parts), record(manifest, manifest_id)]


def bundle(records: list[dict[str, Any]], **over: Any) -> dict[str, Any]:
    doc = {
        "schema": "l9.strategic-plan-memory-read/v1",
        "query": KEY.query("manifest"),
        "outcome": "RECORDS" if records else "EMPTY",
        "complete": True,
        "error": None,
        "records": records,
    }
    doc.update(over)
    return doc


def instruction_line(candidate: dict[str, Any]) -> str:
    return (
        f"admit strategic plan {candidate['plan_ref']} candidate {candidate['candidate_digest']} "
        f"graph {candidate['proposed_graph']['digest']}"
    )


def type_instruction(
    tmp: Path,
    line: str,
    *,
    session: str = SESSION,
    origin: str | None = "human",
    now: float | None = None,
) -> list[dict[str, Any]]:
    """Record *line* as the host prompt hook would, with a transcript that carries the turn."""
    transcript = tmp / f"transcript-{time.monotonic_ns()}.jsonl"
    turn: dict[str, Any] = {
        "type": "user",
        "isSidechain": False,
        "sessionId": session,
        "message": {"role": "user", "content": line},
    }
    if origin is not None:
        turn["turnOrigin"] = origin
        turn["origin"] = {"kind": origin.replace("_", "-")}
    transcript.write_text(json.dumps(turn) + "\n", encoding="utf-8")
    provenance = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": session,
        "transcript_path": str(transcript),
        "cwd": "/ws",
    }
    captured = omi.capture_plan_admissions(
        line,
        host="claude-code",
        session_id=session,
        provenance=provenance,
        path=omi.account_store_path(),
        now=now,
    )
    return captured["recorded"]
