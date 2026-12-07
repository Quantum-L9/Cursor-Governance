"""COMPOSER-INTENT: an intent-written Problem stays replaceable by a later intent.

The composer swapped its commit-derived Problem for the author's intent text
with no marker, so on the next publish that text was indistinguishable from a
person's and a newer intent bound to the current head could not replace it
(witness: l9-semantic-compiler-engine #126). The author's Problem now lives in
an intent-owned region, as the Reviewer focus does since #912. Text a person
writes stays theirs (rule 48), and an intent for another head is ignored.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from compose_pr_body import (  # noqa: E402
    INTENT_SCHEMA,
    PrIntent,
    compose_pr_body,
    load_intent,
    refresh_body,
)
from test_compose_pr_body import CANONICAL_TEMPLATE, _facts, _section  # noqa: E402

FIRST = "None until the merged revision is relayed."
SECOND = "The relay now names the merged revision; the gate reads it before admission."
HUMAN = "A reviewer rewrote this Problem by hand; it must survive every refresh."
CHANGED = ["M\tops/a.py"]


def _intent(problem: str) -> PrIntent:
    return PrIntent(title="T", problem=problem, reviewer_focus="")


def test_a_newer_intent_replaces_an_earlier_intent_problem() -> None:
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST)), CANONICAL_TEMPLATE
    ).body
    assert FIRST in _section(composed, "Problem")
    body, status = refresh_body(composed, _facts(CHANGED, head="c" * 40, intent=_intent(SECOND)))
    assert status == "updated"
    problem = _section(body, "Problem")
    assert SECOND in problem
    assert FIRST not in body


def test_an_intent_problem_that_replaced_the_composed_one_is_replaceable_too() -> None:
    opened = compose_pr_body(_facts(CHANGED, head="b" * 40), CANONICAL_TEMPLATE).body
    once, _ = refresh_body(opened, _facts(CHANGED, head="c" * 40, intent=_intent(FIRST)))
    assert FIRST in _section(once, "Problem")
    twice, status = refresh_body(once, _facts(CHANGED, head="d" * 40, intent=_intent(SECOND)))
    assert status == "updated"
    assert SECOND in _section(twice, "Problem")
    assert FIRST not in twice


def test_human_problem_text_is_preserved_under_a_newer_intent() -> None:
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST)), CANONICAL_TEMPLATE
    ).body
    # The person replaces the whole Problem, markers included: it is theirs now.
    before = _section(composed, "Problem")
    edited = composed.replace(before, HUMAN, 1)
    assert HUMAN in _section(edited, "Problem")
    body, _ = refresh_body(edited, _facts(CHANGED, head="c" * 40, intent=_intent(SECOND)))
    assert _section(body, "Problem") == _section(edited, "Problem")
    assert SECOND not in body


def test_human_text_beside_the_intent_problem_survives() -> None:
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST)), CANONICAL_TEMPLATE
    ).body
    marker_end = "<!-- PROBLEM-INTENT:END -->"
    edited = composed.replace(marker_end, marker_end + "\n\n" + HUMAN, 1)
    body, _ = refresh_body(edited, _facts(CHANGED, head="c" * 40, intent=_intent(SECOND)))
    problem = _section(body, "Problem")
    assert HUMAN in problem
    assert SECOND in problem
    assert FIRST not in body


def test_an_intent_for_another_head_is_ignored_and_the_problem_kept(tmp_path: Path) -> None:
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST)), CANONICAL_TEMPLATE
    ).body
    path = tmp_path / "pr-intent.json"
    path.write_text(
        json.dumps({"schema": INTENT_SCHEMA, "head": "e" * 40, "title": "T", "problem": SECOND}),
        encoding="utf-8",
    )
    current = "c" * 40
    intent = load_intent(path, current)
    assert intent is None
    body, _ = refresh_body(composed, _facts(CHANGED, head=current, intent=intent))
    assert FIRST in _section(body, "Problem")
    assert SECOND not in body


def test_an_intent_region_without_its_digest_stamp_is_kept() -> None:
    # A region whose stamp is missing proves nothing about who wrote its text,
    # so a newer intent must not overwrite it.
    unstamped = (
        "## Problem\n\n<!-- PROBLEM-INTENT:START -->\n" + HUMAN + "\n<!-- PROBLEM-INTENT:END -->\n"
    )
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST)), CANONICAL_TEMPLATE
    ).body
    before = _section(composed, "Problem")
    edited = composed.replace(before, unstamped.split("\n", 2)[2], 1)
    body, _ = refresh_body(edited, _facts(CHANGED, head="c" * 40, intent=_intent(SECOND)))
    assert HUMAN in _section(body, "Problem")
    assert SECOND not in body
