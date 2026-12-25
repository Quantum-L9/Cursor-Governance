"""Regression tests for the six friction points of ORG-ISSUE-CONVERGENCE-01 cycle 2 (OIC-C2).

Same rule as cycle 1: each test drives the pack's scripts as an agent does, against a
scripted ``gh``. The numbers are the friction points of that run's report.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tests.skills.l9_issue_remediation.test_cycle1_findings import (
    APP,
    LANDED,
    MARKER,
    PUBLISHER,
    Run,
    _close,
    _confirmation,
    _issue,
    _merged_routes,
    _pull,
    _record,
    _registry,
    _resolved,
    _tracker,
)

PR = f"https://github.com/{APP}/pull/7"
PLAN = ("--issues", "issues.json", "--verification", "verification.json", "--output", "plan.json")


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


# --- 1: code-scanning alerts the session may not read ---------------------------


def test_friction_1_a_refused_alert_listing_is_recorded_once(run: Run) -> None:
    run.ingest(_tracker())
    reads = [row for row in run.calls() if "code-scanning" in row["path"]]
    assert len(reads) == 1, "a refusal is asked for once, not per finding"
    receipt = run.converge({}, code=2)
    assert "HTTP 404" in receipt["alerts_unread"][f"{APP}#110"]


def test_friction_1_a_readable_alert_gives_the_finding_its_line(run: Run) -> None:
    alert = {"number": 118, "most_recent_instance": {"location": {"start_line": 42}}}
    tracker = _tracker()
    run.routes(
        {
            f"repos/{APP}/issues": [tracker],
            f"repos/{APP}/issues/110/comments": [],
            f"repos/{APP}/code-scanning/alerts": [alert],
        }
    )
    run.ok("issue_ingest.py", "--repo", APP, "--output", "issues.json")
    receipt = run.converge({}, code=2)
    rows = {row["alert_id"]: row for row in receipt["findings"]}
    assert rows["118"]["line"] == 42
    assert "line" not in rows["11"], "an alert that is not listed gets no invented line"
    assert "alerts_unread" not in receipt


# --- 2: fixed on main, but no merged pull request names the issue ----------------


def test_friction_2_the_refusal_names_the_way_to_close(run: Run) -> None:
    run.routes(_merged_routes(9, _issue(9), text="an unrelated title"))
    done = _close(run)
    assert done.returncode != 0
    assert "closure evidence must name the issue" in done.stderr
    assert f"Fixes {APP}#9" in done.stderr
    assert run.calls("PATCH") == run.calls("POST") == []


def test_friction_2_a_published_reference_settles_the_row(run: Run) -> None:
    run.ingest(_issue(5))
    records = {f"{APP}#5": _resolved()}
    run.converge(records, code=2)
    run.ok("converge_run.py", *PLAN[:4], "--template", "actions")
    (entry,) = run.read("actions.json").values()
    assert entry["already_fixed"] is True
    landed = run.write("a.json", {f"{APP}#5": {**entry, **LANDED}})
    receipt = run.converge(records, "--actions", landed)
    assert receipt["dispositions"][0]["disposition"] == "CLOSE_PUBLISHED"
    # Without the mark post_merge.py would trust this pull request's own files.
    unmarked = run.write("b.json", {f"{APP}#5": LANDED})
    receipt = run.converge(records, "--actions", unmarked, code=2)
    assert receipt["dispositions"][0]["disposition"] == "CLOSE_OWED"


def test_friction_2_an_earlier_fix_needs_its_own_confirmation(run: Run) -> None:
    run.routes(_merged_routes(5, _issue(5)))
    record = {f"{APP}#5": {**LANDED, "already_fixed": True}}
    (row,) = run.settle("--apply", code=2, record=record)["issues"]
    assert (row["state"], "CONFIRMATION_REQUIRED" in row["reason"]) == ("NOT_CLOSED", True)
    assert run.calls("PATCH") == run.calls("POST") == []
    given = run.write("seen.json", {f"{APP}#5": _confirmation(5)})
    (row,) = run.settle("--apply", "--confirmation", given, record=record)["issues"]
    assert row["state"] == "CLOSED"
    # The settled row reads as what it is: fixed before this run, not by it.
    run.ingest(_issue(5))
    landed = run.write("a.json", record)
    records = {f"{APP}#5": _resolved()}
    receipt = run.converge(records, "--actions", landed, "--post-merge", "pm.json")
    assert receipt["dispositions"][0]["disposition"] == "ALREADY_SATISFIED"


# --- 3: the reference line of an issue that must stay open ------------------------


@pytest.mark.parametrize(
    ("issue", "word"),
    [
        pytest.param(_tracker(9), "Refs", id="nightly"),
        pytest.param(_registry(9), "Refs", id="registry"),
        pytest.param(_issue(9, body=MARKER, by=PUBLISHER), "Refs", id="bot-managed"),
        pytest.param(_issue(9), "Fixes", id="plain-issue"),
    ],
)
def test_friction_3_landing_never_closes_a_kept_open_issue(
    run: Run, issue: dict, word: str
) -> None:
    run.routes({f"repos/{APP}/pulls": [], f"repos/{APP}/issues/9": issue})
    landing = run.ok("pr_landing.py", "--issue", f"{APP}#9")
    assert landing["issue_reference"] == f"{word} {APP}#9"


def test_friction_3_another_pull_request_of_a_tracker_is_no_landing(run: Run) -> None:
    """A tracker lists unrelated findings, so a pull request that references it is no match."""
    pulls = [_pull(7, f"Refs {APP}#9")]
    run.routes({f"repos/{APP}/pulls": pulls, f"repos/{APP}/issues/9": _tracker(9)})
    assert run.ok("pr_landing.py", "--issue", f"{APP}#9")["action"] == "first_pr"


# --- 4: the short name of the issue's own repository -------------------------------


@pytest.mark.parametrize(
    ("text", "closes"),
    [
        ("fix: widen the rule (app#9)", True),
        ("fix: widen the rule (#9)", True),
        ("fix: widen the rule (app#90)", False),
        ("fix: widen the rule (other#9)", False),
        ("fix: widen the rule (my-app#9)", False),
        ("fix: widen the rule (other/app#9)", False),
    ],
)
def test_friction_4_the_short_repository_name_names_the_issue(
    run: Run, text: str, closes: bool
) -> None:
    run.routes(_merged_routes(9, _issue(9), text=text))
    assert (_close(run, "--dry-run").returncode == 0) is closes


def test_friction_4_another_repository_cannot_use_the_short_name(run: Run) -> None:
    routes = _merged_routes(9, _issue(9), text="see app#9")
    moved = (f"repos/{APP}/pulls", "repos/acme/other/pulls")
    other = {key.replace(*moved): value for key, value in routes.items()}
    run.routes({**routes, **other})
    done = run(
        "close_resolved_issue.py",
        *("--issue", f"{APP}#9", "--cluster-id", "c", "--ownership", "CODEBASE"),
        *("--owning-repo", APP, "--change", "x", "--resume", "none", "--dry-run"),
        *("--merged-pr", "https://github.com/acme/other/pull/7"),
        *("--current-code-confirmation", json.dumps(_confirmation(9))),
    )
    assert "closure evidence must name the issue" in done.stderr


# --- 5: the text that reaches the pull request -------------------------------------


def test_friction_5_the_run_prints_the_reference_lines(run: Run) -> None:
    run.ingest(_issue(5), _issue(6), _tracker())
    records = {
        f"{APP}#5": _record(),
        f"{APP}#6": _resolved(),
        f"{APP}#110/118": _record("src/rules.py"),
    }
    given = run.write("verification.json", records)
    argv = ("--issues", "issues.json", "--verification", given, "--output", "plan.json")
    answer = run.ok("converge_run.py", *argv, code=2)
    assert answer["pr_references"] == [f"Fixes {APP}#5", f"Fixes {APP}#6", f"Refs {APP}#110"]


GATE = ("--intent", "converge", "--issues", "issues.json", "--pr", PR)


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("Fixes #5\n\nCloses #110", "fix"),
        ("Closes #5, #110", "fix"),
        ("Fixes #5", "fix: rules\n\nCloses #110"),
    ],
    ids=["body", "composer-list", "commit-message"],
)
def test_friction_5_the_gate_refuses_to_close_a_tracker(run: Run, body: str, message: str) -> None:
    run.ingest(_issue(5), _tracker())
    run.routes(
        {
            f"repos/{APP}/pulls/7": _pull(7, body),
            f"repos/{APP}/pulls/7/commits": [{"commit": {"message": message}}],
        }
    )
    answer = run.ok("open_issues_gate.py", *GATE, code=2)
    assert (answer["chain"], answer["status"]) == (False, "CLOSES_KEPT_OPEN_ISSUE")
    assert answer["closes"] == {f"{APP}#7": [f"{APP}#110"]}
    assert "handoff" not in answer


def test_friction_5_the_gate_reads_an_issue_the_run_did_not_ingest(run: Run) -> None:
    run.ingest(_issue(5))
    routes = {
        f"repos/{APP}/pulls/7": _pull(7, "Fixes #5, closes #84"),
        f"repos/{APP}/pulls/7/commits": [{"commit": {"message": "fix"}}],
    }
    run.routes({**routes, f"repos/{APP}/issues/84": _registry()})
    answer = run.ok("open_issues_gate.py", *GATE, code=2)
    assert answer["closes"] == {f"{APP}#7": [f"{APP}#84"]}
    run.routes(routes)
    answer = run.ok("open_issues_gate.py", *GATE)
    assert answer["chain"] is True
    assert any(f"{APP}#84" in line for line in answer["unchecked_references"])


def test_friction_5_a_correct_pull_request_still_chains(run: Run) -> None:
    run.ingest(_issue(5), _tracker())
    run.routes(
        {
            f"repos/{APP}/pulls/7": _pull(7, f"Fixes #5\n\nRefs {APP}#110"),
            f"repos/{APP}/pulls/7/commits": [{"commit": {"message": "fix"}}],
        }
    )
    answer = run.ok("open_issues_gate.py", *GATE)
    assert answer["chain"] is True
    assert "unchecked_references" not in answer


# --- 6: the TODO.md state is read, not asked for ------------------------------------


def _checkout(run: Run, *, todo: bool, repo: str = APP) -> str:
    path = run.home / "checkout"
    path.mkdir()
    for args in (
        ("init", "-q"),
        ("remote", "add", "origin", f"https://github.com/{repo}.git"),
    ):
        subprocess.run(["git", "-C", str(path), *args], check=True)
    if todo:
        (path / "TODO.md").write_text("# TODO\n", encoding="utf-8")
    return str(path)


@pytest.mark.parametrize(("todo", "action"), [(True, "update"), (False, "skip")])
def test_friction_6_a_checkout_answers_for_its_repository(
    run: Run, todo: bool, action: str
) -> None:
    run.ingest(_issue(5))
    run.converge({f"{APP}#5": _record()}, "--checkout", _checkout(run, todo=todo), code=2)
    (ref,) = run.read("plan.json")["session_refs"]
    assert (ref["repo"], ref["action"]) == (APP, action)


@pytest.mark.parametrize(
    ("answer", "action"),
    [
        ({"path": "TODO.md"}, "todo_update_deferred"),
        (None, "skip"),
        ({"refuse": "Server Error (HTTP 502)"}, "unknown"),
    ],
    ids=["exists", "absent", "unreadable"],
)
def test_friction_6_without_a_checkout_github_answers(
    run: Run, answer: dict | None, action: str
) -> None:
    run.ingest(_issue(5))
    run.routes({f"repos/{APP}/contents/TODO.md": answer} if answer else {})
    run.converge({f"{APP}#5": _record()}, code=2)
    (ref,) = run.read("plan.json")["session_refs"]
    assert (ref["repo"], ref["action"]) == (APP, action)


def test_friction_6_a_bad_checkout_is_a_named_error(run: Run) -> None:
    run.ingest(_issue(5))
    run.write("verification.json", {f"{APP}#5": _record()})
    done = run("converge_run.py", *PLAN, "--checkout", str(run.home))
    assert "BLOCKED: INVALID_CHECKOUT:" in done.stderr
    assert "Traceback" not in done.stderr
