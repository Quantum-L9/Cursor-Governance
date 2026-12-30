"""Keep Claude platform helpers from duplicating L9-owned capability planes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "environment/agents/adapters/claude-code/settings.template.json"

#: Memory 3.0 reaches Claude Code only through the account connector named
#: L9-Memory (ledger D5), under its CLI and cloud tool prefixes. The former
#: l9-graphite-memory stdio server is retired (mcp.template.json
#: _retired_servers) and keeps no permission entry.
HOSTED_PREFIXES = ("mcp__claude_ai_L9-Memory__",)
RETIRED_PREFIX = "mcp__l9-graphite-memory__"

CANONICAL_MEMORY_TOOLS = {
    "memory_health",
    "memory_search",
    "memory_hydrate",
    "memory_conflicts",
    "memory_phase_lock",
    "memory_write_agent",
    "memory_write_governed",
    "memory_close",
}

#: Admin and generic-ingest tools. memory_ingest_governed_candidate is absent on
#: purpose: the relay requires the agent to carry hook records through it on the
#: connector (test_capability_friction_contract.py pins it allowed).
FORBIDDEN_MEMORY_TOOLS = {
    "memory_ingest",
    "memory_delete",
    "memory_promote",
    "memory_bootstrap",
    "memory_distill",
    "memory_synthesize_procedures",
    "memory_invalidate_source",
}
# memory_record_reuse left this set on 2026-12-09 (operator disposition 3,
# REUSE-ALLOW): it is permitted through the authenticated agent-lane MCP
# interfaces. test_memory_record_reuse_lanes.py pins that, and that the
# hook-principal prohibition on record_reuse is unchanged.

LEGACY_ALIASES = {
    "write",
    "search",
    "health",
    "bootstrap",
    "phase_lock",
    "verify_phase_lock",
    "conflicts",
    "graphiti_query",
    "graphiti_write_governed",
}


def _each(tools: set[str]) -> set[str]:
    return {prefix + tool for prefix in HOSTED_PREFIXES for tool in tools}


def _permissions() -> tuple[set[str], set[str]]:
    settings = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    permissions = settings["permissions"]
    return set(permissions["allow"]), set(permissions["deny"])


def test_governance_ssot_is_persistent_additional_directory() -> None:
    settings = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    assert settings["permissions"]["additionalDirectories"] == ["~/.cursor-governance"]


def test_claude_duplicate_memory_and_scheduler_planes_are_disabled() -> None:
    settings = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    env = settings["env"]
    assert env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"
    assert env["CLAUDE_CODE_DISABLE_CRON"] == "1"


def test_canonical_memory_lifecycle_and_governed_write_are_no_prompt() -> None:
    allow, deny = _permissions()
    assert _each(CANONICAL_MEMORY_TOOLS) <= allow
    assert _each(CANONICAL_MEMORY_TOOLS).isdisjoint(deny)


def test_retired_stdio_memory_server_keeps_no_permission_entry() -> None:
    allow, deny = _permissions()
    assert not [entry for entry in allow | deny if entry.startswith(RETIRED_PREFIX)]


def test_retired_provider_memory_plane_is_denied() -> None:
    allow, deny = _permissions()
    assert "mcp__graphiti-memory__*" in deny
    assert not any(item.startswith("mcp__graphiti-memory__") for item in allow)


def test_generic_and_admin_memory_writes_are_not_ambient_capabilities() -> None:
    allow, deny = _permissions()
    forbidden = _each(FORBIDDEN_MEMORY_TOOLS)
    assert forbidden <= deny
    assert allow.isdisjoint(forbidden)


def _told_to_agents() -> dict[str, str]:
    """Every mode contract, slash command and rendered launch prompt an agent is given."""
    sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
    import cto_mode  # noqa: PLC0415
    import projection_mode  # noqa: PLC0415

    paths = [*ROOT.glob("governance/*/MODE.yaml"), *ROOT.glob("commands/*.md")]
    texts = {str(path.relative_to(ROOT)): path.read_text(encoding="utf-8") for path in paths}
    contract = cto_mode.load_contract()
    pec = cto_mode.load_lcto_pec_contract()
    texts["reporting CTO prompt"] = projection_mode.render_reporting_cto_prompt(contract, "m")
    texts["coding agent prompt"] = projection_mode.render_child_prompt(contract, "m")
    texts["auditor prompt"] = cto_mode.auditor_launch_prompt(contract, "m")
    texts["lcto-pec sub-CTO prompt"] = cto_mode.render_lcto_pec_prompt(pec, "m")
    return texts


def test_no_mode_text_or_launch_prompt_names_a_forbidden_memory_tool() -> None:
    """Regression: until 2026-12-30 the memory step told every launched agent to call
    memory_synthesize_procedures at lane close, a tool the settings deny."""
    texts = _told_to_agents()
    assert "governance/cto-mode/MODE.yaml" in texts
    named = {
        (where, tool)
        for where, text in texts.items()
        for tool in FORBIDDEN_MEMORY_TOOLS
        if tool in text.replace("memory.", "memory_")
    }
    assert named == set()


def test_legacy_aliases_cannot_become_a_second_agent_vocabulary() -> None:
    allow, deny = _permissions()
    aliases = _each(LEGACY_ALIASES)
    assert aliases <= deny
    assert allow.isdisjoint(aliases)


def test_phase_lock_is_memory_write_precondition_not_repository_authority() -> None:
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "memory.phase_lock governs memory-write consistency only" in text
    assert "it is never repository-write" in text


def _exposed_memory_tools() -> set[str]:
    """Every tool the memory package registers, as Claude Code names it."""
    from l9_graphite_memory import mcp_tools  # noqa: PLC0415 - the locked, vendored package

    return {tool["name"].replace(".", "_") for tool in mcp_tools.tool_definitions()}


def test_every_memory_permission_names_a_tool_claude_code_can_match() -> None:
    """Regression: every entry was dotted (memory.write_agent), which Claude Code never
    emits — it maps '.' to '_' — so no allow matched (every write prompted) and no
    admin deny applied."""
    allow, deny = _permissions()
    exposed = _exposed_memory_tools()
    for entry in sorted(allow | deny):
        prefix = next((p for p in HOSTED_PREFIXES if entry.startswith(p)), None)
        if prefix is None:
            continue
        assert "." not in entry, f"{entry}: Claude Code tool names never contain '.'"
        assert entry[len(prefix) :] in exposed, f"{entry}: not a tool the memory server exposes"


def test_every_exposed_admin_or_alias_tool_is_decided() -> None:
    """No exposed memory tool is left to an ad-hoc prompt by omission, except the
    two read-only capability probes the package documents as operator-facing."""
    allow, deny = _permissions()
    for prefix in HOSTED_PREFIXES:
        decided = {e[len(prefix) :] for e in allow | deny if e.startswith(prefix)}
        undecided = _exposed_memory_tools() - decided
        assert undecided <= {"memory_retention", "memory_generated_data_capabilities"}, (
            prefix,
            sorted(undecided),
        )
