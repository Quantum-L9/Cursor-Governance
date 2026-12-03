"""R05-R09 (outside re-audit round 2, #1335): the train counts a queue merge only on bound evidence.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

``TrainRunner._merge`` / ``_queue_evidence`` at head aad4c564 accept a nested queue row with no
head, a status line that contradicts the row, a GitHub readback without a merge commit (the
executor's SHA is substituted), a readback at another head, and a malformed merge SHA. The
finding also names the repository identity being absent at both levels. Each case must leave the
PR out of ``merged``. The executor output is parsed through ``LiveGitHub.merge`` (the real stdout
parser); the GitHub readback is set explicitly per case, never manufactured from the status line.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_train  # noqa: E402
from cto_train import TrainRunner, validate_train  # noqa: E402

SLUG = "Quantum-L9/Cursor-Governance"
BASE = "main"
A = "a" * 40
B = "b" * 40
MERGE_COMMIT = "f" * 40


def _train() -> dict[str, Any]:
    return validate_train(
        {
            "schema": "l9.cto-train/v1",
            "campaign": "mq-b-r05-r09",
            "repo": SLUG,
            "base": BASE,
            "prs": [{"number": 1, "lane": "A", "proven_head": A}],
            "order": [1],
            "pairs": [],
            "integration_receipt": None,
            "runtime": None,
            "static": [],
            "suite": [],
        }
    )


class ReadbackGitHub:
    """GitHub fake: the post-merge readback is exactly ``readback``, whatever the executor said."""

    def __init__(self, executor: dict[str, Any], readback: dict[str, Any]) -> None:
        self.view = {
            "number": 1,
            "state": "open",
            "merged": False,
            "mergeable_state": "clean",
            "head": {"sha": A, "ref": "feat/1"},
            "base": {"ref": BASE},
        }
        self.executor = executor
        self.readback = readback
        self.merged_called = False

    def pull(self, pr: int) -> dict[str, Any]:
        if self.merged_called:
            return copy.deepcopy(self.readback)
        return copy.deepcopy(self.view)

    def compare(self, base: str, head: str) -> str:
        return "diverged"

    def open_pulls(self) -> list[dict[str, Any]]:
        return [] if self.merged_called else [copy.deepcopy(self.view)]

    def retarget(self, pr: int, base: str) -> None:
        raise AssertionError("no retarget expected")

    def board(self, pr: int) -> dict[str, Any]:
        return {"board": "merge", "reason": "required checks green"}

    def merge(self, pr: int, head_sha: str, long_lived_bases: tuple[str, ...]) -> dict[str, Any]:
        self.merged_called = True
        return copy.deepcopy(self.executor)


def _row(**fields: Any) -> dict[str, Any]:
    row = {
        "granted_head": A,
        "merge_commit_sha": MERGE_COMMIT,
        "merged_by": "operator",
        "pr": 1,
        "repo": SLUG,
        "status": "MERGED",
    }
    row.update(fields)
    return {k: v for k, v in row.items() if v is not _ABSENT}


_ABSENT = object()


def _executor_result(monkeypatch, envelope: dict[str, Any], status_line: str, rc: int):
    stdout = json.dumps(envelope, indent=2, sort_keys=True) + "\n" + status_line + "\n"

    def fake_run(argv, **kw):
        return subprocess.CompletedProcess(argv, rc, stdout=stdout, stderr="")

    monkeypatch.setattr(cto_train.subprocess, "run", fake_run)
    return cto_train.LiveGitHub(SLUG).merge(1, A, (BASE,))


def _readback(**fields: Any) -> dict[str, Any]:
    view = {
        "number": 1,
        "state": "closed",
        "merged": True,
        "merge_commit_sha": MERGE_COMMIT,
        "head": {"sha": A, "ref": "feat/1"},
        "base": {"ref": BASE},
    }
    view.update(fields)
    return {k: v for k, v in view.items() if v is not _ABSENT}


def _run(monkeypatch, tmp_path, *, rows, status_line="MERGED", rc=0, readback=None, repo=SLUG):
    envelope: dict[str, Any] = {"queue": rows}
    if repo is not _ABSENT:
        envelope["repo"] = repo
    executor = _executor_result(monkeypatch, envelope, status_line, rc)
    gh = ReadbackGitHub(executor, readback if readback is not None else _readback())
    runner = TrainRunner(_train(), gh, workspace=tmp_path, sleep=lambda s: None)
    return runner.run()


def _not_merged(summary: dict[str, Any]) -> None:
    assert all(item["pr"] != 1 for item in summary["merged"]), summary["merged"]


def test_r05_row_without_a_head_is_not_merged(monkeypatch, tmp_path) -> None:
    summary = _run(monkeypatch, tmp_path, rows=[_row(granted_head=_ABSENT)])
    _not_merged(summary)


def test_r05_repo_absent_at_both_levels_is_not_merged(monkeypatch, tmp_path) -> None:
    summary = _run(monkeypatch, tmp_path, rows=[_row(repo=_ABSENT)], repo=_ABSENT)
    _not_merged(summary)


def test_r06_merged_line_contradicting_a_pending_row_is_not_merged(monkeypatch, tmp_path) -> None:
    summary = _run(monkeypatch, tmp_path, rows=[_row(status="MERGE_PENDING")])
    _not_merged(summary)


def test_r07_readback_without_a_merge_sha_is_not_merged(monkeypatch, tmp_path) -> None:
    summary = _run(
        monkeypatch, tmp_path, rows=[_row()], readback=_readback(merge_commit_sha=_ABSENT)
    )
    _not_merged(summary)


def test_r08_readback_at_another_head_is_not_merged(monkeypatch, tmp_path) -> None:
    summary = _run(
        monkeypatch,
        tmp_path,
        rows=[_row()],
        readback=_readback(head={"sha": B, "ref": "feat/1"}),
    )
    _not_merged(summary)


def test_r09_malformed_merge_sha_is_not_merged(monkeypatch, tmp_path) -> None:
    summary = _run(
        monkeypatch,
        tmp_path,
        rows=[_row(merge_commit_sha="not-a-sha")],
        readback=_readback(merge_commit_sha="not-a-sha"),
    )
    _not_merged(summary)


def test_bound_row_and_coherent_readback_is_merged(monkeypatch, tmp_path) -> None:  # control
    summary = _run(monkeypatch, tmp_path, rows=[_row()])
    merged = [item for item in summary["merged"] if item["pr"] == 1]
    assert len(merged) == 1, summary
    assert merged[0]["merge_commit_sha"] == MERGE_COMMIT
