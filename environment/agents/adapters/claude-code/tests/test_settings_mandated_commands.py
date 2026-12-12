#!/usr/bin/env python3
"""Every standing command L9 law mandates has an allow rule (lane SETTINGS-ALIGN).

Operator question (master M-ASN-CG-293): what in settings.template.json lags
current L9 capabilities. A command the law tells an agent to run, and that
prompts anyway, is friction the law itself creates: in auto mode it is refused,
and on a watched session it waits on a click. This file is the one source list of
those mandated standing commands; every entry must be allowed by the template,
and the projected .claude/settings.json must carry the same allow list.

Only commands L9 already mandates are listed (rules 48/88 publish path,
CANONICAL_LAW §6.2.15 merge tool, governance/cto-mode/MODE.yaml campaign
tooling, rule 03 operator memory CLI, the claude-code-remote read-only and
check-in tools, and the two REST maintenance endpoints). An allow rule only
removes the vendor's approval prompt; every PreToolUse gate (merge_gate,
local_execution_gate, worktree isolation) still runs on these commands. Nothing
here broadens a merge, contents or settings route, and no wildcard MCP rule is
added.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ADAPTER = Path(__file__).resolve().parents[1]
REPO = ADAPTER.parents[3]
TEMPLATE = ADAPTER / "settings.template.json"
PROJECTED = REPO / ".claude" / "settings.json"

PY = '"$HOME/.cursor-governance/.venv/bin/python"'
SHA = "b" * 40


def _abs(script: str) -> str:
    return f'{PY} "$HOME/.cursor-governance/ops/autonomy/{script}"'


def _both(script: str, *args: str) -> list[str]:
    """The absolute (governance clone) and repo-relative spellings of one command."""
    tail = " ".join(args)
    return [f"{_abs(script)} {tail}".rstrip(), f"python3 ops/autonomy/{script} {tail}".rstrip()]


#: The single source list: concrete command lines each mandated tool is invoked with.
MANDATED_COMMANDS: list[str] = [
    # Publish path (rules 48 and 88; swarm children publish with PR_REMEDIATE=1).
    "make pr",
    "PR_REMEDIATE=0 make pr",
    "PR_REMEDIATE=1 make pr",
    "l9 pr",
    "PR_REMEDIATE=0 l9 pr",
    "PR_REMEDIATE=1 l9 pr",
    *_both("l4_local.py", "begin", "--contract-id", "LANE-X"),
    *_both("l4_local.py", "authorize-release"),
    *_both("l4_local.py", "status"),
    # The one merge tool (CANONICAL_LAW §6.2.15/§6.2.17) and the merge board.
    f"{_abs('stack_safe_merge.py')} --repo Quantum-L9/X --pr 7 --head-sha {SHA} --run",
    f"{_abs('stack_safe_merge.py')} --repo Quantum-L9/X --queue 7@{SHA}",
    ".venv/bin/python ops/autonomy/stack_safe_merge.py "
    f"--repo Quantum-L9/X --pr 7 --head-sha {SHA} --run",
    *_both("pr_board.py", "--repo", "Quantum-L9/X", "--pr", "7"),
    # CTO protocol tooling (governance/cto-mode/MODE.yaml campaign_tooling).
    *[c for a in ("on", "off", "launch-spec", "child-prompt") for c in _both("cto_mode.py", a)],
    *[
        c
        for a in ("tick", "decide", "pool", "send", "ready-check", "transfer-packet")
        for c in _both("cto_campaign.py", a)
    ],
    *_both("cto_claims.py", "check"),
    *_both("cto_train.py", "plan"),
    *_both("cto_integrate.py", "check"),
    *_both("ci_triage.py", "classify"),
    *_both("audit_verdict.py", "check"),
    *[
        c
        for a in ("register-cto", "register-auditor", "trailer")
        for c in _both("session_role.py", a)
    ],
    *[c for a in ("handoff", "status", "check") for c in _both("session_debt.py", a)],
    # Operator memory CLI (rule 03; exempt in memory_gate).
    *[
        f"{py} -m ops.memory.cli {a} --workspace ."
        for py in ("python", "python3")
        for a in ("hydrate", "search", "resolve", "health", "readiness")
    ],
    *[
        f"{py} -m ops.memory.agent_write {a}"
        for py in ("python", "python3")
        for a in ("build", "validate")
    ],
    # REST maintenance endpoints (never merge, contents or settings).
    "gh api --method PUT repos/Quantum-L9/X/pulls/7/update-branch",
    "gh api -X POST repos/Quantum-L9/X/actions/runs/123/rerun-failed-jobs",
]

#: Mandated MCP tools: claude-code-remote read-only and check-in tools, and the
#: PR-activity subscription under the server that actually exposes it.
MANDATED_MCP_TOOLS: list[str] = [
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
]

#: Session and environment changes stay prompting.
STILL_PROMPTING_MCP_TOOLS = [
    "mcp__claude-code-remote__create_session",
    "mcp__claude-code-remote__archive_session",
    "mcp__claude-code-remote__unarchive_session",
    "mcp__claude-code-remote__create_environment",
    "mcp__claude-code-remote__update_environment",
    "mcp__claude-code-remote__switch_environment",
]

#: Routes this lane must not open: merge, contents and settings endpoints.
NEVER_ALLOWED_COMMANDS = [
    "gh api --method PUT repos/Quantum-L9/X/pulls/7/merge",
    "gh api -X PUT repos/Quantum-L9/X/pulls/7/merge",
    "gh api --method PUT repos/Quantum-L9/X/contents/README.md",
    "gh api --method PATCH repos/Quantum-L9/X",
    "gh api -X POST repos/Quantum-L9/X/actions/runs/123/rerun-failed-jobs --method PUT",
    "gh pr merge 7",
]

# Claude Code Bash rule semantics (code.claude.com/docs/en/permissions): a rule
# matches the whole command; `*` is any text, spaces included; a trailing `:*` is a
# word-boundary prefix wildcard; a compound command needs every part allowed.
_SEPARATORS = re.compile(r"\|\||&&|\|&|[;|&\n]")


def _rule_matches(rule: str, command: str) -> bool:
    if not (rule.startswith("Bash(") and rule.endswith(")")):
        return False
    body = rule[len("Bash(") : -1]
    if body.endswith(":*"):
        prefix = body[: -len(":*")]
        pattern = ".*".join(re.escape(part) for part in prefix.split("*"))
        return bool(re.fullmatch(pattern + r"(?:\s.*)?", command, flags=re.DOTALL))
    pattern = ".*".join(re.escape(part) for part in body.split("*"))
    return bool(re.fullmatch(pattern, command, flags=re.DOTALL))


def _allowed(rules: list[str], command: str) -> bool:
    parts = [part.strip() for part in _SEPARATORS.split(command)]
    return all(any(_rule_matches(rule, part) for rule in rules) for part in parts if part)


def _permissions(path: Path) -> dict[str, list[str]]:
    return json.loads(path.read_text(encoding="utf-8"))["permissions"]


class MandatedCommandsAllowed(unittest.TestCase):
    def test_every_mandated_command_has_an_allow_rule(self) -> None:
        allow = _permissions(TEMPLATE)["allow"]
        missing = [c for c in MANDATED_COMMANDS if not _allowed(allow, c)]
        self.assertEqual(missing, [], "mandated commands with no allow rule")

    def test_every_mandated_mcp_tool_is_allowed(self) -> None:
        allow = set(_permissions(TEMPLATE)["allow"])
        self.assertEqual([t for t in MANDATED_MCP_TOOLS if t not in allow], [])

    def test_session_and_environment_changes_still_prompt(self) -> None:
        allow = set(_permissions(TEMPLATE)["allow"])
        self.assertEqual([t for t in STILL_PROMPTING_MCP_TOOLS if t in allow], [])
        self.assertFalse([r for r in allow if r.startswith("mcp__") and r.endswith("*")])

    def test_no_merge_contents_or_settings_route_is_opened(self) -> None:
        allow = _permissions(TEMPLATE)["allow"]
        opened = [c for c in NEVER_ALLOWED_COMMANDS if _allowed(allow, c)]
        self.assertEqual(opened, [])

    def test_no_mandated_rule_is_also_denied(self) -> None:
        perms = _permissions(TEMPLATE)
        self.assertEqual(set(perms["allow"]) & set(perms["deny"]), set())

    def test_projection_carries_the_template_allow_list(self) -> None:
        self.assertEqual(_permissions(PROJECTED)["allow"], _permissions(TEMPLATE)["allow"])

    def test_matcher_follows_the_documented_semantics(self) -> None:
        self.assertTrue(_rule_matches("Bash(make pr:*)", "make pr"))
        self.assertTrue(_rule_matches("Bash(make pr:*)", "make pr OPEN_PR=0"))
        self.assertFalse(_rule_matches("Bash(make pr:*)", "make precommit-repo"))
        self.assertFalse(_allowed(["Bash(l9 pr:*)"], "l9 pr && gh pr merge 7"))


if __name__ == "__main__":
    unittest.main()
