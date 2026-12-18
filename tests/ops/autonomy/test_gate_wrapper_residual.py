"""G35 residual (master ruling 2026-12-02 14:17Z): parallel-style arguments, run-time command words.

Builder tests. The auditor adds failing tests for further class-B members to this PR separately.
"""

from __future__ import annotations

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


# --- a plain `$NAME` command word the command itself assigned (unbraced marker) -------------


@pytest.mark.parametrize(
    "command",
    [
        'P=/a/py; B=/a/s.py; "$P" "$B" --repo x',
        "P=/a/py; B=/a/s.py; $P $B --repo x",
        'P=$(command -v python3); B=/a/s.py; "$P" "$B" --repo x',
        "P=$(command -v python3); B=/a/s.py; $P $B --repo x",
        'P=/a/py; P=$OTHER; B=/a/s.py; "$P" "$B" --repo x',
    ],
)
def test_a_plain_variable_command_word_the_command_assigned_stays_allowed(
    command: str, tmp_path: Path
) -> None:
    """Clean or dirty, an unbraced `$P` is a plain variable: outside the ruled set, exactly
    like a `$P` the command never assigned."""
    assert not gate.command_runs_unscoped_pytest(command), command
    assert not gate.command_is_remote_mutation(command), command
    assert gate.evaluate("Bash", {"command": command}, root=tmp_path) is None, command


@pytest.mark.parametrize(
    "command",
    [
        "CMD=$(echo make); ${CMD} test",
        'CMD=$(echo make); "${CMD}" test',
        "CMD=make; CMD=$OTHER; ${CMD} test",
        "CMD=$(echo make); $(echo $CMD) test",
        "CMD=$(echo make); `echo $CMD` test",
    ],
)
def test_a_braced_or_substituted_command_word_the_command_assigned_fails_closed(
    command: str, tmp_path: Path
) -> None:
    assert gate.command_runs_unscoped_pytest(command), command
    reason = gate.evaluate("Bash", {"command": command}, root=tmp_path)
    assert reason and reason.startswith("GATE_WRAPPER_UNPARSEABLE"), reason
