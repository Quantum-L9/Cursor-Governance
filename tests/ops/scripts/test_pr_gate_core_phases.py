"""Publication does not replay Core phases; repair-guard and first-pass yield stay.

The local gate keeps the reader wave and publication protections. Hosted Core
owns test selection. These tests pin that `run_pr_gate.sh` does not call
`_gate_run_core_phases` and does not run the Core phase sequence, and they keep
the repair guard before a second repair publish plus the first-pass-yield
measurement.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
GATE = REPO / "ops" / "scripts" / "run_pr_gate.sh"
OPEN_PR = REPO / "ops" / "scripts" / "open_pr_after_gate.sh"
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import pr_board  # noqa: E402


def test_publication_does_not_replay_core_phases() -> None:
    text = GATE.read_text(encoding="utf-8")
    assert "_gate_run_core_phases" not in text
    assert "core phase: make" not in text
    assert "# >>> core-phases" not in text
    assert "make setup" not in text
    wave_end = text.index('echo "FAIL: reader wave had a failing job"')
    mypy = text.index("mypy: advisory on PR gate")
    receipt = text.rindex("_gate_write_receipt pass")
    assert wave_end < mypy < receipt
    between = text[wave_end:mypy]
    assert "setup" not in between
    assert "test-fast" not in between
    assert "_gate_run_core_phases" not in between


def test_the_repair_guard_runs_before_the_push_on_an_open_pr_only() -> None:
    text = OPEN_PR.read_text(encoding="utf-8")
    guard = text.index("--repair-guard")
    push = text.index("\n_push_with_bounded_recover\n")
    assert guard < push
    block = text[text.rindex("if [[", 0, guard) : push]
    assert '"$pr_identity" == "open"' in block
    # The guard runs the board shipped with this script: $GOV_ROOT can be an older
    # clone whose pr_board.py has no --repair-guard.
    assert '"$SCRIPT_DIR/../autonomy/pr_board.py"' in block
    assert "$GOV_ROOT/ops/autonomy/pr_board.py" not in block


# --- pr_board: first-pass yield and the repair guard --------------------------

REQUIRED = ["Analyze", "Lint"]


def _install(monkeypatch: pytest.MonkeyPatch, heads: list[tuple[str, dict[str, str]]]) -> None:
    """Stub GitHub: commits in order, each with its required-check states."""
    runs = {
        sha: [
            {"name": name, "status": "completed", "conclusion": state.lower()}
            for name, state in states.items()
        ]
        for sha, states in heads
    }

    def gh_json(args: list[str]) -> Any:
        path = args[-1]
        if path.endswith("/commits?per_page=100&page=1"):
            return [{"sha": sha} for sha, _ in heads]
        if "/pulls/" in path:
            return {"base": {"ref": "main", "repo": {"default_branch": "main"}}}
        raise AssertionError(path)

    monkeypatch.setattr(pr_board, "_gh_json", gh_json)
    monkeypatch.setattr(pr_board, "required_checks", lambda repo, branch: (REQUIRED, False))
    monkeypatch.setattr(pr_board, "_rest_check_runs", lambda repo, sha: runs.get(sha, []))


GREEN = {"Analyze": "SUCCESS", "Lint": "SUCCESS"}
RED = {"Analyze": "FAILURE", "Lint": "SUCCESS"}


def test_first_pass_yield_counts_only_completed_initial_ci(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outcomes = {
        "1": [("a1", GREEN)],
        "2": [("b1", RED), ("b2", RED), ("b3", GREEN)],
        "3": [("c1", {"Analyze": "CANCELLED", "Lint": "SUCCESS"}), ("c2", GREEN)],
        # Codex P2 on #2058: a red check beside a cancelled one is still incomplete.
        "5": [("e1", {"Analyze": "FAILURE", "Lint": "CANCELLED"}), ("e2", GREEN)],
        "4": [("d0", {}), ("d1", GREEN), ("d2", GREEN)],
    }

    def first_pass(repo: str, pr: str) -> dict[str, Any]:
        _install(monkeypatch, outcomes[pr])
        return original(repo, pr)

    original = pr_board.pr_first_pass
    monkeypatch.setattr(pr_board, "pr_first_pass", first_pass)
    report = pr_board.first_pass_yield("o/r", ["1", "2", "3", "4", "5"])
    by_pr = {r["pr"]: r for r in report["prs"]}
    assert by_pr[1]["initial"] == "pass"
    assert by_pr[2]["initial"] == "fail" and by_pr[2]["failing"] == ["Analyze"]
    assert by_pr[2]["repair_publishes"] == 2
    # A cancelled initial run was superseded: incomplete, not a failure.
    assert by_pr[3]["initial"] == "incomplete"
    # A head with no required check is not a CI'd head; a base merge onto a green
    # head is not a repair.
    assert by_pr[4]["initial"] == "pass" and by_pr[4]["ci_heads"] == 2
    assert by_pr[4]["repair_publishes"] == 0
    assert by_pr[5]["initial"] == "incomplete" and by_pr[5]["failing"] == ["Analyze"]
    # The red head was still followed by a repair publish.
    assert by_pr[5]["repair_publishes"] == 1
    assert report["completed_initial_required_ci"] == 3
    assert report["passed_initial_required_ci"] == 2
    assert report["first_pass_yield"] == round(2 / 3, 4)
    # PR 2's two repairs plus PR 5's one.
    assert report["repair_publishes_total"] == 3


def test_first_pass_yield_with_nothing_completed_is_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install(monkeypatch, [])
    report = pr_board.first_pass_yield("o/r", ["9"])
    assert report["first_pass_yield"] is None
    assert report["prs"][0]["initial"] == "none"


def _intent(tmp_path: Path, head: str, diagnosis: str | None) -> Path:
    doc: dict[str, Any] = {"schema": "l9.pr_intent.v1", "head": head[:12]}
    if diagnosis is not None:
        doc["causal_diagnosis"] = diagnosis
    path = tmp_path / "pr-intent.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


HEAD = "f" * 40
DIAGNOSIS = "Analyze fails because test_x reads a stale generated receipt; regenerate it"


@pytest.mark.parametrize(
    ("heads", "expected"),
    [
        ([], pr_board.GUARD_OK),
        ([("a1", GREEN)], pr_board.GUARD_OK),
        ([("a1", RED)], pr_board.GUARD_OK),
        ([("a1", RED), ("a2", GREEN)], pr_board.GUARD_OK),
        ([("a1", RED), ("a2", RED)], pr_board.GUARD_REFUSE),
    ],
)
def test_the_repair_guard_refuses_only_a_second_repair_without_diagnosis(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    heads: list[tuple[str, dict[str, str]]],
    expected: int,
) -> None:
    _install(monkeypatch, heads)
    rc, message = pr_board.repair_guard("o/r", "5", HEAD, _intent(tmp_path, HEAD, None))
    assert rc == expected, message


@pytest.mark.parametrize(
    ("head", "diagnosis", "expected"),
    [
        (HEAD, DIAGNOSIS, pr_board.GUARD_OK),
        # Bound to another head: the diagnosis does not describe this publish.
        ("e" * 40, DIAGNOSIS, pr_board.GUARD_REFUSE),
        # Too short to be a diagnosis.
        (HEAD, "Analyze flaky", pr_board.GUARD_REFUSE),
        # Long, but names no red required check.
        (HEAD, "fixed it by changing a few things in the scripts directory", 3),
    ],
)
def test_a_head_bound_diagnosis_naming_the_red_check_admits_the_repair(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, head: str, diagnosis: str, expected: int
) -> None:
    _install(monkeypatch, [("a1", RED), ("a2", RED)])
    intent = _intent(tmp_path, head, diagnosis)
    rc, message = pr_board.repair_guard("o/r", "5", HEAD, intent)
    assert rc == expected, message


def test_unreadable_telemetry_fails_closed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def broken(args: list[str]) -> Any:
        raise RuntimeError("HTTP 502")

    monkeypatch.setattr(pr_board, "_gh_json", broken)
    rc, message = pr_board.repair_guard("o/r", "5", HEAD, _intent(tmp_path, HEAD, DIAGNOSIS))
    assert rc == pr_board.GUARD_TELEMETRY
    assert "HTTP 502" in message
