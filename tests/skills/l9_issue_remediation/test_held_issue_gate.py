"""The PR handoff gate honours the holds a run recorded.

A verified hold is BLOCKED in the run receipt. Its inspected paths are source files, so its
class is CODEBASE, and the gate used to read that class alone and call the issue automatable
(Enrichment.Inference.Engine, 2026-12-24: #260, #280 and #580 beside pull request #640).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.skills.l9_issue_remediation.test_cycle1_findings import (
    APP,
    Run,
    _by_id,
    _issue,
    _pull,
    _record,
)

BLOCKER = {"name": "a recorded decision", "owner": "Founder", "unblock_action": "decide it"}
CONTRACT = {"contract_hold": True, "contract": "decision H1 keeps the alert open"}
ARCHITECTURE = {"architecture_hold": True, "decision": "D2 is open"}


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


def _held(observed: dict, **extra: object) -> dict:
    return _record("src/b.py", observed=observed, blocker=BLOCKER, **extra)


def _gate(run: Run, *args: str, code: int = 0) -> dict:
    routes = {f"repos/{APP}/pulls/7": _pull(7, "Fixes #5"), f"repos/{APP}/pulls/7/commits": []}
    run.routes(routes)
    argv = ("--intent", "converge", "--issues", "plan.json", *args)
    return run.ok("open_issues_gate.py", *argv, code=code)


@pytest.mark.parametrize("observed", [CONTRACT, ARCHITECTURE], ids=["contract", "architecture"])
def test_a_held_issue_beside_a_covered_one_does_not_stop_the_handoff(
    run: Run, observed: dict
) -> None:
    run.ingest(_issue(5), _issue(6))
    landed = run.write("actions.json", {f"{APP}#5": {"landed_pr": f"{APP}#7"}})
    records = {f"{APP}#5": _record(), f"{APP}#6": _held(observed)}
    receipt = run.converge(records, "--actions", landed)
    assert receipt["status"] == "COMPLETE"
    row = _by_id(run.read("plan.json")["issues"])[f"{APP}#6"]
    assert row["ownership"] == "CODEBASE", "the class alone does not say it is held"

    decision = _gate(run, "--pr", f"{APP}#7")
    assert (decision["chain"], decision["status"]) == (True, "CHAIN_PR_REMEDIATION")
    handed = run.read("pr-handoff.json")["items"]
    assert [item["issues"] for item in handed] == [[f"{APP}#5"]], "the held issue is not handed off"


def test_only_held_issues_are_reported_as_leftovers(run: Run) -> None:
    run.ingest(_issue(6))
    run.converge({f"{APP}#6": _held(CONTRACT)})
    decision = _gate(run, code=2)
    assert (decision["chain"], decision["status"]) == (False, "LEFTOVERS_REPORTED")


@pytest.mark.parametrize(
    "record",
    [
        None,
        _held(CONTRACT, existing_paths=[]),
        _record("src/b.py"),
    ],
    ids=["unverified", "hold-not-bound", "bound-without-a-hold"],
)
def test_an_issue_without_a_verified_hold_still_stops_the_handoff(
    run: Run, record: dict | None
) -> None:
    run.ingest(_issue(5), _issue(6))
    records = {f"{APP}#5": _record(), **({f"{APP}#6": record} if record else {})}
    run.converge(records, code=2)
    decision = _gate(run, "--pr", f"{APP}#7", code=2)
    assert (decision["chain"], decision["status"]) == (False, "BLOCKED_OPEN_ISSUES")
