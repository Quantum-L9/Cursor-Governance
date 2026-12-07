"""COMPOSE-INTENT-2: the sce#126 repro shape round-trips through GitHub.

A multi-line intent Problem (a table, issue and commit references, an ellipsis)
is composed, read back the way open_pr_after_gate.sh reads an open PR body
(GitHub may store CRLF; ``gh api --jq .body`` adds a trailing newline), and
refreshed with a newer intent bound to a later head. The newer intent must
replace the older intent-written text, and a person's in-place edit must
survive it.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from compose_pr_body import PrIntent, compose_pr_body, refresh_body  # noqa: E402
from test_compose_pr_body import CANONICAL_TEMPLATE, _facts, _section  # noqa: E402

OLDER = (
    "| Gate | State |\n"
    "|---|---|\n"
    "| MEMBERSHIP_CLOSURE_ADMISSION | None until the merged revision is relayed |\n"
    "\n"
    "Depends on #315 @ad53cb1 (not merged…)."
)
NEWER = "MEMBERSHIP_CLOSURE_ADMISSION is relayed at the merged revision of #315."
PERSON = "Reviewer note: the relay is still pending; keep this paragraph."
CHANGED = ["M\tops/a.py"]


def _intent(problem: str) -> PrIntent:
    return PrIntent(title="T", problem=problem, reviewer_focus="")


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
    edited = _opened().replace(OLDER, PERSON, 1)
    body, _ = refresh_body(
        _as_read_back(edited), _facts(CHANGED, head="c" * 40, intent=_intent(NEWER))
    )
    assert PERSON in _section(body, "Problem")
    assert NEWER not in body
