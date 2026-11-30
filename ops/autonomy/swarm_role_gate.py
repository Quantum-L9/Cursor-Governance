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

A CTO that reports to a master CTO (operator ruling 2026-11-30) is a CTO and keeps
these tools, because it runs its own swarm. Its reporting line adds two denials: it never
steers its master (interrupt, archive, unarchive, retitle, retag), and it never launches
another CTO. It may send its master a report line (operator ruling 2026-11-30); its
transcript stays the record. Its launches are an allowlist, never a denylist: the
``append_system_prompt`` must be exactly the canonical coding-agent prompt
(``cto_mode.py child-prompt`` / ``launch-spec``, rendered from the mode contract), and
a launch carrying ``register-cto`` or the ``role:cto`` tag is denied whatever its prompt
says. The unbriefed-launch breakglass does not lift this rule.

Contract: stdin is the Claude PreToolUse payload; a deny prints the standard
``permissionDecision: deny`` document and exits 0; no decision exits 0 silently.
"""

from __future__ import annotations

import json
import os
import re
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
#: First words of the ROLE line in MODE.yaml reporting_cto_system_prompt. That prompt
#: carries the same REPORTING sentinel, so the launch rule above admits it unchanged.
REPORTING_CTO_ROLE_SENTINEL = "ROLE: CTO reporting to a master CTO"
#: Signals of a CTO launch, denied to a reporting CTO independently of the prompt text.
CTO_REGISTRATION_MARKER = "register-cto"
CTO_ROLE_TAG = "role:cto"
#: Where the canonical child prompt names its CTO; the prompt is re-rendered from it.
_CHILD_CTO_SESSION = re.compile(r"register-child --cto-session ([A-Za-z0-9_-]+)")
#: Tools that steer one other session by ``session_id``. A reporting CTO may send its
#: master a message (operator ruling 2026-11-30), so ``send_message`` is not one of them.
STEERING_TOOLS = frozenset(
    {
        "interrupt_session",
        "archive_session",
        "unarchive_session",
        "set_session_title",
        "set_session_tags",
    }
)
CTO_UPWARD_REASON = (
    "denied: this CTO reports to a master CTO (ops/autonomy/session_role.py) and the "
    "target is that master. It never steers the master (interrupt, archive, unarchive, "
    "retitle, retag); it reports with CTO-STATUS:, CTO-QUESTION: or CTO-BLOCKER: lines "
    "in its own reply and may send the master the same line "
    "(governance/cto-mode/MODE.yaml invariants.cto_reports_to_master)."
)
CTO_TIER_REASON = (
    "denied: a CTO that reports to a master CTO launches coding agents only. Only the "
    "master launches CTOs "
    "(governance/cto-mode/MODE.yaml invariants.cto_reports_to_master)."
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


def _is_canonical_child_prompt(prompt: str) -> bool:
    """True only when ``prompt`` is the rendered coding-agent prompt, byte for byte.

    The CTO session is read from the prompt's own registration line and the prompt is
    re-rendered from the mode contract with it; any edit fails the comparison. A contract
    that cannot be loaded admits nothing (fail closed).
    """
    match = _CHILD_CTO_SESSION.search(prompt)
    if match is None:
        return False
    try:
        import cto_mode  # noqa: PLC0415 - loaded only for a reporting CTO's launch
        import projection_mode  # noqa: PLC0415

        expected = projection_mode.render_child_prompt(cto_mode.load_contract(), match.group(1))
    except Exception:  # noqa: BLE001 - an unreadable contract admits no launch
        return False
    return prompt == expected


def _reporting_cto_launch_reason(tool_input: Any) -> str | None:
    """A reporting CTO launches coding agents only: admit the canonical child prompt."""
    if not isinstance(tool_input, dict):
        return CTO_TIER_REASON
    tags = tool_input.get("tags")
    tag_values = tags if isinstance(tags, list) else [tags]
    if any(isinstance(tag, str) and tag.strip().lower() == CTO_ROLE_TAG for tag in tag_values):
        return CTO_TIER_REASON
    prompt = tool_input.get("append_system_prompt")
    if not isinstance(prompt, str):
        return LAUNCH_REASON
    if CTO_REGISTRATION_MARKER in prompt:
        return CTO_TIER_REASON
    if _is_canonical_child_prompt(prompt):
        return None
    # Without the REPORTING rule this is an unbriefed launch; with it, a non-canonical
    # prompt is not a coding agent's. Either way it is denied, and no breakglass lifts it.
    return LAUNCH_REASON if CHILD_REPORTING_SENTINEL not in prompt else CTO_TIER_REASON


def _reporting_cto_reason(tool_name: str, event: dict[str, Any] | None, master: str) -> str | None:
    """What a CTO that reports to a master may not do: steer it, or launch a CTO."""
    short = tool_name[len(REMOTE_PREFIX) :]
    tool_input = (event or {}).get("tool_input")
    if short == "create_session":
        return _reporting_cto_launch_reason(tool_input)
    if short in STEERING_TOOLS:
        if master and master in _targets(tool_input):
            return CTO_UPWARD_REASON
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
    reporting = session_role.reporting_cto_record(session_id)
    if reporting:
        master = str(reporting.get("cto_session") or "")
        denied = _reporting_cto_reason(tool_name, event, master)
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
