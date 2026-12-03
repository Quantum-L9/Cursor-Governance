"""GV2-04: shared-worktree isolation does not apply to disposable scratch clones.

Lane spec: docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/
GV2-04_ISOLATION_SCOPE.md. The raw-worktree-add rule and the dirty
branch-switch rule are lifted only when the targeted repository's top level
(and, for ``worktree add``, the new worktree path) resolve after ``realpath``
strictly inside ``tempfile.gettempdir()``. Every other rule stays everywhere.

The temporary directory is pinned per test (``tempfile.tempdir``) to a
``scratch`` folder, with an ``outside`` sibling standing in for any path
outside it, so the verdicts do not depend on the host's TMPDIR.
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
    "L9_GIT_REVERT_AUTHORIZED",
    "L9_GIT_BROAD_ADD_AUTHORIZED",
    "L9_GIT_SWITCH_AUTHORIZED",
    "L9_GIT_RESET_AUTHORIZED",
    "L9_GIT_CLEAN_AUTHORIZED",
    "L9_WORKTREE_ADD_AUTHORIZED",
)
_WT_MSG = "raw git worktree add denied"
_SWITCH_MSG = "branch checkout/switch denied"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _make_repo(path: Path, *, dirty: bool = True) -> Path:
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "config", "user.name", "t")
    (path / "a.txt").write_text("a\n")
    _git(path, "add", "--", "a.txt")
    _git(path, "commit", "-q", "-m", "init")
    _git(path, "branch", "other")
    if dirty:
        (path / "untracked.txt").write_text("u\n")
        (path / "a.txt").write_text("changed\n")
    return path


@pytest.fixture
def layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    for key in _ESCAPES:
        monkeypatch.delenv(key, raising=False)
    scratch = tmp_path / "scratch"
    outside = tmp_path / "outside"
    scratch.mkdir()
    outside.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    clone = _make_repo(scratch / "clone")
    foreign = _make_repo(outside / "repo")
    sha = _git(clone, "rev-parse", "HEAD")
    return {"scratch": scratch, "outside": outside, "clone": clone, "foreign": foreign, "sha": sha}


def _deny(command: str, root: Path) -> str | None:
    return command_violates_worktree_isolation(command, root=root)


# --- allowed inside the temporary directory --------------------------------


def test_worktree_add_inside_scratch_is_allowed(layout: dict[str, Path]) -> None:
    clone, scratch, sha = layout["clone"], layout["scratch"], layout["sha"]
    command = f"git -C {clone} worktree add {scratch}/wt {sha}"
    assert _deny(command, root=layout["outside"]) is None


def test_worktree_add_inside_scratch_variants_are_allowed(layout: dict[str, Path]) -> None:
    clone, scratch, sha = layout["clone"], layout["scratch"], layout["sha"]
    for command in (
        f"cd {clone} && git worktree add -b feat/x {scratch}/wt2 {sha}",
        f"git -C {clone} worktree add --detach -- {scratch}/wt3 {sha}",
        f"git worktree add ../wt4 {sha}",
    ):
        assert _deny(command, root=clone) is None, command


def test_dirty_branch_switch_inside_scratch_is_allowed(layout: dict[str, Path]) -> None:
    clone = layout["clone"]
    for command in (
        "git switch other",
        "git checkout other",
        f"git -C {clone} checkout --detach {layout['sha']}",
        f"cd {clone} && git switch other",
    ):
        assert _deny(command, root=clone) is None, command


# --- still denied outside it ------------------------------------------------


def test_worktree_add_outside_scratch_is_denied(layout: dict[str, Path]) -> None:
    foreign, outside, sha = layout["foreign"], layout["outside"], layout["sha"]
    reason = _deny(f"git -C {foreign} worktree add {outside}/wt {sha}", root=foreign)
    assert reason is not None and _WT_MSG in reason


def test_dirty_branch_switch_outside_scratch_is_denied(layout: dict[str, Path]) -> None:
    foreign = layout["foreign"]
    for command in ("git switch other", f"git -C {foreign} checkout other"):
        reason = _deny(command, root=foreign)
        assert reason is not None and _SWITCH_MSG in reason, command


def test_governance_clone_is_not_scratch(layout: dict[str, Path]) -> None:
    """The governance checkout these tests run from is never a scratch clone."""
    reason = _deny(f"git -C {ROOT} worktree add {layout['scratch']}/wt HEAD", root=ROOT)
    assert reason is not None and _WT_MSG in reason


def test_worktree_add_from_scratch_to_outside_is_denied(layout: dict[str, Path]) -> None:
    clone, outside, sha = layout["clone"], layout["outside"], layout["sha"]
    reason = _deny(f"git -C {clone} worktree add {outside}/wt {sha}", root=clone)
    assert reason is not None and _WT_MSG in reason


def test_worktree_add_from_outside_into_scratch_is_denied(layout: dict[str, Path]) -> None:
    foreign, scratch = layout["foreign"], layout["scratch"]
    reason = _deny(f"git -C {foreign} worktree add {scratch}/wt HEAD", root=foreign)
    assert reason is not None and _WT_MSG in reason


def test_mixed_chain_is_judged_per_segment(layout: dict[str, Path]) -> None:
    clone, foreign = layout["clone"], layout["foreign"]
    command = f"git -C {clone} switch other && git -C {foreign} switch other"
    reason = _deny(command, root=clone)
    assert reason is not None and _SWITCH_MSG in reason


def test_git_dir_outside_scratch_is_not_exempt(layout: dict[str, Path]) -> None:
    clone, foreign = layout["clone"], layout["foreign"]
    command = f"git --git-dir={foreign}/.git --work-tree={foreign} switch other"
    reason = _deny(command, root=clone)
    assert reason is not None and _SWITCH_MSG in reason


# --- symlinks ----------------------------------------------------------------


def test_symlinked_worktree_target_escaping_scratch_is_denied(layout: dict[str, Path]) -> None:
    clone, scratch, outside = layout["clone"], layout["scratch"], layout["outside"]
    (scratch / "escape").symlink_to(outside, target_is_directory=True)
    reason = _deny(f"git -C {clone} worktree add {scratch}/escape/wt HEAD", root=clone)
    assert reason is not None and _WT_MSG in reason


def test_symlinked_repo_escaping_scratch_is_denied(layout: dict[str, Path]) -> None:
    scratch, foreign = layout["scratch"], layout["foreign"]
    link = scratch / "linked-repo"
    link.symlink_to(foreign, target_is_directory=True)
    reason = _deny(f"git -C {link} worktree add {scratch}/wt HEAD", root=scratch)
    assert reason is not None and _WT_MSG in reason
    reason = _deny(f"cd {link} && git switch other", root=scratch)
    assert reason is not None and _SWITCH_MSG in reason


# --- unresolvable targets ----------------------------------------------------


def test_unresolvable_targets_are_denied(layout: dict[str, Path]) -> None:
    clone, scratch = layout["clone"], layout["scratch"]
    for command in (
        f"git -C {scratch}/missing worktree add {scratch}/wt HEAD",
        f'git -C {clone} worktree add "$WT" HEAD',
        f"git -C {clone} worktree add",
        f'git -C "{clone} worktree add {scratch}/wt HEAD',
        f"cd $(mktemp -d) && git worktree add {scratch}/wt HEAD",
    ):
        reason = _deny(command, root=clone)
        assert reason is not None and _WT_MSG in reason, command


def test_unknown_session_root_is_not_exempt(layout: dict[str, Path]) -> None:
    reason = command_violates_worktree_isolation(
        f"git worktree add {layout['scratch']}/wt HEAD", root=None
    )
    assert reason is not None and _WT_MSG in reason


def test_temporary_directory_of_filesystem_root_exempts_nothing(
    layout: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", "/")
    clone = layout["clone"]
    reason = _deny("git switch other", root=clone)
    assert reason is not None and _SWITCH_MSG in reason


# --- other rules unchanged inside the temporary directory -------------------


def test_other_rules_still_deny_inside_scratch(layout: dict[str, Path]) -> None:
    clone = layout["clone"]
    cases = {
        "git " + "revert --no-edit HEAD": "revert",
        "git reset --hard HEAD": "git reset denied",
        "git add -A": "broad staging",
        "git add .": "broad staging",
        "git diff --name-only | xargs git add": "piping name-only diff",
    }
    for command, needle in cases.items():
        reason = _deny(command, root=clone)
        assert reason is not None and needle in reason, command


# --- auditor tests (GV2-04 audit) ---
# Auditor tests for lane GV2-04 (PR #1406), judged against docs/campaigns/12-03-26/
# CG_Governance_Friction_Campaign_v2/lanes/GV2-04_ISOLATION_SCOPE.md.
#
# ACCEPTANCE: "The same two commands targeting the governance clone, a workspace
# under /home/user, or any path outside the temporary directory are still denied
# with the existing message." CHANGE: "Anything unresolvable is not exempt."
#
# git takes the repository from the GIT_DIR / GIT_WORK_TREE environment as well
# as from -C / --git-dir / --work-tree. A command run from a scratch cwd whose
# env prefix names a repository outside the temporary directory acts on THAT
# repository, yet the exemption judges only the cwd's top level and lifts the
# rule. On main (before this PR) every case below is denied.


@pytest.mark.parametrize(
    "prefix",
    [
        "GIT_DIR={foreign}/.git",
        "GIT_DIR={foreign}/.git GIT_WORK_TREE={foreign}",
        "GIT_WORK_TREE={foreign} GIT_DIR={foreign}/.git",
    ],
)
def test_env_named_repository_outside_scratch_is_not_exempt_for_switch(
    layout: dict[str, Path], prefix: str
) -> None:
    clone, foreign = layout["clone"], layout["foreign"]
    command = f"{prefix.format(foreign=foreign)} git switch other"
    reason = _deny(command, root=clone)
    assert reason is not None and _SWITCH_MSG in reason, command


def test_env_named_repository_outside_scratch_is_not_exempt_for_worktree_add(
    layout: dict[str, Path],
) -> None:
    clone, foreign, scratch = layout["clone"], layout["foreign"], layout["scratch"]
    command = f"GIT_DIR={foreign}/.git git worktree add {scratch}/wt-env {layout['sha']}"
    reason = _deny(command, root=clone)
    assert reason is not None and _WT_MSG in reason, command
