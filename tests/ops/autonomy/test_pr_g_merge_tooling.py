"""Lane PR-G (B8): known false positives in the merge and CI tooling.

Witnesses (master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, #1518 head 6d4dfe79,
02-governance-friction-handoff.md and 03-cto-protocol-brief.md):
- ``master-pr-board-numeric-repo-route``: pr_board resolved the Core-required workflow over
  ``repositories/{id}``, which the session proxy refuses, so every queue entry read
  MERGE_PENDING until Quantum-L9/l9-ci-core was attached;
- ``stack-safe-merge-queue-false-refused``: ``stack_safe_merge.py --queue`` reported "REFUSED
  removed from the queue without merging" for #1455@fd600e27, which GitHub shows merged as
  e6b58f2a;
- the Core expense guard's full-suite verdict ``REPO_TEST_FULL`` is Core's gate rule: triage
  says gate_config, owner Quantum-L9/l9-ci-core (relayed by CTO
  session_01FYrDGW2Q8cMDHfRpVvLxCH for PR-G).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))

import ci_triage  # noqa: E402
import core_contract  # noqa: E402
import pr_board  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
CORE = "Quantum-L9/l9-ci-core"
CORE_ID = "1285564308"
WORKFLOW_PATH = ".github/workflows/org-ci.yml"
WORKFLOW_NAME = "Organization CI (Core)"
HEAD = "f" * 40
REFUSAL = "gh: GitHub access to this repository is not enabled for this session. (HTTP 403)"
RUNS = f"repos/{REPO}/actions/runs?head_sha={HEAD}&per_page=100"
NUMERIC = f"repositories/{CORE_ID}/actions/workflows/org-ci.yml"


# --- pr_board: a required workflow is read by name, not by numeric id ------------------------


def _scripted(monkeypatch: pytest.MonkeyPatch, answers: dict[str, Any]) -> list[str]:
    calls: list[str] = []

    def fake_gh(args: list[str]) -> Any:
        endpoint = args[1]
        calls.append(endpoint)
        if endpoint not in answers:
            raise RuntimeError(REFUSAL)
        return answers[endpoint]

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    return calls


def _run(name: str, path: str) -> dict[str, Any]:
    return {"name": name, "path": path, "check_suite_id": 1}


def test_a_core_workflow_resolves_by_name_from_the_heads_own_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Core is not attached: repos/{core} and the numeric route are both refused.
    calls = _scripted(
        monkeypatch,
        {
            f"repos/{REPO}": {"id": 1},
            RUNS: {"workflow_runs": [_run(WORKFLOW_NAME, WORKFLOW_PATH), _run("CI", "ci.yml")]},
        },
    )
    names, unresolved = pr_board.resolve_workflow_names(
        REPO, [{"path": WORKFLOW_PATH, "repository_id": CORE_ID}], HEAD
    )
    assert names == {WORKFLOW_PATH: WORKFLOW_NAME}
    assert unresolved == {}
    assert NUMERIC not in calls


def test_a_run_path_with_a_ref_suffix_still_matches(monkeypatch: pytest.MonkeyPatch) -> None:
    _scripted(
        monkeypatch,
        {
            f"repos/{REPO}": {"id": 1},
            RUNS: {
                "workflow_runs": [
                    _run(WORKFLOW_NAME, f"{CORE}/.github/workflows/org-ci.yml@refs/heads/main")
                ]
            },
        },
    )
    names, _ = pr_board.resolve_workflow_names(
        REPO, [{"path": WORKFLOW_PATH, "repository_id": CORE_ID}], HEAD
    )
    assert names == {WORKFLOW_PATH: WORKFLOW_NAME}


def test_an_ambiguous_file_name_falls_back_to_the_recorded_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _scripted(
        monkeypatch,
        {
            f"repos/{REPO}": {"id": 1},
            RUNS: {
                "workflow_runs": [
                    _run(WORKFLOW_NAME, WORKFLOW_PATH),
                    _run("Local org-ci", WORKFLOW_PATH),
                ]
            },
        },
    )
    names, unresolved = pr_board.resolve_workflow_names(
        REPO, [{"path": WORKFLOW_PATH, "repository_id": CORE_ID}], HEAD
    )
    assert names == {}
    assert unresolved[WORKFLOW_PATH].startswith(NUMERIC)
    assert "403" in unresolved[WORKFLOW_PATH]


def test_without_a_head_the_numeric_route_and_its_reason_are_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _scripted(monkeypatch, {f"repos/{REPO}": {"id": 1}})
    names, unresolved = pr_board.resolve_workflow_names(
        REPO, [{"path": WORKFLOW_PATH, "repository_id": CORE_ID}]
    )
    assert names == {}
    assert unresolved[WORKFLOW_PATH].startswith(NUMERIC)
    assert RUNS not in calls


# --- stack_safe_merge --queue: re-read the merge before reporting an eject -------------------


@pytest.fixture
def _offline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(ssm, "_unbound_ledger_path", lambda: tmp_path / ssm.UNBOUND_LEDGER_NAME)
    monkeypatch.setattr(
        ssm,
        "queue_state",
        lambda *_a, **_k: {"queued": False, "head": HEAD, "armed": False, "merged": False},
    )


MERGE_COMMIT = "e6b58f2a" + "0" * 32


@pytest.mark.usefixtures("_offline")
def test_a_queue_exit_that_merged_is_reported_merged_not_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ssm,
        "merged_state",
        lambda repo, pr: {
            "merged": True,
            "merge_commit_sha": MERGE_COMMIT,
            "merged_by": "github-merge-queue",
            "head": HEAD,
        },
    )
    outcome = ssm.watch_step(REPO, "1455", HEAD)
    assert outcome is not None and outcome["status"] == "MERGED", outcome
    assert outcome["merge_commit_sha"] == MERGE_COMMIT
    assert ssm.queue_status_line([outcome]).startswith("MERGED") or "REFUSED" not in (
        ssm.queue_status_line([outcome])
    )


@pytest.mark.usefixtures("_offline")
def test_a_queue_exit_that_did_not_merge_is_still_ejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ssm,
        "merged_state",
        lambda repo, pr: {"merged": False, "merge_commit_sha": None, "head": HEAD},
    )
    outcome = ssm.watch_step(REPO, "1455", HEAD)
    assert outcome is not None and outcome["status"] == "EJECTED", outcome


@pytest.mark.usefixtures("_offline")
def test_an_unreadable_re_read_is_still_ejected_and_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(repo: str, pr: str) -> dict[str, Any]:
        raise RuntimeError("HTTP 502")

    monkeypatch.setattr(ssm, "merged_state", broken)
    outcome = ssm.watch_step(REPO, "1455", HEAD)
    assert outcome is not None and outcome["status"] == "EJECTED", outcome
    assert "HTTP 502" in outcome["reason"]


@pytest.mark.usefixtures("_offline")
def test_a_merge_of_another_head_is_never_certified(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        ssm,
        "merged_state",
        lambda repo, pr: {"merged": True, "merge_commit_sha": MERGE_COMMIT, "head": "b" * 40},
    )
    outcome = ssm.watch_step(REPO, "1455", HEAD)
    assert outcome is not None and outcome["status"] != "MERGED", outcome


# --- ci_triage: the Core expense guard's full-suite verdict ----------------------------------

GUARD_LOG = (
    "2026-12-06T17:54:56.5910437Z static judge is not a hosted test receipt\n"
    "2026-12-06T17:54:56.5916642Z REPO_TEST_FULL make test runs the whole repository suite\n"
    "2026-12-06T17:54:56.5925329Z suite_pass=false\n"
    "2026-12-06T17:54:56.6000000Z ##[error]Process completed with exit code 1.\n"
)


def _fetch_for(log: str, files: list[str]) -> Any:
    """REST payloads for PR #7 whose one failing check is Core's Analyze, read from its log."""
    run = {
        "id": 23,
        "name": core_contract.required_check_name(),
        "status": "completed",
        "conclusion": "failure",
        "app": {"slug": "github-actions"},
        "details_url": f"https://github.com/{REPO}/actions/runs/1/job/23",
        "output": {"title": None, "summary": None, "text": None},
    }
    fixture: dict[str, Any] = {
        f"repos/{REPO}/pulls/7": {
            "number": 7,
            "head": {"sha": HEAD, "ref": "feature"},
            "base": {"sha": "b" * 40, "ref": "main"},
        },
        f"repos/{REPO}/pulls/7/files?per_page=100&page=1": [{"filename": f} for f in files],
        f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100": {
            "total_count": 1,
            "check_runs": [run],
        },
        f"repos/{REPO}/branches/main": {"name": "main", "commit": {"sha": "b" * 40}},
        f"repos/{REPO}/commits/{'b' * 40}/check-runs?per_page=100": {
            "total_count": 0,
            "check_runs": [],
        },
        f"repos/{REPO}/check-runs/23/annotations?per_page=100": [],
        f"repos/{REPO}/actions/jobs/23/logs": log,
    }
    return ci_triage.fixture_fetch(fixture)


def test_repo_test_full_is_gate_config_owned_by_core() -> None:
    doc = ci_triage.classify(REPO, 7, fetch=_fetch_for(GUARD_LOG, ["Makefile"]))
    [check] = doc["checks"]
    assert check["verdict"] == "gate_config", check
    assert check["evidence"].startswith("REPO_TEST_FULL")
    assert check["owner_hint"] == "Quantum-L9/l9-ci-core"


def test_unknown_script_keeps_its_owner_routing() -> None:
    log = GUARD_LOG.replace("REPO_TEST_FULL make test", "UNKNOWN_SCRIPT pytest selection")
    doc = ci_triage.classify(REPO, 7, fetch=_fetch_for(log, []))
    [check] = doc["checks"]
    assert check["verdict"] == "gate_config"
    assert check["owner_hint"] != "Quantum-L9/l9-ci-core"
