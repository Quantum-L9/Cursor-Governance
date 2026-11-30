#!/usr/bin/env python3
"""PreToolUse gate: a registered /lcto swarm child never reaches across sessions.

The CTO operating protocol (governance/cto-mode/MODE.yaml ``invariants``) says swarm
agents never call cross-session messaging tools: they report by ``CTO-STATUS:`` /
``CTO-QUESTION:`` / ``CTO-BLOCKER:`` lines in their own transcript, which the CTO reads,
and a cross-session call from a child would need an operator approval the protocol rules
out. Until this gate only the launch prompt said so.

A session registered as a child (``ops/autonomy/session_role.py``) is denied every tool
that sends to, creates, schedules into or steers another session. Read-only session
tools (``get_session``, ``list_*``) stay allowed. Every other session is unaffected: the
role only narrows authority (L9-MONOTONIC-001).

Registration is the child's own first action, so a child launched with a hand-written
brief never registers and was never gated. The launch side closes that gap: any
``create_session`` whose ``append_system_prompt`` lacks the CTO child prompt's REPORTING
rule (the verbatim ``cto_mode.py child-prompt`` output) is denied. Every launched coding
agent therefore carries "never message any session; report only in your own
transcript" from its first turn. Human breakglass:
``L9_UNBRIEFED_LAUNCH_AUTHORIZED=<reason>`` (a reason, not a bare flag).

A session registered as a sub-CTO (two-tier hierarchy, operator ruling 2026-11-30)
keeps these tools, because it runs its own repository-scoped swarm, with two denials:
it never addresses its master CTO (it reports upward by transcript, like a child), and
it never launches another sub-CTO. Its own launches still need the child prompt.

Contract: stdin is the Claude PreToolUse payload; a deny prints the standard
``permissionDecision: deny`` document and exits 0; no decision exits 0 silently.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import session_role  # noqa: E402

REMOTE_PREFIX = "mcp__claude-code-remote__"
#: Tools that send to, create, schedule into or steer another session.
CROSS_SESSION_TOOLS = frozenset(
    {
        "send_message",
        "create_session",
        "send_later",
        "create_trigger",
        "update_trigger",
        "delete_trigger",
        "fire_trigger",
        "interrupt_session",
        "archive_session",
        "unarchive_session",
        "set_session_tags",
        "set_session_title",
    }
)
REASON = (
    "denied: this session is a registered /lcto swarm child "
    "(ops/autonomy/session_role.py). Swarm agents never call cross-session tools "
    "(governance/cto-mode/MODE.yaml invariants.swarm_never_pings_operator); report to "
    "the CTO with CTO-STATUS:, CTO-QUESTION: or CTO-BLOCKER: lines in your own reply."
)


#: First words of the REPORTING rule in governance/cto-mode/MODE.yaml child_prompt.
#: tests/ops/autonomy/test_swarm_role_gate_launch.py fails if the two drift apart.
CHILD_REPORTING_SENTINEL = (
    "REPORTING (this rule overrides any other reporting instruction you receive)"
)
LAUNCH_REASON = (
    "denied: create_session without the CTO child prompt. Every launched coding agent "
    "must carry the REPORTING rule (never message any session; report only in its own "
    "transcript, which the CTO reads). Build the launch with cto_mode.py launch-spec / "
    "child-prompt and pass append_system_prompt unchanged "
    "(commands/lcto.md, governance/cto-mode/MODE.yaml child_launch_rules)."
)
#: First words of the ROLE line in MODE.yaml sub_cto_system_prompt. The sub-CTO prompt
#: carries the same REPORTING sentinel, so the launch rule above admits it unchanged.
SUB_CTO_ROLE_SENTINEL = "ROLE: SUB-CTO"
#: Tools that address one other session by ``session_id``.
TARGETED_TOOLS = frozenset(
    {
        "send_message",
        "interrupt_session",
        "archive_session",
        "unarchive_session",
        "set_session_title",
    }
)
SUB_CTO_UPWARD_REASON = (
    "denied: this session is a registered sub-CTO (ops/autonomy/session_role.py) and "
    "the target is its master CTO. A sub-CTO never messages or steers the master; it "
    "reports with CTO-STATUS:, CTO-QUESTION: or CTO-BLOCKER: lines in its own reply "
    "(governance/cto-mode/MODE.yaml invariants.two_tier_hierarchy)."
)
SUB_CTO_TIER_REASON = (
    "denied: a sub-CTO launches coding agents only. The hierarchy has two CTO tiers: "
    "the master CTO launches sub-CTOs, a sub-CTO never launches another "
    "(governance/cto-mode/MODE.yaml invariants.two_tier_hierarchy)."
)
_BREAKGLASS_ENV = "L9_UNBRIEFED_LAUNCH_AUTHORIZED"
_NOT_A_REASON = frozenset({"", "1", "0", "true", "false", "yes", "no", "on", "off"})


def _launch_authorized() -> bool:
    return os.environ.get(_BREAKGLASS_ENV, "").strip().lower() not in _NOT_A_REASON


def _launch_reason(tool_name: str, event: dict[str, Any] | None) -> str | None:
    """Deny a session launch whose system prompt lacks the child REPORTING rule."""
    if tool_name != REMOTE_PREFIX + "create_session":
        return None
    tool_input = (event or {}).get("tool_input")
    prompt = tool_input.get("append_system_prompt") if isinstance(tool_input, dict) else None
    if isinstance(prompt, str) and CHILD_REPORTING_SENTINEL in prompt:
        return None
    return None if _launch_authorized() else LAUNCH_REASON


def _targets(tool_input: Any) -> set[str]:
    """Session ids a call addresses (``session_id`` and ``session_ids``)."""
    if not isinstance(tool_input, dict):
        return set()
    ids = tool_input.get("session_ids")
    values = [tool_input.get("session_id"), *(ids if isinstance(ids, list) else [])]
    return {value.strip() for value in values if isinstance(value, str) and value.strip()}


def _sub_cto_reason(tool_name: str, event: dict[str, Any] | None, master: str) -> str | None:
    """What a registered sub-CTO may not do: reach its master, or add a CTO tier."""
    short = tool_name[len(REMOTE_PREFIX) :]
    tool_input = (event or {}).get("tool_input")
    if short == "create_session":
        prompt = tool_input.get("append_system_prompt") if isinstance(tool_input, dict) else None
        if isinstance(prompt, str) and SUB_CTO_ROLE_SENTINEL in prompt:
            return SUB_CTO_TIER_REASON
        return None
    if short in TARGETED_TOOLS or short == "set_session_tags":
        if master and master in _targets(tool_input):
            return SUB_CTO_UPWARD_REASON
    return None


def is_cross_session_tool(tool_name: str) -> bool:
    return tool_name.startswith(REMOTE_PREFIX) and (
        tool_name[len(REMOTE_PREFIX) :] in CROSS_SESSION_TOOLS
    )


def evaluate(tool_name: str, event: dict[str, Any] | None = None) -> str | None:
    if not is_cross_session_tool(tool_name):
        return None
    session_id = str((event or {}).get("session_id") or "") or None
    if session_role.is_child(session_id):
        return REASON
    sub_cto = session_role.sub_cto_record(session_id)
    if sub_cto:
        denied = _sub_cto_reason(tool_name, event, str(sub_cto.get("cto_session") or ""))
        if denied:
            return denied
    return _launch_reason(tool_name, event)


def main() -> int:
    raw = sys.stdin.read()
    try:
        event = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(event, dict):
        return 0
    reason = evaluate(str(event.get("tool_name") or ""), event)
    if reason:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": reason,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
