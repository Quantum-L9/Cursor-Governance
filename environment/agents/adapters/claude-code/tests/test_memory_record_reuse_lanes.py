#!/usr/bin/env python3
"""memory.record_reuse: allowed for the authenticated agent lane, refused for hooks.

Operator disposition 3 (REUSE-ALLOW, 2026-12-09), verbatim: "Authorize
memory.record_reuse for the authenticated agent lane only, subject to existing
namespace authorization."

The agent lane is the account connector L9-Memory, whose tools Claude Code names
mcp__claude_ai_L9-Memory__* (terminal CLI) and mcp__L9-Memory__* (cloud host).
Both names of memory_record_reuse must be pre-approved in the template and in the
committed .claude/settings.json that reconcile_claude_settings.py renders from it,
and must not also be denied (a deny rule wins over an allow rule).

The hook lane is unchanged: record_reuse stays in HOOK_FORBIDDEN_OPERATIONS, so
every hook envelope refuses it (CANONICAL_LAW §8.19, MEM-G6). Server-side
namespace grants are not touched here; they still decide every call.
"""

from __future__ import annotations

import json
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

TEMPLATE = REPO / "environment/agents/adapters/claude-code/settings.template.json"
RENDERED = REPO / ".claude/settings.json"
AGENT_LANE = (
    "mcp__L9-Memory__memory_record_reuse",
    "mcp__claude_ai_L9-Memory__memory_record_reuse",
)


def _permissions(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["permissions"]


def test_template_allows_the_agent_lane_record_reuse_and_does_not_deny_it() -> None:
    perms = _permissions(TEMPLATE)
    for name in AGENT_LANE:
        assert name in perms["allow"], name
        assert name not in perms["deny"], name


def test_rendered_settings_allow_the_agent_lane_record_reuse() -> None:
    perms = _permissions(RENDERED)
    for name in AGENT_LANE:
        assert name in perms["allow"], name
        assert name not in perms["deny"], name


def test_only_record_reuse_moved_to_the_agent_lane() -> None:
    """The authorization names one operation: every other reuse-adjacent
    admin tool stays denied."""
    deny = _permissions(TEMPLATE)["deny"]
    for tool in ("memory_invalidate_source", "memory_synthesize_procedures", "memory_promote"):
        for prefix in ("mcp__L9-Memory__", "mcp__claude_ai_L9-Memory__"):
            assert prefix + tool in deny, prefix + tool


def test_every_hook_envelope_still_refuses_record_reuse() -> None:
    assert "record_reuse" in HOOK_FORBIDDEN_OPERATIONS
    assert forbidden_for_hooks("record_reuse")
    surfaces = hook_surfaces()
    assert surfaces
    for surface in surfaces:
        envelope = envelope_for(surface)
        assert not envelope.permits("record_reuse"), surface
        verdict = envelope.violation("record_reuse", namespace="cursor-governance")
        assert verdict is not None and "forbids it for every hook principal" in verdict, surface
