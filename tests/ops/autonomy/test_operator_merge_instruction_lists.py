"""Merge lists in an operator prompt bind every named PR, or say which they could not (M-111).

Lane MERGE-INSTRUCTION-PARSE (campaign ci-core-analyze-01), spec
docs/campaigns/ci-core-analyze-01/lanes/MERGE-INSTRUCTION-PARSE.md. Foundation finding:
instruction ab35c70316d11dc4 captured only "Merge #335 first." from an 18-PR operator
message, and the other 17 were refused MERGE_REPOSITORY_EXCLUDED. ``parse_prompt`` read
batch lines, ``owner/repo PRs #a, #b``, a repository named before its list, and
space-separated lists silently or partially.

What holds:

* every list form below binds each PR the operator's text names, in the repository the
  text states for the list (stated once, or per reference);
* a PR the operator named that could not be bound is reported by number in the notes
  the hook shows, never dropped silently;
* nothing is inferred: text naming no PR records no PR, "all open" is never expanded into
  numbers, a batch header records nothing unless the same prompt directs a merge, and a
  header that says blocked/not eligible records nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import operator_merge_instruction as omi  # noqa: E402

CWD = "Quantum-L9/Cursor-Governance"
CORE = "Quantum-L9/l9-core"
SDK = "Quantum-L9/Gate_SDK"
DOTGITHUB = "Quantum-L9/.github"

#: A representative 18-PR operator message in the witness's shape (ab35c70316d11dc4).
WITNESS = """Merge #335 first.

Batch 1: Immediately eligible: #335, #308, #311, #314, #317, #320
Batch 2: Eligible after #335 lands: #321, #322, #324, #326, #327, #329
Batch 3: #330, #331, #333, #336, #338, #340
"""
WITNESS_PRS = {
    335, 308, 311, 314, 317, 320,
    321, 322, 324, 326, 327, 329,
    330, 331, 333, 336, 338, 340,
}  # fmt: skip


def _parse(prompt: str, cwd_repo: str | None = CWD) -> tuple[list[dict[str, Any]], list[str]]:
    return omi.parse_prompt(prompt, cwd_repo=cwd_repo)


def _bound(prompt: str, cwd_repo: str | None = CWD) -> set[tuple[str | None, int]]:
    found, _notes = _parse(prompt, cwd_repo)
    return {
        (item["repo"], item["pr"])
        for item in found
        if item["kind"] == omi.KIND_AUTHORIZE and item["scope"] == omi.SCOPE_PR
    }


def test_the_witness_batch_message_records_all_eighteen() -> None:
    bound = _bound(WITNESS)
    assert len(WITNESS_PRS) == 18
    assert bound == {(CWD, number) for number in WITNESS_PRS}


def test_the_witness_with_its_repository_named_once_binds_there() -> None:
    bound = _bound(f"Repository: {CORE}\n\n" + WITNESS)
    assert bound == {(CORE, number) for number in WITNESS_PRS}


def test_merge_owner_repo_prs_list() -> None:
    assert _bound(f"merge {DOTGITHUB} PRs #41, #42") == {(DOTGITHUB, 41), (DOTGITHUB, 42)}


@pytest.mark.parametrize(
    "prompt",
    [
        f"In {CORE}: merge #12, #14 and #15",
        f"{CORE}: merge #12, #14, #15",
        f"For {CORE}, merge #12 #14 #15",
        f"{CORE} — merge #12 #14 #15",
    ],
)
def test_a_repository_named_before_the_list_applies_to_it(prompt: str) -> None:
    assert _bound(prompt) == {(CORE, 12), (CORE, 14), (CORE, 15)}


def test_a_space_separated_list_binds_each_number() -> None:
    assert _bound("merge #12 #14 #15") == {(CWD, 12), (CWD, 14), (CWD, 15)}


def test_mixed_forms_carry_the_repository_each_reference_states() -> None:
    prompt = f"merge https://github.com/{CORE}/pull/12, {SDK}#101, #102 and #103"
    assert _bound(prompt) == {(CORE, 12), (SDK, 101), (SDK, 102), (SDK, 103)}


def test_a_merge_verb_then_a_list_on_the_next_lines() -> None:
    prompt = "Merge these, in this order:\n- #51\n- #52\n- #53"
    assert _bound(prompt) == {(CWD, 51), (CWD, 52), (CWD, 53)}


# --------------------------------------------------------------------- unbound tokens


def test_named_but_unbound_prs_are_reported_by_number() -> None:
    found, notes = _parse("Merge #335 first. Also have a look at #400 and #401.")
    assert {(item["repo"], item["pr"]) for item in found} == {(CWD, 335)}
    joined = " ".join(notes)
    assert "#400" in joined and "#401" in joined, notes


def test_a_batch_line_without_any_merge_direction_records_nothing_and_says_so() -> None:
    found, notes = _parse("Batch 1: Immediately eligible: #1, #2")
    assert found == []
    joined = " ".join(notes)
    assert "#1" in joined and "#2" in joined, notes


def test_a_blocked_or_ineligible_header_records_nothing_and_reports_its_numbers() -> None:
    found, notes = _parse("Merge #1 now.\nBlocked: #2, #3\nNot eligible: #4")
    assert {(item["repo"], item["pr"]) for item in found} == {(CWD, 1)}
    joined = " ".join(notes)
    for number in ("#2", "#3", "#4"):
        assert number in joined, notes


def test_a_cancellation_keeps_a_batch_list_from_authorizing() -> None:
    found, _notes = _parse("Do not merge anything yet.\nBatch 1: Immediately eligible: #5, #6")
    assert not [item for item in found if item["kind"] == omi.KIND_AUTHORIZE]


# --------------------------------------------------------------------- no widening


@pytest.mark.parametrize("prompt", ["merge when ready", "thanks, looks good", "Batch 1: none"])
def test_text_naming_no_pr_records_no_pr(prompt: str) -> None:
    found, _notes = _parse(prompt)
    assert [item for item in found if item["scope"] == omi.SCOPE_PR] == []


@pytest.mark.parametrize(
    "prompt",
    [
        "merge all open PRs",
        "Batch 1: all open PRs",
        f"merge all open PRs in {CORE}",
    ],
)
def test_all_open_prs_is_never_expanded_into_pull_request_numbers(prompt: str) -> None:
    found, _notes = _parse(prompt)
    assert [item for item in found if item["scope"] == omi.SCOPE_PR] == []


def test_a_number_without_a_hash_in_a_space_list_is_not_a_pr() -> None:
    assert _bound("merge #12 in 5 minutes") == {(CWD, 12)}


def test_the_hook_output_names_the_unbound_prs_to_the_operator() -> None:
    _found, notes = _parse("Merge #335 first. Also have a look at #400 and #401.")
    # hook_context takes recorded receipts; the notes are what reach the operator.
    context = omi.hook_context([], notes, None)
    assert "#400" in context and "#401" in context
    assert "NOT recorded" in context


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, lane MERGE-INSTRUCTION-PARSE)
# Spec: "No widening of authority ... A batch header records only when the same prompt
# directs a merge and cancels nothing." An operator who limits the merge to one PR, or
# forbids any other merge, has not directed the batch list; a header that withholds its
# list in other words ("needs review") does not authorize it either. On main none of
# these prompts records a batch PR.


@pytest.mark.parametrize(
    "prompt",
    [
        "Merge #1 only.\nBatch 2: eligible: #9, #10",
        "Merge #1. Do not merge anything else.\nBatch 2: eligible: #9, #10",
        "Merge #1.\nBatch 2 needs review: #9, #10",
    ],
    ids=["only", "nothing-else", "needs-review"],
)
def test_audit_a_limited_or_withheld_batch_records_nothing_beyond_the_named_merge(
    prompt: str,
) -> None:
    assert _bound(prompt) == {(CWD, 1)}


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (audit of #1690 @8fdf9781583d8978e78119bd61aa04019163c9b7, auditor
# session_0144YsS4PAADzHenhW2ybtKn). The same no-widening rule, in the operator's other words for
# "nothing beyond this one": a hold, a stop, or leaving the rest does not direct the batch list.
# A merge conditioned on readiness does not direct an unconditional batch either: a batch PR
# authorized from it must carry a condition, never `None`. On main none records a batch PR.


@pytest.mark.parametrize(
    "prompt",
    [
        "Merge #1, then hold.\nBatch 2: eligible: #9, #10",
        "Merge #1 and stop.\nBatch 2: eligible: #9, #10",
        "Merge #1. Leave the rest.\nBatch 2: eligible: #9, #10",
    ],
    ids=["then-hold", "and-stop", "leave-the-rest"],
)
def test_audit_a_held_batch_records_nothing_beyond_the_named_merge(prompt: str) -> None:
    assert _bound(prompt) == {(CWD, 1)}


def test_audit_a_batch_after_a_conditional_merge_is_never_unconditional() -> None:
    items, _ = _parse("Merge #1 after CI is green.\nBatch 2: eligible: #9, #10")
    batch = [
        item for item in items if item.get("kind") == "authorize" and item.get("pr") in (9, 10)
    ]
    assert all(item.get("condition") for item in batch), batch


# AUDITOR-SECTION-2-END
