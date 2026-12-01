#!/usr/bin/env python3
"""Manus lifecycle status for the hosted Memory connector, not a Memory client.

Manus reaches Memory directly as a custom MCP server authorized through the
``manus-native`` OAuth client (``memory-mcp-connector.json``). This module only
reports that contract's state: it reads the adapter-local connector file and
does no Memory, filesystem-outside-the-adapter, subprocess, hydrate, close or
temporary-file work. Startup policy is health-only; retrieval is explicit and
on demand through the hosted connector, never a repository-write precondition.
The stdio/HMAC door is retired.

Manus fires no session hook (``session/session_contract.md``), so its Memory
lifecycle is agent-driven on the agent lane (CANONICAL_LAW §8.6, ADR-0031,
ADR-0033): ``agent_lane_flow()`` describes it. No hook envelope, ``memory.close``
or distill applies to Manus.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

MANUS_AGENT_ID = "manus"
MANUS_USER_ID = "manus_agent"
MANUS_SOURCE = "manus"
START_SURFACE = "manus-session-start"
END_SURFACE = "manus-session-end"
MAX_TASK_CHARS = 1_000
MAX_SUMMARY_CHARS = 4_000
MAX_NEXT_ACTION_CHARS = 1_000
MAX_CONTEXT_CHARS = 12_000
_SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
_LEGACY_AUTHORITY_NAMES = (
    "L9_MANUS_MEMORY_AUTHORITY_JSON",
    "L9_MEMORY_AGENTS_DOOR_SECRET",
    "L9_MEMORY_HUMAN_DOOR_SECRET",
    "L9_MEMORY_AGENT_ASSERTION",
    "L9_MEMORY_AGENT_SIGNING_KEYS_JSON",
    "L9_MEMORY_AGENT_GRANTS_JSON",
    "L9_MEMORY_IDENTITY_ASSERTION_JSON",
    "L9_MEMORY_IDENTITY_ASSERTION_HMAC",
    "L9_MEMORY_SECRET_MAP",
    "L9_MEMORY_GRANTS_MAP",
)


CONNECTOR_PATH = Path(__file__).resolve().parent / "memory-mcp-connector.json"
RETIRED_DOOR = (
    "RETIRED: the stdio/HMAC signed agent door is retired; Manus reaches Memory "
    "through the hosted-native OAuth connector (memory-mcp-connector.json)"
)


AGENT_LANE_CLOSE_CLASS = "episodic"
_AGENT_LANE_FLOW: dict[str, Any] = {
    "schema": "l9.manus.memory-lifecycle-flow.v1",
    "host_hooks": False,
    "driver": "agent",
    "lane": "agent",
    "hook_envelope": None,
    "start": {
        "steps": ["memory_lifecycle_status", "memory.hydrate"],
        "health": "status only at session start; no records read",
        "hydrate": "explicit, on demand, only when the task needs prior context",
        "precondition_for_repository_writes": False,
    },
    "close": {
        "tool": "memory.write_agent",
        "memory_class": AGENT_LANE_CLOSE_CLASS,
        "records": "one atomic fact per write; independent facts are separate writes",
        "arguments_built_by": "python -m ops.memory.agent_write build",
        "forbidden_operations": ["memory.close", "distill", "session_continuation capsule"],
        "requires_actor_admission": "BOUND",
        "unbound_effect": "the server refuses the write; report it as a gap, never reroute it",
    },
}


def agent_lane_flow() -> dict[str, Any]:
    """Fixed descriptor of the agent-driven Manus lifecycle; pure, no I/O."""
    return json.loads(json.dumps(_AGENT_LANE_FLOW))


class MemoryAccessError(RuntimeError):
    """A retired Memory door was requested."""


def _connector() -> dict[str, Any]:
    try:
        data = json.loads(CONNECTOR_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"_error": f"memory-mcp-connector.json unreadable: {exc}"}
    return data if isinstance(data, dict) else {"_error": "connector must be a JSON object"}


def native_memory_status(env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Report the hosted connector's committed state and environment names, not values."""
    source = os.environ if env is None else env
    connector = _connector()
    authentication = connector.get("authentication") or {}
    admission = (connector.get("actor_admission") or {}).get("status", "UNKNOWN")
    readiness = connector.get("readiness") or {}
    errors = [connector["_error"]] if "_error" in connector else []
    if admission != "BOUND":
        errors.append(
            "Manus actor UNBOUND on the Memory server: read-only tools answer and "
            "consequential writes are refused until the operator binds manus-native"
        )
    return {
        "status": readiness.get("status", "UNKNOWN"),
        "connector": "hosted-native",
        "transport": connector.get("transport", "UNKNOWN"),
        "authentication": "unverified",
        "native_client": authentication.get("registration", "UNKNOWN"),
        "actor_admission": admission,
        "writes": readiness.get("writes", "UNKNOWN"),
        "live": "UNKNOWN",
        "startup": "health-only",
        "retrieval": "explicit-on-demand",
        "coding_session_requires_memory": False,
        "legacy_environment_present": [name for name in _LEGACY_AUTHORITY_NAMES if name in source],
        "lifecycle": agent_lane_flow(),
        "errors": errors,
    }


def _hosted_only(operation: str, surface: str) -> dict[str, Any]:
    """Fixed report for start/close: no I/O, no content echo, no receipt."""
    return {
        "status": "HOSTED_CONNECTOR_ONLY",
        "operation": operation,
        "surface": surface,
        "connector": "hosted-native",
        "startup": "health-only",
        "retrieval": "explicit-on-demand",
        "coding_session_requires_memory": False,
        "lifecycle": agent_lane_flow(),
        "detail": (
            "Manus has no session hook: the agent hydrates on demand and, at close, writes "
            "atomic episodic facts with memory.write_agent on the hosted connector; this "
            "adapter neither emulates nor records either, and no memory.close or distill runs"
        ),
    }


def signed_agent_door_status(env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Retained name only: inherited assertions never mean ready."""
    return native_memory_status(env)


def require_signed_agent_door(env: Mapping[str, str] | None = None) -> None:
    del env
    raise MemoryAccessError(RETIRED_DOOR)


def validate_session_id(value: Any) -> str:
    if not isinstance(value, str) or not _SESSION_ID.fullmatch(value):
        raise ValueError("session_id must be 1-120 safe identifier characters")
    return value


def start_session(*, workspace: Any, task: Any, session_id: Any) -> dict[str, Any]:
    """Status only: Manus hydrates through the hosted connector, not this adapter."""
    del workspace, task, session_id
    return _hosted_only("health-only-start", START_SURFACE)


def close_session_from_manus(
    *, workspace: Any, session_id: Any, summary: Any, next_action: Any
) -> dict[str, Any]:
    """Status only: no fake close receipt or admin distill emulation."""
    del workspace, session_id, summary, next_action
    return _hosted_only("close", END_SURFACE)


__all__ = [
    "AGENT_LANE_CLOSE_CLASS",
    "END_SURFACE",
    "MAX_CONTEXT_CHARS",
    "MANUS_AGENT_ID",
    "MemoryAccessError",
    "START_SURFACE",
    "agent_lane_flow",
    "close_session_from_manus",
    "native_memory_status",
    "require_signed_agent_door",
    "signed_agent_door_status",
    "start_session",
    "validate_session_id",
]
