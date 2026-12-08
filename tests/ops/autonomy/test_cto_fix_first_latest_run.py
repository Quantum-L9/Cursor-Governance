"""PROTO-FIXFIRST: ready-check judges each check by its newest run.

Witness: #1645 @65ad8e83. `make pr` edited the PR body, which re-ran `pr / body` and
cancelled the older run; both runs stay on the head. GitHub's `filter=latest` dedupes only
within one check suite, so a reader keeping every run would refuse the head forever on a
superseded cancelled run. Only the newest run of a name is its current state, and a newest
run that is red still refuses (fix-first is unchanged).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

HEAD = "b" * 40


def _runs_api(runs: list[dict[str, Any]]) -> Any:
    def fake(path: str) -> Any:
        if "/check-runs" in path:
            return {"check_runs": runs if "page=1" in path else []}
        return {"statuses": []}

    return fake


def test_a_superseded_cancelled_run_is_not_red(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = [
        {"id": 1, "name": "pr / body", "conclusion": "cancelled", "started_at": "T08:29:10Z"},
        {"id": 2, "name": "pr / body", "conclusion": "success", "started_at": "T08:29:20Z"},
    ]
    monkeypatch.setattr(cto_campaign, "_gh_api", _runs_api(runs))
    checks = cto_campaign.live_head_checks("o/r", HEAD)
    assert checks == [{"name": "pr / body", "kind": "check", "result": "success"}]
    assert cto_campaign.fix_first_findings(checks) == []


def test_the_newest_run_being_red_still_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = [
        {"id": 1, "name": "Lint", "conclusion": "success", "started_at": "T08:00:00Z"},
        {"id": 2, "name": "Lint", "conclusion": "failure", "started_at": "T08:10:00Z"},
    ]
    monkeypatch.setattr(cto_campaign, "_gh_api", _runs_api(runs))
    findings = cto_campaign.fix_first_findings(cto_campaign.live_head_checks("o/r", HEAD))
    assert findings and findings[0].startswith("FIX_FIRST_CHECK_RED")


def test_same_start_falls_back_to_the_higher_run_id(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = [
        {"id": 9, "name": "Lint", "conclusion": "success", "started_at": "T08:00:00Z"},
        {"id": 3, "name": "Lint", "conclusion": "cancelled", "started_at": "T08:00:00Z"},
    ]
    monkeypatch.setattr(cto_campaign, "_gh_api", _runs_api(runs))
    assert cto_campaign.live_head_checks("o/r", HEAD)[0]["result"] == "success"


def _actions_api(runs: list[dict[str, Any]], workflow_of: dict[str, int]) -> Any:
    def fake(path: str) -> Any:
        if "/check-runs" in path:
            return {"check_runs": runs if "page=1" in path else []}
        if "/actions/runs/" in path:
            return {"workflow_id": workflow_of[path.rsplit("/", 1)[-1]]}
        return {"statuses": []}

    return fake


def _run(run_id: int, run_number: str, conclusion: str) -> dict[str, Any]:
    url = f"https://github.com/o/r/actions/runs/{run_number}/job/{run_id}"
    return {
        "id": run_id,
        "name": "Analyze",
        "app": {"id": 15368, "slug": "github-actions"},
        "conclusion": conclusion,
        "details_url": url,
    }


def test_a_green_run_of_another_workflow_does_not_hide_a_red_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two workflows of one app report the same name: each is its own check."""
    runs = [_run(1, "100", "failure"), _run(2, "200", "success")]
    monkeypatch.setattr(cto_campaign, "_gh_api", _actions_api(runs, {"100": 7, "200": 8}))
    findings = cto_campaign.fix_first_findings(cto_campaign.live_head_checks("o/r", HEAD))
    assert findings and findings[0].startswith("FIX_FIRST_CHECK_RED")


def test_a_retriggered_run_of_the_same_workflow_still_supersedes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The #1645 case: a PR edit starts a new run of the same workflow; the old one
    is cancelled and the new one passes. Keying on the run (or check suite) would
    bring the false red back."""
    runs = [_run(1, "100", "cancelled"), _run(2, "101", "success")]
    monkeypatch.setattr(cto_campaign, "_gh_api", _actions_api(runs, {"100": 7, "101": 7}))
    checks = cto_campaign.live_head_checks("o/r", HEAD)
    assert checks == [{"name": "Analyze", "kind": "check", "result": "success"}]


def test_an_unreadable_workflow_run_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = [_run(1, "100", "success")]

    def fake(path: str) -> Any:
        if "/check-runs" in path:
            return {"check_runs": runs if "page=1" in path else []}
        if "/actions/runs/" in path:
            return {}
        return {"statuses": []}

    monkeypatch.setattr(cto_campaign, "_gh_api", fake)
    with pytest.raises(cto_campaign.CampaignError, match="workflow of Actions run 100"):
        cto_campaign.live_head_checks("o/r", HEAD)


def test_pr_board_latest_runs_keep_each_workflow() -> None:
    """pr_board's REST rollup: one name, two workflows, two checks."""
    import pr_board  # noqa: PLC0415

    def run(run_id: int, suite: int, conclusion: str) -> dict[str, Any]:
        return {
            "id": run_id,
            "name": "Test Suite",
            "app": {"id": 15368},
            "check_suite": {"id": suite},
            "conclusion": conclusion,
            "started_at": f"2026-12-08T08:0{run_id}:00Z",
        }

    runs = [run(1, 11, "failure"), run(2, 22, "success"), run(3, 33, "success")]
    kept = pr_board._latest_check_runs(runs, {"11": "A", "22": "B", "33": "A"})
    assert sorted(r["id"] for r in kept) == [2, 3]
    kept = pr_board._latest_check_runs(runs[:2], {"11": "A", "22": "B"})
    assert sorted(r["conclusion"] for r in kept) == ["failure", "success"]


def test_pr_board_unmapped_actions_suite_stays_its_own_check() -> None:
    """A partial workflow map never folds an unnamed Actions suite into another."""
    import pr_board  # noqa: PLC0415

    def run(run_id: int, suite: int, conclusion: str, app_id: int = 15368) -> dict[str, Any]:
        return {
            "id": run_id,
            "name": "Test Suite",
            "app": {"id": app_id},
            "check_suite": {"id": suite},
            "conclusion": conclusion,
            "started_at": f"2026-12-08T08:0{run_id}:00Z",
        }

    kept = pr_board._latest_check_runs([run(1, 11, "failure"), run(2, 22, "success")], {"22": "B"})
    assert sorted(r["conclusion"] for r in kept) == ["failure", "success"]
    other = [run(1, 11, "cancelled", 99), run(2, 22, "success", 99)]
    kept = pr_board._latest_check_runs(other, {"33": "A"})
    assert [r["conclusion"] for r in kept] == ["success"]


def test_pr_board_unreadable_workflow_map_is_a_board_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import pr_board  # noqa: PLC0415

    def fake(args: list[str]) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(pr_board, "_gh_json", fake)
    with pytest.raises(pr_board.BoardError, match="actions/runs probe failed"):
        pr_board._rest_workflow_names("o/r", "abc")


def test_pr_board_lagging_workflow_map_is_a_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """An Actions suite actions/runs does not name yet: undecidable, never merge."""
    import pr_board  # noqa: PLC0415

    def fake(args: list[str]) -> Any:
        path = args[-1]
        if "/actions/runs" in path:
            return {"workflow_runs": [{"check_suite_id": 1, "name": "A"}]}
        if "/check-runs" in path:
            return {
                "check_runs": [
                    {"id": 1, "name": "T", "app": {"id": 15368}, "check_suite": {"id": 1}},
                    {"id": 2, "name": "T", "app": {"id": 15368}, "check_suite": {"id": 2}},
                ]
            }
        return {"statuses": []}

    monkeypatch.setattr(pr_board, "_gh_json", fake)
    with pytest.raises(pr_board.BoardError, match="check suite 2"):
        pr_board._rest_rollup("o/r", "abc")


def test_pr_board_workflow_map_reads_every_page(monkeypatch: pytest.MonkeyPatch) -> None:
    import pr_board  # noqa: PLC0415

    calls: list[str] = []

    def fake(args: list[str]) -> Any:
        calls.append(args[-1])
        if "page=2" in args[-1]:
            return {"workflow_runs": [{"check_suite_id": 999, "name": "late"}]}
        return {"workflow_runs": [{"check_suite_id": i, "name": "w"} for i in range(100)]}

    monkeypatch.setattr(pr_board, "_gh_json", fake)
    names = pr_board._rest_workflow_names("o/r", "abc")
    assert names["999"] == "late" and len(calls) == 2
