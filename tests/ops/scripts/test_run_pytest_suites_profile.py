"""ops/scripts/run_pytest_suites.sh: which runner profile each CI event selects.

Core's dispatched nightly runs this repository's `make test` on a `schedule`
event. Under `--profile local` the unscoped full suite ran serially and hit the
runner's 1800 s suite timeout (exit 124). A scheduled or manually dispatched
GitHub Actions run must therefore select `--profile ci` (registry-declared
xdist), the profile the native nightly already uses.

merge_group selects `--profile ci` too: Core runs the bounded `make test-fast`
there, but its scope fail-safe escalates to `make test` (the unscoped whole
suite) when no test names a changed file, and serially that run timed out
(exit 124) and ejected every such queue entry. pull_request keeps its
changed-file scope, push keeps `--profile local`, and a local shell keeps
`--profile local`.

Each case runs the real wrapper in a temporary root whose interpreter is a stub
that records the runner argv, so no suite executes.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "ops" / "scripts"

_STUB_PYTHON = """#!/usr/bin/env bash
if [[ "${1:-}" == "-c" ]]; then exit 0; fi
printf '%s\\n' "$@" > "$ARGV_LOG"
"""


def _fake_root(tmp_path: Path) -> Path:
    root = tmp_path / "root"
    lib = root / "ops" / "scripts" / "lib"
    lib.mkdir(parents=True)
    shutil.copy2(SCRIPTS / "run_pytest_suites.sh", root / "ops" / "scripts")
    shutil.copy2(SCRIPTS / "resolve_governance_paths.sh", root / "ops" / "scripts")
    shutil.copy2(SCRIPTS / "lib" / "ci_pr_scope.sh", lib)
    (root / "ops" / "scripts" / "ensure_gov_python.sh").write_text(
        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8"
    )
    bin_dir = root / ".venv" / "bin"
    bin_dir.mkdir(parents=True)
    python = bin_dir / "python"
    python.write_text(_STUB_PYTHON, encoding="utf-8")
    python.chmod(python.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return root


def _run(tmp_path: Path, **env: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    root = _fake_root(tmp_path)
    argv_log = tmp_path / "argv.log"
    full_env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GITHUB_", "GIT_"))
        and k not in ("L9_CI_FULL_SUITE", "L9_CORE_TEST_SCOPE")
    }
    full_env.update(env)
    full_env["ARGV_LOG"] = str(argv_log)
    result = subprocess.run(
        ["bash", str(root / "ops" / "scripts" / "run_pytest_suites.sh"), "--tb=short", "-q"],
        cwd=root,
        env=full_env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    argv = argv_log.read_text(encoding="utf-8").splitlines() if argv_log.is_file() else []
    return result, argv


def _profile(argv: list[str]) -> str:
    return argv[argv.index("--profile") + 1]


@pytest.mark.parametrize("event", ["schedule", "workflow_dispatch", "merge_group"])
def test_scheduled_or_dispatched_actions_run_uses_the_ci_profile(
    tmp_path: Path, event: str
) -> None:
    result, argv = _run(tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME=event)
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "ci"
    assert "--changed-file" not in argv
    assert argv[-3:] == ["--", "--tb=short", "-q"]


def test_full_suite_override_on_schedule_still_uses_the_ci_profile(tmp_path: Path) -> None:
    result, argv = _run(
        tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="schedule", L9_CI_FULL_SUITE="1"
    )
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "ci"


def test_push_keeps_the_local_profile(tmp_path: Path) -> None:
    result, argv = _run(tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="push")
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "local"


def test_merge_group_outside_actions_keeps_the_local_profile(tmp_path: Path) -> None:
    """The event name alone never selects ci: only a GitHub Actions run does."""
    result, argv = _run(tmp_path, GITHUB_EVENT_NAME="merge_group")
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "local"


def test_local_shell_keeps_the_local_profile(tmp_path: Path) -> None:
    result, argv = _run(tmp_path, GITHUB_EVENT_NAME="schedule")
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "local"


def test_cores_full_scope_signal_runs_the_whole_suite_on_pull_request(tmp_path: Path) -> None:
    """l9-ci-core #651: Core's escalated `make test` carries L9_CORE_TEST_SCOPE=full.
    The wrapper runs it unscoped under the ci profile instead of refusing it
    (Codex P1 on #2167: a helper-only change made that run exit 1)."""
    result, argv = _run(
        tmp_path,
        GITHUB_ACTIONS="true",
        GITHUB_EVENT_NAME="pull_request",
        L9_CORE_TEST_SCOPE="full",
    )
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "ci"
    assert "--changed-file" not in argv
    assert "full suite refused" not in result.stderr


@pytest.mark.parametrize("value", ["", "FULL", "changed", "1"])
def test_any_other_core_scope_value_on_pull_request_still_refuses(
    tmp_path: Path, value: str
) -> None:
    """No git repository, so the PR scope is unknown: the wrapper still exits 2."""
    result, argv = _run(
        tmp_path,
        GITHUB_ACTIONS="true",
        GITHUB_EVENT_NAME="pull_request",
        L9_CORE_TEST_SCOPE=value,
    )
    assert result.returncode == 2
    assert argv == []


def test_full_suite_override_on_pull_request_is_still_refused(tmp_path: Path) -> None:
    result, argv = _run(
        tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="pull_request", L9_CI_FULL_SUITE="1"
    )
    assert result.returncode == 2
    assert argv == []


def test_pull_request_with_unprovable_scope_still_refuses(tmp_path: Path) -> None:
    """No git repository: the PR scope is unknown, so the wrapper exits 2, never ci."""
    result, argv = _run(tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="pull_request")
    assert result.returncode == 2
    assert argv == []


# --- The runner must accept what the wrapper selects (CU-R10) ---
#
# The cases above stub the interpreter, so they never reach the real runner.
# The wrapper selects `--profile ci` for Core's `L9_CORE_TEST_SCOPE=full` on a
# pull_request, but the runner's `_refuse_pull_request_deep` refused every
# pull_request `ci` run (POLICY_PR_DEEP_FORBIDDEN), so Analyze failed on every
# PR that added a test file. These drive the runner's guard directly.


def _runner_guard(monkeypatch: pytest.MonkeyPatch, profile: str, **env: str) -> int | None:
    import sys

    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import run_python_test_suites as runner

    for key in ("GITHUB_EVENT_NAME", "L9_CI_FULL_SUITE", "L9_CORE_TEST_SCOPE"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return runner._refuse_pull_request_deep(profile)


def test_runner_accepts_cores_full_scope_ci_profile_on_pull_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        _runner_guard(
            monkeypatch, "ci", GITHUB_EVENT_NAME="pull_request", L9_CORE_TEST_SCOPE="full"
        )
        is None
    )


def test_runner_refuses_ci_profile_on_pull_request_without_core_signal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _runner_guard(monkeypatch, "ci", GITHUB_EVENT_NAME="pull_request") == 2
    assert "POLICY_PR_DEEP_FORBIDDEN: --profile ci" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["scoped", "FULL", "full ", "1", ""])
def test_runner_refuses_ci_profile_for_any_other_core_scope_value(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    assert (
        _runner_guard(monkeypatch, "ci", GITHUB_EVENT_NAME="pull_request", L9_CORE_TEST_SCOPE=value)
        == 2
    )


@pytest.mark.parametrize("profile", ["ci", "local"])
def test_runner_refuses_full_suite_override_even_with_core_signal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], profile: str
) -> None:
    refused = _runner_guard(
        monkeypatch,
        profile,
        GITHUB_EVENT_NAME="pull_request",
        L9_CORE_TEST_SCOPE="full",
        L9_CI_FULL_SUITE="1",
    )
    assert refused == 2
    assert "POLICY_PR_DEEP_FORBIDDEN: L9_CI_FULL_SUITE=1" in capsys.readouterr().err


@pytest.mark.parametrize("event", ["push", "schedule", "workflow_dispatch", "merge_group", ""])
@pytest.mark.parametrize("scope", ["full", "scoped", None])
def test_runner_guard_ignores_non_pull_request_events(
    monkeypatch: pytest.MonkeyPatch, event: str, scope: str | None
) -> None:
    env = {"GITHUB_EVENT_NAME": event} if event else {}
    if scope is not None:
        env["L9_CORE_TEST_SCOPE"] = scope
    assert _runner_guard(monkeypatch, "ci", **env) is None


def test_runner_keeps_local_profile_on_pull_request(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _runner_guard(monkeypatch, "local", GITHUB_EVENT_NAME="pull_request") is None


# --- Core's release builder (l9-ci-core tools/l9_release/build.py) ---
#
# Core's reusable release-runner.yml runs `make test` from the factory's
# release-schedule.yml (a schedule or workflow_dispatch event) with build.py's
# `_environment`: the inherited Actions environment plus the reproducibility
# variables below. Release run 50834320932 (Cursor-Governance 4.0.0) timed out
# with exit 124; this pins that the release context takes the ci profile, so a
# release timeout is suite wall time on the runner, never a serial local run.

_RELEASE_BUILD_ENV = {
    "SOURCE_DATE_EPOCH": "1766300000",
    "TZ": "UTC",
    "LC_ALL": "C.UTF-8",
    "PYTHONHASHSEED": "0",
    "UV_NO_PROGRESS": "1",
}


@pytest.mark.parametrize("event", ["schedule", "workflow_dispatch"])
def test_core_release_build_context_uses_the_ci_profile(tmp_path: Path, event: str) -> None:
    result, argv = _run(
        tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME=event, **_RELEASE_BUILD_ENV
    )
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "ci"
    assert "--changed-file" not in argv


def test_release_dry_run_outside_actions_keeps_the_local_profile(tmp_path: Path) -> None:
    """`make release DRY_RUN=1` on a workstation is not a GitHub Actions run."""
    result, argv = _run(tmp_path, **_RELEASE_BUILD_ENV)
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "local"


# --- A red suite is named at the end of stderr ---


def _load_runner():  # type: ignore[no-untyped-def]
    import sys

    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import run_python_test_suites as runner

    return runner


def _suite(suite_id: str) -> dict[str, object]:
    return {"id": suite_id}


def test_ci_profile_names_the_red_suite_last_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under ci the later suites keep running and write stderr; the timed-out
    suite must still be the last thing a stderr-tail reader sees."""
    runner = _load_runner()
    codes = {"repo-root": 124, "later": 0}

    def fake_run_suite(suite, profile, user_args, mapping, **kwargs):  # type: ignore[no-untyped-def]
        if suite["id"] == "later":
            print("later suite stderr chatter", file=__import__("sys").stderr)
        return codes[suite["id"]]

    monkeypatch.setattr(runner, "run_suite", fake_run_suite)
    rc = runner.run_suites([_suite("repo-root"), _suite("later")], "ci", [], {})
    err = capsys.readouterr().err.strip().splitlines()
    assert rc == 124
    assert err[-2:] == [
        "[runner] FAILED suite=repo-root exit=124",
        "[runner] overall: FAIL(exit=124)",
    ]


def test_green_run_writes_no_summary_to_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = _load_runner()
    monkeypatch.setattr(runner, "run_suite", lambda *a, **k: 0)
    assert runner.run_suites([_suite("repo-root")], "ci", [], {}) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "[runner] overall: PASS" in captured.out
