"""#1219: untracked governance runtime state (`.l9/`) is not foreign work.

`make pr` and `l4_local.py` write `.l9/pr/` and `.l9/autonomy/` into the
workspace. A consumer clone whose `.gitignore` does not cover `.l9/` then
showed `?? .l9/` and the branch-switch check refused `git checkout -b` as if
a parallel agent's dirty files were at stake. Only the branch-switch check
ignores that state; every other dirtiness rule (reset included) is unchanged.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

from worktree_isolation_gate import command_violates_worktree_isolation  # noqa: E402

_ESCAPES = (
    "L9_WORKTREE_ISOLATION",
    "L9_GIT_SWITCH_AUTHORIZED",
    "L9_GIT_RESET_AUTHORIZED",
    "L9_GIT_REVERT_AUTHORIZED",
    "L9_GIT_BROAD_ADD_AUTHORIZED",
)

_SWITCH = "git " + "checkout other"
_CREATE = "git " + "checkout -b feature"
_RESET = "git " + "reset --hard"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in _ESCAPES:
        monkeypatch.delenv(key, raising=False)
    # Pin the temporary directory elsewhere: a repository inside it is a
    # disposable scratch clone, exempt from the switch rule (GV2-04).
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    path = tmp_path / "outside" / "clone"
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "config", "user.name", "t")
    (path / "a.txt").write_text("a\n")
    _git(path, "add", "--", "a.txt")
    _git(path, "commit", "-q", "-m", "init")
    _git(path, "branch", "other")
    return path


def _runtime_state(repo: Path) -> None:
    (repo / ".l9" / "pr").mkdir(parents=True)
    (repo / ".l9" / "pr" / "pr-intent.json").write_text("{}\n")
    (repo / ".l9" / "autonomy").mkdir()
    (repo / ".l9" / "autonomy" / "l4-phase.json").write_text("{}\n")


def _track_contract(repo: Path) -> None:
    (repo / ".l9").mkdir(exist_ok=True)
    (repo / ".l9" / "ci.json").write_text("{}\n")
    _git(repo, "add", "--", ".l9/ci.json")
    _git(repo, "commit", "-q", "-m", "contract")


@pytest.mark.parametrize("command", [_SWITCH, _CREATE])
def test_untracked_runtime_state_alone_does_not_deny_a_branch_switch(
    repo: Path, command: str
) -> None:
    _runtime_state(repo)
    assert command_violates_worktree_isolation(command, root=repo) is None


def test_runtime_state_beside_a_tracked_l9_file_does_not_deny_a_switch(repo: Path) -> None:
    _track_contract(repo)
    (repo / ".l9" / "pr").mkdir()
    (repo / ".l9" / "pr" / "pr-intent.json").write_text("{}\n")
    assert command_violates_worktree_isolation(_SWITCH, root=repo) is None


def test_a_modified_tracked_l9_file_still_denies_a_switch(repo: Path) -> None:
    _track_contract(repo)
    (repo / ".l9" / "ci.json").write_text('{"changed": true}\n')
    reason = command_violates_worktree_isolation(_SWITCH, root=repo)
    assert reason is not None and "switch" in reason


def test_other_untracked_work_beside_runtime_state_still_denies_a_switch(repo: Path) -> None:
    _runtime_state(repo)
    (repo / "foreign.txt").write_text("in flight\n")
    reason = command_violates_worktree_isolation(_SWITCH, root=repo)
    assert reason is not None and "switch" in reason


def test_reset_still_counts_untracked_runtime_state_as_dirty(repo: Path) -> None:
    _runtime_state(repo)
    reason = command_violates_worktree_isolation(_RESET, root=repo)
    assert reason is not None and "reset" in reason
