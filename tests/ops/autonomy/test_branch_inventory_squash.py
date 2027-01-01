"""ARCHIVE-SQUASH: a squash-merged branch is not unpushed work.

Spec: docs/campaigns/12-31-26/autonomy/lanes/ARCHIVE-SQUASH.md. No test reaches GitHub: the
origin URL is GitHub-shaped and git rewrites it to a local bare repository, and ``gh`` is a
script of this file on ``PATH`` that gives the answer the test wrote and records each call.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "_branch_inventory_fixtures_squash", Path(__file__).with_name("test_branch_inventory.py")
)
assert _SPEC and _SPEC.loader
_base = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _base
_SPEC.loader.exec_module(_base)

import branch_inventory  # noqa: E402 - the fixtures put ops/autonomy on sys.path

git, commit, _branch = _base.git, _base.commit, _base._branch
SLUG, LANE = "o/r", "agent/a/L1"


class FakeGh:
    """``gh`` on PATH: answers with ``out``/``err``/``code`` and records its arguments."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.answer([])
        script = folder / "gh"
        script.write_text(
            f'#!/bin/sh\necho "$*" >> "{folder}/calls"\ncat "{folder}/out"\n'
            f'cat "{folder}/err" >&2\nexit "$(cat "{folder}/code")"\n',
            encoding="utf-8",
        )
        script.chmod(0o755)

    def answer(self, body: Any, *, err: str = "", code: int = 0) -> None:
        text = body if isinstance(body, str) else json.dumps(body)
        for name, value in (("out", text), ("err", err), ("code", str(code))):
            (self.folder / name).write_text(value, encoding="utf-8")

    @property
    def calls(self) -> list[str]:
        path = self.folder / "calls"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


@pytest.fixture
def gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    folder = tmp_path / "bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return FakeGh(folder)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    """A lane branch, squash-merged on origin, its remote branch deleted; built once."""
    home = tmp_path_factory.mktemp("built")
    clone = home / "clone"
    git(home, "init", "-q", "--bare", "origin.git")
    git(home, "clone", "-q", "origin.git", "clone")
    commit(clone, "README.md")
    git(clone, "push", "-q", "origin", "HEAD:main")
    git(clone, "switch", "-q", "-c", LANE)
    commit(clone, "one.txt")
    sha = commit(clone, "two.txt")
    git(clone, "push", "-q", "-u", "origin", LANE)
    git(clone, "switch", "-q", "main")
    git(clone, "merge", "-q", "--squash", LANE)
    git(clone, "commit", "-q", "-m", "lane (#7)")
    git(clone, "push", "-q", "origin", "main", f":{LANE}")
    return home, sha


@pytest.fixture
def repo(tmp_path: Path, built: tuple[Path, str]) -> Path:
    """A copy of that clone whose origin is on GitHub by name and local in fact."""
    shutil.copytree(built[0], tmp_path / "home")
    clone = tmp_path / "home" / "clone"
    _origin(clone, f"https://github.com/{SLUG}.git")
    return clone


@pytest.fixture
def tip(built: tuple[Path, str]) -> str:
    return built[1]


def _origin(clone: Path, url: str) -> None:
    git(clone, "config", f"url.{clone.parent / 'origin.git'}.insteadOf", url)
    git(clone, "config", "remote.origin.url", url)


def _pull(sha: str, *, merged: bool = True, repo: str = SLUG) -> dict[str, Any]:
    return {
        "number": 7,
        "state": "closed",
        "merged_at": "2026-12-31T19:23:36Z" if merged else None,
        "head": {"sha": sha, "ref": LANE},
        "base": {"ref": "main", "repo": {"full_name": repo}},
    }


def _lane(repo: Path) -> dict[str, Any]:
    return _branch(branch_inventory.inventory(repo), LANE)


def _unpushed(repo: Path) -> str:
    """The lane branch reads UNPUSHED and blocks; what the report says about GitHub."""
    report = branch_inventory.inventory(repo)
    lane = _branch(report, LANE)
    assert lane["status"] == "UNPUSHED" and lane["unpushed_commits"]
    assert "merged_pull_request" not in lane
    assert f"branch {LANE}: UNPUSHED" in report["blocking"] and report["clean"] is False
    return str(lane["merged_pull_request_check"])


# ---------------------------------------------------------------- the proof


def test_a_squash_merged_branch_is_clean_and_names_its_pull_request(
    repo: Path, tip: str, gh: FakeGh
) -> None:
    gh.answer([_pull(tip)])
    report = branch_inventory.inventory(repo)
    lane = _branch(report, LANE)
    assert lane["status"] == "CLEAN" and lane["unpushed_commits"] == []
    assert lane["merged_pull_request"] == f"{SLUG}#7"
    assert report["clean"] is True and report["blocking"] == []
    assert gh.calls == [f"api --method GET repos/{SLUG}/commits/{tip}/pulls?per_page=100"]


def test_a_detached_worktree_at_the_merged_head_is_clean(repo: Path, tip: str, gh: FakeGh) -> None:
    other = repo.parent / "wt"
    git(repo, "worktree", "add", "-q", "--detach", str(other), tip)
    gh.answer([_pull(tip)])
    report = branch_inventory.inventory(repo)
    (tree,) = [t for t in report["worktrees"] if t["path"] == str(other.resolve())]
    assert tree["status"] == "CLEAN" and tree["merged_pull_request"] == f"{SLUG}#7"
    assert len(gh.calls) == 1, "one commit is asked about once"
    (other / "one.txt").write_text("changed\n", encoding="utf-8")
    report = branch_inventory.inventory(repo)
    (tree,) = [t for t in report["worktrees"] if t["path"] == str(other.resolve())]
    assert tree["status"] == "DIRTY" and "merged_pull_request" not in tree


# ---------------------------------------------------------------- no proof, no archive


def test_one_more_local_commit_is_unpushed(repo: Path, tip: str, gh: FakeGh) -> None:
    git(repo, "switch", "-q", LANE)
    commit(repo, "three.txt")
    git(repo, "switch", "-q", "main")
    gh.answer([_pull(tip)])  # same branch name, same pull request, another head
    assert "has this commit as its head" in _unpushed(repo)


def test_an_earlier_commit_of_the_pull_request_is_unpushed(
    repo: Path, tip: str, gh: FakeGh
) -> None:
    git(repo, "branch", "-f", LANE, f"{tip}~1")
    gh.answer([_pull(tip)])
    _unpushed(repo)


def test_a_closed_unmerged_pull_request_is_no_proof(repo: Path, tip: str, gh: FakeGh) -> None:
    gh.answer([_pull(tip, merged=False)])
    _unpushed(repo)


def test_a_merge_in_another_repository_is_no_proof(repo: Path, tip: str, gh: FakeGh) -> None:
    gh.answer([_pull(tip, repo="fork/r")])
    _unpushed(repo)


@pytest.mark.parametrize(
    ("body", "err", "code", "said"),
    [
        ("", "error connecting to api.github.com", 1, "gh failed with exit 1"),
        ("{}", "gh: Bad credentials (HTTP 401)", 1, "HTTP 401"),
        ("{}", "gh: No commit found for SHA: x (HTTP 422)", 1, "does not know this commit"),
        ("<html>", "", 0, "could not be read"),
        ('{"message": "no list"}', "", 0, "could not be read"),
        ('[{"number": 7, "merged_at": "x", "head": null}]', "", 0, "no merged pull request"),
    ],
)
def test_github_that_gives_no_answer_leaves_the_branch_unpushed(
    repo: Path, tip: str, gh: FakeGh, body: str, err: str, code: int, said: str
) -> None:
    gh.answer(body, err=err, code=code)
    assert said in _unpushed(repo)


def test_a_failed_call_is_no_proof_whatever_it_printed(repo: Path, tip: str, gh: FakeGh) -> None:
    gh.answer([_pull(tip)], err="gh: Server Error (HTTP 502)", code=1)
    assert "HTTP 502" in _unpushed(repo)


def test_github_out_of_reach_is_asked_once(
    repo: Path, tip: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(repo, "branch", "second", f"{tip}~1")
    asked: list[Any] = []
    real = subprocess.run

    def run(argv: list[str], **kwargs: Any) -> Any:
        if argv[0] != "gh":
            return real(argv, **kwargs)
        asked.append(argv)
        raise subprocess.TimeoutExpired(argv, 30)

    monkeypatch.setattr(branch_inventory.subprocess, "run", run)
    assert "TimeoutExpired" in _unpushed(repo)
    assert len(asked) == 1


# ---------------------------------------------------------------- who is asked, about what


def test_only_a_branch_that_would_be_unpushed_is_asked_about(
    repo: Path, tip: str, gh: FakeGh
) -> None:
    git(repo, "push", "-q", "origin", LANE)
    assert _lane(repo)["status"] == "CLEAN" and gh.calls == []


@pytest.mark.parametrize(
    "url",
    [
        "https://gitlab.com/o/r.git",
        "https://example.com/github.com/o/r",
        "https://notgithub.com/o/r",
    ],
)
def test_an_origin_that_is_not_on_github_keeps_its_answer(
    repo: Path, tip: str, gh: FakeGh, url: str
) -> None:
    _origin(repo, url)
    gh.answer([_pull(tip)])
    lane = _lane(repo)
    assert lane["status"] == "UNPUSHED" and gh.calls == []
    assert not [key for key in lane if key.startswith("merged_pull_request")]


@pytest.mark.parametrize(
    "url", ["git@github.com:O/r.git", "ssh://git@github.com/o/r", "https://x@github.com/o/r/"]
)
def test_every_github_spelling_of_origin_is_known(repo: Path, url: str) -> None:
    git(repo, "remote", "set-url", "origin", url)
    assert str(branch_inventory.MergedPulls(repo).repo).lower() == SLUG


def test_other_local_work_keeps_its_rules(repo: Path, tip: str, gh: FakeGh) -> None:
    """The same proven commit under a tag or another ref is still UNPUSHED, as is a stash."""
    gh.answer([_pull(tip)])
    git(repo, "tag", "kept", tip)
    git(repo, "update-ref", "refs/l9/preserved/session/s", tip)
    (repo / "README.md").write_text("edit\n", encoding="utf-8")
    git(repo, "stash", "-q")
    assert branch_inventory.inventory(repo)["blocking"] == [
        "ref refs/l9/preserved/session/s: UNPUSHED",
        "stash stash@{0}: UNPUSHED",
        "tag kept: UNPUSHED",
    ]
