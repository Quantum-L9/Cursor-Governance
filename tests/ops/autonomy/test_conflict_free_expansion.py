"""Conflict-free in-place remediation (CANONICAL_LAW §6.2.24, ADR-0060).

ADR-0052 refused every out-of-footprint file on an open PR's branch and routed it to a
stacked child PR, to avoid conflicts with newer open PRs. On 2026-12-18 that opened
l9-ci-core#694 for a fixture fix no other open PR touched. The gate now admits an
out-of-footprint file in place when every other open PR touching it merges cleanly with
the pushed revision (``git merge-tree``), and still refuses a real conflict or an
unreadable probe. GitHub reads are stubbed; the merge probe runs on real repositories.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = ROOT / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.insert(0, str(AUTONOMY))

import first_publication_gate as fpg  # noqa: E402

BRANCH = "agent/x/lane"
#: Ten lines apart, so an edit of the first and an edit of the last are disjoint hunks
#: (git treats adjacent-line edits as one conflict).
BASE = "A = 1\n" + "".join(f"pad{i} = 0\n" for i in range(10)) + "B = 1\n"


def _shared(a: int = 1, b: int = 1) -> str:
    return BASE.replace("A = 1", f"A = {a}").replace("B = 1", f"B = {b}")


OTHER = "agent/y/other"
PR_FILES = {"src/pr_file.py"}


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _write(work: Path, rel: str, text: str, message: str) -> str:
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(work, "add", rel)
    _git(work, "commit", "-q", "-m", message)
    return _git(work, "rev-parse", "HEAD")


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """An open PR on ``BRANCH`` touching ``src/pr_file.py``, on a main that has
    ``tests/shared.py``."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    _write(work, "tests/shared.py", BASE, "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    _write(work, "src/pr_file.py", "X = 1\n", "the PR")
    _git(work, "push", "-q", "origin", BRANCH)
    return work


def _other_pr(work: Path, text: str) -> str:
    """Another open PR, cut from main, that edits ``tests/shared.py``."""
    _git(work, "checkout", "-q", "-b", OTHER, "origin/main")
    sha = _write(work, "tests/shared.py", text, "other PR")
    _git(work, "checkout", "-q", BRANCH)
    return sha


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    state: dict[str, Any] = {"others": [], "files": {}}
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": PR_FILES)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)
    monkeypatch.setattr(fpg, "_registered_auditor", lambda: False)
    import open_pr_probe

    monkeypatch.setattr(open_pr_probe, "repo_slug", lambda root, remote="origin": "o/r")
    monkeypatch.setattr(fpg, "_other_open_prs", lambda root, slug, branch: state["others"])
    monkeypatch.setattr(
        fpg, "_rest_pr_files", lambda root, slug, number: state["files"].get(number)
    )
    # Every head lives in this clone already; a real run fetches refs/pull/N/head.
    monkeypatch.setattr(fpg, "_fetch_pr_head", lambda root, remote, number, sha: True)
    return state


def test_a_file_no_other_pr_touches_lands_in_place(clone: Path, github: dict[str, Any]) -> None:
    _write(clone, "tests/shared.py", _shared(a=2), "fix a fixture outside the PR")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision == {
        "allowed": True,
        "kind": "conflict_free_expansion",
        "expanded": ["tests/shared.py"],
    }


def test_a_file_another_pr_edits_without_conflict_lands_in_place(
    clone: Path, github: dict[str, Any]
) -> None:
    sha = _other_pr(clone, _shared(b=2))  # other PR edits line B
    github["others"] = [{"number": 9, "head": OTHER, "head_sha": sha}]
    github["files"] = {9: {"tests/shared.py"}}
    _write(clone, "tests/shared.py", _shared(a=2), "fix line A")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is True and decision["kind"] == "conflict_free_expansion"


def test_a_real_conflict_with_another_pr_still_routes_to_a_stacked_pr(
    clone: Path, github: dict[str, Any]
) -> None:
    sha = _other_pr(clone, _shared(a=3))  # other PR edits the same line
    github["others"] = [{"number": 9, "head": OTHER, "head_sha": sha}]
    github["files"] = {9: {"tests/shared.py"}}
    _write(clone, "tests/shared.py", _shared(a=2), "fix line A")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False and decision["kind"] == "scope_expansion"
    assert decision["expanded"] == ["tests/shared.py"]
    assert "#9 conflicts on ['tests/shared.py']" in decision["reason"]
    assert "PR_STACK=auto PR_REMEDIATE=0 make pr" in decision["reason"]


def test_only_the_conflicting_file_is_refused(clone: Path, github: dict[str, Any]) -> None:
    sha = _other_pr(clone, _shared(a=3))
    github["others"] = [{"number": 9, "head": OTHER, "head_sha": sha}]
    github["files"] = {9: {"tests/shared.py"}}
    _write(clone, "tests/shared.py", _shared(a=2), "fix line A")
    _write(clone, "docs/free.md", "free\n", "a file nobody else touches")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False
    assert decision["expanded"] == ["tests/shared.py"]


def test_an_unreadable_open_pr_list_admits_nothing(
    clone: Path, github: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fpg, "_other_open_prs", lambda root, slug, branch: None)
    _write(clone, "tests/shared.py", _shared(a=2), "fix")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False
    assert "could not be read" in decision["reason"]


def test_unreadable_files_of_an_overlapping_pr_admit_nothing(
    clone: Path, github: dict[str, Any]
) -> None:
    github["others"] = [{"number": 9, "head": OTHER, "head_sha": "f" * 40}]
    github["files"] = {}  # #9's files cannot be read
    _write(clone, "tests/shared.py", _shared(a=2), "fix")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False and "#9" in decision["reason"]


def test_a_probe_that_cannot_run_admits_nothing(clone: Path, github: dict[str, Any]) -> None:
    github["others"] = [{"number": 9, "head": OTHER, "head_sha": "f" * 40}]  # no such commit
    github["files"] = {9: {"tests/shared.py"}}
    _write(clone, "tests/shared.py", _shared(a=2), "fix")
    decision = fpg.open_pr_update_decision(clone, BRANCH)
    assert decision["allowed"] is False
    assert "merge probe against #9 could not run" in decision["reason"]


def test_an_in_footprint_update_is_unchanged(clone: Path, github: dict[str, Any]) -> None:
    _write(clone, "src/pr_file.py", "X = 2\n", "in the PR")
    assert fpg.open_pr_update_decision(clone, BRANCH) == {
        "allowed": True,
        "kind": "in_footprint",
        "expanded": [],
    }


def test_the_overlap_probe_reads_an_unresolvable_ref_as_not_run(clone: Path) -> None:
    """merge-tree exits 1 for an unknown ref as for a conflict; that is not a clean merge."""
    scripts = ROOT / "ops" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import pr_overlap_check

    assert pr_overlap_check.probe_ref_conflicts(clone, "f" * 40) is None
    assert fpg._merge_tree_conflicts(clone, "HEAD", "f" * 40) is None
