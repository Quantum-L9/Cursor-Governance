"""publish_cycle.py: the one remediation commit of a cycle, made by code, never pushed."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import protocol  # noqa: E402
import publish_cycle  # noqa: E402

SLUG = "o/n"
PR = 7


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "feat")
    _git(tmp_path, "config", "user.email", "t@t")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "src").mkdir()
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / "src" / name).write_text(f"# {name}\n", encoding="utf-8")
    _git(tmp_path, "add", "src")
    _git(tmp_path, "commit", "-q", "-m", "feat: original work")
    return tmp_path


def _plan(files: list[str]) -> dict[str, Any]:
    return {
        "board": "fix",
        "board_reason": "findings to fix",
        "findings": [
            {
                "id": "f1",
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "fix",
                "evidence": "ruff E501",
                "root_cause": "a long line",
                "confidence": "high",
                "summary": "wrap the long line",
            },
            {
                "id": "f2",
                "source": "review",
                "ownership": "CODEBASE",
                "disposition": "defer",
                "evidence": "design question",
                "root_cause": "needs the owner",
                "defer_reason": "owner decision",
            },
        ],
        "clusters": [{"id": "c1", "finding_ids": ["f1"], "files": files, "action": "edit"}],
        "verify": {"makefile_targets": ["pr"]},
        "commit_policy": {"commits": 1, "publish": "make pr", "no_verify": False},
    }


@pytest.fixture
def wired(monkeypatch: pytest.MonkeyPatch, repo: Path) -> dict[str, Any]:
    """Live reads stubbed: the PR is open at the local HEAD with no remediation yet."""
    state: dict[str, Any] = {
        "head": _git(repo, "rev-parse", "HEAD"),
        "commits": [],
        "decision": {"allowed": True, "kind": "in_footprint", "expanded": []},
        "judged": [],
    }
    monkeypatch.setattr(
        publish_cycle.pr_live,
        "check",
        lambda r, n, head="": {"status": "open", "head": state["head"]},
    )
    monkeypatch.setattr(publish_cycle, "pr_commits", lambda r, n: state["commits"])

    def decide(root: Path, branch: str, source: str) -> dict[str, Any]:
        state["judged"].append((branch, source))
        return state["decision"]

    monkeypatch.setattr(publish_cycle, "footprint_decision", decide)
    return state


def _edit(repo: Path, name: str) -> None:
    path = repo / "src" / name
    path.write_text(path.read_text(encoding="utf-8") + "fixed = True\n", encoding="utf-8")


def _count(repo: Path) -> int:
    return int(_git(repo, "rev-list", "--count", "HEAD"))


def test_makes_exactly_one_commit_with_the_generated_message_and_trailer(
    repo: Path, wired: dict[str, Any]
) -> None:
    _edit(repo, "a.py")
    receipt = publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert _count(repo) == 2
    message = _git(repo, "log", "-1", "--format=%B")
    assert message.startswith("fix(pr-remediation): resolve 1 findings")
    assert "- f1: wrap the long line" in message
    assert "- f2: owner decision" in message
    assert protocol.cycle_trailer(SLUG, PR, 1) in message.splitlines()
    assert _git(repo, "show", "--name-only", "--format=", "HEAD").splitlines() == ["src/a.py"]
    assert receipt["commit_sha"] == _git(repo, "rev-parse", "HEAD")
    assert receipt["publish"] == "make pr"
    assert receipt["branch"] == "feat"
    on_disk = json.loads((repo / ".l9" / "pr" / f"cycle-{PR}.json").read_text())
    assert on_disk["schema"] == protocol.CYCLE_RECEIPT_SCHEMA
    assert protocol.validate_cycle_receipt(on_disk) == []
    # The footprint decision judged the exact tree that was committed, before the commit.
    assert len(wired["judged"]) == 1
    judged_tree = _git(repo, "rev-parse", f"{wired['judged'][0][1]}^{{tree}}")
    assert judged_tree == _git(repo, "rev-parse", "HEAD^{tree}")


def test_refuses_an_unpublished_local_commit(repo: Path, wired: dict[str, Any]) -> None:
    _edit(repo, "a.py")
    publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    _edit(repo, "a.py")
    with pytest.raises(publish_cycle.Refused, match="unpublished commit"):
        publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert _count(repo) == 2


def test_refuses_a_cycle_trailer_already_on_the_pr(repo: Path, wired: dict[str, Any]) -> None:
    trailer = protocol.cycle_trailer(SLUG, PR, 1)
    wired["commits"] = [{"sha": "a" * 40, "commit": {"message": f"fix: x\n\n{trailer}\n"}}]
    _edit(repo, "a.py")
    with pytest.raises(publish_cycle.Refused, match="already on the PR"):
        publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo, cycle=1)
    assert _count(repo) == 1
    receipt = publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert receipt["cycle"] == 2


def test_refuses_a_planned_fix_with_no_change(repo: Path, wired: dict[str, Any]) -> None:
    _edit(repo, "a.py")
    with pytest.raises(publish_cycle.Refused, match="no change"):
        publish_cycle.run(SLUG, PR, _plan(["src/a.py", "src/b.py"]), repo)
    assert _count(repo) == 1


def test_refuses_foreign_dirty_paths_and_never_scoops_them(
    repo: Path, wired: dict[str, Any]
) -> None:
    _edit(repo, "a.py")
    _edit(repo, "c.py")
    with pytest.raises(publish_cycle.Refused, match=r"outside the plan's fix paths.*src/c.py"):
        publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert _count(repo) == 1
    assert _git(repo, "diff", "--cached", "--name-only") == ""


def test_routes_out_of_footprint_paths_to_a_child_branch(repo: Path, wired: dict[str, Any]) -> None:
    wired["decision"] = {"allowed": False, "kind": "scope_expansion", "expanded": ["src/a.py"]}
    _edit(repo, "a.py")
    receipt = publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert receipt["branch"] == "feat--fix"
    assert receipt["publish"] == protocol.PUBLISH_SCOPE_EXPANSION
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "feat--fix"
    assert _git(repo, "rev-parse", "feat") == receipt["head_before"]


def test_refuses_an_undeterminable_footprint_and_changes_nothing(
    repo: Path, wired: dict[str, Any]
) -> None:
    wired["decision"] = {"allowed": False, "kind": "undeterminable", "reason": "no PR files"}
    _edit(repo, "a.py")
    with pytest.raises(publish_cycle.Refused, match="undeterminable"):
        publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert _count(repo) == 1
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "feat"
    assert _git(repo, "diff", "--cached", "--name-only") == ""


def test_refuses_a_pr_that_is_not_open(
    repo: Path, wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        publish_cycle.pr_live, "check", lambda r, n, head="": {"status": "merged", "reason": ""}
    )
    _edit(repo, "a.py")
    with pytest.raises(publish_cycle.Refused, match="merged"):
        publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    assert _count(repo) == 1


def test_amend_folds_a_gate_repair_into_the_unpublished_commit(
    repo: Path, wired: dict[str, Any]
) -> None:
    _edit(repo, "a.py")
    first = publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    _edit(repo, "a.py")
    amended = publish_cycle.amend(SLUG, PR, repo)
    assert _count(repo) == 2
    assert amended["commit_sha"] == _git(repo, "rev-parse", "HEAD") != first["commit_sha"]
    assert protocol.cycle_trailer(SLUG, PR, 1) in _git(repo, "log", "-1", "--format=%B")
    on_disk = json.loads((repo / ".l9" / "pr" / f"cycle-{PR}.json").read_text())
    assert on_disk["commit_sha"] == amended["commit_sha"]


def test_amend_refuses_once_the_commit_was_published(repo: Path, wired: dict[str, Any]) -> None:
    _edit(repo, "a.py")
    receipt = publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    wired["head"] = receipt["commit_sha"]  # the push landed
    _edit(repo, "a.py")
    with pytest.raises(publish_cycle.Refused, match="never amended"):
        publish_cycle.amend(SLUG, PR, repo)
    assert _git(repo, "rev-parse", "HEAD") == receipt["commit_sha"]


def test_amend_refuses_changes_outside_the_cycle_paths(repo: Path, wired: dict[str, Any]) -> None:
    _edit(repo, "a.py")
    publish_cycle.run(SLUG, PR, _plan(["src/a.py"]), repo)
    _edit(repo, "c.py")
    with pytest.raises(publish_cycle.Refused, match="outside the cycle's paths"):
        publish_cycle.amend(SLUG, PR, repo)
