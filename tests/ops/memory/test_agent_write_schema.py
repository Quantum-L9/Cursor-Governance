"""l9.agent_memory_write.v3 — the agent memory write contract.

The JSON Schema is what an agent or operator reads; ops/memory/agent_write.py is
what the builder enforces. Every case is judged by BOTH and must get the same
verdict, so the schema never documents a contract nobody runs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from ops.memory import agent_write as aw

SCHEMAS = Path(__file__).resolve().parents[3] / "ops/memory/schemas"
SCHEMA = json.loads((SCHEMAS / "l9.agent_memory_write.v3.schema.json").read_text(encoding="utf-8"))
#: Kept: memory still accepts v1 and v2 payloads, so both stay readable beside v3.
SCHEMA_V1 = json.loads(
    (SCHEMAS / "l9.agent_memory_write.v1.schema.json").read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
ID = "3fa85f64-5717-4562-b3fc-2c963f66afa6"


def _ok(**extra: Any) -> dict[str, Any]:
    base = {
        "namespace": "quantum-l9",
        "repository": "Quantum-L9/Cursor-Governance",
        "content": "Stop hooks gate on usable_receipt so degraded sessions still close",
        "memory_class": "decision",
        "tags": ["agent:claude-code", "hooks"],
        "idempotency_key": "agent:quantum-l9:0123456789abcdef",
    }
    base.update(extra)
    return {k: v for k, v in base.items() if v is not None}


def _code_accepts(doc: Any) -> bool:
    try:
        aw.validate(doc)
    except aw.AgentWriteError:
        return False
    return True


CASES: list[tuple[str, Any]] = [
    ("minimal", _ok()),
    ("with evidence and supersedes", _ok(source_id="Org/repo#7", supersedes=[ID])),
    ("assertion triple", _ok(subject="hook", predicate="gates on", object="usable_receipt")),
    ("governed", _ok(task_signature="post-publish-handoff")),
    ("dry run", _ok(dry_run=True)),
    ("confidence", _ok(confidence=0.8)),
    ("forbidden namespace main", _ok(namespace="main")),
    ("shared workspace namespace", _ok(namespace="l9-workspace")),
    ("namespace not a slug", _ok(namespace="Cursor Governance")),
    ("content two lines", _ok(content="first fact here\nsecond fact here")),
    ("content too short", _ok(content="too short")),
    ("content too long", _ok(content="x" * (aw.MAX_CONTENT + 1))),
    ("session preamble", _ok(content="SESSION: did a lot of things today")),
    ("credential", _ok(content="the token is ghp_abcdefghijklmnopqrstuvwxyz0123")),
    ("alias class", _ok(memory_class="lesson")),
    ("procedural class", _ok(memory_class="procedural")),
    ("preference class", _ok(memory_class="preference")),
    ("identity class", _ok(memory_class="identity")),
    ("no agent tag", _ok(tags=["hooks", "memory"])),
    ("two agent tags", _ok(tags=["agent:cursor", "agent:claude-code"])),
    ("only agent tag", _ok(tags=["agent:claude-code"])),
    ("uppercase tag", _ok(tags=["agent:claude-code", "Hooks"])),
    ("desktop historical alias", _ok(tags=["agent:claude-code-desktop", "hooks"])),
    ("mobile historical alias", _ok(tags=["agent:claude-code-mobile", "hooks"])),
    ("duplicate tags", _ok(tags=["agent:claude-code", "hooks", "hooks"])),
    ("caller surface", _ok(tags=["agent:claude-code", "surface:claude-code-desktop", "hooks"])),
    ("surface is not a topic", _ok(tags=["agent:claude-code", "surface:claude-code-cli"])),
    (
        "two surfaces",
        _ok(tags=["agent:claude-code", "surface:claude-code-cli", "surface:cursor-ide", "hooks"]),
    ),
    ("malformed surface", _ok(tags=["agent:claude-code", "surface:", "hooks"])),
    ("caller hook-surface", _ok(tags=["agent:claude-code", "hook-surface:pr-publish", "hooks"])),
    ("caller actor", _ok(tags=["agent:claude-code", "actor:claude-code", "hooks"])),
    ("caller claimed-surface", _ok(tags=["agent:claude-code", "claimed-surface:x-y", "hooks"])),
    (
        "caller claimed-hook-surface",
        _ok(tags=["agent:claude-code", "claimed-hook-surface:x-y", "hooks"]),
    ),
    ("topic that merely mentions surface", _ok(tags=["agent:claude-code", "surface-area"])),
    ("no repository", _ok(repository=None)),
    ("repository not owner/name", _ok(repository="Cursor-Governance")),
    ("repository is a URL", _ok(repository="https://github.com/Quantum-L9/Cursor-Governance")),
    ("no idempotency key", _ok(idempotency_key=None)),
    ("short idempotency key", _ok(idempotency_key="k")),
    ("partial assertion", _ok(subject="hook")),
    ("unknown field", _ok(consent={"subject_id": "x"})),
    ("source_trust not agent-set", _ok(source_trust=1)),
    ("bad supersedes id", _ok(supersedes=["not-a-uuid"])),
    ("confidence out of range", _ok(confidence=2)),
    ("dry_run not boolean", _ok(dry_run="yes")),
    ("not an object", ["namespace", "content"]),
]


def test_the_schema_is_valid_draft_2020_12() -> None:
    Draft202012Validator.check_schema(SCHEMA)


def test_v3_is_the_enforced_contract_and_v1_v2_are_kept() -> None:
    assert aw.SCHEMA_ID == "l9.agent_memory_write.v3"
    assert SCHEMA["$id"].endswith("/l9.agent_memory_write.v3.schema.json")
    assert "l9.agent_memory_write.v3" in SCHEMA["title"]
    Draft202012Validator.check_schema(
        json.loads((SCHEMAS / "l9.agent_memory_write.v2.schema.json").read_text(encoding="utf-8"))
    )
    # v1 stays on disk and valid: memory still accepts v1 payloads.
    Draft202012Validator.check_schema(SCHEMA_V1)
    assert SCHEMA_V1["$id"].endswith("/l9.agent_memory_write.v1.schema.json")


def test_no_example_carries_a_reserved_provenance_tag() -> None:
    for example in SCHEMA["examples"]:
        assert not any(t.startswith(aw.RESERVED_TAG_PREFIXES) for t in example["tags"])


def test_schema_fields_and_limits_match_the_code() -> None:
    assert set(SCHEMA["properties"]) == set(aw.KEYS)
    assert SCHEMA["required"] == list(aw.REQUIRED)
    names = list(aw.writable_class_names())
    assert SCHEMA["properties"]["memory_class"]["enum"] == names
    contract = (
        Path(__file__).resolve().parents[3] / "ops/memory/AGENT_WRITE_CONTRACT.md"
    ).read_text(encoding="utf-8")
    assert all(f"`{name}`" in contract for name in names)
    assert "`identity`" in contract
    content = SCHEMA["properties"]["content"]
    assert (content["minLength"], content["maxLength"]) == (aw.MIN_CONTENT, aw.MAX_CONTENT)
    assert SCHEMA["properties"]["namespace"]["not"]["enum"] == list(aw.FORBIDDEN_NAMESPACES)


@pytest.mark.parametrize(("label", "doc"), CASES, ids=[c[0] for c in CASES])
def test_code_and_schema_give_the_same_verdict(label: str, doc: Any) -> None:
    assert VALIDATOR.is_valid(doc) == _code_accepts(doc), label


def test_the_embedded_example_validates_and_matches_the_builder() -> None:
    for example in SCHEMA["examples"]:
        VALIDATOR.validate(example)
        assert aw.validate(example) == example


def test_every_payload_field_is_an_argument_the_memory_tool_accepts() -> None:
    """The payload is passed to the tool unchanged, so it may only use real arguments."""
    from l9_graphite_memory import mcp_tools  # noqa: PLC0415 - the locked, vendored package

    tools = {tool["name"]: tool for tool in mcp_tools.tool_definitions()}
    agent_args = set(tools["memory.write_agent"]["inputSchema"]["properties"])
    governed_args = set(tools["memory.write_governed"]["inputSchema"]["properties"])
    # The bound release may predate Memory ADR-111, which added the required `repository`.
    adr_111 = {"repository"} - agent_args
    assert set(aw.KEYS) - {"task_signature"} - adr_111 <= agent_args
    assert set(aw.KEYS) - adr_111 <= governed_args | {"dry_run"}
    if "repository" in agent_args:
        assert "repository" in tools["memory.write_agent"]["inputSchema"].get("required", ())
