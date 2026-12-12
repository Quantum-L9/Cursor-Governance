"""MQ-f: G34's rules check under a merge queue, plus the queue-file drift check.

Lane spec ``lanes/MQf_G34_UNDER_A_QUEUE.md`` (and its 2026-12-02 amendment). Builder-authored
tests (CTO DIRECTIVE AUDIT-FLOW). Seams: ``L9_STACK_PROBE_FILE`` for the rules inputs,
``L9_MERGE_QUEUE_FILE`` for the committed queue source, and the module's existing functions
(``pr_base``, ``queue_rule``, ``authorization_status``, ``board_verdict``, ``live_head_sha``,
``queue_state``) for everything else. Nothing reaches GitHub.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import merge_gate  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
OTHER = "Quantum-L9/EIE"
PR = "71"
HEAD = "a" * 40
CONTEXTS = ["Lint and Type Check", "Test Suite"]


def _write(path: Path, payload: Any) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.fixture
def queue_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Point the committed queue source at a temp file; returns a setter."""

    def _set(entries: list[dict[str, str]] | None, *, raw: str | None = None) -> Path:
        path = tmp_path / "merge-queue.json"
        if raw is not None:
            path.write_text(raw, encoding="utf-8")
        elif entries is not None:
            _write(path, {"schema": "l9.merge-queue.v1", "queues": entries})
        monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(path))
        return path

    return _set


def _rules(strict: bool, threads: bool = True) -> list[dict[str, Any]]:
    return [
        {
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": strict,
                "required_status_checks": [{"context": c} for c in CONTEXTS],
            },
        },
        {"type": "pull_request", "parameters": {"required_review_thread_resolution": threads}},
        {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}},
    ]


@pytest.fixture
def probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Write one probe entry for REPO#PR; returns a setter taking overrides."""

    def _set(**overrides: Any) -> None:
        entry: dict[str, Any] = {
            "base": "main",
            "merge_queue": True,
            "branch_rules": _rules(strict=False),
            "mergeable_state": "clean",
            "required_statuses": {c: "success" for c in CONTEXTS},
            "unresolved_threads": 0,
        }
        entry.update(overrides)
        path = _write(tmp_path / "probe.json", {f"{REPO}#{PR}": entry})
        monkeypatch.setenv("L9_STACK_PROBE_FILE", str(path))

    return _set


# --- drift: committed file vs live read -----------------------------------------------------


def test_absent_file_is_a_read_failure_that_fails_closed(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(tmp_path / "missing.json"))
    for live in (True, False):
        verdict = ssm.queue_drift(REPO, "main", live)
        assert verdict is not None and verdict[0] == "refuse", verdict


def test_declared_queues_compare_repo_case_insensitively(queue_file) -> None:
    queue_file([{"repo": "quantum-l9/cursor-governance", "base": "main"}])
    assert ssm.queue_drift(REPO, "main", True) is None


@pytest.mark.parametrize(
    "raw",
    [
        "{not json",
        '{"schema": "l9.merge-queue.v1", "queues": {}}',
        '{"schema": "l9.merge-queue.v1", "queues": [{"repo": "x"}]}',
        '{"schema": "other", "queues": []}',
    ],
)
def test_unreadable_file_fails_closed_for_the_merge(queue_file, raw) -> None:
    queue_file(None, raw=raw)
    assert ssm.queue_drift(REPO, "main", True)[0] == "refuse"
    assert ssm.queue_drift(REPO, "main", False)[0] == "refuse"


def test_shipped_queue_file_declares_exactly_the_activated_queues(monkeypatch) -> None:
    # MQ-d activation (decisions OC, MQC-1): the shipped file names this repository's main,
    # plus Quantum-L9/.github main ([M-90] DOTGITHUB-QUEUE-ACTIVATE). An empty list, an extra
    # entry or another base fails.
    monkeypatch.delenv(merge_gate.MERGE_QUEUE_FILE_ENV, raising=False)
    assert merge_gate.load_merge_queues() == frozenset(
        {(REPO.lower(), "main"), ("quantum-l9/.github", "main")}
    )
    assert ssm.queue_drift(REPO, "main", True) is None
    assert ssm.queue_drift(REPO, "release", False) is None


def test_live_queue_with_a_silent_file_refuses(queue_file) -> None:
    queue_file([{"repo": OTHER, "base": "main"}])
    verdict = ssm.queue_drift(REPO, "main", True)
    assert verdict is not None and verdict[0] == "refuse"
    assert "does not declare" in verdict[1]


def test_file_entry_without_a_live_queue_warns(queue_file) -> None:
    queue_file([{"repo": REPO, "base": "main"}])
    verdict = ssm.queue_drift(REPO, "main", False)
    assert verdict is not None and verdict[0] == "warn"


def test_no_queue_and_no_entry_is_no_drift(queue_file) -> None:
    queue_file([])
    assert ssm.queue_drift(REPO, "main", False) is None


def _admission_seams(monkeypatch, *, live_queue: bool) -> list[str]:
    calls: list[str] = []
    rule = {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}} if live_queue else None
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": rule)

    def _auth(repo, pr, head):
        calls.append("auth")
        return {"status": "AUTHORIZED", "head_sha": head}

    monkeypatch.setattr(ssm, "authorization_status", _auth)
    monkeypatch.setattr(ssm, "board_verdict", lambda repo, pr: {"board": "merge", "reason": ""})
    monkeypatch.setattr(ssm, "live_head_sha", lambda repo, pr: HEAD)
    return calls


def test_admission_refuses_a_live_queue_the_file_is_silent_about(
    queue_file, probe, monkeypatch
) -> None:
    queue_file([])
    probe()
    calls = _admission_seams(monkeypatch, live_queue=True)
    record = ssm.admit_for_queue(REPO, PR, HEAD)
    assert record is not None and record["status"] == "MERGE_PENDING", record
    assert record["queue_drift"] == "live-queue-file-silent-or-unreadable"
    assert calls == [], "drift refuses before authorization is consulted"


def test_admission_warns_when_the_file_declares_a_queue_github_lacks(
    queue_file, monkeypatch, capsys
) -> None:
    queue_file([{"repo": REPO, "base": "main"}])
    _admission_seams(monkeypatch, live_queue=False)
    record = ssm.admit_for_queue(REPO, PR, HEAD)
    assert record is not None and "has no merge_queue rule" in record["reason"]
    assert "WARN:" in capsys.readouterr().err


def test_admission_refuses_on_an_unreadable_file_even_without_a_live_queue(
    queue_file, monkeypatch
) -> None:
    queue_file(None, raw="{not json")
    _admission_seams(monkeypatch, live_queue=False)
    record = ssm.admit_for_queue(REPO, PR, HEAD)
    assert record is not None and record["queue_drift"] == "file-unreadable", record


def test_admission_with_agreeing_file_and_green_rules_admits(
    queue_file, probe, monkeypatch
) -> None:
    queue_file([{"repo": REPO, "base": "main"}])
    probe()
    _admission_seams(monkeypatch, live_queue=True)
    assert ssm.admit_for_queue(REPO, PR, HEAD) is None


# --- G34 under a queue ----------------------------------------------------------------------
# The probe entry carries ``merge_queue: true`` and a ``merge_queue`` rule: these are G34's
# answers on a queue base. G34 refuses behind only under a strict policy, so with strict off
# (the runbook turns it off when the queue rule is added) a behind head is not refused.


def test_behind_with_strict_off_is_not_refused_on_a_queue_base(probe) -> None:
    probe(mergeable_state="behind", branch_rules=_rules(strict=False))
    assert ssm.branch_rules_refusal(REPO, PR, HEAD) is None


def test_behind_with_strict_on_is_not_refused_on_a_queue_base(probe) -> None:
    # Corrected 2026-12-03. This test asserted a refusal, assuming the ruleset's
    # strict policy would be turned off when the queue rule was added; on
    # Cursor-Governance it was not, and every green PR behind main was refused
    # while GitHub itself accepted the same PRs into the queue (the operator
    # enqueued #1405-#1413, all behind, from the web UI). The queue builds each
    # merge group on the latest base, so behind is its normal input.
    probe(mergeable_state="behind", branch_rules=_rules(strict=True))
    assert ssm.branch_rules_refusal(REPO, PR, HEAD) is None


def test_strict_behind_still_refuses_where_the_base_has_no_queue(probe) -> None:
    rules = [r for r in _rules(strict=True) if r["type"] != "merge_queue"]
    probe(mergeable_state="behind", branch_rules=rules, merge_queue=False)
    record = ssm.branch_rules_refusal(REPO, PR, HEAD)
    assert record is not None and "behind" in record["reason"]


def test_a_queue_base_still_refuses_a_failed_required_check_when_behind(probe) -> None:
    probe(
        mergeable_state="behind",
        branch_rules=_rules(strict=True),
        required_statuses={"Lint and Type Check": "success", "Test Suite": "failure"},
    )
    record = ssm.branch_rules_refusal(REPO, PR, HEAD)
    assert record is not None and "Test Suite" in record["reason"]
    assert "behind" not in record["reason"]


@pytest.mark.parametrize(
    ("statuses", "word"),
    [
        ({"Lint and Type Check": "success"}, "absent"),
        ({"Lint and Type Check": "success", "Test Suite": "in_progress"}, "in_progress"),
        ({"Lint and Type Check": "success", "Test Suite": "failure"}, "failure"),
    ],
)
def test_required_context_not_success_at_head_refuses_on_a_queue_base(
    probe, statuses, word
) -> None:
    probe(mergeable_state="behind", required_statuses=statuses)
    record = ssm.branch_rules_refusal(REPO, PR, HEAD)
    assert record is not None and record["status"] == "MERGE_PENDING"
    assert "Test Suite" in record["reason"] and word in record["reason"]


def test_unresolved_threads_refuse_on_a_queue_base(probe) -> None:
    probe(unresolved_threads=2)
    record = ssm.branch_rules_refusal(REPO, PR, HEAD)
    assert record is not None and "unresolved review thread" in record["reason"]


def test_unreadable_rules_refuse(tmp_path, monkeypatch) -> None:
    bad = tmp_path / "probe.json"
    bad.write_text("{broken", encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(bad))
    record = ssm.branch_rules_refusal(REPO, PR, HEAD)
    assert record is not None and "could not be read" in record["reason"]


def test_blocked_is_refused_at_queue_admission(queue_file, monkeypatch) -> None:
    """A PR not yet queued that GitHub reports BLOCKED is refused before enqueue (board FIX)."""
    queue_file([{"repo": REPO, "base": "main"}])
    _admission_seams(monkeypatch, live_queue=True)
    monkeypatch.setattr(
        ssm,
        "board_verdict",
        lambda repo, pr: {"board": "fix", "reason": "GitHub reports BLOCKED"},
    )
    record = ssm.admit_for_queue(REPO, PR, HEAD)
    assert record is not None and "BLOCKED" in record["reason"]


def _run_seams(monkeypatch, *, live_queue: bool, rules: Any) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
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
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    rule = {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}} if live_queue else None
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": rule)
    monkeypatch.setattr(ssm, "branch_rules_refusal", rules)
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)

    def _queue(repo, items, **_kw):
        seen["queued"] = items
        return [{"status": "QUEUED", "repo": repo, "pr": int(PR), "granted_head": HEAD}]

    monkeypatch.setattr(ssm, "run_queue", _queue)
    return seen


def test_run_on_a_queue_base_refused_by_the_rules_never_reaches_the_queue(
    queue_file, monkeypatch
) -> None:
    queue_file([{"repo": REPO, "base": "main"}])
    seen = _run_seams(
        monkeypatch,
        live_queue=True,
        rules=lambda repo, pr, head: ssm._pending(repo, pr, head, "base-branch rules not met"),
    )
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    assert code == ssm.MERGE_PENDING_EXIT
    assert "queued" not in seen


def test_run_on_a_queue_base_with_rules_met_hands_the_pr_to_the_queue(
    queue_file, monkeypatch
) -> None:
    queue_file([{"repo": REPO, "base": "main"}])
    seen = _run_seams(monkeypatch, live_queue=True, rules=lambda repo, pr, head: None)
    ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    assert seen["queued"] == [(PR, HEAD)]


# --- the direct path is unchanged ---------------------------------------------------------


def test_direct_path_ignores_blocked_exactly_as_before(probe, monkeypatch) -> None:
    probe(mergeable_state="blocked")

    def _never(repo, pr):
        raise AssertionError("the direct path never reads queue membership")

    monkeypatch.setattr(ssm, "queue_state", _never)
    assert ssm.branch_rules_refusal(REPO, PR, HEAD) is None


def test_direct_run_on_a_non_queue_base_only_warns_on_drift(
    queue_file, monkeypatch, capsys
) -> None:
    queue_file([{"repo": REPO, "base": "main"}])
    monkeypatch.setenv("L9_STACK_SAFE_MERGE_DRY_RUN", "1")
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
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
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)

    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    captured = capsys.readouterr()
    assert code == 0
    assert "WARN:" in captured.err and "does not report" in captured.err

    queue_file([])
    code_again = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    again = capsys.readouterr()
    assert code_again == 0
    assert again.out == captured.out, "drift never changes what the direct path does"
    assert "WARN:" not in again.err


def test_direct_run_refuses_when_the_queue_file_is_unreadable(
    queue_file, monkeypatch, capsys
) -> None:
    queue_file(None, raw="{not json")
    monkeypatch.setenv("L9_STACK_SAFE_MERGE_DRY_RUN", "1")
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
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
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", HEAD])
    captured = capsys.readouterr()
    assert code == ssm.MERGE_PENDING_EXIT
    record, _ = json.JSONDecoder().raw_decode(captured.out.lstrip())
    assert record["status"] == "MERGE_PENDING" and record["queue_drift"] == "file-unreadable"
