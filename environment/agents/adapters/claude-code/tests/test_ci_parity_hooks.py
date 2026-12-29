"""The CI-parity Claude hook: edit-time feedback only, Cursor invariance, retirement.

CI-parity's PR-path role is retired (2026-12-03,
docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md): no push gate, no commit-triggered scan,
no make pr job, no whole-tree lane.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"
REPO_ROOT = Path(__file__).resolve().parents[5]


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"{name}_test", HOOKS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> None:
    autonomy = str(REPO_ROOT / "ops" / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    from surface_detect import scrub_cursor_host_markers

    scrub_cursor_host_markers(monkeypatch.delenv)
    monkeypatch.delenv("L9_CI_PARITY", raising=False)
    monkeypatch.setenv("L9_GOVERNANCE_SURFACE", "claude-code")


#: Every marker ``surface_detect`` reads as a live Claude runtime or an explicit
#: surface. A live runtime outranks a Cursor host marker (claude-vscode runs the
#: real CLI inside Cursor), so a Cursor test run from a Claude session must clear
#: all of them or the detector correctly reports Claude.
_CLAUDE_SURFACE_MARKERS = (
    "L9_GOVERNANCE_SURFACE",
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_CODE_REMOTE",
)


@pytest.fixture
def cursor(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _CLAUDE_SURFACE_MARKERS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("L9_CI_PARITY", raising=False)
    monkeypatch.setenv("CURSOR_AGENT", "1")


def _stub_runner(tmp_path: Path, rc: int, out: str) -> Path:
    stub = tmp_path / "runner.py"
    stub.write_text(f"import sys\nprint({out!r})\nsys.exit({rc})\n")
    return stub


def _run_main(module: ModuleType, event: dict, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    return module.main()


def test_posttool_edit_returns_findings_as_context(
    claude: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    hook = _load("ci_parity_posttool")
    monkeypatch.setattr(
        hook,
        "RUNNER",
        _stub_runner(tmp_path, 0, "ci-parity (edited lines):\n  a.sh:3: [error] SC1000 — bad"),
    )
    target = tmp_path / "a.sh"
    target.write_text("x\n")
    rc = _run_main(
        hook, {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}, monkeypatch
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert "a.sh:3" in payload["hookSpecificOutput"]["additionalContext"]


def test_posttool_is_silent_on_cursor(
    cursor: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    hook = _load("ci_parity_posttool")
    monkeypatch.setattr(hook, "RUNNER", _stub_runner(tmp_path, 0, "findings"))
    target = tmp_path / "a.sh"
    target.write_text("x\n")
    assert (
        _run_main(
            hook, {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}, monkeypatch
        )
        == 0
    )
    assert capsys.readouterr().out == ""


def test_no_push_gate_exists_or_is_registered() -> None:
    assert not (HOOKS / "ci_parity_push_gate.py").exists()
    assert "ci_parity_push_gate" not in (HOOKS / "l9_hook_exec.sh").read_text()
    for path in (HOOKS.parent / "settings.template.json", REPO_ROOT / ".claude" / "settings.json"):
        hooks = json.loads(path.read_text())["hooks"]
        assert "ci_parity_push_gate" not in json.dumps(hooks), path
        post = json.dumps(hooks["PostToolUse"])
        assert "--class observer ci_parity_posttool.py" in post, path
        assert "--class gate ci_parity_posttool.py" not in json.dumps(hooks), path


def test_make_pr_runs_no_ci_parity_job() -> None:
    text = (REPO_ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text()
    assert "_gate_run_ci_parity" not in text and "ops/ci_parity" not in text
    assert "env-block" not in text


def test_a_commit_starts_no_background_scan(
    claude: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """HEAD moving used to start `run.py --commit --background`; nothing starts now."""
    post = _load("ci_parity_posttool")
    started: list[list[str]] = []
    monkeypatch.setattr(post, "_detach", lambda argv, log: started.append(argv))
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for message in ("one", "two"):
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "-c",
                "user.name=t",
                "-c",
                "user.email=t@t",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                message,
            ],
            check=True,
        )
        rc = _run_main(
            post,
            {"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git commit"}},
            monkeypatch,
        )
        assert rc == 0
    assert started == []
    text = (HOOKS / "ci_parity_posttool.py").read_text()
    assert "--commit" not in text and "--background" not in text and "last-head" not in text


def test_a_push_still_refreshes_sonarcloud(
    claude: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    post = _load("ci_parity_posttool")
    started: list[list[str]] = []
    monkeypatch.setattr(post, "_detach", lambda argv, log: started.append(argv))
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _run_main(
        post,
        {"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git push -u origin x"}},
        monkeypatch,
    )
    assert len(started) == 1 and str(post.SONAR) in started[0] and "--auto" in started[0]


def test_no_whole_tree_or_codeql_lane_remains() -> None:
    """Operator, 2026-12-03: CodeQL and the whole-tree lanes (semgrep-l9,
    semgrep-pro, osv-scanner) are retired; only edit-time fast lanes remain."""
    post = _load("ci_parity_posttool")
    assert not hasattr(post, "_RECEIPT_REMINDER")
    assert not hasattr(post, "diff_is_security_relevant")
    sys.path.insert(0, str(REPO_ROOT / "ops" / "ci_parity"))
    import manifest  # noqa: PLC0415

    loaded = manifest.load()
    for retired in ("codeql", "semgrep-l9", "semgrep-pro", "osv-scanner"):
        assert retired not in loaded.lanes
    assert {"codeql", "l9-ci", "osv-scanner"}.isdisjoint(loaded.tools)
    assert {lane.tier for lane in loaded.lanes.values()} == {"fast"}
    run_py = (REPO_ROOT / "ops" / "ci_parity" / "run.py").read_text()
    for gone in ("_lane_codeql", "_lane_semgrep_l9", "_lane_osv", "def mode_commit"):
        assert gone not in run_py


def test_a_commit_hook_off_claude_emits_nothing(
    cursor: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    post = _load("ci_parity_posttool")
    rc = _run_main(
        post,
        {"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": "git commit"}},
        monkeypatch,
    )
    assert rc == 0
    assert capsys.readouterr().out == ""


def test_deps_hook_self_heals_and_fingerprints_package_lock_json() -> None:
    deps = (HOOKS / "session_deps_cloud.sh").read_text()
    assert '"$_CI_PARITY_INSTALL" --check' in deps and "setsid" in deps
    assert "package-lock.json" in deps and "package-lock.yaml" not in deps
    setup = (HOOKS.parent / "web" / "setup.sh").read_text()
    assert "ops/ci_parity/install.py" in setup and "SessionStart retries" in setup


# --- files a shell command wrote ----------------------------------------------------------


@pytest.fixture
def shell(
    claude: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
):
    """A repository with one commit, and a runner that says which files it was given."""
    hook = _load("ci_parity_posttool")
    stub = tmp_path / "runner.py"
    stub.write_text("import sys\nprint(*(a.rsplit('/', 1)[-1] for a in sys.argv[2:]))\n")
    monkeypatch.setattr(hook, "RUNNER", stub)
    import manifest  # noqa: PLC0415

    real = manifest.load()
    loaded = dataclasses.replace(real, cache_root=tmp_path / "cache")
    monkeypatch.setattr(manifest, "load", lambda: loaded)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "old.py").write_text("a = 1\n")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, "add", "old.py"], check=True)
    subprocess.run([*git, "-c", "commit.gpgsign=false", "commit", "-qm", "one"], check=True)
    clock = [time.time() + 100]

    def write(name: str) -> None:
        clock[0] += 1
        (repo / name).write_text("b = 2\n")
        os.utime(repo / name, (clock[0], clock[0]))

    def go(command: str = "x", tool: str = "Bash", cwd: Path = repo, **tool_input: str) -> str:
        event = {
            "tool_name": tool,
            "session_id": "s1",
            "cwd": str(cwd),
            "tool_input": {"command": command, **tool_input},
        }
        assert _run_main(hook, event, monkeypatch) == 0
        # The clock runs ahead of the real one: carry the marks it left along.
        clock[0] += 1
        for mark in (tmp_path / "cache" / "last-check" / "s1").iterdir():
            if mark.stat().st_mtime < time.time() + 50:
                os.utime(mark, (clock[0], clock[0]))
        out = capsys.readouterr().out
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""

    return repo, write, go


def test_files_a_shell_command_wrote_are_checked_once(shell) -> None:
    _, write, go = shell
    assert go() == "", "the first call has nothing to compare with"
    assert go() == "", "a command that wrote nothing checks nothing"
    write("old.py")
    write("new.py")
    write("notes.txt")
    assert go() == "new.py old.py", "changed and untracked, newest first; no lane reads .txt"
    assert go() == "", "a file is checked once per write"


def test_a_repository_the_command_went_to_is_checked(shell, tmp_path: Path) -> None:
    repo, write, go = shell
    go()
    for command in (f"cd {repo} && x", f"cd {tmp_path}; cd 'repo'\nx", f"git -C {repo} status"):
        write("old.py")
        assert go(command, cwd=tmp_path) == "old.py", command
    write("old.py")
    assert go("echo nowhere", cwd=tmp_path) == ""


def test_a_command_in_another_repository_hides_nothing(shell, tmp_path: Path) -> None:
    """Two commands side by side: the other one's check must not cover this one's write."""
    _, write, go = shell
    other = tmp_path / "other"
    other.mkdir()
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    go()
    write("old.py")
    assert go(cwd=other) == ""
    assert go() == "old.py"


def test_a_command_that_wrote_many_files_says_what_was_not_checked(shell) -> None:
    _, write, go = shell
    go()
    for number in range(5):
        write(f"n{number}.py")
    checked, note = go().split("\n")
    assert checked == "n4.py n3.py n2.py"
    assert note == "ci-parity: 2 more file(s) this command wrote were not checked"


def test_a_file_the_edit_tool_wrote_is_not_checked_again(shell) -> None:
    repo, write, go = shell
    go()
    write("old.py")
    assert go(tool="Edit", file_path=str(repo / "old.py")) == "old.py"
    assert go() == ""


# --- analysis that did not run is said, never read as clean --------------------------------


@pytest.mark.parametrize(
    ("body", "words"),
    [("import time\ntime.sleep(30)\n", "did not finish"), ("raise SystemExit(3)\n", "exit 3")],
    ids=["timeout", "crash"],
)
def test_a_check_that_did_not_run_names_the_files(
    claude: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    body: str,
    words: str,
) -> None:
    hook = _load("ci_parity_posttool")
    stub = tmp_path / "runner.py"
    stub.write_text(body)
    monkeypatch.setattr(hook, "RUNNER", stub)
    monkeypatch.setattr(hook, "FILE_TIMEOUT", 1)
    target = tmp_path / "a.py"
    target.write_text("x = 1\n")
    _run_main(hook, {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}, monkeypatch)
    text = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert words in text and "a.py" in text and "not analyzed" in text


@pytest.mark.parametrize("installed", [True, False])
def test_a_hosted_session_without_the_lsp_is_told_so(
    claude: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    installed: bool,
) -> None:
    hook = _load("ci_parity_posttool")
    import manifest  # noqa: PLC0415

    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    monkeypatch.setattr(hook, "RUNNER", _stub_runner(tmp_path, 0, ""))
    monkeypatch.setattr(
        manifest.Manifest, "resolve", lambda _self, _name: tmp_path if installed else None
    )
    for name in ("a.py", "b.sh"):
        (tmp_path / name).write_text("x\n")
        event = {"tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / name)}}
        _run_main(hook, event, monkeypatch)
    out = capsys.readouterr().out
    assert ("defense pack" in out) is (not installed)
    assert "b.sh" not in out


def test_files_written_and_committed_by_one_command_are_named_unchecked(shell) -> None:
    repo, write, go = shell
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    commit = [*git, "-c", "commit.gpgsign=false", "commit", "-qam"]
    go()
    write("old.py")
    subprocess.run([*commit, "two"], check=True)
    assert "1 file(s) this command wrote and committed were not analyzed: old.py" in go()
    # A file checked before its commit is not named again.
    write("new.py")
    assert go() == "new.py"
    subprocess.run([*git, "add", "new.py"], check=True)
    subprocess.run([*commit, "three"], check=True)
    assert go() == ""


def test_a_repository_named_only_by_an_absolute_path_is_checked(shell, tmp_path: Path) -> None:
    """The task worktree is outside the session's cwd, and a heredoc needs no `cd`."""
    repo, write, go = shell
    go()
    for command in (f"cat > {repo}/old.py <<'E'\nE", f"W={repo}; cp x $W/old.py"):
        write("old.py")
        assert go(command, cwd=tmp_path) == "old.py", command
