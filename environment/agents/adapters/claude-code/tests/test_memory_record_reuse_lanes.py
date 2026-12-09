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
2. every other deny entry is unchanged: the deny list equals the one at the
   merge-base with origin/main, minus exactly those two aliases;
3. the hook-principal prohibition is intact: HOOK_FORBIDDEN_OPERATIONS still
   holds record_reuse and every hook envelope refuses it.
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
AGENT_LANE = (
    "mcp__L9-Memory__memory_record_reuse",
    "mcp__claude_ai_L9-Memory__memory_record_reuse",
)


def _permissions(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["permissions"]


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True
    ).stdout


def _baseline_deny() -> list[str]:
    """The template's deny list at the merge-base with origin/main.

    Fails (never skips) when origin/main is not available: the assertion it
    feeds is one of the three the disposition requires.
    """
    base = _git("merge-base", "HEAD", "origin/main").strip()
    document = json.loads(_git("show", f"{base}:{TEMPLATE_REL}"))
    return document["permissions"]["deny"]


def test_both_agent_lane_aliases_are_allowed_and_not_denied() -> None:
    for path in (TEMPLATE, RENDERED):
        perms = _permissions(path)
        for name in AGENT_LANE:
            assert name in perms["allow"], f"{path}: {name} not allowed"
            assert name not in perms["deny"], f"{path}: {name} still denied"


def test_every_other_deny_entry_is_unchanged() -> None:
    baseline = _baseline_deny()
    expected = [entry for entry in baseline if entry not in AGENT_LANE]
    assert _permissions(TEMPLATE)["deny"] == expected


def test_the_memory_connector_allow_list_gains_only_the_two_aliases() -> None:
    """Disposition 3 governs the Memory connector's tool permissions; a separately
    authorized Bash rule (PERM-GH-MAKEPR) is pinned by its own test."""
    base = _git("merge-base", "HEAD", "origin/main").strip()

    def memory(entries: list[str]) -> set[str]:
        return {
            e for e in entries if e.startswith(("mcp__L9-Memory__", "mcp__claude_ai_L9-Memory__"))
        }

    before = memory(json.loads(_git("show", f"{base}:{TEMPLATE_REL}"))["permissions"]["allow"])
    after = memory(_permissions(TEMPLATE)["allow"])
    assert sorted(after - before) == sorted(AGENT_LANE)
    assert not before - after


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
