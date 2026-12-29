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


# --- COMPOSE-INTENT-2: the sce#126 repro shape ---------------------------------
#
# A multi-line intent Problem (a table, issue and commit references, an
# ellipsis) is composed, read back the way open_pr_after_gate.sh reads an open
# PR body (GitHub may store CRLF; ``gh api --jq .body`` adds a trailing
# newline), and refreshed with a newer intent bound to a later head.

OLDER = (
    "| Gate | State |\n"
    "|---|---|\n"
    "| MEMBERSHIP_CLOSURE_ADMISSION | None until the merged revision is relayed |\n"
    "\n"
    "Depends on #315 @ad53cb1 (not merged…)."
)
NEWER = "MEMBERSHIP_CLOSURE_ADMISSION is relayed at the merged revision of #315."
PERSON_EDIT = "Reviewer note: the relay is still pending; keep this paragraph."


def _as_read_back(body: str) -> str:
    """The body as open_pr_after_gate.sh reads it from GitHub."""
    return body.replace("\n", "\r\n") + "\n"


def _opened() -> str:
    return compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(OLDER)), CANONICAL_TEMPLATE
    ).body


def test_newer_intent_replaces_the_older_intent_problem_after_a_github_round_trip() -> None:
    body, status = refresh_body(
        _as_read_back(_opened()), _facts(CHANGED, head="c" * 40, intent=_intent(NEWER))
    )
    assert status == "updated"
    problem = _section(body, "Problem")
    assert NEWER in problem
    assert "None until the merged revision is relayed" not in body
    assert "not merged…" not in body


def test_a_second_newer_intent_replaces_the_first_replacement() -> None:
    once, _ = refresh_body(
        _as_read_back(_opened()), _facts(CHANGED, head="c" * 40, intent=_intent(NEWER))
    )
    final = "Closed: the relay landed and #315 merged."
    twice, status = refresh_body(
        _as_read_back(once), _facts(CHANGED, head="d" * 40, intent=_intent(final))
    )
    assert status == "updated"
    assert final in _section(twice, "Problem")
    assert NEWER not in twice


def test_a_person_edit_of_the_repro_problem_survives_a_newer_intent() -> None:
    edited = _opened().replace(OLDER, PERSON_EDIT, 1)
    body, _ = refresh_body(
        _as_read_back(edited), _facts(CHANGED, head="c" * 40, intent=_intent(NEWER))
    )
    assert PERSON_EDIT in _section(body, "Problem")
    assert NEWER not in body


# --- Legacy (pre-#1574) bodies: the sce#126 shape ----------------------------
#
# The fixture was composed by compose_pr_body.py at 1e3ec864^ (before the
# PROBLEM-INTENT region existed) from an intent whose Problem is the sce#126
# text, so its Problem is plain, unmarked intent text. Nothing in the body
# proves who wrote it; the newer intent proves it by quoting it exactly.

FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "compose_intent_2" / "sce126_pre1574_body.md"
)
LEGACY = (
    "MEMBERSHIP_CLOSURE_ADMISSION (None until the merged revision is relayed).\n\n"
    "| Dependency | State |\n|---|---|\n"
    "| #315 @ad53cb1 | not merged: the relay has not landed |"
)


def _legacy_intent(problem: str, supersedes: str) -> PrIntent:
    return PrIntent(title="T", problem=problem, reviewer_focus="", supersedes_problem=supersedes)


def _legacy_body() -> str:
    return _as_read_back(FIXTURE.read_text(encoding="utf-8"))


def test_the_fixture_is_a_pre_1574_body_with_an_unmarked_intent_problem() -> None:
    body = _legacy_body().replace("\r\n", "\n")
    assert "PROBLEM-INTENT" not in body
    assert "None until the merged revision is relayed" in _section(body, "Problem")


def test_without_a_supersedes_quote_the_legacy_problem_is_kept() -> None:
    # Fail-safe: no composer-produced or author-supplied evidence, no rewrite.
    body, _ = refresh_body(_legacy_body(), _facts(CHANGED, head="c" * 40, intent=_intent(NEWER)))
    assert "None until the merged revision is relayed" in body
    assert NEWER not in body


def test_legacy_machine_problem_is_replaced_when_the_newer_intent_quotes_it() -> None:
    body, status = refresh_body(
        _legacy_body(), _facts(CHANGED, head="c" * 40, intent=_legacy_intent(NEWER, LEGACY))
    )
    assert status == "updated"
    problem = _section(body, "Problem")
    assert NEWER in problem
    assert "<!-- PROBLEM-INTENT:START -->" in problem
    assert "None until the merged revision is relayed" not in body
    assert "#315 @ad53cb1" not in body
    # The template's guidance comment stays in place above the region.
    assert problem.index("<!-- REQUIRED.") < problem.index("<!-- PROBLEM-INTENT:START -->")


def test_a_closing_line_with_a_keyword_per_issue_survives_every_refresh_once() -> None:
    line = "Closes #12, closes #40"
    legacy = _legacy_body().replace(
        "the relay has not landed |", "the relay has not landed |\r\n\r\n" + line, 1
    )
    migrated, _ = refresh_body(
        legacy, _facts(CHANGED, head="c" * 40, intent=_legacy_intent(NEWER, LEGACY))
    )
    composed = compose_pr_body(
        _facts(CHANGED, head="b" * 40, intent=_intent(FIRST), issue_closes=[12, 40]),
        CANONICAL_TEMPLATE,
    ).body
    refreshed, _ = refresh_body(
        _as_read_back(composed),
        _facts(CHANGED, head="c" * 40, intent=_intent(NEWER), issue_closes=[12, 40]),
    )
    for body in (migrated, refreshed):
        problem = _section(body, "Problem")
        assert NEWER in problem
        assert problem.count(line) == 1
        assert body.lower().count("closes #") == 2


def test_once_migrated_a_later_intent_replaces_it_without_a_quote() -> None:
    once, _ = refresh_body(
        _legacy_body(), _facts(CHANGED, head="c" * 40, intent=_legacy_intent(NEWER, LEGACY))
    )
    final = "Closed: the relay landed and #315 merged."
    twice, _ = refresh_body(
        _as_read_back(once), _facts(CHANGED, head="d" * 40, intent=_intent(final))
    )
    assert final in _section(twice, "Problem")
    assert NEWER not in twice


def test_a_quote_that_does_not_match_exactly_keeps_the_legacy_problem() -> None:
    near = LEGACY.replace("not merged", "not yet merged")
    body, _ = refresh_body(
        _legacy_body(), _facts(CHANGED, head="c" * 40, intent=_legacy_intent(NEWER, near))
    )
    assert "None until the merged revision is relayed" in body
    assert NEWER not in body


def test_person_text_added_beside_the_legacy_problem_is_kept() -> None:
    edited = _legacy_body().replace(
        "the relay has not landed |", "the relay has not landed |\r\n\r\n" + PERSON_EDIT, 1
    )
    body, _ = refresh_body(
        edited, _facts(CHANGED, head="c" * 40, intent=_legacy_intent(NEWER, LEGACY))
    )
    assert PERSON_EDIT in _section(body, "Problem")
    assert "None until the merged revision is relayed" in body
    assert NEWER not in body


def test_person_written_problem_in_a_non_composer_body_is_kept() -> None:
    human = (
        "## Problem\n\n"
        + LEGACY
        + "\n\n## Files touched\n\n<!-- FILES-TOUCHED:START -->\n<!-- FILES-TOUCHED:END -->\n"
    )
    body, _ = refresh_body(
        human, _facts(CHANGED, head="c" * 40, intent=_legacy_intent(NEWER, LEGACY))
    )
    assert "None until the merged revision is relayed" in body
    assert NEWER not in body


def test_load_intent_reads_supersedes_problem(tmp_path: Path) -> None:
    path = tmp_path / "pr-intent.json"
    path.write_text(
        json.dumps(
            {
                "schema": INTENT_SCHEMA,
                "head": "c" * 40,
                "title": "T",
                "problem": NEWER,
                "supersedes_problem": LEGACY,
            }
        ),
        encoding="utf-8",
    )
    intent = load_intent(path, "c" * 40)
    assert intent is not None
    assert intent.supersedes_problem == LEGACY
    body, _ = refresh_body(_legacy_body(), _facts(CHANGED, head="c" * 40, intent=intent))
    assert NEWER in _section(body, "Problem")
