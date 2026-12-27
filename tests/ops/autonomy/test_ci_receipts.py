"""ci_receipts: what CI proved about one commit, and never a pass it did not prove."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import ci_receipts  # noqa: E402
import pr_board  # noqa: E402

SLUG = "o/r"
SHA = "a" * 40
RECEIPT = {"run_id": 7, "tested_revision": SHA}


def _record(**changed: Any) -> dict[str, Any]:
    return {
        "qualified": True,
        "repository": SLUG,
        "commit": SHA,
        "reason": "nightly run 7 passed the full suite",
        "receipt": RECEIPT,
        **changed,
    }


def test_a_qualified_receipt_for_this_commit_is_proof() -> None:
    found = ci_receipts.tests(SLUG, SHA, lambda repo, sha: _record())
    assert (found["status"], found["receipt"]) == (ci_receipts.PROVEN, RECEIPT)


@pytest.mark.parametrize(
    "record",
    [
        pytest.param(_record(qualified=False, reason="no nightly run"), id="refused"),
        pytest.param(_record(qualified="yes"), id="not-a-boolean"),
        pytest.param(_record(commit="b" * 40), id="another-commit"),
        pytest.param(_record(repository="o/other"), id="another-repository"),
        pytest.param(_record(receipt=None), id="no-receipt"),
        pytest.param(None, id="no-record"),
        pytest.param(["not", "a", "record"], id="malformed"),
    ],
)
def test_anything_less_is_not_proven(record: Any) -> None:
    found = ci_receipts.tests(SLUG, SHA, lambda repo, sha: record)
    assert found["status"] == ci_receipts.NOT_PROVEN
    assert found["receipt"] is None and found["reason"]


def test_an_unreadable_receipt_is_not_proven_and_says_why() -> None:
    def boom(repo: str, sha: str) -> dict[str, Any]:
        raise OSError("connection reset")

    found = ci_receipts.tests(SLUG, SHA, boom)
    assert found["status"] == ci_receipts.NOT_PROVEN
    assert "connection reset" in found["reason"]


def test_checks_are_classified_like_the_board_and_a_skip_is_no_pass(monkeypatch) -> None:
    nodes = [
        {"name": "lint", "status": "completed", "conclusion": "success"},
        {"name": "issue", "status": "completed", "conclusion": "skipped"},
        {"name": "slow", "status": "in_progress"},
        {"name": "scan", "status": "completed", "conclusion": "failure"},
        {"context": "legacy", "state": "success"},
    ]
    monkeypatch.setattr(pr_board, "_rest_rollup", lambda repo, sha: nodes)
    found = ci_receipts.checks(SLUG, SHA)
    assert found["passed"] == ["legacy", "lint"]
    assert found["running"] == ["slow (in_progress)"]
    assert found["failing"] == ["scan (failure)"]


def test_unreadable_checks_are_an_error_not_an_empty_success(monkeypatch, capsys) -> None:
    def boom(repo: str, sha: str) -> list[Any]:
        raise pr_board.BoardError("check-runs probe failed")

    monkeypatch.setattr(pr_board, "_rest_rollup", boom)
    monkeypatch.setattr(
        ci_receipts, "tests", lambda repo, sha: {"status": "proven", "reason": "x", "receipt": {}}
    )
    assert ci_receipts.main(["--repo", SLUG, "--sha", SHA]) == 1
    assert "unreadable" in capsys.readouterr().out


def test_the_reader_comes_from_the_core_the_nightly_runs(monkeypatch) -> None:
    answers = {
        "repos/o/core": {"default_branch": "main"},
        "repos/o/core/commits/main": {"sha": SHA},
    }
    monkeypatch.setattr(ci_receipts.l9_release, "load_pin", lambda: {"repository": "o/core"})
    monkeypatch.setattr(ci_receipts.l9_release, "_api", lambda path: answers[path])
    assert ci_receipts.nightly_pin() == {"repository": "o/core", "revision": SHA}
    answers["repos/o/core/commits/main"] = {"sha": "main"}
    with pytest.raises(RuntimeError, match="could not be read"):
        ci_receipts.nightly_pin()


def test_a_short_sha_is_refused() -> None:
    with pytest.raises(SystemExit) as stop:
        ci_receipts.main(["--repo", SLUG, "--sha", "abc123"])
    assert stop.value.code == 2
