"""SEMGREP-FIX: the merge-policy read boundaries catch read failures, not every exception.

Semgrep L9-PYTHON-BROAD-EXCEPT (code-scanning alert #2594, tracker #1131) flagged the broad
``except Exception`` handlers that #1920 and #2022 added to ``merge_policy``. They now catch
``merge_policy.READ_FAILURES``. These tests pin both halves of that contract: a read failure is
still unresolved (never absent, never a pass), and a programming error propagates instead of
being swallowed into a merge decision.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import merge_policy  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = 7
HEAD = "a" * 40


class RaisingVerdicts:
    """A verdict client whose comment read raises ``error``."""

    def __init__(self, error: BaseException) -> None:
        self.error = error

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        raise self.error

    def head_sha(self, repo: str, pr: int) -> str:
        return HEAD


class RaisingFacts:
    """Merge facts whose first read raises ``error``."""

    def __init__(self, error: BaseException) -> None:
        self.error = error

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        raise self.error

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        raise self.error

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        raise self.error


READ_ERRORS = [
    RuntimeError("gh api failed: HTTP 502"),
    OSError("gh: not found"),
    ValueError("not JSON"),
    KeyError("sha"),
    TypeError("payload was not a list"),
]


def test_read_failures_name_exactly_the_read_failure_types() -> None:
    assert merge_policy.READ_FAILURES == (OSError, RuntimeError, ValueError, LookupError, TypeError)
    assert Exception not in merge_policy.READ_FAILURES
    assert BaseException not in merge_policy.READ_FAILURES


@pytest.mark.parametrize("error", READ_ERRORS, ids=lambda e: type(e).__name__)
def test_an_unreadable_comment_list_is_a_malformed_verdict(error: BaseException) -> None:
    client = RaisingVerdicts(error)
    assert merge_policy._malformed_verdict_at(client, REPO, PR, HEAD) is True  # noqa: SLF001


@pytest.mark.parametrize("error", READ_ERRORS, ids=lambda e: type(e).__name__)
def test_an_unreadable_criteria_read_is_criteria_unreadable(error: BaseException) -> None:
    findings = merge_policy.criterion_findings(REPO, PR, None, RaisingVerdicts(error))  # type: ignore[arg-type]
    assert [f.code for f in findings] == [merge_policy.CRITERIA_UNREADABLE]


@pytest.mark.parametrize("error", READ_ERRORS, ids=lambda e: type(e).__name__)
def test_an_unreadable_chain_fact_carries_nothing(error: BaseException) -> None:
    record, why = merge_policy.base_merge_chain_carry(
        REPO,
        PR,
        HEAD,
        verdict_client=RaisingVerdicts(RuntimeError("unused")),
        merge_facts=RaisingFacts(error),
    )
    assert record is None
    assert "unproven" in why


def test_a_programming_error_in_the_comment_read_propagates() -> None:
    with pytest.raises(AttributeError):
        merge_policy._malformed_verdict_at(  # noqa: SLF001
            RaisingVerdicts(AttributeError("bug")), REPO, PR, HEAD
        )
    with pytest.raises(AttributeError):
        merge_policy.criterion_findings(REPO, PR, None, RaisingVerdicts(AttributeError("bug")))  # type: ignore[arg-type]


def test_a_programming_error_in_the_chain_walk_propagates() -> None:
    with pytest.raises(AttributeError):
        merge_policy.base_merge_chain_carry(
            REPO,
            PR,
            HEAD,
            verdict_client=RaisingVerdicts(RuntimeError("unused")),
            merge_facts=RaisingFacts(AttributeError("bug")),
        )
