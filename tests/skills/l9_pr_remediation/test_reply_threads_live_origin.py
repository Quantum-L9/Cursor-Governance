"""reply_threads judges a citation against what origin serves now (#1473, audit of #1619).

The audit found a local --evidence-ref (HEAD, a branch) published a commit only the
session's clone held. Reachability is now decided by `git ls-remote origin`: a ref
name in this clone vouches for nothing unless origin serves a tip that is or contains
the commit. Real repository, real bare origin; only the gh transport is faked.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "skills" / "l9-pr-remediation" / "scripts"))

import reply_threads  # noqa: E402

ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=ENV
    ).stdout.strip()


@pytest.fixture()
def checkout(tmp_path: Path) -> dict[str, Any]:
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    for name in ("published", "local"):
        (work / name).write_text(name, encoding="utf-8")
        git(work, "add", name)
        git(work, "commit", "-q", "-m", name)
        if name == "published":
            git(work, "push", "-q", "origin", "main")
            git(work, "fetch", "-q", "origin")
    return {
        "path": work,
        "published": git(work, "rev-parse", "origin/main"),
        "local": git(work, "rev-parse", "HEAD"),
    }


@pytest.fixture()
def posted(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    seen: list[list[str]] = []

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        seen.append(argv)
        joined = " ".join(argv)
        if "/pulls/" in joined and "/comments" not in joined and "/resolve" not in joined:
            return json.dumps({"number": 7, "head": {"sha": "a" * 40}})
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return json.dumps([{"id": 1, "node_id": "PRRT_abc", "resolved": True}])
        if "/resolve" in joined:
            return json.dumps({"comment_ids": [1], "resolved": True})
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    monkeypatch.setenv("GH_GRAPHQL_UNSUPPORTED", "1")
    return seen


def run(tmp_path: Path, repo: Path, body: str, *extra: str) -> int:
    ledger = tmp_path / "threads.json"
    ledger.write_text(
        json.dumps(
            {
                "prs": [
                    {
                        "number": 7,
                        "threads": [
                            {
                                "comment_id": 1,
                                "inspected": True,
                                "disposition": "fixed",
                                "body": body,
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return reply_threads.main(
        ["--repo", "o/r", "--input", str(ledger), "--repo-path", str(repo), *extra]
    )


def test_an_evidence_ref_origin_serves_admits_its_citation(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    repo = checkout["path"]
    git(repo, "push", "-q", "origin", f"{checkout['local']}:refs/pull/9/head")
    git(repo, "fetch", "-q", "origin", "+refs/pull/9/head:refs/l9/evidence/pr9")
    body = f"**Fixed** in `{checkout['local'][:7]}`"
    assert run(tmp_path, repo, body, "--evidence-ref", "refs/l9/evidence/pr9") == 0
    assert posted


def test_a_locally_made_evidence_ref_vouches_for_nothing(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    repo = checkout["path"]
    git(repo, "update-ref", "refs/l9/evidence/forged", checkout["local"])
    with pytest.raises(SystemExit) as exc:
        run(tmp_path, repo, "**Acknowledged**", "--evidence-ref", "refs/l9/evidence/forged")
    assert exc.value.code == 1
    assert posted == []


def test_a_pushed_but_unfetched_commit_counts_as_published(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    repo = checkout["path"]
    git(repo, "push", "-q", "origin", f"{checkout['local']}:refs/heads/fix")
    assert run(tmp_path, repo, f"**Fixed** in `{checkout['local'][:7]}`") == 0
    assert posted


def test_a_hand_made_remote_tracking_ref_publishes_nothing(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    repo = checkout["path"]
    git(repo, "update-ref", "refs/remotes/origin/forged", checkout["local"])
    with pytest.raises(SystemExit) as exc:
        run(tmp_path, repo, f"**Fixed** in `{checkout['local'][:7]}`")
    assert exc.value.code == 1
    assert posted == []


def test_an_unreachable_origin_fails_closed(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]], capsys: Any
) -> None:
    repo = checkout["path"]
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    with pytest.raises(SystemExit) as exc:
        run(tmp_path, repo, f"**Fixed** in `{checkout['published'][:7]}`")
    assert exc.value.code == 1
    assert posted == []
    assert "cannot verify" in capsys.readouterr().err
