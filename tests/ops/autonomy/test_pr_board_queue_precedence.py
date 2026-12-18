"""MQ-e acceptance, audit finding F1 on #1322: a queue wait never hides a fixable blocker.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQe_QUEUE_AWARE_PUBLISH_AND_BOARD.md, item 3 ("under a merge queue, BEHIND is wait, not fix").

Item 3 replaces the BEHIND catch-up with a wait, because the queue rebuilds the merge group. It
does not make BEHIND outrank the blockers GitHub will not merge through: an unresolved review
thread, CHANGES_REQUESTED, a draft, or a failing required check. A queue admits none of those
PRs, so a ``wait`` there never ends: the false wait MQ-e exists to remove. On a plain base the
same PR is ``fix`` today and stays ``fix``.

Every case goes through the live path (``board_for``) with GitHub replaced by a scripted
``pr_board._gh_json``, the seam ``test_pr_board.py`` uses; the queue is a ``merge_queue`` rule on
the base, read live.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import pr_board  # noqa: E402
from pr_board import FIX, WAIT, board_for  # noqa: E402

TARGET = "Quantum-L9/example"
PR = "9"
CHECKS = ["Lint and Type Check", "Test Suite"]
RULES = [
    {
        "type": "required_status_checks",
        "parameters": {
            "required_status_checks": [{"context": c} for c in CHECKS],
            "strict_required_status_checks_policy": True,
        },
    }
]
QUEUE_RULE = {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}


def _view(**overrides: object) -> dict:
    view: dict = {
        "number": int(PR),
        "headRefName": "agent/x/lane",
        "baseRefName": "main",
        "headRefOid": "e" * 40,
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "BEHIND",
        "reviewDecision": "",
        "statusCheckRollup": [{"name": c, "conclusion": "SUCCESS"} for c in CHECKS],
    }
    view.update(overrides)
    return view


BLOCKERS = {
    "unresolved-thread": ({}, [{"isResolved": False}], "thread"),
    "changes-requested": ({"reviewDecision": "CHANGES_REQUESTED"}, [], "changes_requested"),
    "draft": ({"isDraft": True}, [], "draft"),
    "failing-required-check": (
        {
            "statusCheckRollup": [
                {"name": CHECKS[0], "conclusion": "SUCCESS"},
                {"name": CHECKS[1], "conclusion": "FAILURE"},
            ]
        },
        [],
        CHECKS[1].lower(),
    ),
}


def _install(monkeypatch: pytest.MonkeyPatch, rules: list[dict], view: dict, threads: list) -> None:
    def fake_gh(args: list[str]):
        if args[:2] == ["pr", "view"]:
            return copy.deepcopy(view)
        if args[:2] == ["api", "graphql"]:
            return {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": threads}}}}}
        if args == ["api", f"repos/{TARGET}/rules/branches/main"]:
            return copy.deepcopy(rules)
        if args == ["api", f"repos/{TARGET}/branches/main/protection"]:
            raise RuntimeError("HTTP 404: Branch not protected")
        raise AssertionError(f"unexpected gh call: {args}")

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    # This double answers review threads over GraphQL: the GraphQL surface, whatever the host.
    monkeypatch.setattr(pr_board, "_rest_only", lambda: False)
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)


@pytest.mark.parametrize("blocker", sorted(BLOCKERS))
def test_a_behind_pr_with_a_fixable_blocker_is_fix_under_a_queue(
    monkeypatch: pytest.MonkeyPatch, blocker: str
) -> None:
    overrides, threads, named = BLOCKERS[blocker]
    _install(monkeypatch, [*RULES, QUEUE_RULE], _view(**overrides), threads)
    verdict = board_for(TARGET, PR)
    assert verdict["board"] == FIX, verdict
    assert named in verdict["reason"].lower(), verdict["reason"]
    assert "catch up" not in verdict["reason"].lower(), verdict["reason"]


@pytest.mark.parametrize("blocker", sorted(BLOCKERS))
def test_the_same_pr_on_a_plain_base_is_still_fix(
    monkeypatch: pytest.MonkeyPatch, blocker: str
) -> None:
    overrides, threads, _ = BLOCKERS[blocker]
    _install(monkeypatch, RULES, _view(**overrides), threads)
    assert board_for(TARGET, PR)["board"] == FIX


def test_a_clean_behind_pr_under_a_queue_still_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, [*RULES, QUEUE_RULE], _view(), [])
    verdict = board_for(TARGET, PR)
    assert verdict["board"] == WAIT, verdict
    assert "merge queue" in verdict["reason"].lower()
