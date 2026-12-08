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
