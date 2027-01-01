"""Tests for ops/autonomy/session_debt.py.

The gate exists because doctrine did not hold three operator rules: commit
implies push, a known bug is work, and a pre-existing error is in scope once
identified. Each is reduced to a debt item the Stop hook can fail closed on.

The hard requirement is not "detects unpushed work" — it is "detects unpushed
work AND can be cleared by pushing". A gate that fires on an already-published
branch is unsatisfiable, and an unsatisfiable gate trains people to bypass
gates. The single-branch-refspec case below is that exact trap: it is how every
cloud clone is configured, and a detector trusting local remote-tracking refs
reports a pushed branch as unpushed forever.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import session_debt  # noqa: E402


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def make_origin(path: Path) -> Path:
    subprocess.run(
        ["git", "init", "-q", "--bare", "-b", "main", str(path)], check=True, capture_output=True
    )
    return path


def make_clone(origin: Path, path: Path, *, single_branch: bool = False) -> Path:
    subprocess.run(["git", "clone", "-q", str(origin), str(path)], check=True, capture_output=True)
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")
    (path / "f.txt").write_text("base", encoding="utf-8")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "base")
    git(path, "push", "-q", "-u", "origin", "main")
    if single_branch:
        # Exactly how a cloud clone is configured: origin/<feature> never exists.
        git(
            path,
            "config",
            "--replace-all",
            "remote.origin.fetch",
            "+refs/heads/main:refs/remotes/origin/main",
        )
    return path


@pytest.fixture
def origin(tmp_path: Path) -> Path:
    return make_origin(tmp_path / "origin.git")


@pytest.fixture
def clone(origin: Path, tmp_path: Path) -> Path:
    return make_clone(origin, tmp_path / "work")


def commit_on_branch(root: Path, branch: str) -> None:
    git(root, "checkout", "-q", "-b", branch)
    (root / "feature.txt").write_text("work", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "feature work")


# --- Rule 1: commit implies push --------------------------------------------


def test_unpushed_branch_is_debt(clone: Path) -> None:
    commit_on_branch(clone, "feat/x")
    debt = session_debt.publish_debt(clone)
    assert debt is not None
    assert debt["branch"] == "feat/x"
    assert "not on origin" in debt["detail"]


def test_pushing_clears_the_debt(clone: Path) -> None:
    commit_on_branch(clone, "feat/x")
    assert session_debt.publish_debt(clone) is not None
    git(clone, "push", "-q", "-u", "origin", "feat/x")
    assert session_debt.publish_debt(clone) is None


def test_pushed_branch_with_single_branch_refspec_is_not_debt(origin: Path, tmp_path: Path) -> None:
    """The unsatisfiable-gate trap, and the reason this is not a one-liner.

    With a main-only refspec no refs/remotes/origin/feat/x is ever created, so
    local refs cannot prove publication however many times the branch is
    pushed. The remote must be consulted or the gate can never be cleared.
    """
    work = make_clone(origin, tmp_path / "single", single_branch=True)
    commit_on_branch(work, "feat/x")
    git(work, "push", "-q", "origin", "feat/x")
    assert git(work, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/feat") == ""
    assert session_debt.publish_debt(work) is None


def test_new_commit_after_a_push_is_debt_again(clone: Path) -> None:
    commit_on_branch(clone, "feat/x")
    git(clone, "push", "-q", "-u", "origin", "feat/x")
    (clone / "more.txt").write_text("more", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "more work")
    debt = session_debt.publish_debt(clone)
    assert debt is not None
    assert debt["remote_sha"]


def test_checkout_behind_the_remote_tip_is_not_debt(origin: Path, tmp_path: Path) -> None:
    """A second worktree left on an older commit has no unpushed work.

    Debt is unpushed *work*, not a stale checkout. Reporting it would also be
    unclearable: pushing does nothing when the remote is already ahead.
    """
    first = make_clone(origin, tmp_path / "first")
    commit_on_branch(first, "feat/x")
    git(first, "push", "-q", "origin", "feat/x")
    behind = git(first, "rev-parse", "HEAD")

    (first / "later.txt").write_text("later", encoding="utf-8")
    git(first, "add", "-A")
    git(first, "commit", "-q", "-m", "later work")
    git(first, "push", "-q", "origin", "feat/x")

    second = tmp_path / "second"
    subprocess.run(
        ["git", "clone", "-q", str(origin), str(second)], check=True, capture_output=True
    )
    git(second, "fetch", "-q", "origin", "feat/x")
    git(second, "checkout", "-q", "-b", "feat/x", behind)
    assert git(second, "rev-parse", "HEAD") == behind
    assert session_debt.publish_debt(second) is None


def test_merged_and_deleted_branch_is_not_debt(clone: Path) -> None:
    """CI-036's own case, reproduced inside the checker.

    A squash merge gives the branch's commits no ancestry to main by design, and
    the merge deletes the branch, so absence upstream is indistinguishable from
    never-pushed by reachability alone. Reporting it would attach the remedy
    "push it" to a branch the merge deleted.
    """
    commit_on_branch(clone, "feat/x")
    git(clone, "push", "-q", "-u", "origin", "feat/x")
    # Squash-merge into main and delete the branch, exactly as GitHub does.
    git(clone, "checkout", "-q", "main")
    git(clone, "merge", "-q", "--squash", "feat/x")
    git(clone, "commit", "-q", "-m", "feat: squashed (#1)")
    git(clone, "push", "-q", "origin", "main")
    git(clone, "push", "-q", "origin", "--delete", "feat/x")
    git(clone, "checkout", "-q", "feat/x")

    assert git(clone, "ls-remote", "--heads", "origin", "feat/x") == ""
    head = git(clone, "rev-parse", "HEAD")
    unreachable = subprocess.run(
        ["git", "-C", str(clone), "merge-base", "--is-ancestor", head, "origin/main"],
        capture_output=True,
        check=False,
    )
    assert unreachable.returncode != 0, "squash merge must leave HEAD unreachable from main"
    assert session_debt.publish_debt(clone) is None


def test_never_pushed_branch_is_still_debt_when_absent_upstream(clone: Path) -> None:
    """The direction that matters: absence upstream must still catch real debt.

    Both cases look identical to ls-remote. Only upstream config separates them,
    so this pins that a branch with none is not excused by the check above.
    """
    commit_on_branch(clone, "feat/never")
    # `config --get` exits 1 on a missing key, so this cannot use the checked helper.
    upstream = subprocess.run(
        ["git", "-C", str(clone), "config", "--get", "branch.feat/never.remote"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert upstream.returncode != 0 and upstream.stdout.strip() == ""
    debt = session_debt.publish_debt(clone)
    assert debt is not None
    assert debt["branch"] == "feat/never"


def test_feature_branch_merely_ahead_of_main_is_not_debt(clone: Path) -> None:
    """Being ahead of origin/main is what a feature branch IS, not debt."""
    commit_on_branch(clone, "feat/x")
    git(clone, "push", "-q", "origin", "feat/x")
    assert session_debt.publish_debt(clone) is None


def test_main_is_never_publish_debt(clone: Path) -> None:
    (clone / "g.txt").write_text("x", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "on main")
    assert session_debt.publish_debt(clone) is None


def test_unreachable_remote_keeps_debt_but_marks_it_unverified(clone: Path) -> None:
    """Fail closed on the decision, honest about the evidence."""
    commit_on_branch(clone, "feat/x")
    git(clone, "remote", "set-url", "origin", str(clone / "does-not-exist"))
    debt = session_debt.publish_debt(clone)
    assert debt is not None
    assert debt["verified"] is False
    assert "cannot reach origin" in debt["detail"]


# --- Rules 2 and 3: a known bug is work, whoever wrote it --------------------


def test_recorded_finding_is_open_debt(clone: Path) -> None:
    ledger = session_debt.load_ledger(clone)
    ledger["findings"].append({"id": "F-1", "state": "open", "detail": "pre-existing drift"})
    session_debt.save_ledger(clone, ledger)
    report = session_debt.collect([clone])
    assert [f["id"] for f in report["open_findings"]] == ["F-1"]
    assert report["clean"] is False


def test_closing_a_finding_clears_it(clone: Path) -> None:
    ledger = session_debt.load_ledger(clone)
    ledger["findings"].append({"id": "F-1", "state": "closed", "detail": "fixed"})
    session_debt.save_ledger(clone, ledger)
    assert session_debt.collect([clone])["open_findings"] == []


def test_deferring_keeps_the_item_but_discharges_the_turn(clone: Path) -> None:
    """Deferral is weaker than closing on purpose: the next session inherits it.

    This is what stops "pre-existing, not mine" from being an exit (rule 3).
    The item therefore stays in the live view and keeps being reported — what a
    deferral does NOT do is block the turn forever. Rule 42 calls `defer` "the
    correct discharge" when finishing needs authority the session lacks, and its
    Satisfiability section names an unclearable gate as worse than none. This
    test previously asserted clean is False, which made the two statements
    contradict: with everything else discharged, no action available to an agent
    could end a turn.
    """
    ledger = session_debt.load_ledger(clone)
    ledger["findings"].append({"id": "F-1", "state": "deferred", "reason": "needs owner"})
    session_debt.save_ledger(clone, ledger)
    report = session_debt.collect([clone])

    # inherited, visible, and never silent
    assert [f["id"] for f in report["open_findings"]] == ["F-1"]
    assert "F-1" in session_debt._render_findings(report["open_findings"])

    # but it does not block
    assert report["blocking_findings"] == []
    assert report["clean"] is True


def test_an_open_finding_still_blocks(clone: Path) -> None:
    """The exemption is for `deferred` alone — `record` must not clear a turn."""
    ledger = session_debt.load_ledger(clone)
    ledger["findings"].append({"id": "F-1", "state": "open", "detail": "found, not triaged"})
    session_debt.save_ledger(clone, ledger)
    report = session_debt.collect([clone])
    assert [f["id"] for f in report["blocking_findings"]] == ["F-1"]
    assert report["clean"] is False


def test_blocking_states_is_exactly_open() -> None:
    """Widening this set would let a bare `record` discharge abandoned work."""
    assert session_debt.BLOCKING_STATES == frozenset({"open"})
    assert "deferred" in session_debt.OPEN_STATES, "a deferral must stay visible"


def test_a_deferral_does_not_mask_publish_debt(clone: Path) -> None:
    """Deferring a finding must not excuse unpushed commits — different rule."""
    ledger = session_debt.load_ledger(clone)
    ledger["findings"].append({"id": "F-1", "state": "deferred", "reason": "needs owner"})
    session_debt.save_ledger(clone, ledger)
    # main is never publish debt, so the unpushed commit needs a feature branch.
    commit_on_branch(clone, "feat/x")
    report = session_debt.collect([clone])
    assert report["publish_debt"], "an unpushed commit is still rule-1 debt"
    assert report["clean"] is False


def test_a_deferral_does_not_mask_a_corrupt_ledger(clone: Path) -> None:
    """An unreadable ledger cannot prove ANY debt is discharged, deferred or not."""
    path = clone / ".l9" / "autonomy" / session_debt.LEDGER_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    report = session_debt.collect([clone])
    assert report["clean"] is False


def test_corrupt_ledger_is_not_an_empty_ledger(clone: Path) -> None:
    """An unreadable ledger must not silently discharge everything it held."""
    path = clone / ".l9" / "autonomy" / session_debt.LEDGER_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    report = session_debt.collect([clone])
    assert report["clean"] is False
    assert str(clone) in report["unreadable_ledgers"]


# --- Gate behaviour ----------------------------------------------------------


def _run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REPO / "ops" / "autonomy" / "session_debt.py"), *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin", "HOME": str(root), "L9_SESSION_DEBT_ROOTS": str(root)},
    )


def test_check_exits_two_on_open_debt(clone: Path) -> None:
    commit_on_branch(clone, "feat/x")
    result = _run(clone, "check")
    assert result.returncode == 2
    assert "abandoned" in result.stderr
    assert "feat/x" in result.stderr


def test_check_exits_zero_when_clean(clone: Path) -> None:
    commit_on_branch(clone, "feat/x")
    git(clone, "push", "-q", "origin", "feat/x")
    assert _run(clone, "check").returncode == 0


def test_record_then_close_round_trip(clone: Path) -> None:
    assert _run(clone, "record", "F-9", "--detail", "a real bug").returncode == 0
    assert _run(clone, "check").returncode == 2
    assert _run(clone, "close", "F-9", "--evidence", "fixed in abc123").returncode == 0
    payload = json.loads((clone / ".l9" / "autonomy" / session_debt.LEDGER_NAME).read_text())
    assert payload["findings"][0]["state"] == "closed"
    assert payload["findings"][0]["evidence"] == "fixed in abc123"


def test_status_never_fails_the_caller(clone: Path) -> None:
    commit_on_branch(clone, "feat/x")
    result = _run(clone, "status")
    assert result.returncode == 0
    assert "UNPUSHED" in result.stdout


# --- Root scoping: a session is gated on its own repositories ----------------


def test_named_roots_confine_the_scan_to_the_session(
    origin: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Debt another session left in a sibling gov-worktree does not block this one.

    Run 2 of pe-odoo-gate-writeback-v1 was blocked at Stop by an unpushed
    branch in a foreign `~/.l9/gov-worktrees/*` clone. A caller that names its
    roots (explicit `--root`, `L9_SESSION_DEBT_ROOTS`) owns exactly those.
    """
    home = tmp_path / "home"
    foreign_origin = make_origin(tmp_path / "foreign-origin.git")
    foreign = make_clone(foreign_origin, home / ".l9" / "gov-worktrees" / "other-agent__task")
    commit_on_branch(foreign, "feat/foreign-debt")
    mine = make_clone(origin, tmp_path / "mine")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("L9_SESSION_DEBT_ROOTS", raising=False)
    monkeypatch.chdir(mine)

    scoped = session_debt.candidate_roots([str(mine)])
    assert scoped == [mine.resolve()]
    assert session_debt.collect(scoped)["clean"] is True

    monkeypatch.setenv("L9_SESSION_DEBT_ROOTS", str(mine))
    assert session_debt.candidate_roots() == [mine.resolve()]

    # Nothing named: discovery still widens to the machine's worktrees, so the
    # unscoped Stop hook (no project dir) keeps its fail-closed reach.
    monkeypatch.delenv("L9_SESSION_DEBT_ROOTS")
    widened = session_debt.candidate_roots()
    assert foreign.resolve() in widened
    assert session_debt.collect(widened)["clean"] is False


def test_explicit_root_that_is_not_a_repository_falls_back_to_discovery(
    clone: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("L9_SESSION_DEBT_ROOTS", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "empty-home"))
    monkeypatch.chdir(clone)
    roots = session_debt.candidate_roots([str(tmp_path / "not-a-repo")])
    assert clone.resolve() in roots


def test_check_scoped_by_root_ignores_a_foreign_worktree(origin: Path, tmp_path: Path) -> None:
    home = tmp_path / "home"
    foreign_origin = make_origin(tmp_path / "foreign-origin.git")
    foreign = make_clone(foreign_origin, home / ".l9" / "gov-worktrees" / "other-agent__task")
    commit_on_branch(foreign, "feat/foreign-debt")
    mine = make_clone(origin, tmp_path / "mine")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home)}
    unscoped = subprocess.run(
        [sys.executable, str(REPO / "ops" / "autonomy" / "session_debt.py"), "check"],
        cwd=mine,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert unscoped.returncode == 2
    assert "feat/foreign-debt" in unscoped.stderr
    scoped = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops" / "autonomy" / "session_debt.py"),
            "--root",
            str(mine),
            "check",
        ],
        cwd=mine,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert scoped.returncode == 0, scoped.stderr


def test_claude_stop_wrapper_scopes_the_gate_to_the_session_roots(tmp_path: Path) -> None:
    sys.path.insert(0, str(REPO / "environment" / "agents" / "adapters" / "claude-code" / "hooks"))
    try:
        import session_debt_wrap
    finally:
        sys.path.pop(0)
    project = tmp_path / "project"
    event = json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path / "cwd")})
    roots = session_debt_wrap.session_roots(event, {"CLAUDE_PROJECT_DIR": str(project)})
    assert roots == [str(project), str(tmp_path / "cwd")]
    assert session_debt_wrap.session_roots("", {}) == []
    assert session_debt_wrap.session_roots("not json", {"CLAUDE_PROJECT_DIR": str(project)}) == [
        str(project)
    ]
    # Duplicate project dir and cwd collapse to one root.
    same = json.dumps({"cwd": str(project)})
    assert session_debt_wrap.session_roots(same, {"CLAUDE_PROJECT_DIR": str(project)}) == [
        str(project)
    ]


# --- Handoff: what is still to do, and environment friction ------------------

GOVERNANCE_URL = "https://github.com/Quantum-L9/Cursor-Governance.git"


def as_governance(root: Path) -> Path:
    """Point a test clone's origin URL at Cursor-Governance (pushes still go to
    the local bare origin through pushurl)."""
    bare = git(root, "config", "--get", "remote.origin.url")
    git(root, "config", "remote.origin.pushurl", bare)
    git(root, "config", "remote.origin.url", GOVERNANCE_URL)
    git(root, "config", "url." + bare + ".insteadOf", GOVERNANCE_URL)
    return root


@pytest.mark.parametrize(
    ("url", "governed"),
    [
        ("https://github.com/Quantum-L9/Cursor-Governance.git", True),
        ("git@github.com:quantum-l9/cursor-governance.git", True),
        ("http://proxy@127.0.0.1:1/git/Quantum-L9/Cursor-Governance", True),
        ("https://github.com/Quantum-L9/l9-ci-core", False),
        ("https://github.com/someone/not-cursor-governance.git", False),
    ],
)
def test_governance_workspace_is_recognised_by_origin(
    clone: Path, url: str, governed: bool
) -> None:
    git(clone, "config", "remote.origin.url", url)
    assert session_debt.is_governance_workspace(clone) is governed


REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))
from ops.memory import governance_handoff, session_handoff  # noqa: E402


def _handoffs(roots: list[Path], **kw: object) -> tuple[dict, dict]:
    return session_debt.build_handoffs(
        roots,
        pr_number=kw.pop("pr_number", 7),  # type: ignore[arg-type]
        objective="ship the thing",
        status="open, CI running",
        next_steps=kw.pop("next_steps", []),  # type: ignore[arg-type]
        friction_root=kw.pop("friction_root", None),  # type: ignore[arg-type]
        workspace=kw.pop("workspace", None),  # type: ignore[arg-type]
    )


def test_handoff_covers_only_cursor_governance_workspaces(origin: Path, tmp_path: Path) -> None:
    governance = as_governance(make_clone(origin, tmp_path / "gov"))
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(origin), str(other)], check=True)
    git(other, "config", "user.email", "t@example.com")
    git(other, "config", "user.name", "t")
    git(other, "checkout", "-q", "-b", "feat/elsewhere")
    (other / "x.txt").write_text("x", encoding="utf-8")
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", "unpushed elsewhere")
    repo, _ = _handoffs([governance, other])
    assert repo["not_completed"] == [], "another repository's debt is not this handoff's"


def test_unpushed_work_and_open_findings_are_not_completed(clone: Path) -> None:
    commit_on_branch(as_governance(clone), "feat/local")
    assert _run(clone, "record", "bug-1", "--detail", "parser drops a field").returncode == 0
    repo, _ = _handoffs([clone])
    items = [entry["item"] for entry in repo["not_completed"]]
    assert items[0].startswith("push feat/local") and items[1] == "bug-1: parser drops a field"


def test_only_to_dos_are_carried(clone: Path) -> None:
    as_governance(clone)
    (clone / "scratch.txt").write_text("x", encoding="utf-8")
    repo, _ = _handoffs([clone], next_steps=["merge #7"])
    assert repo["completed"] == [] and repo["published"] == [] and repo["verification"] == []
    assert repo["next_actions"] == ["merge #7"]
    assert "scratch.txt" not in json.dumps(repo), "uncommitted files are not to-dos"


def test_deferrals_become_blocked_items_and_human_actions(clone: Path) -> None:
    as_governance(clone)
    assert _run(clone, "record", "f-1", "--detail", "drift in settings").returncode == 0
    assert _run(clone, "defer", "f-1", "--reason", "needs org admin").returncode == 0
    repo, _ = _handoffs([clone])
    assert repo["blocked"][0]["blocker"] == "needs org admin"
    assert repo["human_actions"][0]["action"].startswith("decide f-1")


def test_friction_goes_to_the_governance_handoff_only(clone: Path) -> None:
    as_governance(clone)
    result = _run(
        clone,
        "friction",
        "docker-429",
        "--detail",
        "Docker Hub rate limit",
        "--workaround",
        "pulled from mirror.gcr.io",
    )
    assert result.returncode == 0, result.stderr
    assert _run(clone, "check").returncode == 0, "friction is not abandoned work"
    repo, gov = _handoffs([clone])
    assert gov["environment_friction"] == [
        {"item": "docker-429", "detail": "Docker Hub rate limit"}
    ]
    assert gov["workarounds"] == [{"item": "docker-429", "workaround": "pulled from mirror.gcr.io"}]
    assert "docker-429" not in json.dumps(repo), "friction never lands in the repository brief"
    assert _run(clone, "close", "docker-429", "--evidence", "mirror fallback").returncode == 0
    assert _handoffs([clone])[1]["environment_friction"] == []


def test_friction_outside_governance_is_refused(clone: Path) -> None:
    git(clone, "config", "remote.origin.url", "https://github.com/Quantum-L9/l9-ci-core")
    result = _run(clone, "friction", "x", "--detail", "y")
    assert result.returncode == 1 and "Cursor-Governance" in result.stderr


@pytest.mark.parametrize(
    "argv",
    [("friction", "FR1", "--detail", "d"), ("record", "F2", "--detail", "d")],
)
def test_recording_into_a_corrupt_ledger_keeps_its_bytes(clone: Path, argv: tuple) -> None:
    """A placeholder for an unreadable ledger is never written back over it.

    Regression: friction (and record) on a truncated ledger saved
    ``findings: []`` plus ``unreadable: true``, so the findings the file still
    held were lost and every later ``check`` reported CORRUPT for good.
    """
    as_governance(clone)
    path = clone / ".l9" / "autonomy" / session_debt.LEDGER_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    truncated = '{"schema": "x", "findings": [{"id": "F1", "state": "open"'
    path.write_text(truncated, encoding="utf-8")

    result = _run(clone, *argv)

    assert result.returncode == 1 and "unreadable" in result.stderr
    assert path.read_text(encoding="utf-8") == truncated


def test_handoff_cli_writes_files_the_stop_hook_accepts(clone: Path) -> None:
    commit_on_branch(as_governance(clone), "feat/unpushed")
    assert _run(clone, "friction", "gh-503", "--detail", "transient 503").returncode == 0
    out = clone / "out" / "handoff.md"
    result = _run(
        clone,
        "handoff",
        "--pr",
        "7",
        "--objective",
        "ship it",
        "--status",
        "CI running",
        "--next",
        "merge #7",
        "--out",
        str(out),
    )
    assert result.returncode == 0, result.stderr
    # The Stop hook's own loaders are the acceptance test.
    repo = session_handoff.load(clone, pr_number=7)
    gov = governance_handoff.load(clone, pr_number=7)
    assert repo["next_actions"] == ["merge #7"] and repo["not_completed"]
    assert gov["environment_friction"][0]["item"] == "gh-503"
    page = out.read_text(encoding="utf-8")
    assert "## Still to do" in page and "## Environment friction" in page


def test_handoff_cli_refuses_what_the_contract_refuses(clone: Path) -> None:
    as_governance(clone)
    result = _run(clone, "handoff", "--pr", "7", "--objective", " ", "--status", "x")
    assert result.returncode == 1 and "objective" in result.stderr
    assert not (clone / session_handoff.HANDOFF_REL).exists()


# --- Handoff for a consumer workspace (G08, C9) -------------------------------


def _run_home(root: Path, home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Like ``_run`` but with a separate HOME, so ``~/.cursor-governance`` can
    be a governance clone distinct from the consumer workspace under test."""
    return subprocess.run(
        [sys.executable, str(REPO / "ops" / "autonomy" / "session_debt.py"), *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin", "HOME": str(home), "L9_SESSION_DEBT_ROOTS": str(root)},
    )


def _consumer_handoff(consumer: Path, home: Path) -> subprocess.CompletedProcess[str]:
    return _run_home(
        consumer,
        home,
        "handoff",
        "--pr",
        "7",
        "--objective",
        "ship the consumer change",
        "--status",
        "CI running",
        "--workspace",
        str(consumer),
    )


def test_consumer_workspace_debt_and_findings_reach_handoff_json(
    clone: Path, tmp_path: Path
) -> None:
    """A consumer-origin workspace's unpushed branch and open finding are carried.

    Regression: ``build_handoffs`` read only Cursor-Governance workspaces, so a
    consumer repository's handoff dropped both and the brief was hand-written.
    """
    assert not session_debt.is_governance_workspace(clone), "fixture must be a consumer"
    commit_on_branch(clone, "feat/consumer")
    assert (
        _run(clone, "record", "bug-c", "--detail", "consumer parser drops a field").returncode == 0
    )

    result = _consumer_handoff(clone, tmp_path / "home")

    assert result.returncode == 0, result.stderr
    raw = json.loads((clone / session_handoff.HANDOFF_REL).read_text(encoding="utf-8"))
    items = [entry["item"] for entry in raw["not_completed"]]
    assert any(item.startswith("push feat/consumer") for item in items), items
    assert "bug-c: consumer parser drops a field" in items
    # The Stop hook's own loader accepts it.
    assert session_handoff.load(clone, pr_number=7)["not_completed"]


def test_consumer_handoff_keeps_friction_in_the_governance_ledger(
    clone: Path, tmp_path: Path
) -> None:
    """Friction is still read from, and recorded in, the governance ledger only."""
    home = tmp_path / "home"
    gov_origin = make_origin(tmp_path / "gov-origin.git")
    governance = as_governance(make_clone(gov_origin, home / ".cursor-governance"))
    recorded = _run_home(
        clone,
        home,
        "friction",
        "gh-503",
        "--detail",
        "transient 503",
        "--workspace",
        str(governance),
    )
    assert recorded.returncode == 0, recorded.stderr
    gov_ledger = governance / ".l9" / "autonomy" / session_debt.LEDGER_NAME
    assert "gh-503" in gov_ledger.read_text(encoding="utf-8")
    consumer_ledger = clone / ".l9" / "autonomy" / session_debt.LEDGER_NAME
    assert not consumer_ledger.exists(), "friction never lands in the consumer's ledger"

    result = _consumer_handoff(clone, home)

    assert result.returncode == 0, result.stderr
    gov = governance_handoff.load(clone, pr_number=7)
    assert gov["environment_friction"] == [{"item": "gh-503", "detail": "transient 503"}]
    repo = session_handoff.load(clone, pr_number=7)
    assert "gh-503" not in json.dumps(repo), "friction never lands in the repository brief"


def test_named_consumer_workspace_does_not_admit_other_consumers(tmp_path: Path) -> None:
    """Only the named workspace widens the scan; a sibling consumer stays out."""
    named = make_clone(make_origin(tmp_path / "named.git"), tmp_path / "named")
    sibling = make_clone(make_origin(tmp_path / "sibling.git"), tmp_path / "sibling")
    commit_on_branch(named, "feat/named")
    commit_on_branch(sibling, "feat/sibling")
    repo, _ = _handoffs([named, sibling], workspace=named)
    items = json.dumps(repo["not_completed"])
    assert "feat/named" in items and "feat/sibling" not in items


# --- CP-1: end-session briefs; a CTO session gets a third, CTO protocol brief -----------

SESSION = "session_cp1TestSession"


def _briefs(clone: Path, *extra: str) -> tuple[subprocess.CompletedProcess[str], Path]:
    root = clone / "briefs"
    result = _run(
        clone,
        "handoff",
        "--pr",
        "7",
        "--objective",
        "ship it",
        "--status",
        "CI running",
        "--briefs-root",
        str(root),
        "--session-id",
        SESSION,
        *extra,
    )
    return result, root / SESSION


def _mark_cto(workspace: Path, *, mode: str = "cto", session: str = SESSION) -> None:
    """Write the EXISTING mode marker cto_mode.py writes: no new primitive."""
    schema = {"cto": "l9.cto-mode-session/v1", "lcto-pec": "l9.lcto-pec-mode-session/v1"}[mode]
    path = workspace / ".l9" / f"{mode}-mode" / "session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": schema, "session_id": session}), encoding="utf-8")


def test_non_cto_session_gets_exactly_two_briefs(clone: Path) -> None:
    as_governance(clone)
    result, folder = _briefs(clone)
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in folder.iterdir()) == [
        session_debt.REPOSITORY_BRIEF,
        session_debt.GOVERNANCE_BRIEF,
    ]
    assert "brief 1 of 2" in (folder / session_debt.REPOSITORY_BRIEF).read_text()


def test_lcto_session_gets_three_briefs_with_the_cto_protocol_brief(clone: Path) -> None:
    as_governance(clone)
    _mark_cto(clone)
    findings = clone / "cto-findings.json"
    findings.write_text(
        json.dumps(
            {
                "coordination_stalls": ["relay stalled an admission for 2.5 hours"],
                "ranked_changes": [
                    {
                        "change": "carry owner decisions as receipts",
                        "files": ["governance/cto-mode/MODE.yaml", "commands/lcto.md"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    result, folder = _briefs(clone, "--cto-brief-input", str(findings))
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in folder.iterdir()) == [
        session_debt.REPOSITORY_BRIEF,
        session_debt.GOVERNANCE_BRIEF,
        session_debt.CTO_PROTOCOL_BRIEF,
    ]
    brief = (folder / session_debt.CTO_PROTOCOL_BRIEF).read_text(encoding="utf-8")
    assert "ranks above briefs 1 and 2 in value" in brief
    assert "mode `/lcto`" in brief
    for _, heading in session_debt.CTO_BRIEF_SECTIONS:
        assert f"## {heading}" in brief
    assert (
        "1. carry owner decisions as receipts — `governance/cto-mode/MODE.yaml`, "
        "`commands/lcto.md`" in brief
    )
    # The standing lessons come from MODE.yaml protocol_lessons, ranked (L-1 proposal, L-2).
    assert "## Standing protocol lessons" in brief
    assert "1. L-1 [proposal] PROPOSAL: a governed operator-broadcast record" in brief
    assert "2. L-2 [lane-pr-g]" in brief
    # Sections the CTO recorded nothing for say UNKNOWN; nothing is invented.
    assert brief.count(session_debt.UNRECORDED) == 5
    # /lcto vs /lcto-pec: anything this session did not run is UNKNOWN.
    assert session_debt.NOT_RUN in brief
    # CP-2: operator-facing time is EST/EDT, never UTC.
    assert ("EST" in brief or "EDT" in brief) and "UTC" not in brief
    assert "brief 1 of 3" in (folder / session_debt.REPOSITORY_BRIEF).read_text()


def test_lcto_pec_session_gets_the_cto_protocol_brief(clone: Path) -> None:
    as_governance(clone)
    _mark_cto(clone, mode="lcto-pec")
    result, folder = _briefs(clone)
    assert result.returncode == 0, result.stderr
    assert "mode `/lcto-pec`" in (folder / session_debt.CTO_PROTOCOL_BRIEF).read_text()


def test_another_sessions_cto_request_is_not_this_sessions(clone: Path) -> None:
    as_governance(clone)
    _mark_cto(clone, session="session_someoneElse")
    result, folder = _briefs(clone)
    assert result.returncode == 0, result.stderr
    assert not (folder / session_debt.CTO_PROTOCOL_BRIEF).exists()


def test_malformed_cto_brief_input_is_refused(clone: Path) -> None:
    as_governance(clone)
    _mark_cto(clone)
    bad = clone / "bad.json"
    bad.write_text(
        json.dumps({"ranked_changes": [{"change": "x", "file": "a.py"}]}), encoding="utf-8"
    )
    result, folder = _briefs(clone, "--cto-brief-input", str(bad))
    assert result.returncode == 1 and "file" in result.stderr
    assert not folder.exists()


def test_a1_fixed_outline_in_order() -> None:
    assert [key for key, _ in session_debt.CTO_BRIEF_SECTIONS] == [
        "run_outcome",
        "coordination_stalls",
        "waste",
        "scaled",
        "protocol_gaps",
        "ranked_changes",
        "lcto_vs_lcto_pec",
    ]


def test_a1_registered_cto_role_without_a_mode_marker_gets_three_briefs(
    clone: Path, tmp_path: Path
) -> None:
    """A CTO a master launched registers role cto (session_role.py register-cto)."""
    as_governance(clone)
    roles = tmp_path / "roles"
    roles.mkdir()
    (roles / f"{SESSION}.json").write_text(
        json.dumps({"schema": "l9.session-role/v1", "session_id": SESSION, "role": "cto"}),
        encoding="utf-8",
    )
    root = clone / "briefs"
    result = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops" / "autonomy" / "session_debt.py"),
            "handoff",
            "--pr",
            "7",
            "--objective",
            "o",
            "--status",
            "s",
            "--briefs-root",
            str(root),
            "--session-id",
            SESSION,
        ],
        cwd=clone,
        capture_output=True,
        text=True,
        check=False,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(clone),
            "L9_SESSION_DEBT_ROOTS": str(clone),
            "L9_SESSION_ROLE_DIR": str(roles),
        },
    )
    assert result.returncode == 0, result.stderr
    assert (root / SESSION / session_debt.CTO_PROTOCOL_BRIEF).is_file()


# --- the optional consumer is not needed ------------------------------------------------


def test_the_gate_and_the_briefs_need_only_roots_own_files(
    clone: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A copy with root's own files only: no optional consumer, and no manifest that names one."""
    copy = tmp_path / "root-only"
    for rel in ("ops/autonomy", "ops/config", "ops/memory", "governance"):
        shutil.copytree(REPO / rel, copy / rel, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setitem(globals(), "REPO", copy)  # `_run` now runs the copy's session_debt.py
    test_lcto_pec_session_gets_the_cto_protocol_brief(clone)
    test_check_exits_two_on_open_debt(clone)
