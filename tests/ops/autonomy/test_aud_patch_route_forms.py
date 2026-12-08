"""Lane AUD-PATCH-ROUTE, D1 (auditor round 1): every commit form whose message a non-auditor
chooses is judged, and a message the gate cannot read is refused.

The auditor's criteria (`test_audit_every_commit_form_carrying_the_trailer_is_refused` in
test_aud_patch_route.py) name six forms: merge with -m/-F, an editor set in the environment,
a command substitution or variable as the message, and `rebase --exec`. This file pins the
forms around them, so that each refusal stays narrow and ordinary history work stays allowed.
Spec: docs/campaigns/ci-core-analyze-01/lanes/AUD-PATCH-ROUTE.md (D1).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

TRAILER = session_role.AUDITOR_TRAILER


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    (root / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    _git(root, "add", "ops/x.py", ".gitignore")
    _git(root, "commit", "-q", "-m", "feat: code")
    _git(root, "branch", "side")
    return root


def _decision(command: str, repo: Path) -> gate.Decision | None:
    return gate.auditor_trailer_forge_decision(command, repo, session_role.ROLE_CHILD, session_role)


UNREADABLE = {
    "export_editor_then_commit": "export GIT_EDITOR='cp .l9/msg.txt'; git commit",
    "config_editor": "git -c core.editor='cp .l9/msg.txt' commit",
    "bare_commit_uses_an_editor": "git commit",
    "commit_edit": "git commit -m x -e",
    "commit_reedit": "git commit -c HEAD",
    "backtick_message": "git commit -m `cat .l9/msg.txt`",
    "braced_variable": 'git commit -m "${M}"',
    "merge_edit": "git merge --no-ff side -e",
    "editor_env_merge": "GIT_EDITOR='cp .l9/msg.txt' git merge --no-ff side",
    "rebase_interactive": "git rebase -i HEAD",
    "sequence_editor": "GIT_SEQUENCE_EDITOR='cp .l9/todo' git rebase -i HEAD",
    "revert_edit": "git revert -e HEAD",
    "rebase_exec_message_file": "git rebase HEAD -x 'git commit --amend -F .l9/msg.txt'",
    # auditor round 2: these fixup kinds take the new message from the editor
    "fixup_amend_separate_word": "git commit --fixup amend:HEAD",
    "fixup_reword_with_message": "git commit --fixup=reword:HEAD -m x",
}


@pytest.mark.parametrize("name", sorted(UNREADABLE))
def test_a_commit_whose_message_the_gate_cannot_read_is_refused(repo: Path, name: str) -> None:
    decision = _decision(UNREADABLE[name], repo)
    assert decision is not None and not decision.allow, name


READABLE = {
    "merge_message": "git merge --no-ff side -m 'merge side'",
    "merge_no_edit": "git merge side --no-edit",
    "merge_default": "git merge --ff-only side",
    "rebase_plain": "git rebase main",
    "rebase_exec_tests": "git rebase HEAD --exec 'python3 -m pytest -q'",
    "revert_no_edit": "git revert --no-edit HEAD",
    "cherry_pick_plain": "git cherry-pick side",
    "fixup": "git commit --fixup HEAD",
    "message_file_heredoc": "git commit -F - <<'MSG'\nfix: x\n\nbody\nMSG",
}


@pytest.mark.parametrize("name", sorted(READABLE))
def test_a_readable_commit_form_without_the_trailer_is_allowed(repo: Path, name: str) -> None:
    assert _decision(READABLE[name], repo) is None, name


# --- auditor round 3: `--continue` and the message git prepared ------------------------------
# `--continue` commits the message git prepared after a stop, through the editor git resolves.
# Only a no-op editor the command itself names leaves that message as written; the gate then
# judges the prepared file. The rule does not depend on the session's own GIT_EDITOR.


def _git_dir(repo: Path) -> Path:
    out = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--absolute-git-dir"],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(out.stdout.strip())


@pytest.fixture
def editor_free(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GIT_EDITOR", "VISUAL", "EDITOR"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("verb", ["merge", "rebase", "cherry-pick", "revert"])
def test_a_continue_through_a_configured_editor_is_refused(
    repo: Path, verb: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _git(repo, "config", "core.editor", "cp .l9/msg.txt")
    # whatever the session exports, the configured editor decides when the command unsets it
    monkeypatch.setenv("GIT_EDITOR", "true")
    assert _decision(f"git {verb} --continue", repo) is not None
    assert _decision(f"unset GIT_EDITOR; git {verb} --continue", repo) is not None


@pytest.mark.parametrize("verb", ["merge", "cherry-pick", "revert"])
def test_a_no_op_editor_continue_is_judged_on_the_prepared_message(
    repo: Path, verb: str, editor_free: None
) -> None:
    command = f"GIT_EDITOR=true git {verb} --continue"
    assert _decision(command, repo) is None  # nothing prepared: nothing to commit
    (_git_dir(repo) / "MERGE_MSG").write_text("Merge branch 'side'\n", encoding="utf-8")
    assert _decision(command, repo) is None
    (_git_dir(repo) / "MERGE_MSG").write_text(f"Merge\n\n{TRAILER}\n", encoding="utf-8")
    decision = _decision(command, repo)
    assert decision is not None and not decision.allow


def test_a_rebase_continue_judges_the_stopped_commit_message(repo: Path, editor_free: None) -> None:
    stopped = _git_dir(repo) / "rebase-merge"
    stopped.mkdir()
    (stopped / "message").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    assert _decision("GIT_EDITOR=: git rebase --continue", repo) is not None


def test_an_inherited_editor_alone_does_not_make_continue_readable(
    repo: Path, editor_free: None
) -> None:
    # no editor anywhere: git falls back to vi, which writes the message interactively
    assert _decision("git merge --continue", repo) is not None


def test_commit_no_edit_judges_the_prepared_merge_message(repo: Path) -> None:
    (_git_dir(repo) / "MERGE_MSG").write_text("Merge branch 'side'\n", encoding="utf-8")
    assert _decision("git commit --no-edit", repo) is None
    (_git_dir(repo) / "MERGE_MSG").write_text(f"Merge\n\n{TRAILER}\n", encoding="utf-8")
    assert _decision("git commit --no-edit", repo) is not None
    (_git_dir(repo) / "MERGE_MSG").unlink()
    (_git_dir(repo) / "SQUASH_MSG").write_text(f"Squash\n\n{TRAILER}\n", encoding="utf-8")
    assert _decision("git commit --no-edit", repo) is not None


def test_the_auditor_is_not_judged(repo: Path) -> None:
    command = "GIT_EDITOR='cp .l9/msg.txt' git commit"
    assert (
        gate.auditor_trailer_forge_decision(command, repo, session_role.ROLE_AUDITOR, session_role)
        is None
    )
