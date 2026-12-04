"""Auditor tests for lane L5-P2D (campaign pec-hardening-2026-12, PR #1453).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L5-P2D.md. A cited token is a
commit *object name*; the validator must judge the object the text names, and
report the line the reader sees. Each protection is tested in both directions.

Auditor-authored: the builder fixes the code until these pass and never edits
this file.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "ops" / "scripts" / "validate_cited_commits.py"


def _load():
    spec = importlib.util.spec_from_file_location("validate_cited_commits_audit", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


validator = _load()

ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=True,
        env={**os.environ, **ENV},
    )
    return out.stdout.decode().strip()


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n", encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    commit(work, "published.txt")
    git(work, "push", "-q", "origin", "main")
    git(work, "fetch", "-q", "origin")
    git(work, "switch", "-q", "-c", "local")
    commit(work, "unpublished.txt")
    git(work, "switch", "-q", "main")
    return work


def published(repo: Path) -> str:
    return git(repo, "rev-parse", "origin/main")


def unpublished(repo: Path) -> str:
    return git(repo, "rev-parse", "local")


def run(repo: Path, path: Path) -> tuple[int, dict]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = validator.main([str(path), "--repo", str(repo), "--json"])
    return code, json.loads(buf.getvalue())


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "evidence.md"
    path.write_text(text, encoding="utf-8")
    return path


# -- A1: a ref name must not stand in for the cited object ------------------


@pytest.mark.parametrize("kind", ["branch", "tag"])
def test_ref_named_like_short_sha_does_not_mask_unreachable_commit(
    repo: Path, tmp_path: Path, kind: str
) -> None:
    """The text cites an unpublished commit by short sha. A ref of that same
    name pointing at a published commit must not turn the citation green."""
    sha = unpublished(repo)
    short = sha[:10]
    if kind == "branch":
        git(repo, "branch", short, published(repo))
    else:
        git(repo, "tag", short, published(repo))
    code, out = run(repo, write(tmp_path, f"Fixed at {short}.\n"))
    assert code == 1, out
    assert [f["sha"] for f in out["findings"]] == [sha]
    assert out["findings"][0]["status"] == "unreachable"


def test_ref_named_like_short_sha_of_published_commit_still_passes(
    repo: Path, tmp_path: Path
) -> None:
    """Other direction: the cited published commit passes even when a ref of
    the same name points at an unpublished one."""
    sha = published(repo)
    short = sha[:10]
    git(repo, "branch", short, unpublished(repo))
    code, out = run(repo, write(tmp_path, f"Fixed at {short}.\n"))
    assert code == 0, out
    assert out["findings"] == []


def test_hex_named_ref_that_is_no_object_prefix_is_skipped(repo: Path, tmp_path: Path) -> None:
    """Spec: a token that is not a commit object is skipped. A branch name is
    not an object name, so a hex-looking branch must not make a token a
    cited commit."""
    token = "cafe123"
    for sha in (published(repo), unpublished(repo)):
        assert not sha.startswith(token)
    git(repo, "branch", token, unpublished(repo))
    code, out = run(repo, write(tmp_path, f"See {token}.\n"))
    assert code == 0, out
    assert out["findings"] == []
    assert out["stats"]["commits"] == 0


# -- A2: the reported line is the line a reader counts ----------------------


@pytest.mark.parametrize("separator", ["\f", "\v", "\x1c", "\u2028", "\x85"])
def test_reported_line_counts_newlines_only(repo: Path, tmp_path: Path, separator: str) -> None:
    """splitlines() also breaks on form feed, vertical tab, FS, NEL and
    U+2028; an editor, grep -n and GitHub count only newlines."""
    sha = unpublished(repo)
    code, out = run(repo, write(tmp_path, f"intro{separator}more\ncited {sha}\n"))
    assert code == 1, out
    assert [f["line"] for f in out["findings"]] == [2]


# -- regression guards: the refusal still holds in both directions ----------


def test_commit_only_on_a_non_origin_remote_is_refused(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    git(repo, "update-ref", "refs/remotes/upstream/x", sha)
    git(repo, "update-ref", "refs/remotes/origin-fork/x", sha)
    code, out = run(repo, write(tmp_path, f"see {sha}\n"))
    assert code == 1, out


def test_uppercase_and_url_citations_are_checked(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    text = f"see {sha.upper()}\nhttps://github.com/o/r/commit/{sha})\n"
    code, out = run(repo, write(tmp_path, text))
    assert code == 1, out
    assert [f["line"] for f in out["findings"]] == [1, 2]


def test_published_citation_in_url_passes(repo: Path, tmp_path: Path) -> None:
    sha = published(repo)
    code, out = run(repo, write(tmp_path, f"https://github.com/o/r/commit/{sha}\n"))
    assert code == 0, out
