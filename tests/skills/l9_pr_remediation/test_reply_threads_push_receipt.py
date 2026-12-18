"""reply_threads --push-receipt: `Fixed in` replies post only after the one push landed.

Real repository with a real bare origin (the citation check reads it); only the gh
transport is faked, serving the live PR head and its commit list.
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

import protocol  # noqa: E402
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
SLUG = "o/r"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=ENV
    ).stdout.strip()


@pytest.fixture()
def pushed(tmp_path: Path) -> dict[str, Any]:
    """A checkout whose remediation commit is on origin."""
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    (work / "a.py").write_text("x = 1\n", encoding="utf-8")
    git(work, "add", "a.py")
    git(work, "commit", "-q", "-m", "fix: f1")
    git(work, "push", "-q", "origin", "main")
    return {"path": work, "sha": git(work, "rev-parse", "HEAD")}


def _commit(sha: str, message: str, parents: list[str]) -> dict[str, Any]:
    return {"sha": sha, "commit": {"message": message}, "parents": [{"sha": p} for p in parents]}


@pytest.fixture()
def live(monkeypatch: pytest.MonkeyPatch, pushed: dict[str, Any]) -> dict[str, Any]:
    trailer = protocol.cycle_trailer(SLUG, 7, 1)
    state: dict[str, Any] = {
        "head": pushed["sha"],
        "commits": [_commit(pushed["sha"], f"fix: f1\n\n{trailer}\n", ["0" * 40])],
        "calls": [],
        "bodies": [],
    }

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        state["calls"].append(argv)
        state["bodies"].append(input_text or "")
        joined = " ".join(argv)
        if "/pulls/7/commits" in joined:
            return json.dumps(state["commits"])
        if "/pulls/" in joined and "/comments" not in joined and "/resolve" not in joined:
            return json.dumps({"number": 7, "head": {"sha": state["head"]}})
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return json.dumps([{"id": 1, "node_id": "PRRT_abc", "resolved": True}])
        if "/resolve" in joined:
            return json.dumps({"comment_ids": [1], "resolved": True})
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    monkeypatch.setenv("GH_GRAPHQL_UNSUPPORTED", "1")
    return state


def _receipt(tmp_path: Path, sha: str, fix_ids: list[str]) -> Path:
    path = tmp_path / "cycle-7.json"
    path.write_text(
        json.dumps(
            {
                "schema": protocol.CYCLE_RECEIPT_SCHEMA,
                "repo": SLUG,
                "pr": 7,
                "cycle": 1,
                "branch": "feat",
                "head_before": "b" * 40,
                "commit_sha": sha,
                "fix_ids": fix_ids,
                "paths": ["a.py"],
                "publish": "make pr",
            }
        ),
        encoding="utf-8",
    )
    return path


def _ledger(tmp_path: Path, commit: str, finding: str = "f1") -> Path:
    path = tmp_path / "threads.json"
    thread = {
        "comment_id": 1,
        "inspected": True,
        "disposition": "fixed",
        "finding": finding,
        "body": "**Fixed** — wrapped the long line.",
        "path": "a.py",
    }
    path.write_text(
        json.dumps({"cycle": 1, "commit": commit, "prs": [{"number": 7, "threads": [thread]}]}),
        encoding="utf-8",
    )
    return path


def _run(ledger: Path, repo: Path, *extra: str) -> int:
    return reply_threads.main(
        ["--repo", SLUG, "--input", str(ledger), "--repo-path", str(repo), *extra]
    )


def _wrote(calls: list[list[str]]) -> bool:
    return any("/replies" in " ".join(a) or "/issues/" in " ".join(a) for a in calls)


def test_posts_when_the_one_push_landed(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"])
    assert _run(ledger, pushed["path"], "--push-receipt", str(receipt)) == 0
    assert _wrote(live["calls"])
    summaries = [
        body
        for argv, body in zip(live["calls"], live["bodies"], strict=True)
        if "/issues/" in " ".join(argv)
    ]
    assert summaries and pushed["sha"] in summaries[0]


def test_refuses_when_the_live_head_is_not_the_receipt_commit(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], capsys: Any
) -> None:
    live["head"] = "e" * 40
    live["commits"].append(_commit("e" * 40, "fix: a second commit", [pushed["sha"]]))
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    with pytest.raises(SystemExit) as exc:
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt))
    assert exc.value.code == 1
    assert not _wrote(live["calls"])
    assert "live head" in capsys.readouterr().err


def test_accepts_the_gate_writer_rewrite_commit_on_top(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    live["head"] = "d" * 40
    live["commits"].append(_commit("d" * 40, protocol.GATE_WRITER_SUBJECT, [pushed["sha"]]))
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"])
    assert _run(ledger, pushed["path"], "--push-receipt", str(receipt)) == 0


def test_refuses_a_fixed_thread_whose_finding_the_commit_did_not_fix(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], capsys: Any
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"], finding="f9")
    with pytest.raises(SystemExit) as exc:
        _run(ledger, pushed["path"], "--push-receipt", str(receipt))
    assert exc.value.code == 1
    assert live["calls"] == [], "refused before any GitHub call"
    assert "did not fix" in capsys.readouterr().err


def test_refuses_a_claimed_commit_without_a_receipt(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], capsys: Any
) -> None:
    with pytest.raises(SystemExit) as exc:
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"])
    assert exc.value.code == 1
    assert live["calls"] == []
    assert "--push-receipt" in capsys.readouterr().err


def test_refuses_a_receipt_for_another_repository(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    doc = json.loads(receipt.read_text(encoding="utf-8"))
    doc["repo"] = "other/repo"
    receipt.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(SystemExit):
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt))
    assert live["calls"] == []
