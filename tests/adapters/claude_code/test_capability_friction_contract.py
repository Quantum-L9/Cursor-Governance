"""Claude Code capability-friction contract.

The vendor permission layer is not an L9 safety boundary. Safe edits, canonical
memory operations, and read-only inspection should not prompt; L9 policy still
decides whether each governed effect may proceed. Known GraphQL-backed GitHub
commands and raw publication writes must not be standing approvals.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

from reconcile_claude_settings import consumer_settings  # noqa: E402

TEMPLATE = ROOT / "environment/agents/adapters/claude-code/settings.template.json"
PROJECTED = ROOT / ".claude/settings.json"
PREFLIGHT = ROOT / "environment/agents/adapters/claude-code/hooks/bootstrap_capability_preflight.sh"
GRAPHQL = ROOT / "ops/scripts/lib/gh_graphql.sh"


def _settings(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_safe_edit_and_read_envelope_is_no_prompt() -> None:
    allow = set(_settings(TEMPLATE)["permissions"]["allow"])  # type: ignore[index]
    required = {
        "Edit",
        "Write",
        "NotebookEdit",
        "Bash(git status:*)",
        "Bash(git diff:*)",
        "Bash(git log:*)",
        "Bash(git show:*)",
        "Bash(git rev-parse:*)",
        "Bash(git merge-base:*)",
        "Bash(git remote get-url:*)",
        "Bash(git ls-files:*)",
        "Bash(git cat-file:*)",
        "Bash(gh api --method GET:*)",
        "Bash(gh run list:*)",
        "Bash(gh run view:*)",
        "Bash(make pr:*)",
    }
    assert required <= allow


def test_canonical_memory_operations_are_no_prompt() -> None:
    allow = set(_settings(TEMPLATE)["permissions"]["allow"])  # type: ignore[index]
    required = {
        "memory_health",
        "memory_search",
        "memory_hydrate",
        "memory_conflicts",
        "memory_phase_lock",
        "memory_write_agent",
        "memory_write_governed",
        "memory_close",
    }
    for prefix in HOSTED_MEMORY_PREFIXES:
        assert {prefix + tool for tool in required} <= allow


# The account connector's one nameable prefix. The terminal CLI fetches
# claude.ai connectors itself and names their tools
# mcp__claude_ai_<server>__<tool>, spaces and punctuation other than '-'
# becoming '_' (code.claude.com/docs/en/permissions, MCP). Cloud sessions get
# connectors from the cloud host as mcp__<connector-uuid>__<tool>, an opaque
# account-specific id no allow rule can name (see the opaque-prefix tests below
# and docs/campaigns/convergence-12-10/lanes/CONNECTOR-PREFIX.md).
HOSTED_MEMORY_PREFIXES = ("mcp__claude_ai_L9-Memory__",)


def test_relay_connector_calls_are_no_prompt_on_the_hosted_connector() -> None:
    """Every call the relay obliges the agent to make must already be approved.

    The Stop hook blocks the turn until each relayed record is carried to the
    account connector, so a call that prompts turns every turn into an operator
    dialog. Derived from the relay's own tool map, not restated.
    """
    from ops.memory.relay import CONNECTOR_TOOLS

    permissions = _settings(TEMPLATE)["permissions"]
    allow = set(permissions["allow"])  # type: ignore[index]
    deny = set(permissions["deny"])  # type: ignore[index]
    for prefix in HOSTED_MEMORY_PREFIXES:
        for tool in CONNECTOR_TOOLS.values():
            entry = prefix + tool.replace(".", "_")
            assert entry in allow, f"{entry}: relay requires it, so it must not prompt"
            assert entry not in deny, f"{entry}: relay requires it, so it must not be denied"


def test_hosted_connector_keeps_admin_and_generic_ingest_denied() -> None:
    permissions = _settings(TEMPLATE)["permissions"]
    allow = set(permissions["allow"])  # type: ignore[index]
    deny = set(permissions["deny"])  # type: ignore[index]
    for tool in (
        "memory_ingest",
        "memory_delete",
        "memory_promote",
        "memory_bootstrap",
        "memory_distill",
        "memory_invalidate_source",
    ):
        for prefix in HOSTED_MEMORY_PREFIXES:
            assert prefix + tool in deny
            assert prefix + tool not in allow


#: Recorded as the cloud form pending a proof step; no surface ever showed it
#: (the cloud host uses mcp__<connector-uuid>__), so it was retired by
#: CONNECTOR-PREFIX and must not come back as a rule naming no real surface.
RETIRED_CLOUD_PREFIX = "mcp__L9-Memory__"


def test_retired_cloud_prefix_carries_no_permission_entry() -> None:
    for path in (TEMPLATE, PROJECTED):
        permissions = _settings(path)["permissions"]
        for key in ("allow", "deny"):
            stale = [
                e
                for e in permissions[key]  # type: ignore[index]
                if e.startswith(RETIRED_CLOUD_PREFIX)
            ]
            assert not stale, f"{path.name} {key}: {stale}"


def test_readiness_recognizes_exactly_the_pinned_named_prefixes() -> None:
    import emit_claude_readiness as er  # noqa: PLC0415

    assert set(er.CONNECTOR_TOOL_PREFIXES) == set(HOSTED_MEMORY_PREFIXES)


#: Tool names observed in a hosted cloud session on 2026-12-10: claude.ai
#: connectors arrive as mcp__<connector-uuid>__<tool>, the operator's name never
#: appears (docs/campaigns/convergence-12-10/lanes/CONNECTOR-PREFIX.md).
OBSERVED_HOSTED_CONNECTOR_TOOLS = (
    "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__batch",
    "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__update",
    "mcp__69aa048e-0094-4183-94e1-110fbcfe1f9a__execute_sql",
    "mcp__69aa048e-0094-4183-94e1-110fbcfe1f9a__deploy_edge_function",
)


def _allow_matches(rule: str, tool: str) -> bool:
    """Claude Code's allow semantics for an MCP tool name.

    code.claude.com/docs/en/permissions (MCP; Tool name wildcards): mcp__<server>
    and mcp__<server>__* match the whole server, '*' is honoured only after a
    literal mcp__<server>__ prefix, and an unanchored glob such as mcp__* is
    skipped.
    """
    from fnmatch import fnmatchcase  # noqa: PLC0415

    if not rule.startswith("mcp__"):
        return False
    head, sep, tail = rule[len("mcp__") :].partition("__")
    if any(c in head for c in "*?["):
        return False  # glob in the server segment: skipped as an allow rule
    if not sep:
        return tool.startswith(f"mcp__{head}__")
    return fnmatchcase(tool, rule)


def test_no_allow_rule_globs_the_server_segment() -> None:
    """The opaque hosted prefix cannot be pre-approved by a server glob: Claude
    Code skips such an allow rule, and a broad one would approve every server."""
    allow = _settings(TEMPLATE)["permissions"]["allow"]  # type: ignore[index]
    for rule in allow:
        if rule.startswith("mcp__"):
            server = rule[len("mcp__") :].split("__", 1)[0]
            assert not any(c in server for c in "*?["), rule


def test_allow_rules_approve_no_other_hosted_connector_tool() -> None:
    allow = _settings(TEMPLATE)["permissions"]["allow"]  # type: ignore[index]
    for tool in OBSERVED_HOSTED_CONNECTOR_TOOLS:
        hits = [rule for rule in allow if _allow_matches(rule, tool)]
        assert not hits, f"{tool} approved by {hits}"


def test_template_records_the_observed_hosted_prefix_form() -> None:
    comment = " ".join(_settings(TEMPLATE)["_comment"])  # type: ignore[arg-type]
    assert "mcp__<connector-uuid>__" in comment
    assert "CONNECTOR-PREFIX.md" in comment


def test_graphql_and_raw_publish_are_not_standing_approvals() -> None:
    allow = set(_settings(TEMPLATE)["permissions"]["allow"])  # type: ignore[index]
    forbidden = {
        "Bash(git push:*)",
        "Bash(gh pr create:*)",
        "Bash(gh pr view:*)",
        "Bash(gh pr list:*)",
        "Bash(gh pr checks:*)",
        "Bash(gh pr merge:*)",
        "Bash(gh repo view:*)",
        "Bash(gh api --method POST:*)",
        "Bash(gh api -X POST:*)",
    }
    assert allow.isdisjoint(forbidden)


def test_preflight_is_registered_and_projects_without_drift() -> None:
    template = _settings(TEMPLATE)
    projected = _settings(PROJECTED)
    # The committed file is the reconciler's projection, not "template minus
    # comments": keys Claude Code ignores at project scope (syncClaudeAiSkills,
    # issue #690) are left out there. Ask the owner rather than re-derive it.
    assert projected == consumer_settings(template)

    groups = template["hooks"]["SessionStart"]  # type: ignore[index]
    commands = [
        hook["command"]
        for group in groups
        for hook in group.get("hooks", [])
        if isinstance(hook, dict)
    ]
    assert any("bootstrap_capability_preflight.sh" in command for command in commands)
    assert PREFLIGHT.is_file()


def test_preflight_routes_platform_helpers_to_l9_owners() -> None:
    text = PREFLIGHT.read_text(encoding="utf-8")
    assert "Do not invoke Register Repo Root" in text
    assert "canonical l9-graphite-memory control plane" in text
    assert "memory.phase_lock then memory.write_governed" in text
    # ADR-0031: the ordinary agent write takes no phase lock.
    assert "ordinary facts use memory.write_agent" in text
    assert "cto_wakeup" in text  # the /lcto check-in is not PR watching
    assert "Do not invoke Send Later" in text
    assert "publication is make pr only" in text
    assert "Do not invoke Add Repo for this repository at SessionStart" in text
    assert "genuinely different repository" in text
    assert "access=push" not in text
    assert "graphiti_memory_client.py" not in text


def _preflight_impact_line(workspace: Path, home: Path) -> str:
    env = {**os.environ, "HOME": str(home), "CLAUDE_PROJECT_DIR": str(workspace)}
    result = subprocess.run(
        ["bash", str(PREFLIGHT)], capture_output=True, text=True, env=env, timeout=30, check=False
    )
    assert result.returncode == 0, result.stderr
    context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    lines = [row for row in context.splitlines() if row.startswith("Impact: ")]
    assert len(lines) == 1, context
    return lines[0]


def test_preflight_names_the_live_graph_read_for_this_workspace(tmp_path: Path) -> None:
    """Before a shared component changes, the agent is told the exact read to run."""
    home = tmp_path / "home"
    home.mkdir()
    workspace = tmp_path / "widget-lib"
    workspace.mkdir()
    for argv in (
        ["git", "init", "-q", str(workspace)],
        [
            "git",
            "-C",
            str(workspace),
            "remote",
            "add",
            "origin",
            "https://github.com/example-org/widget-lib.git",
        ],
    ):
        subprocess.run(argv, check=True, capture_output=True, timeout=30)
    gov = f"{home}/.cursor-governance"
    line = _preflight_impact_line(workspace, home)
    assert (
        f"{gov}/.venv/bin/python {gov}/ops/autonomy/topology_ceg.py dependents"
        " example-org/widget-lib "
    ) in line
    # An empty answer is not "none", and the packets are the way when the graph cannot answer.
    assert 'NOT_OBSERVED, not "none"' in line
    assert f'{gov}/ops/scripts/topology_query.py find "<name>"' in line


def test_preflight_impact_line_does_not_invent_a_repository(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    outside = tmp_path / "no-repository"
    outside.mkdir()
    # tmp_path may sit under a checkout: stop git from finding one above it.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    line = _preflight_impact_line(outside, home)
    assert "topology_ceg.py dependents OWNER/NAME " in line


def test_preflight_send_later_line_cites_the_profile_pr_watch_key() -> None:
    """The Send Later ban is profile policy; the hook only delivers it."""
    import yaml

    profile = yaml.safe_load(
        (ROOT / "ops/autonomy/surface_profile.yaml").read_text(encoding="utf-8")
    )
    pr_watch = profile["l4_local_autonomy"]["post_push"]["pr_watch"]
    assert pr_watch == "subscribe_pr_activity_events_only"
    line = next(
        row
        for row in PREFLIGHT.read_text(encoding="utf-8").splitlines()
        if "Do not invoke Send Later" in row
    )
    assert f"post_push.pr_watch: {pr_watch}" in line


def test_primary_checkout_does_not_probe_or_request_add_repo(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    subprocess.run(["git", "init"], cwd=workspace, check=True, capture_output=True)
    subprocess.run(
        ["git", "remote", "add", "origin", "https://github.com/Quantum-L9/example-repo.git"],
        cwd=workspace,
        check=True,
        capture_output=True,
    )

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh_log = tmp_path / "gh.log"
    gh = bin_dir / "gh"
    gh.write_text(
        f"#!/usr/bin/env bash\nprintf '%s\\n' \"$*\" >> {gh_log!s}\nexit 99\n",
        encoding="utf-8",
    )
    gh.chmod(0o755)

    env = dict(os.environ)
    env["CLAUDE_PROJECT_DIR"] = str(workspace)
    env["CLAUDE_CODE_REMOTE"] = "true"
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    proc = subprocess.run(
        ["bash", str(PREFLIGHT)],
        cwd=workspace,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    context = payload["hookSpecificOutput"]["additionalContext"]
    assert "primary workspace GitHub repository: Quantum-L9/example-repo" in context
    assert "Repository scope: PRIMARY_CHECKOUT" in context
    assert "Do not invoke Add Repo for this repository at SessionStart" in context
    assert not gh_log.exists(), "SessionStart must not probe GitHub just to validate primary scope"


def test_hosted_surface_short_circuits_graphql_without_executing_gh(tmp_path: Path) -> None:
    log = tmp_path / "gh.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    stub.write_text(
        f"#!/usr/bin/env bash\nprintf '%s\\n' \"$*\" >> {log!s}\nexit 99\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)

    script = f"""
set -u
export PATH={bin_dir!s}:$PATH
export CLAUDE_CODE_REMOTE=true
source {GRAPHQL!s}
rc1=0
GH_GRAPHQL_NOTED=1
gh_graphql pr view --json number >/dev/null 2>/dev/null || rc1=$?
rc2=0
gh pr create --title x >/dev/null 2>/dev/null || rc2=$?
printf '%s %s %s\\n' "$GH_GRAPHQL_UNSUPPORTED" "$rc1" "$rc2"
"""
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    flag, rc1, rc2 = proc.stdout.strip().split()
    assert flag == "1"
    assert int(rc1) != 0
    assert int(rc2) != 0
    assert not log.exists(), "hosted GraphQL guard still executed gh"


def test_rest_get_still_passes_through_graphql_guard(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    stub.write_text(
        '#!/usr/bin/env bash\n[ "$1 $2 $3" = "api --method GET" ] || exit 98\nprintf \'ok\\n\'\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)

    script = f"""
set -e
export PATH={bin_dir!s}:$PATH
export CLAUDE_CODE_REMOTE=true
source {GRAPHQL!s}
gh api --method GET repos/Quantum-L9/Cursor-Governance
"""
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"
