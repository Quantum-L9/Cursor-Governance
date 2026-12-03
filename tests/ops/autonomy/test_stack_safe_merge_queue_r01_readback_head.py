"""R01 (outside re-audit round 2, #1332): the final merge readback must bind the observed head.

Auditor-authored red test (decision TEST-FIRST / ONE-PR). Builders must not edit this file.

``watch_step`` / ``withdraw`` certify a queue entry MERGED through ``_merged_record``, which reads
``repos/{repo}/pulls/{pr}`` back over REST. ``merged_state`` drops ``head.sha`` from that response,
so a final readback reporting ``merged=true`` at head B with a valid merge commit certifies a merge
of the granted head A. Closure (FINDINGS.md R01): validate head and merge commit against one
coherent final observed response; never certify a missing or contradictory final head.

The REST stub sits at the adapter boundary (``_gh_rest_json``), not at ``merged_state``, so the
test does not presuppose where the fix lives. This is a defensive contradictory-provider-evidence
witness, not a claim that GitHub normally changes a merged PR's head.
"""

from __future__ import annotations

import sys
import urllib.parse
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = "53"
A = "a" * 40
B = "b" * 40
MERGE_COMMIT = "e" * 40


@pytest.fixture(autouse=True)
def _offline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(ssm, "_unbound_ledger_path", lambda: tmp_path / ssm.UNBOUND_LEDGER_NAME)


def _final_pull(monkeypatch: pytest.MonkeyPatch, head: dict[str, Any] | None) -> None:
    """REST ``pulls/{n}``: merged, real-looking merge commit, and the given ``head`` object."""

    def _get(path: str) -> Any:
        if urllib.parse.urlsplit(path).path == f"repos/{REPO}/pulls/{PR}":
            view: dict[str, Any] = {
                "merged": True,
                "state": "closed",
                "merge_commit_sha": MERGE_COMMIT,
                "merged_by": {"login": "operator"},
            }
            if head is not None:
                view["head"] = head
            return view
        raise RuntimeError(f"unexpected REST path {path}")

    monkeypatch.setattr(ssm, "_gh_rest_json", _get)


def _merged_at_granted_head(monkeypatch: pytest.MonkeyPatch) -> None:
    """First observation: merged at the granted head A."""
    monkeypatch.setattr(
        ssm,
        "queue_state",
        lambda *_a, **_k: {"queued": False, "head": A, "armed": False, "merged": True},
    )


def test_watch_final_readback_of_another_head_is_not_certified(monkeypatch) -> None:
    _merged_at_granted_head(monkeypatch)
    _final_pull(monkeypatch, {"sha": B})
    outcome = ssm.watch_step(REPO, PR, A)
    assert outcome is not None
    assert outcome["status"] != "MERGED", outcome
    assert not outcome.get("merge_commit_sha"), outcome


def test_watch_final_readback_without_a_head_is_not_certified(monkeypatch) -> None:
    _merged_at_granted_head(monkeypatch)
    _final_pull(monkeypatch, None)
    outcome = ssm.watch_step(REPO, PR, A)
    assert outcome is not None
    assert outcome["status"] != "MERGED", outcome
    assert not outcome.get("merge_commit_sha"), outcome


def test_withdraw_final_readback_of_another_head_is_not_certified(monkeypatch) -> None:
    _merged_at_granted_head(monkeypatch)
    monkeypatch.setattr(ssm, "dequeue_call", lambda *_a, **_k: None)
    monkeypatch.setattr(ssm, "disarm_call", lambda *_a, **_k: None)
    _final_pull(monkeypatch, {"sha": B})
    outcome = ssm.withdraw(REPO, PR, A, "head moved while queued")
    assert outcome["status"] != "MERGED", outcome
    assert not outcome.get("merge_commit_sha"), outcome


def test_final_readback_of_the_granted_head_stays_merged(monkeypatch) -> None:  # control
    _merged_at_granted_head(monkeypatch)
    _final_pull(monkeypatch, {"sha": A})
    outcome = ssm.watch_step(REPO, PR, A)
    assert outcome is not None and outcome["status"] == "MERGED", outcome
    assert outcome["granted_head"] == A
    assert outcome["merge_commit_sha"] == MERGE_COMMIT
