"""G35 residual (master ruling 2026-12-02 14:17Z): parallel-style arguments, run-time command words.

Builder tests. The auditor adds failing tests for further class-B members to this PR separately.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import local_execution_gate as gate  # noqa: E402
from command_parse import unwrap_command  # noqa: E402

PUSH = "git push origin HEAD"


@pytest.mark.parametrize(
    "command",
    [
        "parallel ::: 'make test'",
        "parallel make ::: test",
        "parallel -j4 ::: 'make test' 'make lint'",
        'foo --run="make test"',
        "some-runner 'bash -c \"make test\"'",
    ],
)
def test_an_unknown_heads_multi_word_argument_is_read_as_a_command(command: str) -> None:
    assert gate.command_runs_unscoped_pytest(command), command


def test_a_multi_word_argument_carrying_a_push_is_remote_mutation() -> None:
    assert gate.command_is_remote_mutation(f"parallel ::: '{PUSH}'")


@pytest.mark.parametrize(
    "command",
    ["$(echo make) test", "`echo make` test", "${CMD} test", "time $(echo make) test", "(${X} pr)"],
)
def test_a_command_word_built_at_run_time_fails_closed(command: str, tmp_path: Path) -> None:
    assert unwrap_command(command).unparseable, command
    assert gate.command_runs_unscoped_pytest(command), command
    reason = gate.evaluate("Bash", {"command": command}, root=tmp_path)
    assert reason and reason.startswith("GATE_WRAPPER_UNPARSEABLE"), reason


@pytest.mark.parametrize(
    "command",
    [
        "echo $(date)",
        "git log --since=$(date +%F)",
        '"${HOME}/.venv/bin/python" x.py',
        '"$(git rev-parse --show-toplevel)/ops/scripts/x.sh" --flag',
        '"$GOV_PY" script.py',
        'grep -rn "make test" docs',
        'git commit -m "run make test later"',
        "taskset -c 0 python tool.py",
        "notify-send 'build done'",
    ],
)
def test_argument_position_substitutions_and_static_command_words_stay_allowed(
    command: str, tmp_path: Path
) -> None:
    assert unwrap_command(command).unparseable == (), command
    assert not gate.command_runs_unscoped_pytest(command), command
    assert gate.evaluate("Bash", {"command": command}, root=tmp_path) is None, command


def test_a_substitution_body_in_an_argument_is_still_read() -> None:
    assert gate.command_runs_unscoped_pytest("echo $(make test)")


# --- a command word the command itself assigned (F-2219-2, F-2219-5) -------------------------
#
# The hook main resolves the command's own assignments (resolve_pwd_workspace ->
# resolve_literal_variables) before it evaluates, so these tests drive the hook main with the
# event payload, not evaluate() alone: that is where the verdict changes.

GATE_SCRIPT = ROOT / "ops" / "autonomy" / "local_execution_gate.py"


def _hook_denies(command: str, tmp_path: Path) -> str | None:
    """The hook main's deny reason for ``command`` run in a fresh git repository, else None."""
    home, repo = tmp_path / "home", tmp_path / "repo"
    home.mkdir(exist_ok=True)
    if not repo.exists():
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("L9_", "GIT_", "CLAUDE_", "CURSOR_"))
    }
    env.update({"HOME": str(home), "L9_L4_LOCAL_AUTONOMY": "1"})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    proc = subprocess.run(
        [sys.executable, str(GATE_SCRIPT), "claude"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=repo,
        env=env,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return None
    output = json.loads(proc.stdout.strip().splitlines()[-1]).get("hookSpecificOutput", {})
    if output.get("permissionDecision") != "deny":
        return None
    return str(output.get("permissionDecisionReason") or "deny")


@pytest.mark.parametrize(
    "command",
    [
        'P=$(command -v python3); B=/a/s.py; "$P" "$B" --repo x',
        "P=$(command -v python3); B=/a/s.py; $P $B --repo x",
        'P="$(type -P python3)"; B=/a/s.py; $P $B --repo x',
        'P=/a/py; B=/a/s.py; "$P" "$B" --repo x',
        "P=/a/py; B=/a/s.py; $P $B --repo x",
    ],
)
def test_a_command_word_assigned_a_literal_or_a_command_lookup_is_allowed(
    command: str, tmp_path: Path
) -> None:
    """`P=$(command -v python3); $P x` runs `python3 x` and is classified as that command.
    On the base the lookup forms read as a word assembled at run time and were refused."""
    assert _hook_denies(command, tmp_path) is None, command


@pytest.mark.parametrize(
    "command",
    [
        "G=$(command -v gh); $G pr merge 1 --admin",
        "G=$(echo gh); $G pr merge 1 --admin",
        "G=$(echo git); $G clean -fdx",
        "alias gh=ls; G=$(command -v gh); $G pr merge 1 --admin",
        'P=/a/py; P=$OTHER; B=/a/s.py; "$P" "$B" --repo x',
        "CMD=$(echo make); $CMD test",
        "CMD=$(echo make); ${CMD} test",
        'CMD=$(echo make); "${CMD}" test',
        "CMD=make; CMD=$OTHER; ${CMD} test",
        "CMD=$(echo make); $(echo $CMD) test",
        "CMD=$(echo make); `echo $CMD` test",
    ],
)
def test_a_command_word_assigned_an_unread_value_fails_closed(command: str, tmp_path: Path) -> None:
    """A command word whose variable the command assigned a value the gate cannot read
    (any substitution but a command lookup, or a non-literal) is refused, never treated
    as an unassigned plain `$NAME`; a lookup is classified as the tool it names."""
    assert _hook_denies(command, tmp_path), command
