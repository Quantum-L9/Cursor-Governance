"""Lane D02-P (CG-ARC-01, D-02 realization R4): merge-gate parity and fail-closed.

Witness: the D-02 enforcement audit, findings F4, F13, F14, F19 and F7, and the
surface_profile drift, assigned by CTO session_01FYrDGW2Q8cMDHfRpVvLxCH (CTO ASSIGN D02-P).
``ops/config/merge-authority.json`` stays ``enforcement: disabled``; nothing here changes the
effective policy while disabled except the listed fail-open holes. Each group below fails on
``origin/main``; the never-waive set and the sanctioned ``stack_safe_merge.py --queue`` route
are pinned in disabled mode.

Merge commands are assembled from parts (``GH_MERGE``) so the text of this file is not itself
read as a merge by the hooks that judge the shell commands that edit it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = REPO_ROOT / "ops" / "autonomy"
HOOKS = REPO_ROOT / "ops" / "hooks"
sys.path.insert(0, str(AUTONOMY))
sys.path.insert(0, str(HOOKS))

import before_mcp_merge_gate as mcp_hook  # noqa: E402
import before_shell_execution_gate as shell_hook  # noqa: E402
import merge_authority_switch as switch  # noqa: E402
import merge_gate  # noqa: E402
import stack_safe_merge  # noqa: E402

GH_MERGE = "gh pr " + "merge"
SHA = "a" * 40
REPO = "Quantum-L9/Cursor-Governance"
GATE = AUTONOMY / "merge_gate.py"


@pytest.fixture(autouse=True)
def _disabled(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The shipped mode, read the way production reads it; no breakglass, no child role, and
    no merge queue listed (the queue route is pinned separately, against the real list)."""
    queues = tmp_path / "merge-queue.json"
    queues.write_text(json.dumps({"queues": []}), encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(queues))
    monkeypatch.setenv(switch.ENV_OVERRIDE, "disabled")
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    monkeypatch.setattr(merge_gate.session_role, "is_child", lambda _sid: False)


def _bash(command: str) -> tuple[str, dict[str, Any]]:
    return "Bash", {"command": command}


# --- F4: Cursor shell and MCP hooks run merge_gate.py -------------------------------------


def _shell_event(command: str, cwd: Path) -> dict[str, Any]:
    return {"command": command, "cwd": str(cwd)}


def test_cursor_shell_gate_runs_the_merge_gate(tmp_path: Path) -> None:
    ops = REPO_ROOT / "ops"
    permission, message = shell_hook._merge(
        _shell_event(f"{GH_MERGE} 12 --admin --merge", tmp_path), ops
    )
    assert permission == "deny" and message == merge_gate.NEVER_WAIVE_REASON
    assert shell_hook._merge(_shell_event("ls -la", tmp_path), ops) == ("allow", None)


def test_cursor_shell_gate_denies_auto_merge_end_to_end(tmp_path: Path) -> None:
    event = _shell_event(f"{GH_MERGE} 12 --auto --merge", tmp_path)
    env = {**os.environ, switch.ENV_OVERRIDE: "disabled"}
    env.pop("L9_MERGE_AUTHORIZED", None)
    proc = subprocess.run(
        [sys.executable, str(HOOKS / "before_shell_execution_gate.py")],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    verdict = json.loads(proc.stdout.strip().splitlines()[-1])
    assert verdict["permission"] == "deny", proc.stdout + proc.stderr
    assert "auto-merge" in verdict["user_message"]


def test_cursor_shell_gate_fails_closed_when_the_merge_gate_cannot_load(
    tmp_path: Path,
) -> None:
    empty_ops = tmp_path / "ops"
    (empty_ops / "autonomy").mkdir(parents=True)
    permission, message = shell_hook._merge(_shell_event("ls", tmp_path), empty_ops)
    assert permission == "deny" and message == shell_hook.INTERNAL_EVALUATION_ERROR


@pytest.mark.parametrize(
    ("payload", "denied"),
    [
        ({"tool_name": "merge_pull_request", "tool_input": '{"admin": true}'}, True),
        ({"tool_name": "enable_pr_auto_merge", "tool_input": {}, "server": "github"}, True),
        ({"tool_name": "get_pull_request", "tool_input": '{"pullNumber": 1}'}, False),
        ({"tool_name": "merge_pull_request", "tool_input": "{}"}, False),  # disabled mode
    ],
)
def test_cursor_mcp_gate_judges_bare_tool_names(payload: dict[str, Any], denied: bool) -> None:
    permission, _message = mcp_hook.verdict(json.dumps(payload))
    assert (permission == "deny") is denied


def test_cursor_mcp_tool_names_take_the_claude_form() -> None:
    event, _ = mcp_hook.normalize(
        {"tool_name": "merge_pull_request", "url": "https://api.githubcopilot.com/mcp/"}
    )
    assert (
        event is not None and event["tool_name"] == "mcp__api_githubcopilot_com__merge_pull_request"
    )


def test_cursor_mcp_hook_script_runs_the_merge_gate_first(tmp_path: Path) -> None:
    payload = {"tool_name": "merge_pull_request", "tool_input": '{"admin": true}'}
    env = {**os.environ, switch.ENV_OVERRIDE: "disabled", "HOME": str(tmp_path)}
    proc = subprocess.run(
        ["bash", str(HOOKS / "before_mcp_code_graph_gate.sh")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    verdict = json.loads(proc.stdout.strip().splitlines()[0])
    assert verdict["permission"] == "deny", proc.stdout + proc.stderr


# --- F13: MCP tools are judged by what they do, not by the server's name -------------------


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__gitlab__merge_merge_request",
        "mcp__gitlab__accept_merge_request",
        "mcp__forgejo__mergePullRequest",
        "mcp__gitea__merge_pr",
        "mcp__scm__squash_merge",
        "mcp__github__merge_branch",
    ],
)
def test_a_merge_tool_on_any_server_is_a_merge_tool(tool: str) -> None:
    assert merge_gate._is_merge_tool(tool)
    name, tool_input = tool, {"admin": True}
    assert merge_gate.evaluate(name, tool_input) == merge_gate.NEVER_WAIVE_REASON


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__gitlab__list_merge_requests",
        "mcp__gitlab__create_merge_request",
        "mcp__github__get_pull_request",
        "mcp__scm__merge_status",
        "mcp__memory__merge_records",
        "mcp__scm__disable_auto_merge",
    ],
)
def test_a_tool_that_merges_nothing_is_not_a_merge_tool(tool: str) -> None:
    assert not merge_gate._is_merge_tool(tool)
    assert not merge_gate._is_auto_merge_tool(tool)


@pytest.mark.parametrize(
    "settings",
    ["environment/agents/adapters/claude-code/settings.template.json", ".claude/settings.json"],
)
def test_the_claude_matcher_reaches_a_non_github_merge_tool(settings: str) -> None:
    data = json.loads((REPO_ROOT / settings).read_text(encoding="utf-8"))
    matchers = [
        entry["matcher"]
        for entry in data["hooks"]["PreToolUse"]
        if any("merge_gate_wrap.py" in hook.get("command", "") for hook in entry["hooks"])
    ]
    assert matchers, "no PreToolUse entry runs merge_gate_wrap.py"
    for tool in ("mcp__gitlab__merge_merge_request", "mcp__scm__enable_auto_merge"):
        assert any(re.fullmatch(m, tool) for m in matchers), (tool, matchers)


# --- F14: a malformed hook event is denied, never allowed -----------------------------------


def _run_gate(stdin: str) -> str:
    env = {**os.environ, switch.ENV_OVERRIDE: "disabled"}
    proc = subprocess.run(
        [sys.executable, str(GATE)],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    return proc.stdout


@pytest.mark.parametrize(
    "stdin",
    [
        "not json",
        "[]",
        json.dumps({"tool_input": {"command": "ls"}}),
        json.dumps({"tool_name": "", "tool_input": {}}),
        json.dumps({"tool_name": "Bash", "tool_input": "ls"}),
    ],
)
def test_a_malformed_event_is_denied_with_a_reason(stdin: str) -> None:
    out = json.loads(_run_gate(stdin))
    decision = out["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert decision["permissionDecisionReason"].startswith("MERGE_GATE_MALFORMED_EVENT")


def test_a_well_formed_event_is_still_allowed() -> None:
    assert _run_gate(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})) == ""


# --- F19: auto-merge enablement is gated in every mode ------------------------------------


@pytest.mark.parametrize(
    ("name", "tool_input"),
    [
        _bash(f"{GH_MERGE} 12 --auto --squash"),
        _bash(f"gh api -X PUT repos/{REPO}/pulls/12/ccr/auto_merge -f merge_method=squash"),
        ("mcp__github__enable_pr_auto_merge", {"pullNumber": 12}),
        ("mcp__scm__enable_auto_merge", {}),
    ],
)
def test_auto_merge_is_denied_while_disabled(name: str, tool_input: dict[str, Any]) -> None:
    assert merge_gate.evaluate(name, tool_input) == merge_gate.AUTO_MERGE_DENY_REASON


def test_the_human_breakglass_still_enables_auto_merge(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORIZED", "operator enabled auto-merge for #12")
    name, tool_input = _bash(f"{GH_MERGE} 12 --auto --squash")
    assert merge_gate.evaluate(name, tool_input) is None


@pytest.mark.parametrize(
    "command",
    [
        f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue 12@{SHA}",
        f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --pr 12 --head-sha {SHA} --run",
        f"{GH_MERGE} 12 --squash",
    ],
)
def test_sanctioned_merges_are_still_allowed_while_disabled(command: str) -> None:
    assert merge_gate.evaluate(*_bash(command)) is None


def test_the_queue_route_is_still_allowed_on_the_real_queue_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("L9_MERGE_QUEUE_FILE", raising=False)
    monkeypatch.chdir(REPO_ROOT)
    command = f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue 12@{SHA}"
    assert merge_gate.evaluate(*_bash(command)) is None


@pytest.mark.parametrize(
    "command",
    [f"{GH_MERGE} 12 --admin --merge", "git push --force origin main", "git reset --hard HEAD~1"],
)
def test_the_never_waive_set_still_denies_while_disabled(command: str) -> None:
    assert merge_gate.evaluate(*_bash(command)) == merge_gate.NEVER_WAIVE_REASON


# --- F7: the breakglass means the same thing to merge_gate and stack_safe_merge ------------


def test_the_gate_does_not_waive_a_stack_safe_merge_run_on_the_breakglass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(switch.ENV_OVERRIDE, "strict")
    monkeypatch.setenv("L9_MERGE_AUTHORIZED", "operator breakglass")
    monkeypatch.setattr(merge_gate, "_file_authorizes", lambda *a, **k: False)
    monkeypatch.setattr(merge_gate, "_github_authorizes", lambda *a, **k: False)
    monkeypatch.setattr(merge_gate, "_missing_detail", lambda *a, **k: "no grant")
    argv = ["stack_safe_merge.py", "--repo", REPO, "--pr", "12", "--head-sha", SHA, "--run"]
    reason = merge_gate._stack_safe_run_reason(argv)
    assert reason is not None and "not honoured by stack_safe_merge.py" in reason


def test_stack_safe_merge_says_why_the_breakglass_does_not_authorize_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(switch.ENV_OVERRIDE, "strict")
    monkeypatch.setenv("L9_MERGE_AUTHORIZED", "operator breakglass")
    monkeypatch.setattr(stack_safe_merge, "live_head_sha", lambda repo, pr: SHA)
    monkeypatch.setattr(
        stack_safe_merge,
        "_github_authorization",
        lambda *a: {"authorized": False, "reason": "no human GitHub record"},
    )
    monkeypatch.setattr(stack_safe_merge, "_revocation", lambda *a, **k: None)
    status = stack_safe_merge.authorization_status(REPO, "12", SHA, path=tmp_path / "no-grant.json")
    assert status["status"] == "MERGE_PENDING"
    assert stack_safe_merge.BREAKGLASS_NOTE in status["reason"]


# --- drift: surface_profile states the merge chain only while strict ------------------------


def test_surface_profile_conditions_the_merge_chain_on_the_switch() -> None:
    path = REPO_ROOT / "ops" / "autonomy" / "surface_profile.yaml"
    text = path.read_text(encoding="utf-8")
    lines = {line.split("#")[0].strip(" -"): line for line in text.splitlines() if "#" in line}
    for key in (
        "merge_without_human_grant",
        "agent_issued_merge_grant",
        "repository_wide_merge_authority",
    ):
        assert "strict only" in lines[key], lines.get(key)
    assert "every mode" in lines["auto_merge_enablement_without_human_breakglass"]
    assert "§6.2.16" in text
    forbid = yaml.safe_load(text)["forbid"]
    for key in ("admin_merge", "force_push", "hard_reset", "merge_without_human_grant"):
        assert key in forbid


# --- F15: one resolver, the password-database home, for every merge-authority store ------


def test_every_merge_authority_store_resolves_under_the_account_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util

    import account_home

    def fresh(name: str) -> Any:
        # tests/ops/autonomy/conftest.py patches the receipt readers of the imported
        # modules to a temporary store; judge unpatched copies of them here.
        spec = importlib.util.spec_from_file_location(f"d02p_fresh_{name}", AUTONOMY / f"{name}.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    authorize_merge = fresh("authorize_merge")
    omi = fresh("operator_merge_instruction")
    # stack_safe_merge._instruction_store_path delegates to omi.account_store_path.
    monkeypatch.setattr(stack_safe_merge.omi, "account_store_path", omi.account_store_path)
    elsewhere = tmp_path / "agent-chosen-home"
    elsewhere.mkdir()
    monkeypatch.setenv("HOME", str(elsewhere))
    monkeypatch.delenv("L9_MERGE_AUTHORIZATION_FILE", raising=False)
    monkeypatch.delenv("L9_OPERATOR_INSTRUCTION_FILE", raising=False)
    store = account_home.account_home() / ".l9" / "autonomy"
    assert elsewhere not in store.parents
    grants = {
        merge_gate._auth_file_path(),
        authorize_merge.auth_path(""),
        stack_safe_merge._account_grant_path(),
    }
    receipts = {
        merge_gate._instruction_file_path(),
        omi.default_store_path(),
        omi.account_store_path(),
        authorize_merge.account_instruction_path(),
        stack_safe_merge._instruction_store_path(),
    }
    assert grants == {store / merge_gate.GRANT_FILE_NAME}
    assert receipts == {store / omi.INSTRUCTION_FILE_NAME}
    assert stack_safe_merge._unbound_ledger_path().parent == store


def test_the_test_shim_isolates_a_subprocess_account_home(tmp_path: Path) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from account_home_isolation import isolate_account_home

    code = "import account_home; print(account_home.autonomy_store('x'))"
    env = isolate_account_home({**os.environ, "HOME": str(tmp_path)})
    env["PYTHONPATH"] += os.pathsep + str(AUTONOMY)
    out = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == str(tmp_path / ".l9" / "autonomy" / "x")
