"""MQ-b: cto_train.py reads the merge executor's queue output and refuses diagnosis receipts.

Lane spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQb_TRAIN_QUEUE_SHAPE.md, plus the CTO's addition of 2026-12-01: an integration receipt
whose ``purpose`` is ``diagnosis`` (``cto_integrate.py run --purpose diagnosis``, #1315) is
never per-merge or combined merge evidence.

The executor's queue output is MQ-a's (MQa_QUEUE_TOOL_FIXES.md item 5, and its red test
``test_queue_run_prints_one_status_line_last``): ``stack_safe_merge.py --run`` on the queue path
ends with one status line, ``QUEUED``, ``MERGED``, ``REFUSED <reason>`` or
``DEQUEUE_UNSUPPORTED``; every ``MERGED`` record carries ``merge_commit_sha`` and ``merged_by``.

Written red-first by the builder (lane-e) on the CTO's direction (no auditor free); the auditor
verifies them at audit and they are never weakened afterwards.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_integrate  # noqa: E402
import cto_train  # noqa: E402
from cto_train import TrainRunner, validate_train  # noqa: E402

SLUG = "Quantum-L9/Cursor-Governance"
BASE = "main"
MERGE_COMMIT = "f" * 40


def _sha(ch: str) -> str:
    return ch * 40


def _train(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": "l9.cto-train/v1",
        "campaign": "mq-b",
        "repo": SLUG,
        "base": BASE,
        "prs": [
            {"number": 1, "lane": "A", "proven_head": _sha("a")},
            {"number": 2, "lane": "B", "proven_head": _sha("b")},
        ],
        "order": [1, 2],
        "pairs": [],
        "integration_receipt": None,
        "runtime": None,
        "static": [],
        "suite": [],
    }
    data.update(overrides)
    return validate_train(data)


def _view(n: int, sha: str) -> dict[str, Any]:
    return {
        "number": n,
        "state": "open",
        "merged": False,
        "mergeable_state": "clean",
        "head": {"sha": sha, "ref": f"feat/{n}"},
        "base": {"ref": BASE},
    }


class QueueGitHub:
    """GitHub plus executor fake whose merge returns a scripted executor result per PR."""

    def __init__(self, results: dict[int, dict[str, Any]] | None = None) -> None:
        self.pulls = {1: _view(1, _sha("a")), 2: _view(2, _sha("b"))}
        self.results = results or {}
        self.calls: list[tuple] = []

    def pull(self, pr: int) -> dict[str, Any]:
        return copy.deepcopy(self.pulls[pr])

    def compare(self, base: str, head: str) -> str:
        return "diverged"

    def open_pulls(self) -> list[dict[str, Any]]:
        return [copy.deepcopy(v) for v in self.pulls.values() if v["state"] == "open"]

    def retarget(self, pr: int, base: str) -> None:
        raise AssertionError("no retarget expected")

    def board(self, pr: int) -> dict[str, Any]:
        return {"board": "merge", "reason": "required checks green"}

    def merge(self, pr: int, head_sha: str, long_lived_bases: tuple[str, ...]) -> dict[str, Any]:
        self.calls.append(("merge", pr, head_sha))
        result = self.results.get(pr)
        if result is None:  # today's direct path: a JSON record, no status line
            result = {
                "rc": 0,
                "record": {"status": "MERGED", "method": "merge", "merge_commit_sha": MERGE_COMMIT},
                "stderr": "",
            }
        record = result.get("record") or {}
        status = (result.get("status_line") or (record.get("status"), ""))[0]
        if status == "MERGED" and result.get("rc") == 0:
            self.pulls[pr].update(merged=True, state="closed", merge_commit_sha=MERGE_COMMIT)
        return copy.deepcopy(result)

    def merges(self) -> list[int]:
        return [c[1] for c in self.calls if c[0] == "merge"]


def _runner(train: dict[str, Any], gh: QueueGitHub, tmp_path: Path) -> TrainRunner:
    return TrainRunner(train, gh, workspace=tmp_path, sleep=lambda s: None)


def _executor(stdout: str, rc: int = 0):
    def fake_run(argv, **kw):
        return subprocess.CompletedProcess(argv, rc, stdout=stdout, stderr="")

    return fake_run


# --- the live layer reads the status line ------------------------------------------------


def _record(**fields: Any) -> str:
    return json.dumps({"status": "MERGED", "pr": 1, **fields}, indent=2)


def test_live_merge_reads_a_queued_status_line(monkeypatch) -> None:
    monkeypatch.setattr(cto_train.subprocess, "run", _executor(_record() + "\nQUEUED\n"))
    result = cto_train.LiveGitHub(SLUG).merge(1, _sha("a"), (BASE,))
    assert result["status_line"] == ("QUEUED", "")


def test_live_merge_reads_a_refused_status_line_with_its_reason(monkeypatch) -> None:
    out = json.dumps({"status": "MERGE_PENDING", "reason": "board is fix: red"})
    out += "\nREFUSED board is fix: red\n"
    monkeypatch.setattr(cto_train.subprocess, "run", _executor(out, rc=3))
    result = cto_train.LiveGitHub(SLUG).merge(1, _sha("a"), (BASE,))
    assert result["status_line"] == ("REFUSED", "board is fix: red")


def test_live_merge_without_a_status_line_is_parsed_as_today(monkeypatch) -> None:
    out = _record(merge_commit_sha=MERGE_COMMIT, method="merge")
    monkeypatch.setattr(cto_train.subprocess, "run", _executor(out))
    result = cto_train.LiveGitHub(SLUG).merge(1, _sha("a"), (BASE,))
    assert result["status_line"] is None
    assert result["record"]["status"] == "MERGED"
    assert result["record"]["merge_commit_sha"] == MERGE_COMMIT


def test_a_status_word_that_is_not_the_last_line_is_not_a_status_line(monkeypatch) -> None:
    out = "QUEUED\n" + _record(note="QUEUED inside the record")
    monkeypatch.setattr(cto_train.subprocess, "run", _executor(out))
    result = cto_train.LiveGitHub(SLUG).merge(1, _sha("a"), (BASE,))
    assert result["status_line"] is None


# --- the runner maps each status to the right train state --------------------------------


def test_queued_is_waiting_not_deferred_and_keeps_the_train_pending(tmp_path) -> None:
    gh = QueueGitHub(
        {1: {"rc": 0, "record": {"status": "QUEUED", "pr": 1}, "status_line": ("QUEUED", "")}}
    )
    summary = _runner(_train(), gh, tmp_path).run()
    assert [q["pr"] for q in summary["queued"]] == [1]
    assert all(d["pr"] != 1 for d in summary["deferred"])
    assert all(m["pr"] != 1 for m in summary["merged"])
    assert cto_train.exit_code_for(summary) == cto_train.EXIT_PENDING


def test_a_queued_merge_that_merged_carries_its_sha_and_merger(tmp_path) -> None:
    record = {
        "status": "MERGED",
        "pr": 1,
        "method": "merge",
        "merge_commit_sha": MERGE_COMMIT,
        "merged_by": "operator",
    }
    gh = QueueGitHub({1: {"rc": 0, "record": record, "status_line": ("MERGED", "")}})
    summary = _runner(_train(), gh, tmp_path).run()
    merged = {m["pr"]: m for m in summary["merged"]}
    assert merged[1]["merge_commit_sha"] == MERGE_COMMIT
    assert merged[1]["merged_by"] == "operator"


def test_merged_without_merge_commit_sha_is_an_error_not_success(tmp_path) -> None:
    gh = QueueGitHub(
        {
            1: {
                "rc": 0,
                "record": {"status": "MERGED", "pr": 1, "merged_by": "operator"},
                "status_line": ("MERGED", ""),
            }
        }
    )
    summary = _runner(_train(), gh, tmp_path).run()
    assert all(m["pr"] != 1 for m in summary["merged"])
    deferred = {d["pr"]: d["reason"] for d in summary["deferred"]}
    assert "merge_commit_sha" in deferred[1]


def test_refused_defers_with_the_executors_reason(tmp_path) -> None:
    gh = QueueGitHub(
        {
            1: {
                "rc": 3,
                "record": {"status": "MERGE_PENDING", "reason": "board is fix: red"},
                "status_line": ("REFUSED", "board is fix: red"),
            }
        }
    )
    summary = _runner(_train(), gh, tmp_path).run()
    deferred = {d["pr"]: d["reason"] for d in summary["deferred"]}
    assert "board is fix: red" in deferred[1]


def test_dequeue_unsupported_defers_and_names_it(tmp_path) -> None:
    gh = QueueGitHub(
        {
            1: {
                "rc": 4,
                "record": {"status": "DEQUEUE_UNSUPPORTED", "pr": 1},
                "status_line": ("DEQUEUE_UNSUPPORTED", ""),
            }
        }
    )
    summary = _runner(_train(), gh, tmp_path).run()
    deferred = {d["pr"]: d["reason"] for d in summary["deferred"]}
    assert "DEQUEUE_UNSUPPORTED" in deferred[1]


def test_a_train_without_a_queue_prints_the_summary_it_printed_before(tmp_path) -> None:
    """Operator constraint: non-queue merging stays byte-identical (no new summary keys)."""
    gh = QueueGitHub()
    summary = _runner(_train(), gh, tmp_path).run()
    assert gh.merges() == [1, 2]
    assert set(summary) == {
        "schema",
        "campaign",
        "repo",
        "base",
        "dry_run",
        "merged",
        "already_merged",
        "deferred",
        "retargeted",
        "grants_permission",
    }
    assert cto_train.exit_code_for(summary) == cto_train.EXIT_OK


# --- a diagnosis receipt is never merge evidence -----------------------------------------


def _receipt(tmp_path: Path, **overrides: Any) -> str:
    data: dict[str, Any] = {
        "schema": "l9.cto-integration-receipt/v1",
        "campaign": "mq-b",
        "repo": SLUG,
        "base_ref": BASE,
        "base_sha": _sha("0"),
        "candidate": "cand-1",
        "heads": {"1": _sha("a"), "2": _sha("b")},
        "tree_sha": _sha("9"),
        "resolutions": [],
        "results": {},
        "verdict": "pass",
        "created_at": "2026-12-01T00:00:00Z",
    }
    data.update(overrides)
    path = tmp_path / ".l9" / "cto-mode" / "integration" / "cand-1.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return ".l9/cto-mode/integration/cand-1.json"


def test_a_diagnosis_receipt_is_refused_as_merge_evidence(tmp_path) -> None:
    gh = QueueGitHub()
    train = _train(integration_receipt=_receipt(tmp_path, purpose="diagnosis"))
    summary = _runner(train, gh, tmp_path).run()
    assert gh.merges() == []
    assert [d["pr"] for d in summary["deferred"]] == [1, 2]
    assert all("diagnosis" in d["reason"] for d in summary["deferred"])


@pytest.mark.parametrize(
    "purpose", ["campaign_close", "release_admission", "cross_repo_seam", None]
)
def test_other_purposes_and_legacy_receipts_still_count(tmp_path, purpose: str | None) -> None:
    extra = {} if purpose is None else {"purpose": purpose}
    gh = QueueGitHub()
    summary = _runner(_train(integration_receipt=_receipt(tmp_path, **extra)), gh, tmp_path).run()
    assert gh.merges() == [1, 2]
    assert summary["deferred"] == []


def test_the_refused_purpose_is_cto_integrates_own_value() -> None:
    assert cto_train.DIAGNOSIS_PURPOSE == cto_integrate.DIAGNOSIS


# --- producer envelope: nested queue rows, not a flattened record ------------------------


def _envelope(outcomes: list[dict[str, Any]], status_line: str) -> str:
    """Bytes ``stack_safe_merge._report_queue`` prints: one JSON object, then the status line."""
    body = json.dumps({"queue": outcomes, "repo": SLUG}, indent=2, sort_keys=True)
    return body + "\n" + status_line + "\n"


def _parsed(monkeypatch, stdout: str, rc: int) -> dict[str, Any]:
    monkeypatch.setattr(cto_train.subprocess, "run", _executor(stdout, rc=rc))
    return cto_train.LiveGitHub(SLUG).merge(1, _sha("a"), (BASE,))


def _row(**fields: Any) -> dict[str, Any]:
    base = {
        "granted_head": _sha("a"),
        "merge_commit_sha": MERGE_COMMIT,
        "merged_by": "operator",
        "pr": 1,
        "repo": SLUG,
        "status": "MERGED",
    }
    base.update(fields)
    return base


def test_nested_merged_row_is_counted_once(tmp_path, monkeypatch) -> None:
    parsed = _parsed(monkeypatch, _envelope([_row()], "MERGED"), 0)
    assert parsed["status_line"] == ("MERGED", "")
    assert parsed["rc"] == 0
    gh = QueueGitHub({1: parsed})
    summary = _runner(_train(), gh, tmp_path).run()
    merged = [item for item in summary["merged"] if item["pr"] == 1]
    assert len(merged) == 1
    assert merged[0]["merge_commit_sha"] == MERGE_COMMIT
    assert merged[0]["merged_by"] == "operator"
    assert all(item["pr"] != 1 for item in summary["deferred"])


def test_nested_queued_row_with_pending_exit_is_not_merged(tmp_path, monkeypatch) -> None:
    row = {"granted_head": _sha("a"), "pr": 1, "repo": SLUG, "status": "QUEUED"}
    parsed = _parsed(monkeypatch, _envelope([row], "QUEUED"), 3)
    assert parsed["status_line"] == ("QUEUED", "")
    child = {
        "rc": 0,
        "record": {
            "status": "MERGED",
            "pr": 2,
            "merge_commit_sha": MERGE_COMMIT,
            "method": "merge",
        },
        "status_line": None,
    }
    gh = QueueGitHub({1: parsed, 2: child})
    summary = _runner(_train(), gh, tmp_path).run()
    assert all(item["pr"] != 1 for item in summary["merged"])
    assert [item["pr"] for item in summary.get("queued", [])] == [1]
    assert all(item["pr"] != 2 for item in summary["merged"])


def test_nested_row_for_a_different_head_is_not_merged(tmp_path, monkeypatch) -> None:
    parsed = _parsed(monkeypatch, _envelope([_row(granted_head=_sha("b"))], "MERGED"), 0)
    gh = QueueGitHub({1: parsed})
    train = _train(prs=[{"number": 1, "lane": "A", "proven_head": _sha("a")}], order=[1])
    summary = _runner(train, gh, tmp_path).run()
    assert summary["merged"] == []
    assert "head" in summary["deferred"][0]["reason"]


def test_nested_row_for_a_different_repo_is_not_merged(tmp_path, monkeypatch) -> None:
    stdout = (
        json.dumps({"queue": [_row()], "repo": "other/repo"}, indent=2, sort_keys=True)
        + "\nMERGED\n"
    )
    parsed = _parsed(monkeypatch, stdout, 0)
    gh = QueueGitHub({1: parsed})
    train = _train(prs=[{"number": 1, "lane": "A", "proven_head": _sha("a")}], order=[1])
    summary = _runner(train, gh, tmp_path).run()
    assert summary["merged"] == []
    assert "repo" in summary["deferred"][0]["reason"]


def test_duplicate_nested_rows_are_not_merged(tmp_path, monkeypatch) -> None:
    parsed = _parsed(monkeypatch, _envelope([_row(), _row()], "MERGED"), 0)
    gh = QueueGitHub({1: parsed})
    train = _train(prs=[{"number": 1, "lane": "A", "proven_head": _sha("a")}], order=[1])
    summary = _runner(train, gh, tmp_path).run()
    assert summary["merged"] == []
    assert "exactly once" in summary["deferred"][0]["reason"]


def test_nested_merged_without_a_sha_is_not_merged(tmp_path, monkeypatch) -> None:
    parsed = _parsed(monkeypatch, _envelope([_row(merge_commit_sha=None)], "MERGED"), 0)
    gh = QueueGitHub({1: parsed})
    train = _train(prs=[{"number": 1, "lane": "A", "proven_head": _sha("a")}], order=[1])
    summary = _runner(train, gh, tmp_path).run()
    assert summary["merged"] == []
    assert "merge_commit_sha" in summary["deferred"][0]["reason"]


def test_contradictory_merged_line_and_pending_exit_is_not_merged(tmp_path, monkeypatch) -> None:
    parsed = _parsed(monkeypatch, _envelope([_row()], "MERGED"), 3)
    gh = QueueGitHub({1: parsed})
    train = _train(prs=[{"number": 1, "lane": "A", "proven_head": _sha("a")}], order=[1])
    summary = _runner(train, gh, tmp_path).run()
    assert summary["merged"] == []


def test_dequeue_unsupported_does_not_enqueue_the_successor(tmp_path) -> None:
    blocked = {
        "rc": 5,
        "record": {"status": "DEQUEUE_UNSUPPORTED", "pr": 1},
        "status_line": ("DEQUEUE_UNSUPPORTED", ""),
    }
    child = {
        "rc": 0,
        "record": {"status": "MERGED", "pr": 2, "merge_commit_sha": MERGE_COMMIT},
        "status_line": None,
    }
    gh = QueueGitHub({1: blocked, 2: child})
    summary = _runner(_train(), gh, tmp_path).run()
    assert all(item["pr"] != 2 for item in summary["merged"])
    assert "DEQUEUE_UNSUPPORTED" in summary["deferred"][0]["reason"]
