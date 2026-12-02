"""G35 (F-GATE-WRAPPER): every leading-word check in the execution gate sees through wrappers.

One test group per call site in ``ops/autonomy/local_execution_gate.py`` (and
``command_parse.extract_named_roots``, used only by that gate), as listed in
``lanes/G35_GATE_WRAPPER_UNWRAP.md``. Builder tests; the auditor adds its own to this PR.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

from command_parse import extract_named_roots  # noqa: E402
from local_execution_gate import (  # noqa: E402
    FULL_PYTEST_OVERRIDE_ENV,
    REMEDIATOR_ENV,
    UNPARSEABLE_WRAPPER_LABEL,
    _shell_cwd,
    command_bypasses_publish_path,
    command_has_make_remote,
    command_is_remote_mutation,
    command_make_directory,
    command_make_workspace,
    command_runs_reader_wave,
    command_runs_unscoped_pytest,
    evaluate,
    remediator_env_active,
    unresolved_publish_workspace,
)

UNPARSEABLE = ["bash -c", "bash -c 'make test", "env --no-such-option make test"]


def _repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path.resolve()


# --- command_runs_unscoped_pytest (the reported defect) -------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "(time make test)",
        "time make test",
        "env FOO=1 make test",
        'bash -c "make test"',
        "(make test)",
        "nice -n 5 pytest",
        "sh -c 'pytest .'",
        "nohup pytest &",
        "sudo -E make test",
        "timeout -s KILL 30 make test",
        "{ make test; }",
        "echo $(make pr-full)",
        "bash -lc 'cd /repo && python -m pytest'",
        "env -i PATH=/usr/bin uv run pytest",
    ],
)
def test_catalog_runs_behind_a_wrapper_are_found(command: str) -> None:
    assert command_runs_unscoped_pytest(command), command


@pytest.mark.parametrize(
    "command",
    [
        "(time pytest tests/x.py)",
        "bash -c 'pytest tests/x.py'",
        "time make pr",
        "env FOO=1 make lint",
        "echo 'time make test'",
    ],
)
def test_targeted_and_unrelated_wrapped_forms_stay_allowed(command: str) -> None:
    assert command_runs_unscoped_pytest(command) is None, command


@pytest.mark.parametrize("command", UNPARSEABLE)
def test_an_unparseable_wrapper_is_a_catalog_hit(command: str) -> None:
    assert command_runs_unscoped_pytest(command).startswith(UNPARSEABLE_WRAPPER_LABEL)


# --- command_bypasses_publish_path ----------------------------------------------------------


@pytest.mark.parametrize(
    ("command", "label"),
    [
        ("time make push", "make push"),
        ("(make push)", "make push"),
        ("env A=1 bash -c 'git push origin x'", "git push"),
        ("nice -n 5 gh pr create --fill", "gh pr create"),
    ],
)
def test_publish_bypass_behind_a_wrapper_is_named(command: str, label: str) -> None:
    assert command_bypasses_publish_path(command) == label


def test_publish_bypass_keeps_make_pr_sanctioned() -> None:
    assert command_bypasses_publish_path("time env PR_REMEDIATE=0 make pr") is None


@pytest.mark.parametrize("command", UNPARSEABLE)
def test_publish_bypass_fails_closed_on_an_unparseable_wrapper(command: str) -> None:
    assert command_bypasses_publish_path(command) == UNPARSEABLE_WRAPPER_LABEL


# --- command_has_make_remote / command_is_remote_mutation -----------------------------------


@pytest.mark.parametrize("command", ["time make pr", "(make push)", "env A=1 make pr"])
def test_make_remote_behind_a_wrapper(command: str) -> None:
    assert command_has_make_remote(command)
    assert command_is_remote_mutation(command)


@pytest.mark.parametrize(
    "command", ["time env OPEN_PR=0 make pr", "(make -n pr)", "time make lint"]
)
def test_gate_only_and_unrelated_wrapped_make_is_not_remote(command: str) -> None:
    assert not command_has_make_remote(command)
    assert not command_is_remote_mutation(command)


@pytest.mark.parametrize(
    "command", ["time git push origin main", "(git push)", "sudo -E git push", "nohup gh pr edit 1"]
)
def test_raw_remote_mutation_behind_a_wrapper(command: str) -> None:
    assert command_is_remote_mutation(command)


def test_data_is_still_not_remote_mutation() -> None:
    assert not command_is_remote_mutation("echo 'time git push'")


@pytest.mark.parametrize("command", UNPARSEABLE)
def test_remote_checks_fail_closed_on_an_unparseable_wrapper(command: str) -> None:
    assert command_has_make_remote(command)
    assert command_is_remote_mutation(command)


# --- command_runs_reader_wave / remediator_env_active ---------------------------------------


@pytest.mark.parametrize("command", ["time make pr", "bash -c 'make pr-full'", "(run_pr_gate.sh)"])
def test_reader_wave_behind_a_wrapper(command: str) -> None:
    assert command_runs_reader_wave(command)


@pytest.mark.parametrize("command", UNPARSEABLE)
def test_reader_wave_fails_closed_on_an_unparseable_wrapper(command: str) -> None:
    assert command_runs_reader_wave(command) == UNPARSEABLE_WRAPPER_LABEL


@pytest.mark.parametrize(
    ("command", "active"),
    [
        ("env L9_REMEDIATOR=1 make pr", True),
        ("time env L9_REMEDIATOR=true make pr", True),
        ("L9_REMEDIATOR=1 make pr", True),
        ("env FOO=1 make pr", False),
        ("make pr", False),
    ],
)
def test_remediator_assignment_behind_a_wrapper(
    monkeypatch: pytest.MonkeyPatch, command: str, active: bool
) -> None:
    monkeypatch.delenv(REMEDIATOR_ENV, raising=False)
    assert remediator_env_active(command) is active


# --- workspace resolution: command_make_workspace / command_make_directory / unresolved -----


def test_make_workspace_behind_a_wrapper(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "ws")
    assert command_make_workspace(f"time make pr WS={repo}", tmp_path) == repo
    assert command_make_workspace(f"bash -c 'make pr WS={repo}'", tmp_path) == repo


def test_make_directory_behind_a_wrapper(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "gov")
    assert command_make_directory(f"env A=1 make -C {repo} pr", tmp_path) == repo
    assert command_make_directory(f"(make -C {repo} pr)", tmp_path) == repo


def test_unresolved_workspace_behind_a_wrapper() -> None:
    assert unresolved_publish_workspace("time make pr WS=$X") == "$X"
    assert unresolved_publish_workspace("time OPEN_PR=0 make pr WS=$X") is None


def test_named_roots_behind_a_wrapper() -> None:
    assert "/x" in extract_named_roots("bash -c 'git -C /x push'")
    assert "/y" in extract_named_roots("time make pr WS=/y")


# --- _shell_cwd -----------------------------------------------------------------------------


def test_shell_cwd_unknown_when_a_wrapper_changes_directory(tmp_path: Path) -> None:
    event = {"cwd": str(tmp_path)}
    assert _shell_cwd('make pr WS="$PWD"', event) == tmp_path.resolve()
    assert _shell_cwd('bash -c "cd /tmp" && make pr WS="$PWD"', event) is None
    assert _shell_cwd('(cd sub && make pr WS="$PWD")', event) is None
    assert _shell_cwd('bash -c "cd /tmp &&" make pr WS="$PWD', event) is None


# --- _evaluate ------------------------------------------------------------------------------


@pytest.mark.parametrize("command", UNPARSEABLE)
def test_evaluate_refuses_an_unparseable_wrapper_by_name(command: str, tmp_path: Path) -> None:
    reason = evaluate("Bash", {"command": command}, root=tmp_path)
    assert reason and reason.startswith("GATE_WRAPPER_UNPARSEABLE"), reason


def test_evaluate_refuses_a_wrapped_catalog_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv(FULL_PYTEST_OVERRIDE_ENV, raising=False)
    reason = evaluate("Bash", {"command": "(time make test)"}, root=tmp_path)
    assert reason and "make test" in reason and "whole test catalog" in reason, reason


def test_evaluate_leaves_plain_commands_alone(tmp_path: Path) -> None:
    for command in ("ls -la", "time ruff check ops", "echo 'bash -c'", "git status"):
        assert evaluate("Bash", {"command": command}, root=tmp_path) is None, command


# --- #1367 review findings ------------------------------------------------------------------


def test_sudo_chroot_does_not_hide_a_raw_publish() -> None:
    command = "sudo --chroot / git push origin HEAD"
    assert command_is_remote_mutation(command)
    assert command_bypasses_publish_path(command) == "git push"


def test_an_assignment_prefixed_cd_makes_pwd_unknown(tmp_path: Path) -> None:
    event = {"cwd": str(tmp_path)}
    assert _shell_cwd('{ X=1 cd /tmp; make pr WS="$PWD"; }', event) is None
    assert _shell_cwd('X=1 cd /tmp && make pr WS="$PWD"', event) is None
    assert _shell_cwd('cd "/tmp" && make pr WS="$PWD"', event) is not None
