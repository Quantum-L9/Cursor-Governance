"""SAFE-MERGE-FIX-FIRST: the merge tool never merges over a pending or failing check.

Defect (2026-12-12): ``stack_safe_merge.py --run`` merged #2037 into a stack base while its
Test Suite check was still in_progress. GitHub reported ``unstable``, the base required no
check, so ``branch_rules_refusal`` had nothing to judge and the tool merged. FIX-FIRST
(operator directive 2026-12-08): never merge over a pending or failing check, required or
not. ``pr_board.decide`` applies the same classification, so the board and the executor
agree (``ops/autonomy/fix_first_checks.py``).

Check runs are faked at the ``_check_identity_states`` seam (the FIX-FIRST reader of
``commits/{sha}/check-runs`` and ``/status``); nothing here reads GitHub.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))

import fix_first_checks  # noqa: E402
import pr_board  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = "2037"
HEAD = "a" * 40

BLOCKING = {
    "queued": "running",
    "in_progress": "running",
    "pending": "running",
    "failure": "failed",
    "cancelled": "failed",
    "timed_out": "failed",
}
PASSING = ["success", "skipped", "neutral"]


@pytest.fixture(autouse=True)
def _no_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)


def _fake_checks(monkeypatch: pytest.MonkeyPatch, states: dict[str, str]) -> list[str]:
    reads: list[str] = []

    def _states(repo: str, sha: str) -> dict[str, str]:
        reads.append(sha)
        return dict(states)

    monkeypatch.setattr(ssm, "_check_identity_states", _states)
    return reads


# --- the shared classification ------------------------------------------------------------


@pytest.mark.parametrize("state", PASSING)
def test_classify_passes_success_skipped_neutral(state: str) -> None:
    assert fix_first_checks.classify(state) == fix_first_checks.PASS
    assert fix_first_checks.classify(state.upper()) == fix_first_checks.PASS


@pytest.mark.parametrize(("state", "kind"), sorted(BLOCKING.items()))
def test_classify_blocks_running_and_failed(state: str, kind: str) -> None:
    expected = fix_first_checks.RUNNING_VERDICT if kind == "running" else fix_first_checks.FAIL
    assert fix_first_checks.classify(state) == expected


@pytest.mark.parametrize("state", ["", None, "completed", "something-new"])
def test_unknown_state_fails_never_passes(state: object) -> None:
    assert fix_first_checks.classify(state) == fix_first_checks.FAIL


# --- fix_first_refusal over faked check runs ----------------------------------------------


@pytest.mark.parametrize(("state", "kind"), sorted(BLOCKING.items()))
def test_a_blocking_check_refuses_and_names_the_check(monkeypatch, state: str, kind: str) -> None:
    reads = _fake_checks(monkeypatch, {"Lint and Type Check": "success", "Test Suite": state})
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert reads == [HEAD], "the checks are read at the live head"
    assert record is not None and record["status"] == "MERGE_PENDING"
    assert f"Test Suite ({state})" in record["reason"]
    assert "Lint and Type Check" not in record["reason"]
    field = "checks_running" if kind == "running" else "checks_failing"
    assert record[field] == [f"Test Suite ({state})"]


def test_all_success_passes(monkeypatch) -> None:
    _fake_checks(monkeypatch, {"Lint and Type Check": "success", "Test Suite": "success"})
    assert ssm.fix_first_refusal(REPO, PR, HEAD) is None


@pytest.mark.parametrize("state", ["skipped", "neutral"])
def test_skipped_and_neutral_do_not_block(monkeypatch, state: str) -> None:
    _fake_checks(monkeypatch, {"Test Suite": "success", "optional-scan": state})
    assert ssm.fix_first_refusal(REPO, PR, HEAD) is None


def test_every_blocking_check_is_named(monkeypatch) -> None:
    _fake_checks(
        monkeypatch,
        {"Test Suite": "in_progress", "lint": "failure", "scan": "cancelled", "docs": "skipped"},
    )
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert record is not None
    for label in ("Test Suite (in_progress)", "lint (failure)", "scan (cancelled)"):
        assert label in record["reason"], record["reason"]
    assert "docs" not in record["reason"]


def test_unreadable_checks_refuse(monkeypatch) -> None:
    def _broken(repo: str, sha: str) -> dict[str, str]:
        raise RuntimeError("gh: Server Error (HTTP 502)")

    monkeypatch.setattr(ssm, "_check_identity_states", _broken)
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert record is not None and record["status"] == "MERGE_PENDING"
    assert "could not be read" in record["reason"]


# --- the latest run per (name, app) counts (review #2042; master M-ANS-CG-272) ----------
# A newer run of the same name from the same app supersedes the older one; a same-named
# run from another app, or a commit status, is its own identity and never masks a failure.

ACTIONS = "github-actions"


def _run(
    run_id: int,
    name: str,
    status: str,
    conclusion: str | None = None,
    *,
    app: str = ACTIONS,
    suite: int = 10,
) -> dict:
    return {
        "id": run_id,
        "name": name,
        "status": status,
        "conclusion": conclusion,
        "app": {"slug": app},
        "check_suite": {"id": suite},
    }


def _fake_rest(monkeypatch: pytest.MonkeyPatch, runs: list[dict], statuses: list[dict]) -> None:
    def _pages(path: str, key: str | None = None) -> list[Any]:
        if path.endswith("/check-runs"):
            return list(runs)
        if path.endswith("/status"):
            return list(statuses)
        raise AssertionError(f"unexpected read {path}")

    monkeypatch.setattr(ssm, "_rest_pages", _pages)


def test_a_passing_status_does_not_mask_a_running_check_run(monkeypatch) -> None:
    _fake_rest(
        monkeypatch,
        runs=[_run(1, "Test Suite", "in_progress")],
        statuses=[{"context": "Test Suite", "state": "success"}],
    )
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert record is not None, "a green commit status hid a running check run"
    assert f"Test Suite [app {ACTIONS}] (in_progress)" in record["reason"]


def test_2057_superseded_cancelled_duplicate_does_not_block(monkeypatch) -> None:
    # (1) #2057: two `pr / body` runs at one head, the older cancelled duplicate superseded
    # by a newer success of the same name and app (runs 150519461653 then 150519471847,
    # different check suites). Only the latest counts.
    _fake_rest(
        monkeypatch,
        runs=[
            _run(150519461653, "pr / body", "completed", "cancelled", suite=132303368273),
            _run(150519471847, "pr / body", "completed", "success", suite=132303371111),
            _run(150519400000, "Test Suite", "completed", "success"),
        ],
        statuses=[],
    )
    assert ssm.fix_first_refusal(REPO, PR, HEAD) is None


def test_an_older_success_then_a_newer_failure_refuses(monkeypatch) -> None:
    # (2) same name and app: the newer failure is the latest run.
    _fake_rest(
        monkeypatch,
        runs=[
            _run(1, "lint", "completed", "success"),
            _run(2, "lint", "completed", "failure"),
        ],
        statuses=[],
    )
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert record is not None
    assert "lint (failure)" in record["reason"]


def test_the_same_name_from_another_app_never_masks_a_failure(monkeypatch) -> None:
    # (3) a newer green run of the same name from a different app is its own identity.
    _fake_rest(
        monkeypatch,
        runs=[
            _run(1, "lint", "completed", "failure", app=ACTIONS),
            _run(2, "lint", "completed", "success", app="other-ci"),
        ],
        statuses=[],
    )
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert record is not None, "a same-named green run from another app hid a failure"
    assert f"lint [app {ACTIONS}] (failure)" in record["reason"]


@pytest.mark.parametrize(
    ("status", "conclusion", "label"),
    [
        ("in_progress", None, "in_progress"),
        ("queued", None, "queued"),
        ("completed", "cancelled", "cancelled"),
        ("completed", "timed_out", "timed_out"),
    ],
)
def test_a_latest_run_that_is_pending_or_cancelled_refuses(
    monkeypatch, status: str, conclusion: str | None, label: str
) -> None:
    # (4) an older success never excuses the latest run.
    _fake_rest(
        monkeypatch,
        runs=[
            _run(1, "pr / body", "completed", "success"),
            _run(2, "pr / body", status, conclusion),
        ],
        statuses=[],
    )
    record = ssm.fix_first_refusal(REPO, PR, HEAD)
    assert record is not None
    assert f"pr / body ({label})" in record["reason"]


# --- the #2037 regression, through --run --------------------------------------------------


def _run_seams(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """A granted leaf PR on a stack base that requires no check (``branch_rules_refusal``
    has nothing to judge there and returns None, as it did for #2037)."""
    calls = {"execute": 0}
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        ssm, "long_lived_head", lambda repo, pr, head: {"long_lived": False, "reasons": []}
    )
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [])
    monkeypatch.setattr(ssm, "dead_base", lambda repo, pr, long_lived_bases=(): None)
    monkeypatch.setattr(
        ssm,
        "authorization_status",
        lambda repo, pr, head: {"status": "AUTHORIZED", "head_sha": HEAD},
    )
    monkeypatch.setattr(ssm, "branch_rules_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "merge_precondition", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "agent/stack/base")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)

    def _execute(selection: Any, delete_branch: bool, head_sha: str = "") -> int:
        calls["execute"] += 1
        return 0

    monkeypatch.setattr(ssm, "_execute", _execute)
    return calls


def test_2037_stack_base_with_no_required_checks_and_a_running_check_is_refused(
    monkeypatch, capsys
) -> None:
    calls = _run_seams(monkeypatch)
    _fake_checks(monkeypatch, {"Lint and Type Check": "success", "Test Suite": "in_progress"})
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    captured = capsys.readouterr()
    assert code == ssm.MERGE_PENDING_EXIT == 3
    assert calls["execute"] == 0, "no merge transport may run over a running check"
    record, _ = json.JSONDecoder().raw_decode(captured.out.lstrip())
    assert record["status"] == "MERGE_PENDING"
    assert "Test Suite (in_progress)" in record["reason"]
    assert "MERGE_PENDING" in captured.err


@pytest.mark.parametrize("state", ["failure", "cancelled", "timed_out", "queued"])
def test_run_refuses_any_blocking_check(monkeypatch, capsys, state: str) -> None:
    calls = _run_seams(monkeypatch)
    _fake_checks(monkeypatch, {"Test Suite": state})
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    capsys.readouterr()
    assert code == ssm.MERGE_PENDING_EXIT
    assert calls["execute"] == 0


@pytest.mark.parametrize("extra", ["success", "skipped", "neutral"])
def test_run_reaches_the_merge_when_every_check_passes(monkeypatch, capsys, extra: str) -> None:
    calls = _run_seams(monkeypatch)
    _fake_checks(monkeypatch, {"Test Suite": "success", "optional": extra})
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    capsys.readouterr()
    assert code != ssm.MERGE_PENDING_EXIT
    assert calls["execute"] == 1


# --- the board agrees with the executor ---------------------------------------------------


def _board(state: str, merge_state: str) -> str:
    status = state.upper()
    node: dict[str, Any] = (
        {"name": "Test Suite", "status": status}
        if fix_first_checks.classify(state) == fix_first_checks.RUNNING_VERDICT
        else {"name": "Test Suite", "conclusion": status}
    )
    facts = {
        "view": {
            "number": int(PR),
            "headRefName": "fix/leaf",
            "baseRefName": "agent/stack/base",
            "mergeable": "MERGEABLE",
            "mergeStateStatus": merge_state,
            "reviewDecision": "",
            "statusCheckRollup": [node],
            "reviewThreads": {"nodes": []},
        },
        "required": [],
        "strict": False,
        "conflicted_paths": [],
    }
    return pr_board.decide(facts)["board"]


@pytest.mark.parametrize(("state", "kind"), sorted(BLOCKING.items()))
def test_board_never_says_merge_where_the_executor_refuses(
    monkeypatch, state: str, kind: str
) -> None:
    _fake_checks(monkeypatch, {"Test Suite": state})
    assert ssm.fix_first_refusal(REPO, PR, HEAD) is not None
    board = _board(state, "UNSTABLE")
    assert board == (pr_board.WAIT if kind == "running" else pr_board.FIX)


@pytest.mark.parametrize("state", PASSING)
def test_board_merges_where_the_executor_passes(monkeypatch, state: str) -> None:
    _fake_checks(monkeypatch, {"Test Suite": state})
    assert ssm.fix_first_refusal(REPO, PR, HEAD) is None
    assert _board(state, "CLEAN") == pr_board.MERGE
