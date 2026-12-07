"""Auditor test for COMPOSER-INTENT (PR #1574).

Rule 48 and the lane spec: "a Problem a person rewrote stays". On GitHub a person
edits the visible Problem text; the PROBLEM-INTENT markers are HTML comments that
stay in the edit box around it. A newer intent must not overwrite that edit.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from compose_pr_body import PrIntent, compose_pr_body, refresh_body  # noqa: E402
from test_compose_pr_body import CANONICAL_TEMPLATE, _facts, _section  # noqa: E402

FIRST = "None until the merged revision is relayed."
SECOND = "The relay now names the merged revision; the gate reads it before admission."
HUMAN = "A reviewer rewrote this Problem in place; the markers stayed around it."
CHANGED = ["M\tops/a.py"]


def _intent(problem: str) -> PrIntent:
    return PrIntent(title="T", problem=problem, reviewer_focus="")


def test_a_problem_edited_inside_the_intent_markers_is_kept() -> None:
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST)), CANONICAL_TEMPLATE
    ).body
    assert composed.count(FIRST) == 1
    edited = composed.replace(FIRST, HUMAN, 1)
    body, _ = refresh_body(edited, _facts(CHANGED, head="c" * 40, intent=_intent(SECOND)))
    assert HUMAN in _section(body, "Problem"), "a person's in-place Problem edit was overwritten"
    assert SECOND not in body
