#!/usr/bin/env python3
"""PostToolUse observer: record a CTO's pool of launched sessions (G13 item 4, D6).

After a successful ``mcp__claude-code-remote__create_session`` the new session joins the
calling CTO's pool record (``ops/autonomy/session_role.py`` ``add_pool_member``), with the
role its launch prompt registers: ``auditor`` (``register-auditor``), ``cto``
(``register-cto``) or ``swarm_child``. After ``archive_session`` the archived sessions
leave the pool. ``ops/autonomy/swarm_role_gate.py`` reads the record to refuse steering
outside the pool and a second auditor.

An observer: it never blocks and never prints a decision. A pool that is not recorded
leaves the pool rule unchanged (no record, no rule); an unreadable record makes the gate
fail closed, so this hook never overwrites one it cannot read.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

for _autonomy in (
    Path(__file__).resolve().parents[5] / "ops" / "autonomy",
    Path.home() / ".cursor-governance" / "ops" / "autonomy",
):
    if _autonomy.is_dir() and str(_autonomy) not in sys.path:
        sys.path.insert(0, str(_autonomy))

REMOTE_PREFIX = "mcp__claude-code-remote__"
_SESSION_ID = re.compile(r"\bsession_[A-Za-z0-9]+\b")


def _response_text(response: Any) -> str:
    if isinstance(response, str):
        return response
    try:
        return json.dumps(response)
    except (TypeError, ValueError):
        return str(response)


def created_session_id(response: Any) -> str | None:
    """The new session's id from a create_session result, or None."""
    if isinstance(response, dict):
        for key in ("session_id", "id"):
            value = response.get(key)
            if isinstance(value, str) and value.startswith("session_"):
                return value
    found = _SESSION_ID.findall(_response_text(response))
    return found[0] if found else None


def launched_role(tool_input: Any, roles: Any) -> str:
    prompt = tool_input.get("append_system_prompt") if isinstance(tool_input, dict) else None
    text = prompt if isinstance(prompt, str) else ""
    if "register-cto" in text:
        return roles.ROLE_CTO
    if "register-auditor" in text:
        return roles.ROLE_AUDITOR
    return roles.ROLE_CHILD


def record(event: dict[str, Any], roles: Any) -> str | None:
    """Apply one PostToolUse event to the pool record; returns what was done, or None."""
    tool = str(event.get("tool_name") or "")
    if not tool.startswith(REMOTE_PREFIX):
        return None
    short = tool[len(REMOTE_PREFIX) :]
    owner = str(event.get("session_id") or "")
    if not owner:
        return None
    tool_input = event.get("tool_input")
    if short == "create_session":
        member = created_session_id(event.get("tool_response"))
        if not member:
            return None
        role = launched_role(tool_input, roles)
        roles.add_pool_member(owner, member, role)
        return f"added {member} ({role})"
    if short == "archive_session":
        ids: list[str] = []
        if isinstance(tool_input, dict):
            value = tool_input.get("session_id")
            if isinstance(value, str):
                ids.append(value)
        removed = [m for m in ids if roles.remove_pool_member(owner, m)]
        return f"removed {', '.join(removed)}" if removed else None
    return None


def main() -> int:
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(event, dict):
        return 0
    try:
        import session_role as roles
    except ImportError:
        return 0
    try:
        record(event, roles)
    except Exception as exc:  # noqa: BLE001 - an observer never blocks a finished tool call
        print(
            f"swarm_pool_posttool: pool not recorded ({type(exc).__name__}: {exc})", file=sys.stderr
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
