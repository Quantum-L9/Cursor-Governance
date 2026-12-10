#!/usr/bin/env python3
"""memory_record_reuse: allowed for the authenticated agent lane, refused for hooks.

Operator disposition 3 (REUSE-ALLOW, 2026-12-09), verbatim: "3. Authorized:
permit memory_record_reuse through the existing authenticated agent-lane MCP
interfaces. Preserve server-side namespace authorization, actor attribution and
all hook-principal prohibitions. No other tool permissions are authorized to
change."

The agent-lane MCP interfaces are the account connector L9-Memory, named
mcp__claude_ai_L9-Memory__* (terminal CLI) and mcp__L9-Memory__* (cloud host).
This module asserts:
1. both aliases of memory_record_reuse are allowed, in the template and in the
   rendered .claude/settings.json, and neither is denied;
2. no other tool permission was loosened: every entry denied at BASELINE (main
   just before the change, #1832) except the two aliases is still denied, and
   none of them is allowed;
3. the hook-principal prohibition is intact: HOOK_FORBIDDEN_OPERATIONS still
   holds record_reuse and every hook envelope refuses it.

BASELINE is a fixed main revision, not the merge-base with origin/main: once the
change is on main the merge-base is the change itself, and a diff against it
proves nothing.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ops.memory.hook_envelope import (  # noqa: E402
    HOOK_FORBIDDEN_OPERATIONS,
    envelope_for,
    forbidden_for_hooks,
    hook_surfaces,
)

TEMPLATE_REL = "environment/agents/adapters/claude-code/settings.template.json"
TEMPLATE = REPO / TEMPLATE_REL
RENDERED = REPO / ".claude/settings.json"
#: Quantum-L9/Cursor-Governance main immediately before REUSE-ALLOW (#1832).
BASELINE = "013fbf6671af31a7cc148aac77bbd8a0fde7898c"
AGENT_LANE = (
    "mcp__L9-Memory__memory_record_reuse",
    "mcp__claude_ai_L9-Memory__memory_record_reuse",
)


def _permissions(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["permissions"]


def _baseline_permissions() -> dict:
    """The template's permissions at BASELINE; fails, never skips, if unreadable."""
    shown = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{BASELINE}:{TEMPLATE_REL}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(shown)["permissions"]


def test_both_agent_lane_aliases_are_allowed_and_not_denied() -> None:
    for path in (TEMPLATE, RENDERED):
        perms = _permissions(path)
        for name in AGENT_LANE:
            assert name in perms["allow"], f"{path}: {name} not allowed"
            assert name not in perms["deny"], f"{path}: {name} still denied"


def test_the_aliases_were_denied_at_the_baseline() -> None:
    baseline = _baseline_permissions()
    for name in AGENT_LANE:
        assert name in baseline["deny"], name


def test_no_other_denied_tool_was_loosened() -> None:
    still_denied = [e for e in _baseline_permissions()["deny"] if e not in AGENT_LANE]
    perms = _permissions(TEMPLATE)
    assert set(still_denied) <= set(perms["deny"])
    assert set(still_denied).isdisjoint(perms["allow"])


def test_hook_principal_prohibition_is_intact() -> None:
    assert "record_reuse" in HOOK_FORBIDDEN_OPERATIONS
    assert forbidden_for_hooks("record_reuse")
    surfaces = hook_surfaces()
    assert surfaces
    for surface in surfaces:
        envelope = envelope_for(surface)
        assert not envelope.permits("record_reuse"), surface
        verdict = envelope.violation("record_reuse", namespace="cursor-governance")
        assert verdict is not None and "forbids it for every hook principal" in verdict, surface
