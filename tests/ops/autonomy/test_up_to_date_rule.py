"""A strict up-to-date policy binds only where GitHub enforces it.

GitHub's rules API: ``strict_required_status_checks_policy`` "will not take effect unless at
least one status check is enabled". On 2026-12-24 the organization ruleset was strict and
named no check, six Cursor-Governance pull requests were 1 to 38 commits behind and GitHub
called every one of them clean, yet the merge tool refused each as behind. Every refusal
forced an update-branch, and every update-branch a CI run GitHub never asked for.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import pr_board  # noqa: E402
import stack_safe_merge  # noqa: E402
import up_to_date_rule  # noqa: E402


def _rule(strict: bool, *contexts: str) -> dict[str, Any]:
    return {
        "type": "required_status_checks",
        "parameters": {
            "strict_required_status_checks_policy": strict,
            "required_status_checks": [{"context": c} for c in contexts],
        },
    }


#: Cursor-Governance main as read on 2026-12-24.
LIVE = [_rule(True), _rule(False, "Lint and Type Check", "Test Suite")]

CASES = [
    pytest.param([_rule(True)], False, id="strict-without-a-check"),
    pytest.param([_rule(True, "")], False, id="strict-with-an-unnamed-check"),
    pytest.param(LIVE, False, id="the-strict-ruleset-names-none-another-one-does"),
    pytest.param([_rule(True, "ci")], True, id="strict-with-a-check"),
    pytest.param([_rule(False, "ci")], False, id="not-strict"),
    pytest.param([_rule(True), _rule(True, "ci")], True, id="one-of-two-binds"),
    pytest.param([], False, id="no-rule"),
]


@pytest.mark.parametrize(("rules", "expected"), CASES)
def test_every_reader_gives_the_same_answer(rules: list[dict[str, Any]], expected: bool) -> None:
    assert up_to_date_rule.rules_require(rules) is expected
    assert stack_safe_merge.required_rules(rules, None)["strict"] is expected
    assert pr_board._ruleset_contexts(rules)[1] is expected


def test_the_required_contexts_are_still_read_from_every_ruleset() -> None:
    need = stack_safe_merge.required_rules(LIVE, None)
    assert need["contexts"] == ["Lint and Type Check", "Test Suite"]


def test_classic_protection_is_judged_as_before() -> None:
    classic = {"required_status_checks": {"strict": True, "contexts": ["ci"]}}
    assert stack_safe_merge.required_rules([], classic)["strict"] is True


def test_an_unreadable_rule_still_refuses() -> None:
    with pytest.raises(stack_safe_merge.RulesUnreadable):
        stack_safe_merge.required_rules(["not an object"], None)
