"""R02-R04 (outside re-audit round 2, #1338): a queue landing is certified only on one bound row.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

``cto_land._certified_merge`` @ a1841b89, queue shape:

- R02: the repository may be missing on both the envelope and the row (``require_repo=False``).
- R03: ``granted_head`` is read first, so a contradictory ``head_sha`` on the same row is ignored.
- R04: rows are filtered to the matching valid ones before counting, so a second row for the same
  PR at another head is silently dropped instead of making the receipt inconsistent.

Each case must end MERGE_UNVERIFIED with no merge commit. The executor is the in-process ``Runner``
fake; the gate allows. A valid producer envelope stays MERGED (control).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_land  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
SHA = "a" * 40
OTHER = "c" * 40
MERGE_SHA = "b" * 40


def _runner(stdout: str):
    def run(argv: list[str]) -> tuple[int, str, str]:
        return 0, stdout, ""

    return run


def _land(record: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    return cto_land.land(
        REPO, "7", SHA, gate=lambda command: None, runner=_runner(json.dumps(record))
    )


def _row(**fields: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "status": "MERGED",
        "repo": REPO,
        "pr": 7,
        "granted_head": SHA,
        "merge_commit_sha": MERGE_SHA,
        "merged_by": "operator",
    }
    row.update(fields)
    return row


def _unverified(record: dict[str, Any]) -> None:
    rc, out = _land(record)
    assert rc == cto_land.MERGE_UNVERIFIED_EXIT, out
    assert out["status"] == "MERGE_UNVERIFIED", out
    assert out["merge_commit_sha"] is None, out


def test_r02_queue_without_repo_on_envelope_or_row_is_not_merged() -> None:
    row = _row()
    del row["repo"]
    _unverified({"queue": [row]})


def test_r03_granted_head_does_not_mask_a_contradictory_head_sha() -> None:
    _unverified({"repo": REPO, "queue": [_row(head_sha=OTHER)]})


def test_r04_a_second_row_for_the_pr_at_another_head_is_not_dropped() -> None:
    _unverified(
        {
            "repo": REPO,
            "queue": [_row(), _row(granted_head=OTHER, status="UNBOUND_QUEUE_ENTRY")],
        }
    )


def test_r04_a_second_merged_row_for_the_pr_at_another_head_is_not_dropped() -> None:
    _unverified({"repo": REPO, "queue": [_row(), _row(granted_head=OTHER)]})


def test_one_bound_row_in_a_producer_envelope_is_merged() -> None:  # control
    rc, out = _land({"repo": REPO, "queue": [_row()]})
    assert rc == 0, out
    assert out["status"] == "MERGED"
    assert out["merge_commit_sha"] == MERGE_SHA
