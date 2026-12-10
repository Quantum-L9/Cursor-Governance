"""Revision-bound verdicts (lane AUDITOR-CONVERGE, campaign FACTORY-RELIABILITY-01, item 4).

``cto_campaign.ready_check`` may let ``CTO-STATUS: ready-to-merge`` stand only on an
``AUDIT PASS`` naming the PR's live head. The existing ready-check tests stub
``merge_policy.evaluate``; these run the real reader chain (``merge_policy.evaluate`` ->
``audit_verdict.verify``) so a PASS at any other head is proven void end to end. Only the
GitHub reads are faked.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import campaign_pack  # noqa: E402
import core_contract  # noqa: E402
import cto_campaign  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = 4711
LIVE = "a" * 40
EARLIER = "b" * 40
NEWER = "d" * 40
CONTEXTS = [core_contract.required_check_name(), "Lint and Type Check", "Test Suite"]
LANE_SPEC = f"{REPO}:docs/lanes/AUDITOR-CONVERGE.md@{LIVE}"


@pytest.fixture(autouse=True)
def _lane_spec_is_published(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


def _pass(head: str, *, pr: int = PR, comment_id: int = 10) -> dict[str, Any]:
    body = "\n".join(
        [
            f"AUDIT PASS {REPO}#{pr}@{head}",
            "",
            "Auditor: auditor-revbound",
            f"Lane spec: {LANE_SPEC}",
            f"Required CI at {head}: {len(CONTEXTS)}/{len(CONTEXTS)} success",
        ]
    )
    return {
        "id": comment_id,
        "created_at": f"2026-12-09T00:{comment_id:02d}:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": body,
    }


class Verdicts:
    """The PR's live head (successive reads pop) and its issue comments."""

    def __init__(self, comments: list[dict[str, Any]], heads: Sequence[str] = (LIVE,)) -> None:
        self.comments = comments
        self.heads = list(heads)

    def pull_head(self, repo: str, pr: int) -> str:
        return self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        return self.comments


class GreenChecks:
    def required_contexts(self, repo: str, pr: int) -> Sequence[str]:
        return CONTEXTS

    def context_states(self, repo: str, sha: str) -> Mapping[str, str]:
        return dict.fromkeys(CONTEXTS, "success")


class NotAMerge:
    """Merge facts for an ordinary commit: the live head is no pure merge of the base."""

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        return [EARLIER]

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        return False

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        return {"ops/lane.py"}


def _ready(verdicts: Verdicts, *, live: str = LIVE) -> dict[str, Any]:
    return cto_campaign.ready_check(
        REPO,
        PR,
        fetch=lambda repo, pr: {"state": "open", "head": live, "mergeable_state": "clean"},
        verdict_client=verdicts,
        checks_client=GreenChecks(),
        merge_facts=NotAMerge(),
        all_checks=lambda repo, head: [{"name": "Analyze", "kind": "check", "result": "success"}],
    )


def _codes(verdict: dict[str, Any]) -> list[str]:
    return [finding.split(":", 1)[0] for finding in verdict["findings"]]


def test_a_pass_at_the_live_head_is_ready() -> None:  # control
    verdict = _ready(Verdicts([_pass(LIVE)]))
    assert verdict["ready"] is True, verdict["findings"]
    assert verdict["verdict_comment"] == 10 and verdict["grants_permission"] is False


def test_a_pass_at_an_earlier_head_is_void_at_the_live_head() -> None:
    verdict = _ready(Verdicts([_pass(EARLIER)]))
    assert verdict["ready"] is False
    assert "VERDICT_EARLIER_HEAD" in _codes(verdict)
    assert verdict["verdict_comment"] is None


def test_a_pass_at_the_old_head_is_void_once_the_head_moves() -> None:
    # The PASS names the head ready-check read, but the PR moved before the verdict read:
    # the verdict is bound to a head that is no longer live.
    verdict = _ready(Verdicts([_pass(LIVE)], heads=(NEWER,)))
    assert verdict["ready"] is False
    assert verdict["verdict_comment"] is None


def test_a_pass_naming_another_pr_at_the_live_head_is_not_evidence() -> None:
    verdict = _ready(Verdicts([_pass(LIVE, pr=PR + 1)]))
    assert verdict["ready"] is False
    assert verdict["verdict_comment"] is None


def test_a_later_pass_at_the_live_head_is_ready_beside_a_stale_one() -> None:
    verdict = _ready(Verdicts([_pass(EARLIER, comment_id=10), _pass(LIVE, comment_id=11)]))
    assert verdict["ready"] is True, verdict["findings"]
    assert verdict["verdict_comment"] == 11
