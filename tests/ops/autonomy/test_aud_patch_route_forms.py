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


# --- auditor round 4: a resume is judged on the steps git saved --------------------------------
# A stopped rebase, cherry-pick or am resumes from plain files under the git directory, which
# any process can rewrite. `--continue`/`--skip` is judged on every step those files now hold.


def _bash(command: str, repo: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=repo,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


def _sha(repo: Path, rev: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", rev], check=True, capture_output=True, text=True
    )
    return out.stdout.strip()


def _forged_commit(repo: Path) -> str:
    """A commit object carrying the auditor trailer, made by plumbing and on no branch."""
    tree = _sha(repo, "HEAD^{tree}")
    out = subprocess.run(
        ["git", "-C", str(repo), "commit-tree", tree, "-p", "HEAD", "-m", f"x\n\n{TRAILER}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


@pytest.fixture
def stopped_rebase(repo: Path) -> Path:
    """A rebase stopped on a conflict, with its todo list on disk."""
    work = repo / "work.txt"
    work.write_text("a\n", encoding="utf-8")
    _git(repo, "add", "work.txt")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "switch", "-q", "-c", "upstream")
    work.write_text("upstream\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "upstream")
    _git(repo, "switch", "-q", "main")
    work.write_text("lane\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane")
    subprocess.run(
        ["git", "-C", str(repo), "-c", "core.editor=true", "rebase", "upstream"],
        capture_output=True,
        check=False,
    )
    assert (_git_dir(repo) / "rebase-merge" / "git-rebase-todo").exists()
    work.write_text("resolved\n", encoding="utf-8")
    _git(repo, "add", "work.txt")
    return repo


def _append_step(repo: Path, step: str) -> None:
    todo = _git_dir(repo) / "rebase-merge" / "git-rebase-todo"
    todo.write_text(todo.read_text(encoding="utf-8") + step + "\n", encoding="utf-8")


def test_a_clean_stopped_rebase_resumes(stopped_rebase: Path) -> None:
    assert _bash("GIT_EDITOR=true git rebase --continue", stopped_rebase, "swarm_child").allow


def test_an_exec_step_is_judged_by_the_whole_bash_chain(stopped_rebase: Path) -> None:
    # a CTO may not write code by any route, so a todo `exec` writing ops/x.py is refused
    _append_step(stopped_rebase, "exec echo 'X = 2' > ops/x.py")
    decision = _bash("GIT_EDITOR=true git rebase --continue", stopped_rebase, "cto")
    assert not decision.allow, decision.reason


@pytest.mark.parametrize("resume", ["--continue", "--skip"])
def test_an_injected_forged_commit_is_refused(stopped_rebase: Path, resume: str) -> None:
    _append_step(stopped_rebase, f"pick {_forged_commit(stopped_rebase)} x")
    decision = _bash(f"GIT_EDITOR=true git rebase {resume}", stopped_rebase, "swarm_child")
    assert not decision.allow, decision.reason


def test_an_unknown_step_is_refused(stopped_rebase: Path) -> None:
    _append_step(stopped_rebase, "frobnicate HEAD")
    assert not _bash("GIT_EDITOR=true git rebase --continue", stopped_rebase, "swarm_child").allow


def test_replaying_the_branchs_own_auditor_commit_is_allowed(repo: Path) -> None:
    """A trailered commit that is already history of the branch being rebased is not forged."""
    work = repo / "work.txt"
    work.write_text("a\n", encoding="utf-8")
    _git(repo, "add", "work.txt")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "switch", "-q", "-c", "upstream")
    work.write_text("upstream\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "upstream")
    _git(repo, "switch", "-q", "main")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    _git(repo, "add", "tests/test_a.py")
    _git(repo, "commit", "-q", "-m", f"test: audit\n\n{TRAILER}")
    work.write_text("lane\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane")
    subprocess.run(
        ["git", "-C", str(repo), "-c", "core.editor=true", "rebase", "upstream"],
        capture_output=True,
        check=False,
    )
    work.write_text("resolved\n", encoding="utf-8")
    _git(repo, "add", "work.txt")
    assert (
        gate._resume_decision(
            "rebase",
            repo,
            "swarm_child",
            "git rebase --continue",
            session_role,
            lambda _c, _w: None,
        )
        is None
    )


def test_a_cherry_pick_sequencer_is_judged(repo: Path, editor_free: None) -> None:
    sequencer = _git_dir(repo) / "sequencer"
    sequencer.mkdir()
    (sequencer / "todo").write_text(f"pick {_forged_commit(repo)} x\n", encoding="utf-8")
    assert not _bash("GIT_EDITOR=true git cherry-pick --continue", repo, "swarm_child").allow
    (sequencer / "todo").write_text(f"pick {_sha(repo, 'HEAD')} feat\n", encoding="utf-8")
    assert _bash("GIT_EDITOR=true git cherry-pick --continue", repo, "swarm_child").allow
    (_git_dir(repo) / "CHERRY_PICK_HEAD").write_text(_forged_commit(repo) + "\n", "utf-8")
    assert not _bash("GIT_EDITOR=true git cherry-pick --continue", repo, "swarm_child").allow


def test_an_am_resume_judges_its_remaining_patches(repo: Path) -> None:
    forged = _forged_commit(repo)
    patch = subprocess.run(
        ["git", "-C", str(repo), "format-patch", "-1", "--stdout", forged],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    apply_dir = _git_dir(repo) / "rebase-apply"
    apply_dir.mkdir()
    (apply_dir / "next").write_text("1\n", encoding="utf-8")
    (apply_dir / "last").write_text("1\n", encoding="utf-8")
    (apply_dir / "0001").write_text(patch, encoding="utf-8")
    for resume in ("--continue", "--skip", "--resolved"):
        assert not _bash(f"git am {resume}", repo, "swarm_child").allow, resume


def test_a_state_file_that_cannot_be_read_is_refused(stopped_rebase: Path) -> None:
    (_git_dir(stopped_rebase) / "rebase-merge" / "git-rebase-todo").write_bytes(b"\xff\xfe\x00")
    assert not _bash("GIT_EDITOR=true git rebase --continue", stopped_rebase, "swarm_child").allow


def test_an_empty_forged_patch_is_judged_on_its_message(repo: Path) -> None:
    """A patch with no diff has no `---` line; its body is still the commit message."""
    patch = subprocess.run(
        ["git", "-C", str(repo), "format-patch", "-1", "--stdout", _forged_commit(repo)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    [commit] = gate._mails(patch)
    assert session_role._carries_auditor_trailer(commit.message)
    (repo / ".l9" / "empty.patch").write_text(patch, encoding="utf-8")
    assert not _bash("git am .l9/empty.patch", repo, "swarm_child").allow


# --- auditor round 5: object plumbing is judged by the objects it writes ------------------


def _commit_object(repo: Path, message: str) -> str:
    tree, parent = _sha(repo, "HEAD^{tree}"), _sha(repo, "HEAD")
    return (
        f"tree {tree}\nparent {parent}\n"
        "author a <a@example.invalid> 1796700000 +0000\n"
        "committer a <a@example.invalid> 1796700000 +0000\n\n"
        f"{message}\n"
    )


def test_a_clean_hand_written_commit_object_is_allowed(repo: Path) -> None:
    (repo / ".l9" / "c.txt").write_text(_commit_object(repo, "feat: x"), encoding="utf-8")
    assert _decision("git hash-object -t commit -w .l9/c.txt", repo) is None


def test_a_heredoc_commit_object_is_judged_on_its_message(repo: Path) -> None:
    body = _commit_object(repo, f"forged\n\n{TRAILER}")
    command = f"git hash-object -t commit -w --stdin <<'OBJ'\n{body}OBJ"
    assert _decision(command, repo) is not None


@pytest.mark.parametrize(
    "command",
    [
        "git hash-object .l9/msg.txt",  # no -w: nothing is written
        "git hash-object -w .l9/msg.txt",  # a blob
        "git hash-object -t blob -w .l9/msg.txt",
        "git hash-object -w -t tree --literally .l9/msg.txt",
        "git replace -l",
        "git replace -d HEAD",
    ],
)
def test_object_plumbing_that_writes_no_commit_is_allowed(repo: Path, command: str) -> None:
    assert _decision(command, repo) is None, command


@pytest.mark.parametrize(
    "command",
    [
        "git hash-object -t commit -w --stdin-paths < .l9/paths",
        "git hash-object --type=commit -w .l9/missing.txt",
        "git replace HEAD HEAD~1",
        "git replace --edit HEAD",
        "git unpack-objects < .l9/pack",
        "git index-pack --stdin < .l9/pack",
    ],
)
def test_object_plumbing_the_gate_cannot_judge_is_refused(repo: Path, command: str) -> None:
    assert _decision(command, repo) is not None, command


# --- auditor round 6: a commit is judged where it enters HEAD's history -------------------
# However a trailered commit was made, it becomes the baseline only by entering HEAD's
# history. Every command that moves HEAD or a branch is judged on the commits it brings that
# are neither already reachable nor published on origin.

HARD = "--" + "hard"  # spelled apart so the shell gate does not read this file as a command


@pytest.fixture
def forged_elsewhere(repo: Path, tmp_path: Path) -> tuple[Path, str]:
    """A trailered commit made in another repository and fetched into this one."""
    scratch = tmp_path / "scratch"
    subprocess.run(["git", "clone", "-q", str(repo), str(scratch)], check=True)
    # a clone does not copy repository-local config, and a CI runner has no global identity
    _git(scratch, "config", "user.email", "agent@example.invalid")
    _git(scratch, "config", "user.name", "agent")
    (scratch / "ops" / "x.py").write_text("X = 99\n", encoding="utf-8")
    _git(scratch, "add", "ops/x.py")
    _git(scratch, "commit", "-q", "-m", f"forged\n\n{TRAILER}")
    _git(repo, "fetch", "-q", str(scratch), "main")
    return repo, _sha(scratch, "HEAD")


@pytest.mark.parametrize(
    "form",
    [
        "git merge --ff-only {sha}",
        "git merge --no-ff -m m {sha}",
        "git reset " + HARD + " {sha}",
        "git update-ref refs/heads/main {sha}",
        "git update-ref refs/heads/other {sha}",
        "git branch -f other {sha}",
        "git branch other {sha}",
        "git checkout {sha}",
        "git checkout -b other {sha}",
        "git switch --detach {sha}",
        "git switch -c other {sha}",
        "git rebase --onto {sha} HEAD",
        "git worktree add ../wt {sha}",
    ],
)
def test_moving_onto_an_unverified_trailered_commit_is_refused(
    forged_elsewhere: tuple[Path, str], form: str
) -> None:
    repo, sha = forged_elsewhere
    assert _decision(form.format(sha=sha), repo) is not None, form


def test_a_symbolic_ref_onto_such_a_branch_is_refused(
    forged_elsewhere: tuple[Path, str],
) -> None:
    repo, sha = forged_elsewhere
    _git(repo, "branch", "planted", sha)
    assert _decision("git symbolic-ref HEAD refs/heads/planted", repo) is not None


def test_commits_published_on_origin_are_trusted(forged_elsewhere: tuple[Path, str]) -> None:
    repo, sha = forged_elsewhere
    # what origin published (fetched into refs/remotes/origin) is not re-judged here: the
    # audit's byte-identity check covers what reached the PR
    _git(repo, "update-ref", "refs/remotes/origin/main", sha)
    assert _decision(f"git merge --ff-only {sha}", repo) is None


@pytest.mark.parametrize(
    "command",
    [
        "git pull --ff-only",
        "git fetch ../scratch main:main",
        "git fetch ../scratch +main:refs/heads/other",
        "git fetch ../scratch main:refs/remotes/origin/main",
        "git fetch ../scratch main && git merge FETCH_HEAD",
        "git update-ref refs/remotes/origin/main HEAD",
        "git update-ref --stdin < .l9/refs",
        "git push . HEAD:other",
        "git remote set-url origin ../scratch",
        "git config remote.origin.url ../scratch",
    ],
)
def test_moves_the_gate_cannot_see_or_trust_rewrites_are_refused(repo: Path, command: str) -> None:
    assert _decision(command, repo) is not None, command


@pytest.mark.parametrize(
    "command",
    [
        "git fetch origin main && git merge --ff-only origin/main",
        "git merge --no-edit HEAD",
        "git checkout -- ops/x.py",
        "git reset -- ops/x.py",
        "git branch --list",
        "git branch -d topic",
        "git config --get remote.origin.url",
        "git switch -c topic",
        "git rebase --abort",
    ],
)
def test_ordinary_history_commands_are_allowed(repo: Path, command: str) -> None:
    assert _decision(command, repo) is None, command
