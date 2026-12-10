"""A merge list with an entry that is not a pull request is refused whole (PROTO-SWARM).

Lane PROTO-SWARM (campaign FACTORY-RELIABILITY-01), item 2, remediating #1690
MERGE-INSTRUCTION-PARSE: "batch merge lists must never be partially parsed silently;
every named PR binds or the whole instruction is refused with the unparsed token named."

Before this, ``merge #12, #14, 1x5, #15`` recorded #12 and #14 and only reported #15 as
unbound; the instruction was partially parsed. Now any directed list (a merge verb's
object, the list lines after "Merge these:", or a directed batch line) whose run is cut
short by an entry that is not a pull-request reference authorizes nothing, and the
notes name the token. A revocation in the same prompt still stands: refusing an
authorization never widens authority.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import operator_merge_instruction as omi  # noqa: E402

CWD = "Quantum-L9/Cursor-Governance"


def _parse(prompt: str) -> tuple[list[dict[str, Any]], list[str]]:
    return omi.parse_prompt(prompt, cwd_repo=CWD)


def _authorized(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [item for item in found if item["kind"] == omi.KIND_AUTHORIZE]


@pytest.mark.parametrize(
    ("prompt", "token"),
    [
        ("merge #12, #14, 1x5, #15", "1x5"),
        ("Merge #12, #14 and PR-15.", "PR-15"),
        ("merge #12 #14 #15a", "#15a"),
        ("Merge these, in this order:\n- #51\n- #5x2\n- #53", "#5x2"),
        # The batch must be directed for its list to bind at all: since #1690's F2
        # remediation a bare "Merge #1." directs no batch (an undirected batch is reported,
        # never refused), so the directive reaches past #1 with "then the batches".
        ("Merge #1, then the batches.\nBatch 1: Immediately eligible: #335, #3o8, #311", "#3o8"),
    ],
)
def test_a_list_with_one_unparseable_entry_is_refused_whole_naming_the_token(
    prompt: str, token: str
) -> None:
    found, notes = _parse(prompt)
    assert _authorized(found) == [], found
    joined = " ".join(notes)
    assert "refused" in joined and f"'{token}'" in joined, notes


def test_the_refusal_reaches_the_operator_through_the_hook() -> None:
    _found, notes = _parse("merge #12, #14, 1x5, #15")
    context = omi.hook_context([], notes, None)
    assert "'1x5'" in context


def test_a_revocation_in_a_refused_prompt_still_stands() -> None:
    found, _notes = _parse("Do not merge #9.\nmerge #12, #14, 1x5")
    assert _authorized(found) == []
    assert [(item["kind"], item["pr"]) for item in found] == [(omi.KIND_REVOKE, 9)]


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("merge #12 in 5 minutes", {12}),
        ("merge #12, #14 and then close #20", {12, 14}),
        ("merge #12 v2 is fine", {12}),
        ("Merge #1.\nBlocked: #2, #3x", {1}),
    ],
)
def test_a_complete_list_or_a_withheld_line_is_not_refused(prompt: str, expected: set[int]) -> None:
    found, notes = _parse(prompt)
    assert {item["pr"] for item in _authorized(found)} == expected, (found, notes)
    assert not any("refused" in note for note in notes), notes
