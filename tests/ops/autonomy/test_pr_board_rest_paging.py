"""pr_board's REST rollup reads every page of check runs and commit statuses.

Observed 2026-12-11: Quantum-L9/l9-ci-core PR heads carry 102-125 check runs.
`_rest_rollup` made one `check-runs?per_page=100` request, so the required
`Analyze (central Core)` landed on page 2 unseen and the board reported
"required check(s) still running" about a check that had completed green.

GitHub is replaced by a scripted ``pr_board._gh_json`` keyed by exact endpoint
(the seam ``test_pr_board.py`` uses); any unscripted call fails the test.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_contract  # noqa: E402
import pr_board  # noqa: E402

TARGET = "Quantum-L9/Cursor-Governance"
SHA = "deadbeef"
CHECK_RUNS = f"repos/{TARGET}/commits/{SHA}/check-runs?per_page=100"
STATUS = f"repos/{TARGET}/commits/{SHA}/status"
GRAPHQL_403 = "HTTP 403: This GraphQL query is not enabled for this session."

PULL = {
    "number": 512,
    "draft": False,
    "mergeable": True,
    "mergeable_state": "clean",
    "head": {"ref": "feat/x", "sha": SHA},
    "base": {"ref": "main"},
}


def _scripted_gh(pages: dict[str, object]):
    """REST-only double: GraphQL refused, endpoints answered from ``pages``."""

    def fake_gh(args: list[str]):
        if args[0] == "pr" or (args[0] == "api" and args[1] == "graphql"):
            raise RuntimeError(GRAPHQL_403)
        endpoint = args[1]
        if endpoint.endswith("/pulls/512"):
            return PULL
        if "/pulls/512/reviews" in endpoint:
            return []
        if "/actions/runs" in endpoint:
            return {"workflow_runs": []}
        if endpoint in pages:
            value = pages[endpoint]
            if isinstance(value, Exception):
                raise value
            return value
        raise AssertionError(f"unexpected gh call: {args}")

    return fake_gh


def _green(n: int, start: int = 0) -> list[dict]:
    return [
        {"name": f"filler-{i}", "status": "completed", "conclusion": "success"}
        for i in range(start, start + n)
    ]


def _states(view: dict) -> dict:
    return pr_board._rollup_states(view, {})


def test_required_check_on_page_two_is_seen(monkeypatch) -> None:
    """The regression: 125 runs, the required one 125th — it reads SUCCESS."""
    required = {
        "name": core_contract.required_check_name(),
        "status": "completed",
        "conclusion": "success",
    }
    pages = {
        CHECK_RUNS: {"total_count": 125, "check_runs": _green(100)},
        CHECK_RUNS + "&page=2": {"total_count": 125, "check_runs": [*_green(24, 100), required]},
        STATUS: {"statuses": []},
    }
    monkeypatch.setattr(pr_board, "_gh_json", _scripted_gh(pages))
    view = pr_board._pr_view(TARGET, "512")
    assert _states(view)[core_contract.required_check_name()] == "SUCCESS"
    assert len(view["statusCheckRollup"]) == 125


def test_exactly_full_page_reads_the_next_one(monkeypatch) -> None:
    """A full page of 100 is not the end: the empty page 2 is what ends it."""
    pages = {
        CHECK_RUNS: {"check_runs": _green(100)},
        CHECK_RUNS + "&page=2": {"check_runs": []},
        STATUS: {"statuses": []},
    }
    monkeypatch.setattr(pr_board, "_gh_json", _scripted_gh(pages))
    assert len(pr_board._rest_rollup(TARGET, SHA)) == 100


def test_check_run_page_failure_fails_closed(monkeypatch) -> None:
    """A partial listing is undecidable: BoardError (wait), never a guess."""
    pages = {
        CHECK_RUNS: {"check_runs": _green(100)},
        CHECK_RUNS + "&page=2": RuntimeError("HTTP 502"),
        STATUS: {"statuses": []},
    }
    monkeypatch.setattr(pr_board, "_gh_json", _scripted_gh(pages))
    with pytest.raises(pr_board.BoardError, match="page 2"):
        pr_board._rest_rollup(TARGET, SHA)


def test_commit_statuses_beyond_first_answer_are_read(monkeypatch) -> None:
    """Combined status answers 30 by default; a short answer is re-read in full."""
    pages = {
        CHECK_RUNS: {"check_runs": []},
        STATUS: {
            "total_count": 101,
            "statuses": [{"context": f"ctx-{i}", "state": "success"} for i in range(30)],
        },
        STATUS + "?per_page=100&page=1": {
            "total_count": 101,
            "statuses": [{"context": f"ctx-{i}", "state": "success"} for i in range(100)],
        },
        STATUS + "?per_page=100&page=2": {
            "total_count": 101,
            "statuses": [{"context": "semgrep/scan", "state": "failure"}],
        },
    }
    monkeypatch.setattr(pr_board, "_gh_json", _scripted_gh(pages))
    states = _states(pr_board._pr_view(TARGET, "512"))
    assert states["semgrep/scan"] == "FAILURE"
    assert len(states) == 101


def test_commit_status_later_page_failure_fails_closed(monkeypatch) -> None:
    pages = {
        CHECK_RUNS: {"check_runs": []},
        STATUS: {"total_count": 150, "statuses": []},
        STATUS + "?per_page=100&page=1": RuntimeError("HTTP 502"),
    }
    monkeypatch.setattr(pr_board, "_gh_json", _scripted_gh(pages))
    with pytest.raises(pr_board.BoardError, match="commit status"):
        pr_board._rest_rollup(TARGET, SHA)
