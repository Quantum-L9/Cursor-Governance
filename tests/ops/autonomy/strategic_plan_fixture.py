"""Shared fixtures for the Strategic Plan retrieval and admission tests (ADR-0064).

A plain module, imported by name like ``launch_record_fixture``. It builds Plan revisions,
candidates and the Memory records ``ops/memory/plan_write.py`` would store, the operator
evidence a host produces (a prompt-hook receipt with its host transcript, and a ``get_event``
result), and a test-only projection that carries the Foundation rule ids proposed in
Quantum-L9/.github candidate v3.68.0. The bound projection does not carry them: the strings
are written out here, not imported from the code under test, so a constant that drifts from
the proposal fails a test.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
for entry in (str(REPO / "ops" / "autonomy"), str(REPO), str(Path(__file__).resolve().parent)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import launch_record_fixture  # noqa: E402
import operator_merge_instruction as omi  # noqa: E402
import strategic_plan  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

#: The key a mode contract declares once it names the admission-revocation tag.
KEY = pw.RetrievalKey("quantum-l9", "Quantum-L9/Cursor-Governance", revocation_declared=True)
#: The key the contract declares today: no revocation tag, so nothing reads as verified.
KEY_WITHOUT_REVOCATIONS = pw.RetrievalKey("quantum-l9", "Quantum-L9/Cursor-Governance")
AGENT = "claude-code"
#: The host session id: what the prompt hook's payload and CLAUDE_CODE_SESSION_ID carry.
SESSION = "11111111-2222-3333-4444-555555555555"
#: The same session's address in the hosted record (``session_<suffix>``).
REMOTE = "session_01PlannerActsHere00000000"
EVENT = "9c0ffee0-0000-4000-8000-0000000ad317"
PLAN = "plan:l9"
LOCAL_HOST = strategic_plan.Host(session=SESSION, hosted=False, remote_session="")
HOSTED_HOST = strategic_plan.Host(session=SESSION, hosted=True, remote_session=REMOTE)

# --- the Foundation rule ids, verbatim (F-1, F-2) ----------------------------------------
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
#: What the bound authority model resolves a strategic_authority_ref to (D-8, F-6). Written
#: out, so the code's constants are held to these strings.
AUTHORITY_RESOLUTION_KEY = "strategic_authority_ref_resolves_to"
AUTHORITY_REF = "l9.authority/strategic"

REAL_GRAPH = strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
REAL_CANDIDATE = strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
REAL_AUTHORITY = strategic_plan.load_payload(strategic_plan.AUTHORITY_MODEL)
REAL = (REAL_GRAPH, REAL_CANDIDATE)


def _without_rules() -> tuple[dict[str, Any], dict[str, Any]]:
    graph_schema, candidate_schema = copy.deepcopy(REAL_GRAPH), copy.deepcopy(REAL_CANDIDATE)
    for schema, rule in (
        (graph_schema, GRAPH_DIGEST_RULE),
        (candidate_schema, CANDIDATE_DIGEST_RULE),
    ):
        schema["semantic_rules"] = [r for r in schema["semantic_rules"] if r != rule]
    for rule in (*GRAPH_REVISION_RULES, "absent_revision"):
        graph_schema["revision_rules"].pop(rule, None)
    for rule in CANDIDATE_RULES:
        candidate_schema["candidate_rules"].pop(rule, None)
    return graph_schema, candidate_schema


def _authority_without_resolution() -> dict[str, Any]:
    model = copy.deepcopy(REAL_AUTHORITY)
    model["strategic_authority"].pop(AUTHORITY_RESOLUTION_KEY, None)
    return model


#: The projection as it stood before Quantum-L9/.github v3.64.0 declared F-1, F-2 and F-6.
#: Every refusal those rules lift is still exercised against it.
UNRULED = _without_rules()
UNRULED_GRAPH, UNRULED_CANDIDATE = UNRULED
UNRULED_AUTHORITY = _authority_without_resolution()


def ruled_schemas(
    *, digests: bool = True, initialization: bool = True
) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(graph_schema, candidate_schema)`` declaring exactly the rule groups asked for."""
    graph_schema, candidate_schema = copy.deepcopy(UNRULED)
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


def ruled_authority() -> dict[str, Any]:
    """The authority model declaring what a strategic_authority_ref resolves to."""
    model = copy.deepcopy(UNRULED_AUTHORITY)
    model["strategic_authority"][AUTHORITY_RESOLUTION_KEY] = AUTHORITY_REF
    return model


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
        "strategic_authority_ref": "l9.authority/strategic",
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
        "strategic_authority_ref": "l9.authority/strategic",
        "rationale_refs": ["pr:2338"],
        "provenance": {"source": "fixture"},
    }
    doc["candidate_digest"] = digest_without(doc, "candidate_digest")
    return doc


def instruction_line(candidate: dict[str, Any]) -> str:
    return (
        f"admit strategic plan {candidate['plan_ref']} candidate {candidate['candidate_digest']} "
        f"graph {candidate['proposed_graph']['digest']}"
    )


def admission_block(
    candidate: dict[str, Any],
    *,
    event_ref: str | None = EVENT,
    session: str | None = None,
) -> dict[str, Any]:
    """An admission block citing the operator's line for *candidate*.

    With an ``event_ref`` it cites the hosted record (session ``REMOTE``); with None it is
    the local-receipt-only form and cites the host session.
    """
    line = instruction_line(candidate)
    return {
        "candidate_ref": candidate["candidate_ref"],
        "candidate_digest": candidate["candidate_digest"],
        "proposed_graph_digest": candidate["proposed_graph"]["digest"],
        "operator_instruction": {
            "host": "claude-code",
            "session_id": session or (REMOTE if event_ref else SESSION),
            "event_ref": event_ref,
            "recorded_at": "2026-12-24T10:00:00Z",
            "instruction_digest": omi.instruction_digest(line),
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
    event_ref: str | None = EVENT,
) -> list[dict[str, Any]]:
    """Every record of one stored revision: its parts, then its manifest (last)."""
    block = admission or admission_block(candidate_for(doc, predecessor), event_ref=event_ref)
    parts = pw.part_arguments(doc, key=KEY, agent_id=AGENT)
    manifest = pw.manifest_arguments(
        doc, block, key=KEY, agent_id=AGENT, predecessor_record_id=predecessor_id
    )["write_governed"]
    return [*(record(item) for item in parts), record(manifest, manifest_id)]


def bundle(records: list[dict[str, Any]], **over: Any) -> dict[str, Any]:
    """A Memory read bundle: the manifest tag alone when empty; else the one read a reader
    judges a revision from (manifests, parts and admission revocations)."""
    tags = KEY.read_query()["tags"] if records else [pw.TAG_MANIFEST]
    doc = {
        "schema": "l9.strategic-plan-memory-read/v1",
        "query": {"namespace": KEY.namespace, "repository": KEY.repository, "tags": tags},
        "outcome": "RECORDS" if records else "EMPTY",
        "complete": True,
        "error": None,
        "records": records,
    }
    doc.update(over)
    return doc


def event_envelope(
    line: str,
    *,
    session: str = REMOTE,
    event_uuid: str = EVENT,
    **catchall: Any,
) -> dict[str, Any]:
    """What a session gets from ``get_event`` for the operator's typed *line*, enveloped.

    The result has the shape observed for an operator-typed prompt
    (``launch_record_fixture.commission_response``). Keywords change the server-side fields:
    ``inbound_origin="send_message"``, ``text_not_typed=True``, ``client_platform=None``.
    """
    result = json.loads(launch_record_fixture.commission_response(event_uuid, line, **catchall))
    return {
        "schema": "l9.operator-instruction-event/v1",
        "session_id": session,
        "event_uuid": event_uuid,
        "event": result,
    }


def revocation_line(candidate_digest: str) -> str:
    """The exact line the operator types to withdraw the admission of one candidate."""
    return f"revoke strategic plan admission {candidate_digest}"


def revocation(
    candidate_digest: str,
    *,
    event_ref: str,
    record_id: str | None = None,
    session: str = REMOTE,
    line: str | None = None,
) -> dict[str, Any]:
    """The stored admission-revocation record citing the operator's revoke event."""
    content = {
        "schema": pw.REVOCATION_SCHEMA,
        "candidate_digest": candidate_digest,
        "operator_instruction": {
            "host": "claude-code",
            "session_id": session,
            "event_ref": event_ref,
            "instruction_digest": omi.instruction_digest(line or revocation_line(candidate_digest)),
        },
    }
    return record(pw.revocation_arguments(content, key=KEY, agent_id=AGENT), record_id)


def record_get_event(
    home: Path,
    envelope: dict[str, Any],
    *,
    session: str = SESSION,
    error: bool = False,
) -> None:
    """Append to *session*'s host transcript the ``get_event`` call *envelope* stands for:
    the assistant's tool call naming the session and the event, and the host's answer."""
    use_id = "toolu_" + uuid.uuid4().hex[:20]
    call = {
        "type": "assistant",
        "sessionId": session,
        "message": {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "id": use_id,
                    "name": "mcp__claude-code-remote__get_event",
                    "input": {
                        "session_id": envelope["session_id"],
                        "event_uuid": envelope["event_uuid"],
                    },
                }
            ],
        },
    }
    answer: dict[str, Any] = {
        "type": "tool_result",
        "tool_use_id": use_id,
        "content": [{"type": "text", "text": json.dumps(envelope.get("event"))}],
    }
    if error:
        answer["is_error"] = True
        answer["content"] = [{"type": "text", "text": "event not found"}]
    result = {
        "type": "user",
        "sessionId": session,
        "message": {"role": "user", "content": [answer]},
    }
    with host_transcript(home, session).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(call) + "\n" + json.dumps(result) + "\n")


def host_transcript(home: Path, session: str = SESSION) -> Path:
    """Where the host keeps *session*'s transcript: ``~/.claude/projects/<project>/<id>.jsonl``."""
    path = home / ".claude" / "projects" / "-ws" / f"{session}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def turn(text: str, session: str = SESSION, origin: str | None = "human", **extra: Any) -> dict:
    """One user record as the host writes it into a transcript."""
    entry: dict[str, Any] = {
        "type": "user",
        "isSidechain": False,
        "sessionId": session,
        "message": {"role": "user", "content": text},
        **extra,
    }
    if origin is not None:
        entry["turnOrigin"] = origin
        entry["origin"] = {"kind": origin.replace("_", "-")}
    return entry


def type_instruction(
    home: Path,
    line: str,
    *,
    session: str = SESSION,
    origin: str | None = "human",
    now: float | None = None,
    transcript: Path | None = None,
    turn_text: str | None = None,
) -> list[dict[str, Any]]:
    """Record *line* as the host prompt hook would, with the host transcript carrying the turn.

    The turn is appended to the host's own transcript for *session* under *home*. *transcript*
    makes the receipt name another file; *turn_text* makes the transcript carry other text.
    """
    path = transcript or host_transcript(home, session)
    text = turn_text if turn_text is not None else line
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(turn(text, session, origin)) + "\n")
    provenance = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": session,
        "transcript_path": str(path),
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


def local(home: Path) -> Any:
    """``(subject, session) -> verdict`` reading the test's store and its host transcript root."""

    def check(subject: dict[str, str], session: str | None) -> dict[str, Any]:
        return omi.plan_admission_instruction(subject, session_id=session, home=home)

    return check
