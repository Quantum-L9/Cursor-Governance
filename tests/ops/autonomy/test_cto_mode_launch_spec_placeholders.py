"""E3 builder tests: a placeholder-decorated ``## SPEC`` item is not an acceptance criterion.

Review finding 4765286862 on #1359: the check skipped only exact placeholders, so
``- TODO: define acceptance later`` or ``- docs/lane.md and TBD`` was counted as a criterion and a
brief whose only items were unfinished template wording was admitted.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_mode  # noqa: E402

_BRIEF = """# Lane X
Brief-Kind: builder

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
{items}

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`.
"""


def _judge(items: str) -> tuple[str | None, str]:
    return cto_mode.judge_brief(_BRIEF.format(items=items))


@pytest.mark.parametrize(
    "items",
    [
        "- TODO: define acceptance later",
        "- docs/lane.md and TBD",
        "- FIXME",
        "- **TBD**",
        "- `TODO`",
        "- acceptance criteria to be defined",
        "- define later",
        "- criteria: fill in later",
        "- [ ] TODO add the red test",
        "- n/a.",
        "- ?",
        "- ...",
        "- n/a for now",
        "- none yet",
        "- N/A — later",
        "- pending",
        "- acceptance criteria later",
        "- TODO: define acceptance later\n- docs/lane.md and TBD",
    ],
)
def test_only_placeholder_items_are_refused(items: str) -> None:
    assert _judge(items) == ("BRIEF_SPEC_ACCEPTANCE_MISSING", "builder")


@pytest.mark.parametrize(
    "items",
    [
        "- launch-spec refuses an incomplete brief with exit 4",
        "- refuses a brief whose acceptance list is a TODO stub\n- launch-spec exits 4",
        "- TODO: define acceptance later\n- launch-spec exits 4 on a brief with no ## SPEC",
        "- the todolist parser keeps order",
        "- refuses when none of the items is a criterion",
        "- a later push makes the proof stale",
        "- `make pr` exits 0 on the lane head",
        "- tests/ops/autonomy/test_x.py::test_y",
    ],
    ids=[
        "genuine",
        "genuine-beside-a-marker-item",
        "genuine-beside-a-placeholder",
        "marker-inside-a-word",
        "none-as-a-word",
        "later-as-a-word",
        "command",
        "test-path",
    ],
)
def test_a_genuine_criterion_still_passes(items: str) -> None:
    assert _judge(items) == (None, "builder")


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        ("?", False),
        ("n/a for now", False),
        ("none yet", False),
        ("[ ] TODO", False),
        ("TBD (CTO to fill in)", False),
        ("n.a.", False),
        ("N.A", False),
        ("will be added in the next PR", False),
        ("to follow in a later PR", False),
        ("covered by a follow-up PR", False),
        ("gets done in a subsequent commit", False),
        ("see the spec", False),
        ("refer to the lane doc", False),
        ("see tests/ops/autonomy/test_x.py::test_y", True),
        ("check that make pr exits 0", True),
        ("a later push makes the proof stale", True),
        ("launch-spec exits 4", True),
        ("`make pr` exits 0", True),
    ],
)
def test_is_acceptance_criterion_classifies_the_class(item: str, expected: bool) -> None:
    assert cto_mode.is_acceptance_criterion(item) is expected
