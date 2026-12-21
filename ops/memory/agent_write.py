"""The agent memory write contract — ``l9.agent_memory_write.v3``.

A model-authored durable fact is not freehand text. It is one atomic fact in a
fixed shape: the ARGUMENTS of the MCP tool ``memory_write_agent`` (or
``memory_write_governed`` when a ``task_signature`` is present), built and
checked here, then passed to the tool unchanged.

    python -m ops.memory.agent_write build --namespace cursor-governance \\
        --class decision --content "Stop hooks gate on usable_receipt, not fresh_receipt" \\
        --tag hooks --source-id Quantum-L9/Cursor-Governance#651
    python -m ops.memory.agent_write validate payload.json

What this module is and is not (CANONICAL_LAW §8.6, ADR-0033, INV-03b):

* It is the agent's own contract: the agent builds or validates its payload
  and keeps the verdict. It does no memory I/O, constructs no memory client,
  and sits in front of no tool call — no hook, matcher, deny list or receipt
  stands between the agent and ``memory_write_agent``.
* ``MemoryService`` still decides identity, namespace grants, admission and
  quarantine; nothing here widens or narrows that.

Machine form: ``ops/memory/schemas/l9.agent_memory_write.v3.schema.json``
(held to this module by ``tests/ops/memory/test_agent_write_schema.py``).
Contract: ``ops/memory/AGENT_WRITE_CONTRACT.md``. v2 sent no caller-reserved
provenance tag (``surface:``, ``hook-surface:``, ``actor:``, ``claimed-*``):
the memory server stamps provenance itself (l9-graphite-memory 3.2.0). v3 adds
the required ``repository`` (``owner/name``): Memory ADR-111 makes agent memory
one organization namespace (``quantum-l9``) and repository identity the record's
``provenance.repository``; the server refuses a write without it. The v1 and v2
schemas stay on disk because memory still accepts those payloads.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from ops.memory.agent_identity import (
    HISTORICAL_ACTOR_ALIASES,
    resolve_agent_id,
)
from ops.memory.state_ref import StateRefError, StateRevision

SCHEMA_ID = "l9.agent_memory_write.v3"
WRITE_TOOL = "mcp__l9-graphite-memory__memory_write_agent"
GOVERNED_TOOL = "mcp__l9-graphite-memory__memory_write_governed"


def _vocabulary() -> tuple[Any, Any, Any]:
    """The bound package's class table. A missing package fails closed.

    This module keeps no ``CLASSES`` / ``ALIASES`` / ``REFUSED_CLASSES``.
    ``lesson`` resolves to ``procedural`` because that is what
    ``l9-graphite-memory`` says, and the agent lane accepts every class
    except ``identity``.
    """
    try:
        from l9_graphite_memory.contracts.class_vocabulary import (  # noqa: PLC0415
            AGENT_WRITABLE_CLASSES,
            agent_writable_class,
            resolve_memory_class,
        )
    except ImportError as exc:
        raise AgentWriteError(
            "bound l9-graphite-memory class vocabulary is not importable; "
            "refusing a private class table"
        ) from exc
    return resolve_memory_class, agent_writable_class, AGENT_WRITABLE_CLASSES


def writable_class_names() -> tuple[str, ...]:
    """Canonical agent-lane classes, sorted, from the bound package."""
    _, _, allowed = _vocabulary()
    return tuple(sorted(member.value for member in allowed))


#: Never write targets: shared, default or ambiguous namespaces.
FORBIDDEN_NAMESPACES = ("main", "master", "default", "test", "l9-workspace")
NAMESPACE_RE = r"^[a-z0-9][a-z0-9-]{1,62}$"
#: ``owner/name`` (Memory ADR-111 ``require_repository``): the record's provenance.repository.
REPOSITORY_RE = r"^[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+$"

MIN_CONTENT = 12
MAX_CONTENT = 600
#: One line — a fact, not a blob.
ONE_LINE_RE = r"^[^\r\n]+$"
#: A SESSION: / WORK: / LESSONS: style preamble marks a prose summary.
PREAMBLE_RE = r"^[A-Z][A-Z ]{2,20}:"
#: Credential shapes that must never reach memory.
SECRET_RE = r"(ghp_|gho_|ghs_|github_pat_|xox[bap]-|sk-[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|-----BEGIN)"

TAG_RE = r"^[a-z0-9][a-z0-9_.:/-]{0,79}$"
AGENT_TAG_RE = r"^agent:[a-z0-9][a-z0-9-]{1,40}$"
#: Provenance tags the memory server stamps and a caller never sends (v2). From
#: l9-graphite-memory 3.2.0 a caller surface:/hook-surface: equal to the server's
#: stamp is dropped, any other is rewritten to claimed-surface:/claimed-hook-surface:
#: with a receipt warning, and caller claimed-* and actor: are refused; a later
#: release refuses all of them.
RESERVED_TAG_PREFIXES = ("surface:", "hook-surface:", "actor:", "claimed-")
MIN_TAGS, MAX_TAGS = 2, 12
IDEMPOTENCY_RE = r"^[A-Za-z0-9._:/#@-]{8,200}$"
MAX_TEXT_FIELD = 300
MAX_REFS = 20

REQUIRED = ("namespace", "repository", "content", "memory_class", "tags", "idempotency_key")
OPTIONAL = (
    "source_id",
    "subject",
    "predicate",
    "object",
    "supersedes",
    "references",
    "confidence",
    "valid_from",
    "valid_to",
    "task_signature",
    "dry_run",
)
KEYS = frozenset(REQUIRED + OPTIONAL)
ASSERTION = ("subject", "predicate", "object")


class AgentWriteError(ValueError):
    """The payload does not satisfy l9.agent_memory_write.v3."""


def _string(value: Any, field: str, *, max_len: int = MAX_TEXT_FIELD) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AgentWriteError(f"{field} must be a non-empty string")
    if len(value) > max_len:
        raise AgentWriteError(f"{field} is {len(value)} characters; at most {max_len}")
    return value


def _uuids(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or len(value) > MAX_REFS:
        raise AgentWriteError(f"{field} must be a list of at most {MAX_REFS} record ids")
    for item in value:
        try:
            uuid.UUID(str(item))
        except ValueError as exc:
            raise AgentWriteError(f"{field} item {item!r} is not a record id (UUID)") from exc
    return value


def _timestamp(value: Any, field: str) -> str:
    text = _string(value, field)
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AgentWriteError(f"{field} must be an ISO 8601 date-time") from exc
    return text


def validate(payload: Any) -> dict[str, Any]:
    """Return the payload unchanged when it satisfies the contract; raise otherwise."""
    if not isinstance(payload, dict):
        raise AgentWriteError("payload must be a JSON object of tool arguments")
    unknown = sorted(set(payload) - KEYS)
    if unknown:
        raise AgentWriteError(f"unknown field(s) {', '.join(unknown)}")
    missing = [key for key in REQUIRED if key not in payload]
    if missing:
        raise AgentWriteError(f"missing required field(s) {', '.join(missing)}")

    namespace = _string(payload["namespace"], "namespace", max_len=63)
    if not re.search(NAMESPACE_RE, namespace):
        raise AgentWriteError(f"namespace {namespace!r} is not a repository namespace slug")
    if namespace in FORBIDDEN_NAMESPACES:
        raise AgentWriteError(f"namespace {namespace!r} is never a write target")

    repository = _string(payload["repository"], "repository", max_len=140)
    if not re.search(REPOSITORY_RE, repository):
        raise AgentWriteError(
            f"repository {repository!r} is not owner/name "
            "(for example Quantum-L9/Cursor-Governance)"
        )

    content = payload["content"]
    if not isinstance(content, str):
        raise AgentWriteError("content must be a string")
    if not MIN_CONTENT <= len(content) <= MAX_CONTENT:
        raise AgentWriteError(
            f"content is {len(content)} characters; one fact is {MIN_CONTENT}-{MAX_CONTENT}"
        )
    if not re.search(ONE_LINE_RE, content):
        raise AgentWriteError("content must be one line: one fact per write")
    if re.search(PREAMBLE_RE, content):
        raise AgentWriteError("content starts with a SESSION:/WORK:-style preamble: write the fact")
    if re.search(SECRET_RE, content):
        raise AgentWriteError("content looks like it carries a credential; never write secrets")

    memory_class = payload["memory_class"]
    resolve, writable, _allowed = _vocabulary()
    if not isinstance(memory_class, str) or not memory_class:
        raise AgentWriteError("memory_class must be a canonical agent-lane class")
    try:
        resolved = resolve(memory_class)
    except ValueError as exc:
        raise AgentWriteError(str(exc)) from exc
    if memory_class != resolved.value:
        raise AgentWriteError(
            f"memory_class {memory_class!r} is an alias of {resolved.value}; "
            "write the canonical class"
        )
    try:
        writable(memory_class)
    except ValueError as exc:
        raise AgentWriteError(str(exc)) from exc

    tags = payload["tags"]
    if not isinstance(tags, list) or not MIN_TAGS <= len(tags) <= MAX_TAGS:
        raise AgentWriteError(
            f"tags must be a list of {MIN_TAGS}-{MAX_TAGS} tags: agent:<id> plus at least one topic"
        )
    if len(set(map(str, tags))) != len(tags):
        raise AgentWriteError("tags must be unique")
    for tag in tags:
        if not isinstance(tag, str) or not re.search(TAG_RE, tag):
            raise AgentWriteError(f"tag {tag!r} is not a lowercase tag (a-z0-9 _ . : / -)")
    agent_tags = [t for t in tags if re.search(AGENT_TAG_RE, t)]
    if len(agent_tags) != 1:
        raise AgentWriteError("tags must carry exactly one agent:<id> tag")
    author = agent_tags[0].removeprefix("agent:")
    if author in HISTORICAL_ACTOR_ALIASES:
        raise AgentWriteError(
            f"agent:{author} is a historical ActorIdentity alias, readable but never a new "
            f"author; the builder stamps agent:{HISTORICAL_ACTOR_ALIASES[author]}"
        )
    reserved = [t for t in tags if t.startswith(RESERVED_TAG_PREFIXES)]
    if reserved:
        raise AgentWriteError(
            f"tag(s) {', '.join(reserved)} are provenance the memory server stamps; "
            "a caller never sends surface:, hook-surface:, actor: or claimed-* tags"
        )
    if not [t for t in tags if not t.startswith("agent:")]:
        raise AgentWriteError("tags must carry at least one topic tag besides agent:<id>")

    key = payload["idempotency_key"]
    if not isinstance(key, str) or not re.search(IDEMPOTENCY_RE, key):
        raise AgentWriteError("idempotency_key must be 8-200 characters of [A-Za-z0-9._:/#@-]")

    present = [name for name in ASSERTION if name in payload]
    if present and len(present) != len(ASSERTION):
        raise AgentWriteError("subject, predicate and object are given together or not at all")
    for name in ("source_id", "task_signature", *ASSERTION):
        if name in payload:
            _string(payload[name], name)
    for name in ("supersedes", "references"):
        if name in payload:
            _uuids(payload[name], name)
    for name in ("valid_from", "valid_to"):
        if name in payload:
            _timestamp(payload[name], name)
    if "confidence" in payload:
        confidence = payload["confidence"]
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, int | float)
            or not 0 <= confidence <= 1
        ):
            raise AgentWriteError("confidence must be a number from 0 to 1")
    if "dry_run" in payload and not isinstance(payload["dry_run"], bool):
        raise AgentWriteError("dry_run must be true or false")
    return payload


def fact_key(namespace: str, memory_class: str, content: str, repository: str | None = None) -> str:
    """The default idempotency key: the same fact in the same namespace is one record.

    Every repository shares the organization namespace (ADR-111), so the repository is part
    of the fact's identity: one sentence about two repositories is two records.
    """
    normalized = " ".join(content.split()).casefold()
    scope = f"{memory_class}\x1f{normalized}"
    if repository:
        scope = f"{repository.casefold()}\x1f{scope}"
    digest = hashlib.sha256(scope.encode()).hexdigest()[:16]
    return f"agent:{namespace}:{digest}"


def build(
    *,
    namespace: str,
    repository: str,
    memory_class: str,
    content: str,
    agent_id: str,
    tags: list[str] | tuple[str, ...] = (),
    source_id: str | None = None,
    task_signature: str | None = None,
    supersedes: list[str] | tuple[str, ...] = (),
    idempotency_key: str | None = None,
    dry_run: bool = False,
    state_ref: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a contract-conforming payload (aliases mapped, agent tag and key added).

    The builder stamps only ``agent:<id>``; it never stamps a surface, and a
    caller-reserved provenance tag among ``tags`` is refused, not stripped.

    ``state_ref`` cites the exact State revision the fact arose from, as the
    ``source_id`` locator of ``ops.memory.state_ref``. It is refused, never
    truncated, when it does not fit, and it cannot be combined with another
    ``source_id``: the one field holds one citation.
    """
    if state_ref is not None:
        if source_id:
            raise AgentWriteError("give source_id or state_ref, not both")
        try:
            source_id = StateRevision.from_state_ref(state_ref).locator()
        except StateRefError as exc:
            raise AgentWriteError(str(exc)) from exc
    _, writable, _allowed = _vocabulary()
    try:
        memory_class = writable(memory_class).value
    except ValueError as exc:
        raise AgentWriteError(str(exc)) from exc
    content = " ".join(str(content).split())
    topics = [t for t in tags if t != f"agent:{agent_id}"]
    all_tags = [f"agent:{agent_id}", *topics]
    repository = str(repository).strip()
    payload: dict[str, Any] = {
        "namespace": namespace,
        "repository": repository,
        "content": content,
        "memory_class": memory_class,
        "tags": list(dict.fromkeys(all_tags)),
        "idempotency_key": idempotency_key
        or fact_key(namespace, memory_class, content, repository),
    }
    if source_id:
        payload["source_id"] = source_id
    if task_signature:
        payload["task_signature"] = task_signature
    if supersedes:
        payload["supersedes"] = list(supersedes)
    if dry_run:
        payload["dry_run"] = True
    return validate(payload)


def tool_for(payload: dict[str, Any]) -> str:
    """The MCP tool these arguments are for."""
    return GOVERNED_TOOL if payload.get("task_signature") else WRITE_TOOL


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps({"tool": tool_for(payload), "arguments": payload}, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ops.memory.agent_write", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="build a conforming payload and print tool + arguments")
    b.add_argument("--namespace", required=True, help="from `ops.memory.cli resolve`")
    b.add_argument(
        "--repository",
        required=True,
        help="owner/name this fact is about (provenance.repository, Memory ADR-111); "
        "the `repository` field of `python -m ops.memory.cli resolve`",
    )
    b.add_argument(
        "--class",
        dest="memory_class",
        required=True,
        help="canonical class, or a spelling the bound vocabulary resolves",
    )
    b.add_argument("--content", required=True, help="one atomic fact, one line")
    b.add_argument("--tag", action="append", default=[], help="topic tag (repeatable)")
    b.add_argument(
        "--agent-id",
        default=resolve_agent_id() or None,
        help="default: this process's DERIVED identity (ops/memory/agent_identity.py)",
    )
    b.add_argument("--source-id", help="evidence: PR, commit, ADR, file path")
    b.add_argument(
        "--state-ref",
        help="StateRef JSON of the State revision the fact arose from (ops/memory/state_ref.py); "
        "rendered losslessly into source_id",
    )
    b.add_argument("--task-signature", help="present => memory_write_governed")
    b.add_argument("--supersedes", action="append", default=[], help="record id replaced")
    b.add_argument("--idempotency-key")
    b.add_argument("--dry-run", action="store_true")
    v = sub.add_parser("validate", help="validate tool arguments from a file or stdin (-)")
    v.add_argument("path")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            derived = resolve_agent_id()
            if derived and args.agent_id != derived:
                raise AgentWriteError(
                    f"identity drift: --agent-id {args.agent_id!r} but this process is "
                    f"{derived!r}; the author is derived, never chosen"
                )
            if not args.agent_id:
                raise AgentWriteError(
                    "no memory identity for this process (ops/memory/agent_identity.py)"
                )
            payload = build(
                namespace=args.namespace,
                repository=args.repository,
                memory_class=args.memory_class,
                content=args.content,
                agent_id=args.agent_id,
                tags=args.tag,
                source_id=args.source_id,
                task_signature=args.task_signature,
                supersedes=args.supersedes,
                idempotency_key=args.idempotency_key,
                dry_run=args.dry_run,
                state_ref=json.loads(args.state_ref) if args.state_ref else None,
            )
        else:
            text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text("utf-8")
            data = json.loads(text)
            payload = validate(data.get("arguments", data) if isinstance(data, dict) else data)
    except (AgentWriteError, json.JSONDecodeError, OSError) as exc:
        print(f"REFUSED ({SCHEMA_ID}): {exc}", file=sys.stderr)
        return 1
    _emit(payload)
    return 0


__all__ = [
    "FORBIDDEN_NAMESPACES",
    "GOVERNED_TOOL",
    "KEYS",
    "REQUIRED",
    "RESERVED_TAG_PREFIXES",
    "SCHEMA_ID",
    "WRITE_TOOL",
    "AgentWriteError",
    "build",
    "fact_key",
    "main",
    "tool_for",
    "validate",
    "writable_class_names",
]

if __name__ == "__main__":
    raise SystemExit(main())
