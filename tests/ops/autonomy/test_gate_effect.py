"""Lane GATE-EFFECT (campaign FACTORY-RELIABILITY-01): gates judge effect, not command text.

Spec: docs/campaigns/FACTORY-RELIABILITY-01/lanes/GATE-EFFECT.md. Every false refusal fixed
here has an allow test, paired with a deny test for the prohibited operation it resembles.
No exception list is added; each fix is in the gate's existing classifier.

Witnesses:
* CTO brief: ``cd .l9/cto-mode/briefs && cat a b > PE-HARDEN.md`` judged as writing
  ``<hook cwd>/PE-HARDEN.md`` (binding gate, relative leading ``cd``);
* this lane's own session: a swarm child's Write into its scratchpad refused for want of
  mode state above ``/tmp``; a program writing one repository file refused because its text
  mentioned ``.l9/cto-mode``; a heredoc note mentioning ``git reset --hard`` refused as a hard
  reset (merge_gate); ``git checkout`` in a repository the same command had just created
  judged by the lane worktree's dirt (worktree isolation);
* #1705: a merge of main into a stacked PR read main's changes as scope expansion;
* #1702: an open-PR push judged by HEAD's diff, not by the revision the refspec sends;
* #1688 / #1679 / #1689: already satisfied on main; locked here as regressions.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))

import coding_agent_binding_gate as gate  # noqa: E402
import first_publication_gate as fpg  # noqa: E402
import merge_gate  # noqa: E402
import session_role  # noqa: E402
import worktree_isolation_gate as wig  # noqa: E402

AUDIT = "tests/ops/test_audit.py"
AUDITOR_BODY = "def test_contract() -> None:\n    assert 1 + 1 == 2\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _ident(repo: Path) -> None:
    _git(repo, "config", "user.email", "agent@example.invalid")
    _git(repo, "config", "user.name", "agent")


@pytest.fixture(autouse=True)
def _claims(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Judge scratchpad claims in a private store, never ``~/.l9/scratchpad-claims``.

    ``in_session_scratchpad`` claims a Claude Code scratchpad layout path
    (``<tmp>/claude-<uid>/s/<id>/scratchpad``) for the judging session on first
    sight. When pytest's ``tmp_path`` lies in such a scratchpad (an agent running
    the suite with its scratchpad as the temporary directory), the probe session
    ``sess-1`` claimed the real one in the machine's store, and the lane checkout
    became its "scratchpad": the swarm-child repository write was allowed (CIR-L4B).

    The store is redirected here, and ``sess-1`` already owns another scratchpad,
    so the lane is never that session's scratchpad wherever ``tmp_path`` sits.
    Scratchpad allows in this module come from ``L9_SCRATCH_ROOT``, not a claim.
    """
    store = tmp_path / "claims"
    monkeypatch.setattr(gate, "SCRATCHPAD_CLAIMS_DIR", store)
    (store / "by-session").mkdir(parents=True)
    (store / "by-session" / "sess-1").write_text("not-the-lane", encoding="utf-8")
    return store


@pytest.fixture
def lane(tmp_path: Path) -> Path:
    """A lane checkout with an auditor-authored test and a CTO briefs directory."""
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _ident(root)
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "add", "ops/x.py")
    _git(root, "commit", "-q", "-m", "feat: builder code")
    (root / "tests" / "ops").mkdir(parents=True)
    (root / AUDIT).write_text(AUDITOR_BODY, encoding="utf-8")
    _git(root, "add", AUDIT)
    _git(
        root,
        "commit",
        "-q",
        "-m",
        f"test: red\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: x",
    )
    briefs = root / ".l9" / "cto-mode" / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "a").write_text("a\n", encoding="utf-8")
    (briefs / "b").write_text("b\n", encoding="utf-8")
    return root


def _bash(command: str, cwd: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


# --- binding gate: a relative leading `cd` moves the command -------------------------------

CTO_BRIEF_WRITE = "cd .l9/cto-mode/briefs && cat a b > PE-HARDEN.md"


def test_cto_relative_cd_into_its_briefs_writes_there(lane: Path) -> None:
    decision = _bash(CTO_BRIEF_WRITE, lane, "cto")
    assert decision.allow, decision.reason


@pytest.mark.parametrize(
    "command",
    [
        "cd .l9/cto-mode/briefs && cat a b > ../../../ops/y.py",
        "cd .l9/cto-mode/briefs; cat a b > PE-HARDEN.md",
        "cd .l9/cto-mode/briefs || cat a b > PE-HARDEN.md",
        "cd .l9/cto-mode/briefs && cd - && cat a b > PE-HARDEN.md",
        "cd .l9/cto-mode/missing && cat a b > PE-HARDEN.md",
        "cat .l9/cto-mode/briefs/a > PE-HARDEN.md",
    ],
)
def test_a_cto_repository_write_is_still_refused(lane: Path, command: str) -> None:
    assert not _bash(command, lane, "cto").allow, command


def test_a_builder_relative_cd_judges_paths_where_the_command_runs(lane: Path) -> None:
    (lane / "sandbox" / "tests" / "ops").mkdir(parents=True)
    decision = _bash(f"cd sandbox && echo x >> {AUDIT}", lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


@pytest.mark.parametrize("redirect", ["2>&1", ">&2", "&>/dev/null", "2>&1 | tail -1"])
def test_a_redirect_ampersand_keeps_the_leading_cd(lane: Path, redirect: str) -> None:
    # Witness: `cd <worktree> && … 2>&1` read the `&` of `2>&1` as a background job, dropped
    # the cd, and judged the command in the hook cwd.
    command = f"cd .l9/cto-mode/briefs && cat a b > PE-HARDEN.md {redirect}"
    decision = _bash(command, lane, "cto")
    assert decision.allow, decision.reason


def test_a_background_job_still_runs_in_the_hook_cwd(lane: Path) -> None:
    command = "cd .l9/cto-mode/briefs && true & cat a b > PE-HARDEN.md"
    assert not _bash(command, lane, "cto").allow


def test_a_builder_relative_cd_into_the_auditor_test_is_still_refused(lane: Path) -> None:
    command = "cd tests && echo x >> ops/test_audit.py"
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow
    assert not _bash(f"cd lane && echo x >> {AUDIT}", lane.parent, session_role.ROLE_CHILD).allow


# --- binding gate: the session scratchpad is not a code change ------------------------------


def _child_write(path: Path, cwd: Path, env: dict[str, str]) -> gate.Decision:
    return gate.evaluate(
        "Write",
        {"file_path": str(path), "content": "probe\n"},
        cwd=cwd,
        env=env,
        session_id="sess-1",
        is_child=lambda _sid: True,
        role_of=lambda _sid: session_role.ROLE_CHILD,
    )


def test_a_swarm_child_writes_its_scratchpad_before_mode_is_on(lane: Path, tmp_path: Path) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    decision = _child_write(
        scratch / "probe" / "cases.txt", lane, {"L9_SCRATCH_ROOT": str(scratch)}
    )
    assert decision.allow, decision.reason


def test_a_swarm_child_repository_write_still_needs_mode(lane: Path, tmp_path: Path) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    env = {"L9_SCRATCH_ROOT": str(scratch)}
    assert not _child_write(lane / "ops" / "y.py", lane, env).allow
    assert not _child_write(scratch / ".." / "lane" / "ops" / "y.py", lane, env).allow


# --- binding gate: `.l9/cto-mode` is not the assignment store -------------------------------


def _program(mention: str) -> str:
    return (
        "python3 - <<'PY'\n"
        "from pathlib import Path\n"
        f"# see {mention}\n"
        "p = Path('ops') / 'x.py'\n"
        "p.write_text(p.read_text())\n"
        "PY"
    )


def test_a_program_mentioning_cto_mode_is_not_judged_as_the_store(lane: Path) -> None:
    assert (
        gate.assignment_store_bash_decision(_program(".l9/cto-mode/briefs"), lane, None, env={})
        is None
    )


@pytest.mark.parametrize("mention", [".l9/cto/assignments", "~/.l9/cto", "the .l9/cto/ tree"])
def test_an_undeterminable_write_naming_the_store_is_still_refused(
    lane: Path, mention: str
) -> None:
    decision = gate.assignment_store_bash_decision(_program(mention), lane, None, env={})
    assert decision is not None and not decision.allow, mention


# --- binding gate: already satisfied on main, locked (#1679, #1689) ------------------------


@pytest.fixture
def audit_patch(lane: Path) -> Path:
    target = lane / AUDIT
    target.write_text(AUDITOR_BODY.replace("== 2", "== 3"), encoding="utf-8")
    patch = lane.parent / "edit.patch"
    patch.write_text(_git(lane, "diff") + "\n", encoding="utf-8")
    _git(lane, "checkout", "--", AUDIT)
    return patch


def test_git_apply_check_of_an_auditor_test_patch_only_reads(lane: Path, audit_patch: Path) -> None:
    decision = _bash(f"git apply --check {audit_patch}", lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


def test_git_apply_of_an_auditor_test_patch_is_refused(lane: Path, audit_patch: Path) -> None:
    assert not _bash(f"git apply {audit_patch}", lane, session_role.ROLE_CHILD).allow


def test_a_docs_heredoc_naming_an_auditor_test_is_allowed(lane: Path) -> None:
    command = f"cat > docs/note.md <<'MD'\nThe file {AUDIT} is locked.\nMD"
    decision = _bash(command, lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


def test_a_heredoc_into_an_auditor_test_is_refused(lane: Path) -> None:
    command = f"cat > {AUDIT} <<'PY'\ndef test_contract():\n    pass\nPY"
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow


def test_an_editable_install_elsewhere_is_allowed(lane: Path, tmp_path: Path) -> None:
    sdk = tmp_path / "sdk"
    sdk.mkdir()
    decision = _bash(f"cd {sdk} && pip install -e .", lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


def test_an_editable_install_chained_to_an_auditor_test_write_is_refused(
    lane: Path, tmp_path: Path
) -> None:
    sdk = tmp_path / "sdk"
    sdk.mkdir()
    command = f"cd {sdk} && pip install -e . && echo x >> {lane / AUDIT}"
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow


@pytest.mark.parametrize(
    "command",
    [
        f"git log -1 -- {AUDIT}",
        f"git diff origin/main -- {AUDIT}",
        f"git show HEAD:{AUDIT}",
        "gh api repos/o/r/pulls?state=open&per_page=100 --jq '.[].number'",
        "gh api 'repos/o/r/issues/1/comments?per_page=100&page=2'",
    ],
)
def test_read_only_git_and_gh_queries_are_allowed(lane: Path, command: str) -> None:
    decision = _bash(command, lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


@pytest.mark.parametrize(
    "command",
    [
        f"git checkout HEAD~1 -- {AUDIT}",
        f"git restore --source=HEAD~1 {AUDIT}",
        f"gh api 'repos/o/r/contents/{AUDIT}?ref=main' --jq .content > {AUDIT}",
    ],
)
def test_the_writing_git_and_gh_forms_are_still_refused(lane: Path, command: str) -> None:
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow, command


# --- binding gate: a literal commit message is read, not executed --------------------------

CODE_SPAN_MESSAGE = "fix: judge `git apply --check` by effect\n\nUses $(nothing) literally.\n"


def test_a_commit_message_file_with_code_spans_is_read(lane: Path) -> None:
    (lane / ".l9" / "msg.txt").write_text(CODE_SPAN_MESSAGE, encoding="utf-8")
    decision = _bash("git commit -q -F .l9/msg.txt", lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


def test_a_quoted_heredoc_commit_message_with_code_spans_is_read(lane: Path) -> None:
    command = f"git commit -q -F - <<'MSG'\n{CODE_SPAN_MESSAGE}MSG"
    decision = _bash(command, lane, session_role.ROLE_CHILD)
    assert decision.allow, decision.reason


@pytest.mark.parametrize(
    "command",
    [
        'git commit -q -m "$(cat .l9/msg.txt)"',
        'git commit -q -m "fix: $SUBJECT"',
        "git commit -q -F - <<MSG\nfix: $(cat .l9/msg.txt)\nMSG",
        'git commit -q -F - <<< "$MESSAGE"',
    ],
)
def test_a_commit_message_the_shell_expands_is_still_refused(lane: Path, command: str) -> None:
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow, command


def test_a_message_file_carrying_the_auditor_trailer_is_still_refused(lane: Path) -> None:
    text = f"test: x\n\n{session_role.AUDITOR_TRAILER}\n"
    (lane / ".l9" / "msg.txt").write_text(text, encoding="utf-8")
    assert not _bash("git commit -q -F .l9/msg.txt", lane, session_role.ROLE_CHILD).allow


# --- merge_gate: a mention is not an executed hard reset, clean or admin merge -------------


@pytest.mark.parametrize(
    "command",
    [
        "cat > notes.md <<'MD'\nnever run git reset --hard on a shared clone\nMD",
        "gh api repos/o/r/issues -f body='git clean -fd was refused'",
        "echo 'gh pr merge 7 --admin is never waived' > note.txt",
        "python3 ops/autonomy/session_debt.py friction x --detail 'git reset --hard refused'",
        "git log --grep='git reset --hard'",
    ],
)
def test_a_mentioned_never_waived_operation_is_not_refused(command: str) -> None:
    assert not merge_gate._never_waive_command(command), command


@pytest.mark.parametrize(
    "command",
    [
        "git reset --hard origin/main",
        "git -C /tmp/x reset -q --hard HEAD~1",
        "GIT_TRACE=0 git reset --hard",
        "bash -c 'git reset --hard'",
        "true && git clean -fd",
        "gh pr merge 7 --admin --squash",
        "git push --force origin lane",
    ],
)
def test_an_executed_never_waived_operation_is_still_refused(command: str) -> None:
    assert merge_gate._never_waive_command(command), command


def test_a_reset_alias_is_judged_by_its_text() -> None:
    assert merge_gate._never_waive_command("git -c alias.wipe='reset --hard' wipe")


# --- CTO ANSWER Q3: git_guardrails is the one classifier; merge_gate delegates -------------


@pytest.mark.parametrize(
    "command",
    [
        "git reset --hard origin/main",
        "git -C /tmp/x reset -q --hard HEAD~1",
        "bash -c 'git reset --hard'",
        "git clean -fd",
        "git clean -f -d",  # missed by merge_gate's own `-fd` parse before delegation
        "git clean -df build/",
    ],
)
def test_both_entry_points_still_refuse_hard_reset_and_clean(command: str) -> None:
    import git_guardrails  # noqa: PLC0415

    # merge_gate: never waived, whatever the tree holds.
    assert merge_gate._never_waive_command(command), command
    # git_guardrails: refused when the tree holds work it would destroy.
    dirty = git_guardrails.StaticProbe(
        dirty=(git_guardrails.DirtyPath("a.py", git_guardrails.Ownership.USER_OR_FOREIGN),),
        clean_targets=("build/x", "untracked.py"),
        published_head=True,
        unique_commits=True,
        lease_known=False,
    )
    context = git_guardrails.GuardContext(env={}, probe=dirty)
    outcome = git_guardrails.evaluate_command(command, context).outcome
    assert outcome is git_guardrails.Outcome.DENY_REQUIRES_HUMAN, command


def test_merge_gate_reads_reset_and_clean_through_git_guardrails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []
    import git_guardrails  # noqa: PLC0415

    real = git_guardrails.evaluate_command

    def spy(command: str, *args, **kwargs):  # noqa: ANN002, ANN003
        seen.append(command)
        return real(command, *args, **kwargs)

    monkeypatch.setattr(git_guardrails, "evaluate_command", spy)
    assert merge_gate._never_waive_command("git reset --hard")
    assert seen, "merge_gate classified a hard reset without git_guardrails"


# --- first publication gate: footprint by authored commits, from the pushed revision -------

BRANCH = "agent/x/child"
PR_FILES = {"src/pr_file.py"}
SHARED = "src/shared.py"


def _commit(work: Path, rel: str, text: str, message: str | None = None) -> str:
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(work, "add", rel)
    _git(work, "commit", "-q", "-m", message or f"update {rel}")
    return _git(work, "rev-parse", "HEAD")


@pytest.fixture
def stacked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A stacked child PR branch: it holds its parent's change to ``src/shared.py`` (not in
    the child PR's files) and its own ``src/pr_file.py``; main then changes another hunk of
    ``src/shared.py``."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _ident(work)
    lines = "".join(f"{n}\n" for n in range(1, 10))
    _commit(work, SHARED, lines, "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    _commit(work, SHARED, lines.replace("1\n", "1 parent\n", 1), "parent PR change")
    _commit(work, "src/pr_file.py", "X = 1\n", "child PR change")
    _git(work, "push", "-q", "origin", BRANCH)
    _git(work, "checkout", "-q", "main")
    _commit(work, SHARED, lines.replace("9\n", "9 main\n"), "main moves")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", BRANCH)
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": PR_FILES)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)
    return work


def test_merging_main_into_a_stacked_pr_is_in_footprint(stacked: Path) -> None:
    _git(stacked, "merge", "-q", "--no-edit", "origin/main")
    decision = fpg.open_pr_update_decision(stacked, BRANCH)
    assert decision["allowed"] is True and decision["kind"] == "in_footprint", decision


def test_an_evil_merge_of_main_is_still_scope_expansion(stacked: Path) -> None:
    _git(stacked, "merge", "-q", "--no-commit", "origin/main")
    (stacked / SHARED).write_text("rewritten\n", encoding="utf-8")
    _git(stacked, "add", SHARED)
    _git(stacked, "commit", "-q", "-m", "merge main, and rewrite shared")
    decision = fpg.open_pr_update_decision(stacked, BRANCH)
    assert decision["kind"] == "scope_expansion" and decision["expanded"] == [SHARED], decision


def test_a_commit_after_the_merge_outside_the_pr_is_still_refused(stacked: Path) -> None:
    _git(stacked, "merge", "-q", "--no-edit", "origin/main")
    _commit(stacked, "src/new_module.py", "Y = 1\n")
    decision = fpg.open_pr_update_decision(stacked, BRANCH)
    assert decision["kind"] == "scope_expansion" and decision["expanded"] == ["src/new_module.py"]


def test_the_footprint_is_judged_on_the_revision_the_refspec_sends(
    stacked: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    in_scope = _commit(stacked, "src/pr_file.py", "X = 2\n")
    _commit(stacked, "src/new_module.py", "Y = 1\n")
    assert (
        fpg.first_publication_verdict(f"git push origin {in_scope}:{BRANCH}", root=stacked) is None
    )
    assert fpg.first_publication_verdict(f"git push origin HEAD:{BRANCH}", root=stacked)
    assert fpg.first_publication_verdict("git push origin", root=stacked)


CHILD = "agent/x/child-of-parent"
PARENT = "agent/x/parent"


@pytest.fixture
def child_of_parent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A child PR whose base is its parent PR's branch (not main); the parent then moves."""
    origin = tmp_path / "origin2.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws2"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _ident(work)
    _commit(work, "base.txt", "base\n", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", PARENT)
    _commit(work, "src/parent.py", "P = 1\n", "parent PR")
    _git(work, "push", "-q", "origin", PARENT)
    _git(work, "checkout", "-q", "-b", CHILD)
    _commit(work, "src/pr_file.py", "X = 1\n", "child PR")
    _git(work, "push", "-q", "origin", CHILD)
    _git(work, "checkout", "-q", PARENT)
    _commit(work, "src/parent_more.py", "Q = 1\n", "parent PR moves")
    _git(work, "push", "-q", "origin", PARENT)
    _git(work, "checkout", "-q", CHILD)
    _git(work, "fetch", "-q", "origin")
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": PR_FILES)
    monkeypatch.setattr(fpg, "_open_pr_base", lambda root, branch, remote="origin": PARENT)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)
    return work


def test_merging_the_parent_pr_into_a_stacked_child_is_in_footprint(child_of_parent: Path) -> None:
    _git(child_of_parent, "merge", "-q", "--no-edit", f"origin/{PARENT}")
    decision = fpg.open_pr_update_decision(child_of_parent, CHILD)
    assert decision["allowed"] is True and decision["kind"] == "in_footprint", decision


def test_the_child_authoring_its_parents_file_is_still_refused(child_of_parent: Path) -> None:
    _git(child_of_parent, "merge", "-q", "--no-edit", f"origin/{PARENT}")
    _commit(child_of_parent, "src/parent_more.py", "Q = 2\n", "child edits a parent file")
    decision = fpg.open_pr_update_decision(child_of_parent, CHILD)
    assert decision["expanded"] == ["src/parent_more.py"], decision


def test_an_evil_merge_of_the_parent_is_still_refused(child_of_parent: Path) -> None:
    _git(child_of_parent, "merge", "-q", "--no-commit", f"origin/{PARENT}")
    (child_of_parent / "src" / "parent_more.py").write_text("rewritten\n", encoding="utf-8")
    _git(child_of_parent, "add", "src/parent_more.py")
    _git(child_of_parent, "commit", "-q", "-m", "merge parent, and rewrite its file")
    decision = fpg.open_pr_update_decision(child_of_parent, CHILD)
    assert decision["expanded"] == ["src/parent_more.py"], decision


def test_a_redirect_is_not_a_refspec_or_a_force(stacked: Path) -> None:
    command = f"git push origin HEAD:{BRANCH} 2>&1 | tail -5"
    assert [form["branch"] for form in fpg.publication_forms(command)] == [BRANCH]
    assert not merge_gate._never_waive_command(command)
    assert merge_gate._never_waive_command(f"git push origin +HEAD:{BRANCH} 2>&1 | tail -5")


# --- worktree isolation: a repository the command creates holds no foreign work ------------


@pytest.fixture
def dirty_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A dirty checkout outside the scratch exemption (the witness ran under /root, not the
    system temp directory, which the gate already exempts as scratch clones)."""
    monkeypatch.setattr(wig, "_scratch_root", lambda: None)
    root = tmp_path / "root"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _ident(root)
    _commit(root, "a.txt", "a\n")
    _git(root, "branch", "side")
    (root / "a.txt").write_text("in-flight work\n", encoding="utf-8")
    return root


def test_a_checkout_in_a_repository_the_command_creates_is_allowed(
    dirty_root: Path, tmp_path: Path
) -> None:
    fresh = tmp_path / "fresh"
    command = f"git init -q -b main {fresh} && cd {fresh} && git checkout -q side"
    assert wig.command_violates_worktree_isolation(command, root=dirty_root) is None
    relative = "git init -q fresh2 && cd fresh2 && git checkout -q side"
    assert wig.command_violates_worktree_isolation(relative, root=dirty_root) is None


def test_a_checkout_in_the_dirty_checkout_is_still_refused(
    dirty_root: Path, tmp_path: Path
) -> None:
    assert wig.command_violates_worktree_isolation("git checkout -q side", root=dirty_root)
    fresh = tmp_path / "fresh"
    via_work_tree = (
        f"git init -q {fresh} && cd {fresh} && git --work-tree={dirty_root} checkout -q side"
    )
    assert wig.command_violates_worktree_isolation(via_work_tree, root=dirty_root)
    exported = (
        f"export GIT_DIR={dirty_root}/.git; git init -q {fresh} && cd {fresh} "
        "&& git checkout -q side"
    )
    assert wig.command_violates_worktree_isolation(exported, root=dirty_root)
    reinit = f"git init -q {dirty_root} && cd {dirty_root} && git checkout -q side"
    assert wig.command_violates_worktree_isolation(reinit, root=dirty_root)


@pytest.mark.parametrize(
    "template",
    [
        # core.worktree points the fresh repository's checkout at the protected tree
        "git init -q {f} && cd {f} && git -c core.worktree={d} checkout -q side",
        # a symlink made first: git init re-initialises the protected repository through it
        "ln -s {d} {f} && git init -q {f} && cd {f} && git checkout -q side",
        "ln -sfn {d} {f}; git init -q {f} && cd {f} && git checkout -q side",
        # any other command that puts something at the path before git init
        "mv {d} {f} && git init -q {f} && cd {f} && git checkout -q side",
        "cp -r {d} {f} && git init -q {f} && cd {f} && git checkout -q side",
    ],
    ids=["core-worktree", "symlink", "symlink-semicolon", "mv", "cp"],
)
def test_a_disposable_clone_cannot_redirect_into_the_protected_tree(
    dirty_root: Path, tmp_path: Path, template: str
) -> None:
    command = template.format(f=tmp_path / "fresh", d=dirty_root)
    assert wig.command_violates_worktree_isolation(command, root=dirty_root), command


def test_mkdir_before_git_init_keeps_the_fresh_repository_exempt(
    dirty_root: Path, tmp_path: Path
) -> None:
    fresh = tmp_path / "fresh"
    command = f"mkdir -p {fresh} && git init -q {fresh} && cd {fresh} && git checkout -q side"
    assert wig.command_violates_worktree_isolation(command, root=dirty_root) is None


# --- worktree isolation: a scoop loop is a name-only diff piped into `git add` -------------


def test_scoped_add_beside_unrelated_name_only_and_piped_diff_is_not_a_scoop() -> None:
    command = (
        "git add -- ops/a.py docs/b.md && git merge-tree --write-tree --name-only X HEAD "
        "&& git diff --stat origin/main...HEAD | tail -1"
    )
    assert not wig._is_diff_name_pipe_add(command)


@pytest.mark.parametrize(
    "command",
    [
        "git diff --name-only | xargs git add",
        "git diff --name-only -z | xargs -0 git add --",
        'git diff --name-status | while read s f; do git add "$f"; done',
        "git diff --name-only | grep -v WIP | xargs git add",
        "cd /x && git diff --name-only origin/main | xargs -I{} git add {}",
    ],
)
def test_a_name_only_diff_piped_into_add_is_still_a_scoop(command: str) -> None:
    assert wig._is_diff_name_pipe_add(command), command


# AUDITOR-SECTION-BEGIN (audit of #1736 @145f1cf9c800e360d042ca7674bf185303c770ac, auditor
# session_0144YsS4PAADzHenhW2ybtKn). Each case below EXECUTES the prohibited operation; the
# spec's F5 says unparseable text keeps the text patterns (fail closed) and each allow is
# paired with a deny for what it resembles. A heredoc fed to a shell is its script, an
# unquoted heredoc runs its command substitutions, `--admin=true` is `--admin`, a run-time
# built command word cannot be read, and git accepts `--appl` for `--apply`.
_HARD = "re" + "set --hard"
_CLEAN = "clean -fd"


@pytest.mark.parametrize(
    "command",
    [
        f"bash <<'SH'\ngit {_HARD}\nSH",
        f"sh <<SH\ngit {_CLEAN}\nSH",
        f"cat > n.md <<MD\n$(git {_HARD})\nMD",
        "gh pr merge 7 --admin=true --squash",
        f"bash -c \"$(printf %s 'git {_HARD}')\"",
    ],
    ids=[
        "bash-heredoc",
        "sh-heredoc",
        "unquoted-heredoc-substitution",
        "admin-equals",
        "built-word",
    ],
)
def test_audit_an_executed_never_waived_operation_in_any_shell_form_is_refused(
    command: str,
) -> None:
    assert merge_gate._never_waive_command(command), command


def test_audit_an_abbreviated_apply_flag_still_writes_the_auditor_test(
    lane: Path, audit_patch: Path
) -> None:
    command = f"git apply --stat --appl {audit_patch}"
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow, command


def test_audit_a_grouped_name_only_diff_piped_into_add_is_a_scoop() -> None:
    command = "{ git diff --name-only; } | xargs git add"
    assert wig._is_diff_name_pipe_add(command), command


# AUDITOR-SECTION-END


# --- #1736 audit repair: each new fail-closed rule, paired with what it must still allow -----
_RESET_TEXT = "re" + "set --hard"
_GH_MERGE = "gh pr " + "merge 7"


@pytest.mark.parametrize(
    "command",
    [
        f"cat > n.md <<MD\nnote: git {_RESET_TEXT} is never waived\nMD",
        f"cat > n.md <<'MD'\n$(git {_RESET_TEXT})\nMD",
        "gh api -X POST repos/o/r/issues/1/comments --input - <<'JSON'\n"
        f'{{"body": "git {_RESET_TEXT}"}}\nJSON',
        f"{_GH_MERGE} --squash",
    ],
    ids=["unquoted-heredoc-prose", "quoted-heredoc-substitution", "rest-body", "plain-merge"],
)
def test_repair_text_that_runs_nothing_prohibited_is_not_never_waived(command: str) -> None:
    assert not merge_gate._never_waive_command(command), command


@pytest.mark.parametrize(
    "command",
    [
        f"zsh <<'SH'\ngit {_RESET_TEXT}\nSH",
        f'bash -c "$(cat cmd.txt)"; git {_RESET_TEXT}',
        f"echo <<X\n`git {_RESET_TEXT}`\nX",
        f"{_GH_MERGE} --admin=false",
    ],
    ids=["zsh-heredoc", "built-word-then-reset", "backtick-heredoc", "admin-equals-any-value"],
)
def test_repair_each_executed_form_is_never_waived(command: str) -> None:
    assert merge_gate._never_waive_command(command), command


@pytest.mark.parametrize("flag", ["--ap", "--app", "--appl", "--apply"])
def test_repair_every_abbreviation_of_apply_writes(
    lane: Path, audit_patch: Path, flag: str
) -> None:
    command = f"git apply --check {flag} {audit_patch}"
    assert not _bash(command, lane, session_role.ROLE_CHILD).allow, command


def test_repair_a_check_beside_an_unrelated_long_option_is_still_a_read(
    lane: Path, audit_patch: Path
) -> None:
    command = f"git apply --check --allow-overlap {audit_patch}"
    assert _bash(command, lane, session_role.ROLE_CHILD).allow, command


@pytest.mark.parametrize(
    "command",
    [
        "( git diff --name-only ) | xargs git add",
        "{ cd . && git diff --name-only; } | xargs git add",
    ],
    ids=["subshell", "group-with-operators"],
)
def test_repair_a_grouped_feeder_is_still_the_diff_list(command: str) -> None:
    assert wig._is_diff_name_pipe_add(command), command


def test_repair_a_grouped_stat_diff_beside_a_scoped_add_is_not_a_scoop() -> None:
    assert not wig._is_diff_name_pipe_add(
        "{ git diff --stat; } | tail -1; git add -- a.py; git diff --name-only"
    )
