#!/usr/bin/env python3
"""memory_record_reuse: allowed for the authenticated agent lane, refused for hooks.

Operator disposition 3 (REUSE-ALLOW, 2026-12-09), verbatim: "3. Authorized:
permit memory_record_reuse through the existing authenticated agent-lane MCP
interfaces. Preserve server-side namespace authorization, actor attribution and
all hook-principal prohibitions. No other tool permissions are authorized to
change."

The agent-lane MCP interfaces are the account connector L9-Memory, named
mcp__claude_ai_L9-Memory__* (terminal CLI). The cloud host names it by an
opaque mcp__<connector-uuid>__ prefix no rule can name; the unobserved named
cloud alias mcp__L9-Memory__* was retired by CONNECTOR-PREFIX (CTO answer
2026-12-10, Q3), which removed its entries from these pins.
This module asserts durable invariants with no git-history relativity:
(a) the agent-lane alias of memory_record_reuse is allowed, and not denied, in
    the template and in the rendered .claude/settings.json;
(b) every other allow and deny entry equals the pinned sets below (the template
    at main b082b426, which merged #1832). Any other added, removed or moved
    permission fails here; a later authorized permission change updates these
    pins in the same pull request (PERM-GH-MAKEPR, #1835, added its three make
    pr forms; COMMAND-CENTER-EVICTION-01, 2026-12-22, added the two read-only
    l9-command-center tools);
(c) the hook-principal prohibition is intact: HOOK_FORBIDDEN_OPERATIONS still
    holds record_reuse and every hook envelope refuses it.

An earlier form of (b) diffed the template against merge-base(HEAD, origin/main).
That holds only while the change is unmerged: on main the delta is empty, so it
failed on main and in every merge group (main b082b426, governance-self-check).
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
AGENT_LANE = frozenset(
    {
        "mcp__claude_ai_L9-Memory__memory_record_reuse",
    }
)

PINNED_ALLOW = frozenset(
    {
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/coding_agent_mode.py" on:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_role.py" register-child:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo * --queue *)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo * --run)',  # noqa: E501
        'Bash(GOVERNANCE_SYNC_PUSH=0 GOVERNANCE_SYNC_HARD_RESET=0 bash "$HOME/.cursor-governance/skills/l9-repo-sync/scripts/ff.sh" --ssot:*)',  # noqa: E501
        "Bash(gh api --method GET:*)",
        "Bash(gh run list:*)",
        "Bash(gh run rerun:*)",
        "Bash(gh run view:*)",
        "Bash(gh run watch:*)",
        "Bash(git add --:*)",
        "Bash(git branch:*)",
        "Bash(git cat-file:*)",
        "Bash(git checkout:*)",
        "Bash(git commit:*)",
        "Bash(git diff:*)",
        "Bash(git fetch:*)",
        "Bash(git log:*)",
        "Bash(git ls-files:*)",
        "Bash(git merge-base:*)",
        "Bash(git remote get-url:*)",
        "Bash(git rev-parse:*)",
        "Bash(git show:*)",
        "Bash(git status:*)",
        "Bash(git switch:*)",
        "Bash(git worktree:*)",
        "Bash(make claude-env:*)",
        "Bash(make pr:*)",
        # PERM-GH-MAKEPR (#1835): the make pr forms, operator-authorized 2026-12-09.
        "Bash(OPEN_PR=0 make pr:*)",
        "Bash(PR_REMEDIATE=0 make pr:*)",
        'Bash(make -C "$GOV" pr:*)',
        # SETTINGS-ALIGN (master M-ASN-CG-293): standing commands L9 law already mandates;
        # the single source list is test_settings_mandated_commands.py.
        "Bash(PR_REMEDIATE=1 make pr:*)",
        "Bash(l9 pr:*)",
        "Bash(PR_REMEDIATE=0 l9 pr:*)",
        "Bash(PR_REMEDIATE=1 l9 pr:*)",
        "Bash(python3 ops/autonomy/l4_local.py begin:*)",
        "Bash(python3 ops/autonomy/l4_local.py authorize-release:*)",
        "Bash(python3 ops/autonomy/l4_local.py status:*)",
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/l4_local.py" begin:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/l4_local.py" authorize-release:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/l4_local.py" status:*)',  # noqa: E501
        "Bash(.venv/bin/python ops/autonomy/stack_safe_merge.py --repo * --pr * --head-sha * --run)",  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/pr_board.py" --repo:*)',  # noqa: E501
        "Bash(python3 ops/autonomy/pr_board.py --repo:*)",
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" on:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" off:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" launch-spec:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" child-prompt:*)',  # noqa: E501
        "Bash(python3 ops/autonomy/cto_mode.py on:*)",
        "Bash(python3 ops/autonomy/cto_mode.py off:*)",
        "Bash(python3 ops/autonomy/cto_mode.py launch-spec:*)",
        "Bash(python3 ops/autonomy/cto_mode.py child-prompt:*)",
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" tick:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" decide:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" pool:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" send:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" ready-check:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" transfer-packet:*)',  # noqa: E501
        "Bash(python3 ops/autonomy/cto_campaign.py tick:*)",
        "Bash(python3 ops/autonomy/cto_campaign.py decide:*)",
        "Bash(python3 ops/autonomy/cto_campaign.py pool:*)",
        "Bash(python3 ops/autonomy/cto_campaign.py send:*)",
        "Bash(python3 ops/autonomy/cto_campaign.py ready-check:*)",
        "Bash(python3 ops/autonomy/cto_campaign.py transfer-packet:*)",
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_claims.py":*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_train.py":*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_integrate.py":*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/ci_triage.py":*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/audit_verdict.py":*)',  # noqa: E501
        "Bash(python3 ops/autonomy/cto_claims.py:*)",
        "Bash(python3 ops/autonomy/cto_train.py:*)",
        "Bash(python3 ops/autonomy/cto_integrate.py:*)",
        "Bash(python3 ops/autonomy/ci_triage.py:*)",
        "Bash(python3 ops/autonomy/audit_verdict.py:*)",
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_role.py" register-cto:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_role.py" register-auditor:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_role.py" trailer:*)',  # noqa: E501
        "Bash(python3 ops/autonomy/session_role.py register-cto:*)",
        "Bash(python3 ops/autonomy/session_role.py register-auditor:*)",
        "Bash(python3 ops/autonomy/session_role.py trailer:*)",
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_debt.py" handoff:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_debt.py" status:*)',  # noqa: E501
        'Bash("$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/session_debt.py" check:*)',  # noqa: E501
        "Bash(python3 ops/autonomy/session_debt.py handoff:*)",
        "Bash(python3 ops/autonomy/session_debt.py status:*)",
        "Bash(python3 ops/autonomy/session_debt.py check:*)",
        "Bash(python -m ops.memory.cli hydrate:*)",
        "Bash(python -m ops.memory.cli search:*)",
        "Bash(python -m ops.memory.cli resolve:*)",
        "Bash(python -m ops.memory.cli health:*)",
        "Bash(python -m ops.memory.cli readiness:*)",
        "Bash(python3 -m ops.memory.cli hydrate:*)",
        "Bash(python3 -m ops.memory.cli search:*)",
        "Bash(python3 -m ops.memory.cli resolve:*)",
        "Bash(python3 -m ops.memory.cli health:*)",
        "Bash(python3 -m ops.memory.cli readiness:*)",
        "Bash(python -m ops.memory.agent_write build:*)",
        "Bash(python -m ops.memory.agent_write validate:*)",
        "Bash(python3 -m ops.memory.agent_write build:*)",
        "Bash(python3 -m ops.memory.agent_write validate:*)",
        "Bash(gh api --method PUT repos/*/pulls/*/update-branch)",
        "Bash(gh api -X POST repos/*/actions/runs/*/rerun-failed-jobs)",
        "mcp__claude-code-remote__subscribe_pr_activity",
        "mcp__claude-code-remote__unsubscribe_pr_activity",
        "mcp__claude-code-remote__list_sessions",
        "mcp__claude-code-remote__get_session",
        "mcp__claude-code-remote__list_events",
        "mcp__claude-code-remote__get_event",
        "mcp__claude-code-remote__list_triggers",
        "mcp__claude-code-remote__get_trigger",
        "mcp__claude-code-remote__get_environment",
        "mcp__claude-code-remote__list_environments",
        "mcp__claude-code-remote__list_repos",
        "mcp__claude-code-remote__read_documentation",
        "mcp__claude-code-remote__send_later",
        "mcp__claude-code-remote__create_trigger",
        "mcp__claude-code-remote__update_trigger",
        "mcp__claude-code-remote__delete_trigger",
        "Bash(python3 -u ops/scripts/pr_threads.py:*)",
        "Bash(python3 ops/scripts/pr_threads.py:*)",
        "Bash(python3 ~/.cursor-governance/ops/scripts/pr_threads.py:*)",
        "Edit",
        "Glob",
        "Grep",
        "NotebookEdit",
        "Read",
        "Write",
        "mcp__claude-code-remote__add_repo",
        "mcp__claude-code-remote__register_repo_root",
        "mcp__claude-code-remote__send_message",
        "mcp__claude_ai_L9-Memory__memory_capabilities",
        "mcp__claude_ai_L9-Memory__memory_close",
        "mcp__claude_ai_L9-Memory__memory_conflicts",
        "mcp__claude_ai_L9-Memory__memory_get",
        "mcp__claude_ai_L9-Memory__memory_graph_capabilities",
        "mcp__claude_ai_L9-Memory__memory_graph_centrality",
        "mcp__claude_ai_L9-Memory__memory_graph_community",
        "mcp__claude_ai_L9-Memory__memory_graph_link_prediction",
        "mcp__claude_ai_L9-Memory__memory_graph_neighborhood",
        "mcp__claude_ai_L9-Memory__memory_graph_path",
        "mcp__claude_ai_L9-Memory__memory_graph_search",
        "mcp__claude_ai_L9-Memory__memory_graph_semantic_search",
        "mcp__claude_ai_L9-Memory__memory_graph_structural_embedding",
        "mcp__claude_ai_L9-Memory__memory_graph_structural_similarity",
        "mcp__claude_ai_L9-Memory__memory_graph_traverse",
        "mcp__claude_ai_L9-Memory__memory_health",
        "mcp__claude_ai_L9-Memory__memory_hydrate",
        "mcp__claude_ai_L9-Memory__memory_ingest_governed_candidate",
        "mcp__claude_ai_L9-Memory__memory_lineage",
        "mcp__claude_ai_L9-Memory__memory_list",
        "mcp__claude_ai_L9-Memory__memory_phase_lock",
        "mcp__claude_ai_L9-Memory__memory_record_reuse",
        "mcp__claude_ai_L9-Memory__memory_search",
        "mcp__claude_ai_L9-Memory__memory_verify_phase_lock",
        "mcp__claude_ai_L9-Memory__memory_write_agent",
        "mcp__claude_ai_L9-Memory__memory_write_governed",
        "mcp__claude_ai_L9-Memory__write_agent",
        "mcp__context7__query-docs",
        "mcp__context7__resolve-library-id",
        "mcp__github__actions_get",
        "mcp__github__actions_list",
        "mcp__github__get_check_run",
        "mcp__github__get_commit",
        "mcp__github__get_file_contents",
        "mcp__github__get_job_logs",
        "mcp__github__get_latest_release",
        "mcp__github__get_me",
        "mcp__github__issue_read",
        "mcp__github__list_branches",
        "mcp__github__list_commits",
        "mcp__github__list_issues",
        "mcp__github__list_pull_requests",
        "mcp__github__list_releases",
        "mcp__github__list_tags",
        "mcp__github__pull_request_read",
        "mcp__github__search_code",
        "mcp__github__search_issues",
        "mcp__github__search_pull_requests",
        "mcp__github__subscribe_pr_activity",
        "mcp__github__unsubscribe_pr_activity",
        "mcp__github__update_pull_request",
        "mcp__l9-command-center__command_center_read",
        "mcp__l9-command-center__command_center_status",
        "mcp__plugin_context7_context7__query-docs",
        "mcp__plugin_context7_context7__resolve-library-id",
    }
)

PINNED_DENY = frozenset(
    {
        "Bash(make push:*)",
        "Bash(rm -rf:*)",
        "Read(./.env)",
        "Read(./.mcp.json)",
        "mcp__claude_ai_L9-Memory__bootstrap",
        "mcp__claude_ai_L9-Memory__conflicts",
        "mcp__claude_ai_L9-Memory__graphiti_query",
        "mcp__claude_ai_L9-Memory__graphiti_write_governed",
        "mcp__claude_ai_L9-Memory__health",
        "mcp__claude_ai_L9-Memory__memory_bootstrap",
        "mcp__claude_ai_L9-Memory__memory_delete",
        "mcp__claude_ai_L9-Memory__memory_distill",
        "mcp__claude_ai_L9-Memory__memory_export",
        "mcp__claude_ai_L9-Memory__memory_ingest",
        "mcp__claude_ai_L9-Memory__memory_invalidate_source",
        "mcp__claude_ai_L9-Memory__memory_promote",
        "mcp__claude_ai_L9-Memory__memory_synthesize_procedures",
        "mcp__claude_ai_L9-Memory__phase_lock",
        "mcp__claude_ai_L9-Memory__search",
        "mcp__claude_ai_L9-Memory__verify_phase_lock",
        "mcp__claude_ai_L9-Memory__write",
        "mcp__github__create_pull_request",
        "mcp__github__push_files",
        "mcp__graphiti-memory__*",
    }
)


def _permissions(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["permissions"]


def test_both_agent_lane_aliases_are_allowed_and_not_denied() -> None:
    for path in (TEMPLATE, RENDERED):
        perms = _permissions(path)
        for name in sorted(AGENT_LANE):
            assert name in perms["allow"], f"{path}: {name} not allowed"
            assert name not in perms["deny"], f"{path}: {name} still denied"


def test_the_pins_carry_the_aliases_in_allow_only() -> None:
    assert AGENT_LANE <= PINNED_ALLOW
    assert AGENT_LANE.isdisjoint(PINNED_DENY)


def test_every_other_allow_entry_equals_the_pin() -> None:
    allow = _permissions(TEMPLATE)["allow"]
    assert len(allow) == len(set(allow)), "duplicate allow entries"
    assert set(allow) - AGENT_LANE == PINNED_ALLOW - AGENT_LANE


def test_every_other_deny_entry_equals_the_pin() -> None:
    deny = _permissions(TEMPLATE)["deny"]
    assert len(deny) == len(set(deny)), "duplicate deny entries"
    assert set(deny) == PINNED_DENY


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
