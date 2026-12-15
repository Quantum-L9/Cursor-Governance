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
        if not k.startswith(("GITHUB_", "GIT_")) and k != "L9_CI_FULL_SUITE"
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


def _merge_commit_root(tmp_path: Path) -> Path:
    """A fake root that is a git repo whose HEAD is a two-parent merge changing one doc."""
    root = _fake_root(tmp_path)

    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(root), "-c", "user.email=t@e", "-c", "user.name=t", *args],
            check=True,
            capture_output=True,
        )

    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    git("checkout", "-q", "-b", "pr")
    (root / "notes.patch").write_text("a change no test names\n", encoding="utf-8")
    git("add", "notes.patch")
    git("commit", "-q", "-m", "pr")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "-m", "merge", "pr")
    return root


def test_pull_request_make_test_is_never_narrower_than_test_fast(tmp_path: Path) -> None:
    """MB-12: Core's fail-safe `make test` on a pull request runs test-fast first.

    #2128: no test named the changed file, Core escalated to `make test`, the
    changed-file scope ran 1518 tests where test-fast runs 15918, and a stale
    assertion went green. The bounded selection must run before the scoped one.
    """
    root = _merge_commit_root(tmp_path)
    make_log = tmp_path / "make.log"
    stub_bin = tmp_path / "stub-bin"
    stub_bin.mkdir()
    make = stub_bin / "make"
    make.write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "{make_log}"\n', "utf-8")
    make.chmod(make.stat().st_mode | stat.S_IXUSR)
    argv_log = tmp_path / "argv.log"
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GITHUB_", "GIT_")) and k != "L9_CI_FULL_SUITE"
    }
    env.update(
        GITHUB_ACTIONS="true",
        GITHUB_EVENT_NAME="pull_request",
        ARGV_LOG=str(argv_log),
        PATH=f"{stub_bin}{os.pathsep}{env['PATH']}",
    )
    result = subprocess.run(
        ["bash", str(root / "ops" / "scripts" / "run_pytest_suites.sh"), "-q"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert make_log.read_text(encoding="utf-8").split() == [
        "-C",
        str(root),
        "--no-print-directory",
        "repo-test-fast",
    ]
    argv = argv_log.read_text(encoding="utf-8").splitlines()
    assert "--changed-file" in argv and _profile(argv) == "local"
    assert "the bounded test-fast selection runs first (MB-12)" in result.stderr


def test_push_does_not_run_test_fast_twice(tmp_path: Path) -> None:
    """Only a pull_request scope adds the bounded selection; push keeps one run."""
    stub_bin = tmp_path / "stub-bin"
    stub_bin.mkdir()
    make = stub_bin / "make"
    make.write_text("#!/usr/bin/env bash\nexit 97\n", "utf-8")
    make.chmod(make.stat().st_mode | stat.S_IXUSR)
    result, argv = _run(
        tmp_path,
        GITHUB_ACTIONS="true",
        GITHUB_EVENT_NAME="push",
        PATH=f"{stub_bin}{os.pathsep}{os.environ['PATH']}",
    )
    assert result.returncode == 0, result.stderr
    assert _profile(argv) == "local"


def test_pull_request_with_unprovable_scope_still_refuses(tmp_path: Path) -> None:
    """No git repository: the PR scope is unknown, so the wrapper exits 2, never ci."""
    result, argv = _run(tmp_path, GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="pull_request")
    assert result.returncode == 2
    assert argv == []
