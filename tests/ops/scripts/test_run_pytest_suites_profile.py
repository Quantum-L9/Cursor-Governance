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
