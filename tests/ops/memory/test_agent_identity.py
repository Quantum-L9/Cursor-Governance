"""ops/memory/agent_identity.py — the memory identity is DERIVED, never configured.

Cursor and Claude Code each have one actor, derived from markers the host sets
on the running process. Desktop and mobile are surfaces of ``claude-code``,
not authors. A configured L9_MEMORY_AGENT_ID can never relabel a write.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from ops.memory import agent_identity as ai

CLAUDE = {"CLAUDECODE": "1"}
MOBILE = {**CLAUDE, "CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_ENTRYPOINT": "remote_mobile"}
WEB = {**CLAUDE, "CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_ENTRYPOINT": "remote_desktop"}
_REPO_ROOT = Path(__file__).resolve().parents[3]
REGISTRY = _REPO_ROOT / "environment/agents/agent_registry.yaml"


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"CURSOR_AGENT": "1"}, "cursor"),
        (CLAUDE, "claude-code"),
        ({"CLAUDE_CODE_ENTRYPOINT": "cli"}, "claude-code"),
        (MOBILE, "claude-code"),
        (WEB, "claude-code"),
        # configured values never relabel a surface that has markers
        ({"CURSOR_AGENT": "1", "L9_MEMORY_AGENT_ID": "claude-code"}, "cursor"),
        ({**CLAUDE, "L9_MEMORY_AGENT_ID": "claude-code-mobile"}, "claude-code"),
        ({**MOBILE, "L9_MEMORY_AGENT_ID": "claude-code-desktop"}, "claude-code"),
        # agents with no host markers are identified by their adapter's setting
        ({"L9_MEMORY_AGENT_ID": "manus"}, "manus"),
        ({"L9_MEMORY_AGENT_ID": "codex"}, "codex"),
        ({"L9_MEMORY_AGENT_ID": "gemini"}, "gemini"),
        ({"L9_MEMORY_AGENT_ID": "perplexity"}, ""),
        ({"L9_MEMORY_AGENT_ID": "perplexity-computer"}, ""),
        ({"L9_MEMORY_AGENT_ID": "l-cto"}, ""),
        ({"L9_MEMORY_AGENT_ID": "igorbot"}, ""),
        ({"L9_MEMORY_AGENT_ID": "human"}, ""),
        ({"L9_MEMORY_AGENT_ID": "claude-code-desktop"}, ""),
        # ...and only when it is a registered identity
        ({"L9_MEMORY_AGENT_ID": "agent-b"}, ""),
        ({"L9_MEMORY_AGENT_ID": "IgorBot"}, ""),
        # no guessing
        (
            {**CLAUDE, "CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_ENTRYPOINT": "remote_web"},
            "claude-code",
        ),
        ({**CLAUDE, "CLAUDE_CODE_REMOTE": "true"}, "claude-code"),
        ({"L9_MEMORY_AGENT_ID": "claude-code"}, ""),
        ({}, ""),
    ],
)
def test_the_identity_is_derived_from_host_markers(env: dict[str, str], expected: str) -> None:
    assert ai.resolve_agent_id(env) == expected


def test_oauth_public_client_id_is_not_an_actor() -> None:
    assert ai.resolve_agent_id({"L9_MEMORY_OAUTH_CLIENT_ID": "public-client"}) == ""
    assert ai.resolve_agent_id({"AUTH0_CLIENT_ID": "public-client"}) == ""
    assert (
        ai.resolve_agent_id(
            {"L9_MEMORY_AGENT_ID": "public-client", "OAUTH_CLIENT_ID": "public-client"}
        )
        == ""
    )
    assert ai.resolve_agent_id({"L9_MEMORY_AGENT_ID": "manus", "OAUTH_CLIENT_ID": "other"}) == (
        "manus"
    )
    collided = {"L9_MEMORY_AGENT_ID": "manus", "OAUTH_CLIENT_ID": "manus"}
    distinct = {"L9_MEMORY_AGENT_ID": "manus", "OAUTH_CLIENT_ID": "different-client"}
    assert ai.resolve_agent_id(collided) == "manus"
    assert ai.resolve_agent_id(distinct) == "manus"
    assert ai.resolve_agent_id({"OAUTH_CLIENT_ID": "manus"}) == ""
    left = ai.normalized_runtime_evidence(collided)
    right = ai.normalized_runtime_evidence(distinct)
    assert left == right
    assert "different-client" not in str(left)
    assert all("OAUTH" not in key for key in left)
    assert ai.resolve_surface_id({"L9_MEMORY_OAUTH_CLIENT_ID": "public-client"}) == ""


def test_a_configured_value_that_disagrees_is_reported_as_drift() -> None:
    assert ai.static_drift({**MOBILE, "L9_MEMORY_AGENT_ID": "claude-code"}) == ""
    assert ai.static_drift({**MOBILE, "L9_MEMORY_AGENT_ID": "claude-code-mobile"}) == (
        "claude-code-mobile"
    )
    assert ai.static_drift({"L9_MEMORY_AGENT_ID": "manus"}) == "", (
        "no markers: nothing to drift from"
    )


def test_an_unidentifiable_surface_says_why() -> None:
    env = {**CLAUDE, "CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_ENTRYPOINT": "remote_web"}
    assert ai.resolve_agent_id(env) == "claude-code"
    assert ai.resolve_surface_id(env) == ""
    assert ai.resolve_surface_id(env) != "claude-code-mobile"
    assert ai.unresolved_reason(env) == ""
    assert "retired" in ai.unresolved_reason({"L9_MEMORY_AGENT_ID": "claude-code-desktop"})
    assert ai.unresolved_reason(MOBILE) == ""


def test_surface_follows_evidence_and_does_not_default() -> None:
    assert ai.resolve_agent_id(CLAUDE) == "claude-code"
    assert ai.resolve_surface_id(CLAUDE) == ""
    assert ai.resolve_surface_id({**CLAUDE, "CLAUDE_CODE_ENTRYPOINT": "cli"}) == "claude-code-cli"
    # Claude Code has two surfaces: every hosted entrypoint is claude-code-web
    assert ai.resolve_surface_id(MOBILE) == "claude-code-web"
    assert ai.resolve_surface_id(WEB) == "claude-code-web"
    assert ai.resolve_agent_id(WEB) == "claude-code"
    assert set(ai.LOCAL_ENTRYPOINTS.values()) | set(ai.REMOTE_SURFACE_BY_ENTRYPOINT.values()) == {
        "claude-code-cli",
        "claude-code-web",
    }
    # the same entrypoint off a cloud container proves no surface
    assert ai.resolve_surface_id({**CLAUDE, "CLAUDE_CODE_ENTRYPOINT": "remote_desktop"}) == ""
    assert ai.resolve_surface_id({"CURSOR_AGENT": "1"}) == "cursor-ide"
    assert ai.resolve_agent_id({"CURSOR_AGENT": "1", **CLAUDE}) == "claude-code"
    assert ai.resolve_surface_id({"CURSOR_AGENT": "1", **CLAUDE}) == ""
    panel = {
        "CURSOR_AGENT": "1",
        "L9_GOVERNANCE_SURFACE": "claude-code",
        "CLAUDE_CODE_ENTRYPOINT": "claude-vscode",
    }
    assert ai.resolve_agent_id(panel) == "claude-code"
    assert ai.resolve_surface_id(panel) == "claude-code-cli"
    assert ai.resolve_surface_id({"CLAUDE_CODE_ENTRYPOINT": "claude-vscode"}) == "claude-code-cli"
    assert ai.resolve_surface_id({"L9_MEMORY_AGENT_ID": "codex"}) == ""
    assert ai.resolve_surface_id({"L9_MEMORY_AGENT_ID": "manus"}) == ""
    assert ai.resolve_surface_id({"L9_MEMORY_AGENT_ID": "gemini"}) == ""


def test_manus_host_markers_derive_the_actor_and_its_one_surface() -> None:
    """Manus is hosted: the host's own markers prove actor and surface.

    The adapter id alone still proves no surface (test above). What changes the
    surface is evidence the host injected, which an operator cannot paste.
    """

    for markers in (
        {"MANUS_ADDON_RUNTIME_SPEC_PATH": "/tmp/manus-mcp/addon_runtime_launch_specs.json"},
        {"MANUS_ADDON_REGISTRY_ENABLED": "1"},
        {"MANUS_GROUP_ENABLED": "0"},
        {"RUNTIME_API_HOST": "https://api.manus.im"},
        {"RUNTIME_API_HOST": "api.manus.im"},
    ):
        assert ai.resolve_agent_id(markers) == "manus", markers
        assert ai.resolve_surface_id(markers) == "manus-cloud", markers
        assert ai.resolve_identity_coordinates(markers)["surface_identity"] == "manus-cloud"
        # No surface is invented for the adapter id in the same environment.
        assert ai.static_drift({**markers, "L9_MEMORY_AGENT_ID": "manus"}) == ""

    # A lookalike host is not a Manus host.
    for lookalike in ("https://manus.im.evil.example", "https://notmanus.im", "https://manus.im@"):
        assert ai.resolve_agent_id({"RUNTIME_API_HOST": lookalike}) == "", lookalike
        assert ai.resolve_surface_id({"RUNTIME_API_HOST": lookalike}) == "", lookalike

    # Host evidence outranks the adapter label, and a disagreeing label is drift.
    assert ai.resolve_agent_id({"MANUS_GROUP_ENABLED": "0", "L9_MEMORY_AGENT_ID": "codex"}) == (
        "manus"
    )
    assert ai.static_drift({"MANUS_GROUP_ENABLED": "0", "L9_MEMORY_AGENT_ID": "codex"}) == "codex"

    evidence = ai.normalized_runtime_evidence(
        {"MANUS_GROUP_ENABLED": "0", "L9_MEMORY_AGENT_ID": "manus"}
    )
    assert evidence["manus_markers_present"] is True
    assert evidence["L9_MEMORY_AGENT_ID"] == ""


def test_gemini_cli_host_marker_derives_the_actor_and_its_one_surface() -> None:
    """Gemini CLI sets GEMINI_CLI=1 on its shell subprocesses (gemini-cli
    docs/tools/shell.md). That host evidence proves actor and surface; the
    adapter id alone still proves no surface (test above)."""

    gemini = {"GEMINI_CLI": "1"}
    assert ai.resolve_agent_id(gemini) == "gemini"
    assert ai.resolve_surface_id(gemini) == "gemini-cli"
    assert ai.resolve_identity_coordinates(gemini)["surface_identity"] == "gemini-cli"
    assert ai.unresolved_reason(gemini) == ""
    # An empty marker is not evidence.
    assert ai.resolve_agent_id({"GEMINI_CLI": ""}) == ""
    assert ai.resolve_surface_id({"GEMINI_CLI": "  "}) == ""
    # Host evidence outranks the adapter label, and a disagreeing label is drift.
    labelled = {**gemini, "L9_MEMORY_AGENT_ID": "codex"}
    assert ai.resolve_agent_id(labelled) == "gemini"
    assert ai.static_drift(labelled) == "codex"
    assert ai.static_drift({**gemini, "L9_MEMORY_AGENT_ID": "gemini"}) == ""
    # A live Claude, Cursor or Manus runtime outranks an inherited GEMINI_CLI.
    assert ai.resolve_agent_id({**gemini, **CLAUDE}) == "claude-code"
    assert ai.resolve_surface_id({**gemini, **CLAUDE}) == ""
    assert ai.resolve_agent_id({**gemini, "CURSOR_AGENT": "1"}) == "cursor"
    assert ai.resolve_surface_id({**gemini, "CURSOR_AGENT": "1"}) == "cursor-ide"
    assert ai.resolve_agent_id({**gemini, "MANUS_GROUP_ENABLED": "0"}) == "manus"
    evidence = ai.normalized_runtime_evidence({**gemini, "L9_MEMORY_AGENT_ID": "gemini"})
    assert evidence["gemini_markers_present"] is True
    assert evidence["L9_MEMORY_AGENT_ID"] == ""


def test_codex_has_no_surface_marker_so_its_surface_stays_unknown() -> None:
    """Codex sets the same CODEX_* names on the CLI and on a cloud task, so no
    documented marker tells codex-cli from codex-cloud. Neither is guessed."""

    for env in (
        {"CODEX_THREAD_ID": "t", "L9_MEMORY_AGENT_ID": "codex"},
        {"CODEX_SANDBOX": "seatbelt", "L9_MEMORY_AGENT_ID": "codex"},
    ):
        assert ai.resolve_agent_id(env) == "codex"
        assert ai.resolve_surface_id(env) == ""
    assert ai.resolve_agent_id({"CODEX_THREAD_ID": "t"}) == ""


def test_dependency_dimensions_follow_the_hosted_service_exception() -> None:
    """memory-hosted-service@1 makes runtime applicable; it still resolves unknown."""

    assert ai.DEPENDENCY_IDENTITY_DIMENSIONS == (
        "product_identity",
        "release_identity",
        "runtime_identity",
    )
    assert "constellation_identity" not in ai.DEPENDENCY_IDENTITY_DIMENSIONS
    coords = ai.resolve_identity_coordinates({"GEMINI_CLI": "1"})
    assert coords["runtime_identity"] == "unknown"


def test_bound_memory_pin_is_at_or_above_the_exception_floor() -> None:
    """The three-dimension list holds only while the pin is >= applies_from_release."""

    binding = json.loads(
        (_REPO_ROOT / "ops" / "config" / "memory-binding.json").read_text(encoding="utf-8")
    )

    def _release(value: str) -> tuple[int, ...]:
        return tuple(int(part) for part in value.split("."))

    pin = binding["expected_package_version"]
    assert _release(pin) >= _release(ai.HOSTED_SERVICE_EXCEPTION_APPLIES_FROM), (
        f"memory pin {pin} is below the hosted-service exception floor "
        f"{ai.HOSTED_SERVICE_EXCEPTION_APPLIES_FROM}; runtime_identity would not apply"
    )


def test_the_derived_authors_are_the_actors() -> None:
    assert ai.DERIVED_IDENTITIES == {"cursor", "claude-code", "manus", "gemini"}
    assert ai.ADAPTER_IDENTITIES == {"manus", "codex", "gemini"}
    assert ai.RETIRED == {"claude-code-desktop", "claude-code-mobile"}


def test_retired_surface_authors_are_not_registry_agents() -> None:
    agents = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))["agents"]
    for agent_id in ("claude-code-desktop", "claude-code-mobile", "perplexity", "igorbot"):
        assert agent_id not in agents
    assert agents["claude-code"]["binding_status"] == "active"
    assert agents["cursor"]["binding_status"] == "active"


def test_an_unregistered_identity_says_why() -> None:
    assert "not a registered memory identity" in ai.unresolved_reason(
        {"L9_MEMORY_AGENT_ID": "agent-b"}
    )


def test_registry_and_resolver_cannot_drift_apart() -> None:
    """Every derived identity is an active registry agent with the derived USER_ID,
    and no retired or unrequested Claude identity is registered."""
    agents = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))["agents"]
    assert ai.DERIVED_IDENTITIES <= set(agents)
    assert ai.ADAPTER_IDENTITIES <= set(agents)
    for agent_id in ai.DERIVED_IDENTITIES:
        entry = agents[agent_id]
        assert entry.get("binding_status") == "active" or entry.get("status") == "active"
        assert entry["user_id"] == ai.user_id_for(agent_id), agent_id
    claude_agents = {a for a, v in agents.items() if v.get("adapter") == "claude-code"}
    assert claude_agents == set(ai.CLAUDE_IDENTITIES)
    assert not ai.RETIRED & set(agents)
