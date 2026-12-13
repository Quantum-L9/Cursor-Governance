"""reply_threads refuses to post a commit citation origin does not carry (#1473).

A review reply said "Fixed in <sha>" for a commit that existed only in the
remediating session's clone, so no reviewer could check it. Before any GitHub
write, every reply body and batch summary is judged by validate_cited_commits
against a real repository with a real bare origin; a citation that cannot be
judged is refused too (fail closed). `_run_gh` is the only thing faked: it
records what would have been posted.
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
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import reply_threads  # noqa: E402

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
        ["git", "-C", str(repo), *args], capture_output=True, check=True, env={**os.environ, **ENV}
    )
    return out.stdout.decode().strip()


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n", encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def checkout(tmp_path: Path) -> dict[str, Any]:
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    published = commit(work, "published.txt")
    git(work, "push", "-q", "origin", "main")
    git(work, "fetch", "-q", "origin")
    local = commit(work, "local-only.txt")
    return {"path": work, "published": published, "local": local}


@pytest.fixture()
def posted(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    seen: list[list[str]] = []

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        seen.append(argv)
        joined = " ".join(argv)
        if "/pulls/" in joined and "/comments" not in joined and "/resolve" not in joined:
            return json.dumps({"number": 7, "head": {"sha": "a" * 40}})
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return json.dumps([{"id": 4053495282, "node_id": "PRRT_abc", "resolved": True}])
        if "/resolve" in joined:
            return json.dumps({"comment_ids": [1], "resolved": True})
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    monkeypatch.setenv("GH_GRAPHQL_UNSUPPORTED", "1")
    return seen


def ledger(tmp_path: Path, body: str, *, commit_field: str = "none") -> Path:
    path = tmp_path / "threads.json"
    path.write_text(
        json.dumps(
            {
                "cycle": 1,
                "commit": commit_field,
                "local_verify": "pass",
                "prs": [
                    {
                        "number": 7,
                        "threads": [
                            {
                                "comment_id": 4053495282,
                                "inspected": True,
                                "disposition": "fixed",
                                "body": body,
                                "path": "a.py",
                            }
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def run(path: Path, repo_path: Path, *extra: str) -> int:
    return reply_threads.main(
        ["--repo", "o/r", "--input", str(path), "--repo-path", str(repo_path), *extra]
    )


def test_a_reply_citing_a_commit_not_on_origin_is_refused_before_any_post(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]], capsys: Any
) -> None:
    body = f"**Fixed** in `{checkout['local'][:7]}`"
    with pytest.raises(SystemExit) as exc:
        run(ledger(tmp_path, body), checkout["path"])
    assert exc.value.code == 1
    assert posted == [], "nothing may be posted when a citation is unpublished"
    assert "origin does not carry" in capsys.readouterr().err


def test_reply_refuses_when_live_head_moved(
    tmp_path: Path,
    checkout: dict[str, Any],
    posted: list[list[str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        posted.append(argv)
        joined = " ".join(argv)
        if "/pulls/" in joined and "/comments" not in joined:
            return json.dumps({"number": 7, "head": {"sha": "b" * 40}})
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return json.dumps([{"id": 4053495282, "node_id": "PRRT_abc", "resolved": True}])
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    path = ledger(tmp_path, "**Acknowledged**")
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["prs"][0]["head_sha"] = "a" * 40
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(SystemExit):
        run(path, checkout["path"])
    assert not any("/replies" in " ".join(item) for item in posted)


def test_paginated_comment_pages_are_decoded_before_indexing() -> None:
    pages = reply_threads._decode_paginated(
        '[{"id": 1, "node_id": "PRRC_a"}]\n[{"id": 2, "node_id": "PRRC_b"}]',
        "live threads",
    )
    assert [row["id"] for row in pages] == [1, 2]


def test_reply_refuses_when_live_thread_identity_is_absent(
    tmp_path: Path,
    checkout: dict[str, Any],
    posted: list[list[str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        posted.append(argv)
        joined = " ".join(argv)
        if "/pulls/" in joined and "/comments" not in joined:
            return json.dumps({"number": 7, "head": {"sha": "a" * 40}})
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return "[]"
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    with pytest.raises(SystemExit):
        run(ledger(tmp_path, "**Acknowledged**"), checkout["path"])
    assert not any("/replies" in " ".join(item) for item in posted)


def test_human_decision_is_not_resolved_to_clear_the_gate(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    path = ledger(tmp_path, "**Deferred**")
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["prs"][0]["threads"][0]["disposition"] = "deferred"
    doc["prs"][0]["threads"][0]["ownership"] = "HUMAN"
    doc["prs"][0]["threads"][0]["human_decision"] = True
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert run(path, checkout["path"]) == 0
    assert not any("/resolve" in " ".join(item) for item in posted)


def test_a_reply_citing_a_published_commit_is_posted(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    body = f"**Fixed** in `{checkout['published'][:7]}`"
    assert run(ledger(tmp_path, body), checkout["path"]) == 0
    assert any(a[-1].endswith("/replies") or "/replies" in " ".join(a) for a in posted)


def test_the_batch_summary_commit_is_checked_too(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]]
) -> None:
    path = ledger(tmp_path, "**Acknowledged**", commit_field=checkout["local"][:9])
    with pytest.raises(SystemExit) as exc:
        run(path, checkout["path"])
    assert exc.value.code == 1
    assert posted == []


def test_a_check_that_cannot_run_fails_closed(
    tmp_path: Path, posted: list[list[str]], capsys: Any
) -> None:
    not_a_repo = tmp_path / "plain"
    not_a_repo.mkdir()
    with pytest.raises(SystemExit) as exc:
        run(ledger(tmp_path, "**Fixed** in `abcdef1`"), not_a_repo)
    assert exc.value.code == 1
    assert posted == []
    assert "cannot verify" in capsys.readouterr().err


def test_a_clone_with_no_origin_ref_fails_closed(tmp_path: Path, posted: list[list[str]]) -> None:
    bare = tmp_path / "solo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(bare)], check=True)
    commit(bare, "x.txt")
    with pytest.raises(SystemExit) as exc:
        run(ledger(tmp_path, "**Acknowledged**"), bare)
    assert exc.value.code == 1
    assert posted == []


# --- auditor-contributed criteria (audit of PR #1619 @ 3c8c8a50, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Spec #1473: "An unpublished citation is refused". The
# defect is a reply citing a commit that exists only in the remediating session's clone. A
# local branch or HEAD names exactly such a commit, so passing it as --evidence-ref must not
# make the citation count as published. Each case below was posted at the audited head. The
# producer satisfies these by changing the candidate, never by editing this section.
# AUDITOR-SECTION-BEGIN


@pytest.mark.parametrize("ref", ["HEAD", "main", "refs/heads/main"])
def test_audit_a_local_ref_does_not_publish_an_off_origin_citation(
    tmp_path: Path, checkout: dict[str, Any], posted: list[list[str]], ref: str
) -> None:
    body = f"**Fixed** in `{checkout['local'][:7]}`"
    with pytest.raises(SystemExit) as exc:
        run(ledger(tmp_path, body), checkout["path"], "--evidence-ref", ref)
    assert exc.value.code == 1
    assert posted == [], "a commit only the local clone carries is not published"


# AUDITOR-SECTION-END
