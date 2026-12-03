"""BINDING-GATE-CD: the Bash auditor decision is fast for reads and bounded for writes.

Lane spec: docs/campaigns/CG-GOV-FRICTION-2026-12-03-v3/lanes/BINDING-GATE-CD.md. A ``cd``
or read segment used to expand its directory with ``rglob`` and run git per file (23 s in a
Cursor-Governance checkout, past the hook's 12 s timeout, so the host let the action run
unchecked). Read and navigation segments now pay nothing for naming; a write segment that
names a directory is decided by one ``git ls-files`` plus one batched ``git log`` within an
explicit budget, and is refused with a reason naming the budget when it runs out.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

AUDIT = "tests/pkg0/test_m0.py"
SETTINGS = ROOT / ".claude" / "settings.json"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture(scope="module")
def big_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A repository with 1,000 test files; one of them is auditor-authored."""
    root = tmp_path_factory.mktemp("big") / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    for index in range(1000):
        folder = root / "tests" / f"pkg{index % 40}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"test_m{index}.py").write_text(f"def test_{index}():\n    pass\n")
    (root / "src").mkdir()
    (root / "src" / "x.py").write_text("X = 1\n")
    _git(root, "add", "src", "tests")
    _git(root, "reset", "-q", "--", AUDIT)
    _git(root, "commit", "-q", "-m", "builder tests")
    _git(root, "add", AUDIT)
    _git(root, "commit", "-q", "-m", f"test: red\n\n{session_role.AUDITOR_TRAILER}")
    return root


def _decide(command: str, cwd: Path, **kwargs: object) -> gate.Decision:
    return gate.bash_auditor_decision(command, cwd, "swarm_child", session_role, **kwargs)


def _timed(command: str, cwd: Path, **kwargs: object) -> tuple[gate.Decision, float]:
    start = time.monotonic()
    decision = _decide(command, cwd, **kwargs)
    return decision, time.monotonic() - start


@pytest.mark.parametrize(
    "template",
    [
        "cd {repo} && git log --oneline -1",
        "cd {repo} && git fetch -q origin main && git merge --ff-only origin/main",
        "pushd {repo} && git status && popd",
        "cd {repo} 2>/dev/null && ls tests",
    ],
)
def test_navigation_and_reads_decide_fast_without_walking(
    big_repo: Path, tmp_path: Path, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_a: object, **_k: object) -> list[Path]:
        raise AssertionError("a read or cd segment must not expand a directory")

    monkeypatch.setattr(session_role, "auditor_authored_under", refuse)
    decision, elapsed = _timed(template.format(repo=big_repo), tmp_path)
    assert decision.allow, decision
    assert elapsed < 0.5, elapsed


@pytest.mark.parametrize("command", ["cd / && ls", "cd /tmp && ls", "cd /"])
def test_cd_to_a_large_root_decides_fast(tmp_path: Path, command: str) -> None:
    decision, elapsed = _timed(command, tmp_path)
    assert decision.allow, decision
    assert elapsed < 0.5, elapsed


@pytest.mark.parametrize(
    "command",
    [
        f"cat src/x.py > {AUDIT}",
        f"git show HEAD:src/x.py >>{AUDIT}",
        f"cat /dev/null>{AUDIT}",  # no whitespace before the operator (Codex, #1435)
        f"cat src/x.py>>{AUDIT}",
        f"ls 2>{AUDIT}",
        f"cat src/x.py &>{AUDIT}",
        f"cat src/x.py >|{AUDIT}",
        f"cat src/x.py >& {AUDIT}",
        f"cd src>{AUDIT}",
    ],
)
def test_a_redirect_from_a_read_into_an_auditor_file_is_still_refused(
    big_repo: Path, command: str
) -> None:
    assert not _decide(command, big_repo).allow


@pytest.mark.parametrize(
    "command",
    [f"cat {AUDIT} > /dev/null", f"cat {AUDIT} 2>&1", f"cat {AUDIT}>&2", f"grep x {AUDIT}"],
)
def test_reads_of_the_auditor_file_with_harmless_redirects_stay_allowed(
    big_repo: Path, command: str
) -> None:
    assert _decide(command, big_repo).allow


@pytest.mark.parametrize("command", ["rm -r tests/", "rm -rf tests", f"mv {AUDIT} y.py"])
def test_writes_over_the_auditor_file_are_still_refused(big_repo: Path, command: str) -> None:
    decision, elapsed = _timed(command, big_repo)
    assert not decision.allow, decision
    assert "auditor-authored" in decision.reason
    assert elapsed < gate.BASH_DECISION_BUDGET_S


def test_a_directory_write_runs_one_ls_files_and_one_log(
    big_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    real = subprocess.run

    def spy(argv: list[str], *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        if argv and argv[0] == "git":
            calls.append(list(argv))
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(session_role.subprocess, "run", spy)
    decision, elapsed = _timed("rm -rf tests", big_repo)
    assert not decision.allow
    verbs = [argv[5] for argv in calls]  # git -C <repo> -c core.quotepath=off <verb>
    assert verbs.count("ls-files") == 1, verbs
    assert verbs.count("log") == 1, verbs
    assert len(calls) <= 5, verbs
    assert elapsed < 1.5, elapsed


def test_a_directory_write_without_auditor_files_is_allowed(big_repo: Path) -> None:
    assert _decide("rm -rf src", big_repo).allow
    assert _decide("rm -rf tests/pkg1", big_repo).allow


def test_marker_files_outside_a_repository_are_still_found(tmp_path: Path) -> None:
    folder = tmp_path / "loose" / "tests"
    folder.mkdir(parents=True)
    (folder / "test_x.py").write_text(f"# {session_role.AUDITOR_MARKER}\n")
    decision = _decide("rm -rf loose", tmp_path)
    assert not decision.allow and "auditor-authored" in decision.reason


def test_a_nested_repository_inside_a_plain_directory_is_scanned(
    big_repo: Path, tmp_path: Path
) -> None:
    decision = _decide(f"rm -rf {big_repo.parent}", tmp_path)
    assert not decision.allow and "auditor-authored" in decision.reason


def test_a_write_over_a_directory_past_the_budget_is_refused_naming_it(
    big_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = subprocess.run

    def slow(argv: list[str], *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        if argv and argv[0] == "git" and "log" in argv:
            time.sleep(float(kwargs["timeout"]))  # type: ignore[arg-type]
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])  # type: ignore[arg-type]
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(session_role.subprocess, "run", slow)
    decision, elapsed = _timed("rm -rf tests", big_repo, budget_s=0.5)
    assert not decision.allow
    assert "0.5s decision budget" in decision.reason
    assert str(big_repo / "tests") in decision.reason
    assert elapsed < 1.0, elapsed


def test_git_timeouts_are_the_remaining_budget(
    big_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[float] = []
    real = subprocess.run

    def spy(argv: list[str], *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        if argv and argv[0] == "git":
            seen.append(float(kwargs["timeout"]))  # type: ignore[arg-type]
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(session_role.subprocess, "run", spy)
    _decide("rm -rf tests", big_repo, budget_s=2.0)
    assert seen and max(seen) <= 2.0


def test_a_spent_clock_refuses_before_any_git(big_repo: Path) -> None:
    ticks = iter([0.0] + [100.0] * 10)
    decision = _decide("rm -rf tests", big_repo, budget_s=1.0, clock=lambda: next(ticks))
    assert not decision.allow and "1s decision budget" in decision.reason


def test_the_budget_is_below_the_registered_hook_timeout() -> None:
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    timeouts = [
        hook["timeout"]
        for group in settings["hooks"]["PreToolUse"]
        for hook in group["hooks"]
        if "coding_agent_binding_gate_wrap.py" in hook.get("command", "")
    ]
    assert timeouts, "coding_agent_binding_gate_wrap.py is not registered"
    assert all(gate.BASH_DECISION_BUDGET_S + 2 < timeout for timeout in timeouts), timeouts
