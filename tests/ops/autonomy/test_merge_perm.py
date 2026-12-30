"""Lane MERGE-PERM: the sanctioned merge invocation is pre-approved, nothing else is.

Spec: docs/campaigns/ci-core-analyze-01/lanes/MERGE-PERM.md (operator directive
2026-12-08: agent merges in every repository except Quantum-L9/.github, under the
existing gates).

* The governed settings template allows exactly the canonical
  ``stack_safe_merge.py --repo ... --run`` and ``--repo ... --queue ...`` forms, plus
  the repo-relative ``.venv/bin/python ops/autonomy/stack_safe_merge.py ... --run``
  form (SETTINGS-ALIGN, master M-ASN-CG-293), and no other merge transport (``gh pr
  merge``, the REST merge endpoint, curl, MCP merge tools, ``stack_safe_merge.py
  --print``, another interpreter path).
* ``stack_safe_merge.py`` itself refuses ``--repo Quantum-L9/.github`` (any case)
  for --run, --train and --batch before any GitHub call. ``--queue``, the only route
  into it, needs no operator instruction since the operator decision of 2026-12-30 and
  still ends MERGE_PENDING when a later gate cannot read GitHub.
* ``merge_gate.py`` still recognises the allowed invocation as a merge transport
  and still applies its checks to it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import merge_gate  # noqa: E402
import stack_safe_merge  # noqa: E402
from reconcile_claude_settings import consumer_settings, merge_workspace_settings  # noqa: E402

TEMPLATE = REPO / "environment/agents/adapters/claude-code/settings.template.json"
PROJECTED = REPO / ".claude/settings.json"
HELPER = REPO / "ops/autonomy/stack_safe_merge.py"
GATE = REPO / "ops/autonomy/merge_gate.py"
SHA = "b" * 40

#: The two rules, built from the one owner of the canonical merge prefix.
RUN_RULE = f"Bash({merge_gate.MERGE_COMMAND} --repo * --run)"
QUEUE_RULE = f"Bash({merge_gate.MERGE_COMMAND} --repo * --queue *)"
#: SETTINGS-ALIGN (master M-ASN-CG-293): the repo-relative --run form a CTO runs from
#: a governance worktree (auto mode refused CI and Memory CTO merges without it).
#: merge_gate recognises stack_safe_merge.py by script name, so it still applies.
REL_RUN_RULE = (
    "Bash(.venv/bin/python ops/autonomy/stack_safe_merge.py --repo * --pr * --head-sha * --run)"
)
MERGE_RULES = [RUN_RULE, QUEUE_RULE, REL_RUN_RULE]

RUN = f"{merge_gate.MERGE_COMMAND} --repo Quantum-L9/SEO-Bot --pr 53 --head-sha {SHA} --run"
QUEUE = f"{merge_gate.MERGE_COMMAND} --repo Quantum-L9/SEO-Bot --queue 53@{SHA} 54@{SHA}"
REL_RUN = (
    ".venv/bin/python ops/autonomy/stack_safe_merge.py "
    f"--repo Quantum-L9/SEO-Bot --pr 53 --head-sha {SHA} --run"
)


# --------------------------------------------------------------------------- matcher
# Claude Code Bash rule semantics (code.claude.com/docs/en/permissions, "Wildcard
# patterns", "Compound commands"): a rule matches the whole command text; `*` stands
# for any text, spaces included, anywhere in the rule; `:*` at the end is a trailing
# wildcard; a lone trailing ` *` also matches the bare command; a compound command
# runs without a prompt only when every subcommand is allowed.

_SEPARATORS = re.compile(r"\|\||&&|\|&|[;|&\n]")


def _rule_matches(rule: str, command: str) -> bool:
    if not (rule.startswith("Bash(") and rule.endswith(")")):
        return False
    body = rule[len("Bash(") : -1]
    if body.endswith(":*"):
        body = body[: -len(":*")] + " *"
    pattern = ".*".join(re.escape(part) for part in body.split("*"))
    if re.fullmatch(pattern, command, flags=re.DOTALL):
        return True
    if body.endswith(" *") and body.count("*") == 1:
        return command == body[: -len(" *")]
    return False


def _allowed(rules: list[str], command: str) -> bool:
    parts = [part.strip() for part in _SEPARATORS.split(command)]
    return all(any(_rule_matches(rule, part) for rule in rules) for part in parts if part)


def _template_allow() -> list[str]:
    return list(json.loads(TEMPLATE.read_text(encoding="utf-8"))["permissions"]["allow"])


# --------------------------------------------------------------------------- settings


def test_template_carries_exactly_the_merge_rules_once() -> None:
    allow = _template_allow()
    merge_entries = [rule for rule in allow if "stack_safe_merge" in rule]
    assert merge_entries == MERGE_RULES
    for rule in MERGE_RULES:
        assert allow.count(rule) == 1, rule


def test_canonical_run_and_queue_are_allowed() -> None:
    assert _allowed(MERGE_RULES, RUN)
    assert _allowed(MERGE_RULES, QUEUE)
    assert _allowed(_template_allow(), RUN)
    assert _allowed(_template_allow(), QUEUE)
    assert _allowed(MERGE_RULES, REL_RUN)
    assert _allowed(_template_allow(), REL_RUN)
    # --keep-branch / --preserve-ancestry sit before the mode flag in the canonical form.
    assert _allowed(
        MERGE_RULES,
        f"{merge_gate.MERGE_COMMAND} --repo o/r --pr 1 --head-sha {SHA} --preserve-ancestry --run",
    )


NEGATIVES = [
    "gh pr merge 53 --repo Quantum-L9/SEO-Bot --squash",
    "gh pr merge 53 --repo Quantum-L9/SEO-Bot --auto --merge",
    "gh api -X PUT repos/Quantum-L9/SEO-Bot/pulls/53/merge -f merge_method=squash",
    "gh api --method PUT repos/Quantum-L9/SEO-Bot/pulls/53/merge",
    "gh api --method PUT repos/Quantum-L9/SEO-Bot/pulls/53/ccr/auto_merge",
    "curl -X PUT -H 'Authorization: token x' "
    "https://api.github.com/repos/Quantum-L9/SEO-Bot/pulls/53/merge",
    f"{merge_gate.MERGE_COMMAND} --repo Quantum-L9/SEO-Bot --pr 53 --print",
    f"{merge_gate.MERGE_COMMAND} --repo Quantum-L9/SEO-Bot --pr 53 --json",
    f"{merge_gate.MERGE_COMMAND} --repo Quantum-L9/SEO-Bot --train 53 54",
    f'"/usr/bin/python3" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" '
    f"--repo Quantum-L9/SEO-Bot --pr 53 --head-sha {SHA} --run",
    f"python3 ops/autonomy/stack_safe_merge.py --repo Quantum-L9/SEO-Bot --pr 53 --head-sha {SHA} "
    "--run",
    f'"$HOME/.cursor-governance/.venv/bin/python" "/tmp/stack_safe_merge.py" '
    f"--repo o/r --pr 1 --head-sha {SHA} --run",
    # The repo-relative form is allowed for --run only, never --print or --train.
    ".venv/bin/python ops/autonomy/stack_safe_merge.py --repo o/r --pr 1 --print",
    ".venv/bin/python ops/autonomy/stack_safe_merge.py --repo o/r --train 1 2",
    f"{REL_RUN} && gh pr merge 1 --repo o/r",
    # A permitted merge does not carry a second command with it.
    f"{RUN} && curl -X PUT https://api.github.com/repos/o/r/pulls/1/merge",
    f"{RUN}; gh pr merge 1 --repo o/r",
    f"{QUEUE} | sh",
]


@pytest.mark.parametrize("command", NEGATIVES)
def test_no_other_merge_transport_is_allowed(command: str) -> None:
    assert not _allowed(MERGE_RULES, command), command
    assert not _allowed(_template_allow(), command), command


def test_no_mcp_merge_tool_or_broad_bash_is_allowed() -> None:
    allow = _template_allow()
    for rule in allow:
        assert rule not in {"Bash", "Bash(*)", "Bash(python*)", "Bash(gh*)", "Bash(gh pr:*)"}
        if rule.startswith("mcp__"):
            assert "merge" not in rule.lower() or rule.endswith("pull_request_read"), rule


def test_matcher_agrees_with_the_documented_examples() -> None:
    """Guard the guard: the matcher reproduces the documented rule semantics."""
    assert _rule_matches("Bash(git * main)", "git push origin main")
    assert _rule_matches("Bash(ls *)", "ls -la") and _rule_matches("Bash(ls *)", "ls")
    assert not _rule_matches("Bash(ls *)", "lsof")
    assert not _rule_matches("Bash(npm run build)", "npm run build --watch")
    assert _rule_matches("Bash(make pr:*)", "make pr")
    assert not _allowed(["Bash(safe-cmd *)"], "safe-cmd && other-cmd")


def test_rendered_settings_carry_the_rules_and_render_idempotently() -> None:
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    rendered = consumer_settings(template)
    once = merge_workspace_settings(template, rendered)
    twice = merge_workspace_settings(template, once)
    assert once == twice
    for settings in (rendered, once):
        allow = settings["permissions"]["allow"]
        assert [rule for rule in allow if "stack_safe_merge" in rule] == MERGE_RULES
    projected = json.loads(PROJECTED.read_text(encoding="utf-8"))["permissions"]["allow"]
    assert [rule for rule in projected if "stack_safe_merge" in rule] == MERGE_RULES


# --------------------------------------------------------------------------- refusal


def _stub_env(tmp_path: Path) -> tuple[dict[str, str], Path]:
    """A PATH whose gh, git and curl record any call and fail."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marker = tmp_path / "network-called"
    for name in ("gh", "git", "curl"):
        tool = bin_dir / name
        tool.write_text(f'#!/bin/sh\necho "{name} $*" >> "{marker}"\nexit 97\n', encoding="utf-8")
        tool.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
    for key in ("L9_STACK_PROBE_FILE", "L9_MERGE_AUTHORIZATION_FILE", "GH_TOKEN"):
        env.pop(key, None)
    return env, marker


@pytest.mark.parametrize(
    "repo",
    ["Quantum-L9/.github", "quantum-l9/.github", "QUANTUM-L9/.GITHUB", "Quantum-L9/.github.git"],
)
@pytest.mark.parametrize(
    "mode",
    [
        ["--pr", "7", "--head-sha", SHA, "--run"],
        ["--train", "7"],
        ["--batch", f"7@{SHA}"],
    ],
)
def test_dotgithub_is_refused_before_any_network_call(
    tmp_path: Path, repo: str, mode: list[str]
) -> None:
    env, marker = _stub_env(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(HELPER), "--repo", repo, *mode],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=60,
    )
    assert proc.returncode == stack_safe_merge.EXCLUDED_REPOSITORY_EXIT, proc.stderr
    assert not marker.exists(), marker.read_text(encoding="utf-8")
    payload = json.loads(proc.stdout)
    assert payload["status"] == "REFUSED"
    assert payload["code"] == "MERGE_REPOSITORY_EXCLUDED"
    assert "Quantum-L9/.github" in proc.stderr


def test_dotgithub_queue_reaches_the_later_gates_and_enqueues_nothing_unproven(
    tmp_path: Path,
) -> None:
    """--queue is not excluded: it reads GitHub, and an unreadable head is MERGE_PENDING."""
    env, marker = _stub_env(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(HELPER), "--repo", "Quantum-L9/.github", "--queue", f"7@{SHA}"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=60,
    )
    assert proc.returncode == stack_safe_merge.MERGE_PENDING_EXIT, proc.stderr
    assert "MERGE_REPOSITORY_EXCLUDED" not in proc.stdout
    [record] = json.loads(proc.stdout[: proc.stdout.rindex("}") + 1])["queue"]
    assert record["status"] == "MERGE_PENDING"
    calls = marker.read_text(encoding="utf-8")
    assert f"commits/{SHA}/" in calls, "the checks at the named head were read"
    assert "merge-async" not in calls and "enqueuePullRequest" not in calls


def test_other_repositories_are_not_excluded() -> None:
    for repo in (
        "Quantum-L9/Cursor-Governance",
        "Quantum-L9/SEO-Bot",
        "other/.github",
        "Quantum-L9/github",
    ):
        assert stack_safe_merge.excluded_repository_refusal(repo) is None, repo


def test_dotgithub_print_is_not_a_merge_and_is_not_refused(tmp_path: Path) -> None:
    """Only merging modes are refused; a dry --print still describes the selection."""
    probe = tmp_path / "probe.json"
    probe.write_text(
        json.dumps({"Quantum-L9/.github#7": {"head": "fix/leaf", "children": []}}), encoding="utf-8"
    )
    env = {**os.environ, "L9_STACK_PROBE_FILE": str(probe)}
    proc = subprocess.run(
        [sys.executable, str(HELPER), "--repo", "Quantum-L9/.github", "--pr", "7", "--print"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr


# --------------------------------------------------------------------------- merge_gate


@pytest.mark.parametrize("command", [RUN, QUEUE, REL_RUN])
def test_merge_gate_recognises_the_allowed_invocation(command: str) -> None:
    assert merge_gate._is_merge_attempt("Bash", {"command": command})


@pytest.mark.parametrize("command", [RUN, QUEUE, REL_RUN])
def test_merge_gate_still_denies_the_allowed_invocation_without_a_grant(
    tmp_path: Path, command: str
) -> None:
    """The permission rule removes the host prompt only; merge authority still decides."""
    empty_queue = tmp_path / "merge-queue.json"
    empty_queue.write_text('{"schema": "l9.merge-queue.v1", "queues": []}\n', encoding="utf-8")
    env = {
        **os.environ,
        "L9_L4_LOCAL_AUTONOMY": "1",
        "L9_MERGE_AUTHORITY_MODE": "strict",
        "L9_MERGE_QUEUE_FILE": str(empty_queue),
        "L9_MERGE_AUTHORIZATION_FILE": str(tmp_path / "no-grant.json"),
    }
    for key in ("L9_MERGE_AUTHORIZED", "L9_AUTONOMY_AUTONOMOUS_MERGE", "L9_LOCAL_PUSH_AUTHORIZED"):
        env.pop(key, None)
    proc = subprocess.run(
        [sys.executable, str(GATE)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    decision = json.loads(proc.stdout)
    rendered = json.dumps(decision)
    assert "deny" in rendered, rendered
    assert "MERGE_PENDING" in rendered, rendered
