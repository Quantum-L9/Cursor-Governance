# Lane COMPOSER-INTENT — a newer intent replaces an intent-written Problem

Repository: `Quantum-L9/Cursor-Governance`. Base: `origin/main` @ `c09d05a`.
Authority: CTO ASSIGN from a master directive. Write paths:
`ops/scripts/compose_pr_body.py` and its tests, plus this lane spec. No merge
authority.

## Defect

`refresh_body` handed the author's Problem to `_replace_composed_problem`,
which matches only the Problem the composer derives from commits. Once that
text was swapped for an intent's Problem, nothing marked it as machine-written,
so on the next `make pr` it was indistinguishable from a person's and a newer
intent bound to the current head could not replace it. The sanctioned publish
path could not correct the body, and rule 48 forbids a REST PATCH. Witness:
l9-semantic-compiler-engine #126, whose body still reads "None until the merged
revision is relayed" after a corrected intent for the current head was written
and `make pr` re-run.

## Change

The composer wrote no provenance marker for an intent's Problem. It already
writes one for an intent's Reviewer focus (`REVIEWER-FOCUS-INTENT`, #912), so
the narrowest marker is the same shape: a `PROBLEM-INTENT` machine region.

- `_fill_template` wraps an intent's Problem in `PROBLEM-INTENT`.
- `refresh_body` replaces the region's content with a newer intent's Problem;
  without the region it still matches only the composer's commit-derived
  Problem and replaces it with the wrapped intent text.
- Text outside the region, or a Problem a person rewrote, stays (rule 48).
- An intent whose head is not the current HEAD is still refused by
  `load_intent`, so the existing Problem stays.
- `Closes #n` is written after the region's END marker, so it survives a
  replacement.

## Limitation

A body composed before this change carries an intent Problem with no marker.
That text cannot be told apart from a person's, so it stays as written; #126 is
such a body. It heals once someone removes that Problem line by hand or a
future intent is written into a body that already has the region.

## Acceptance criteria

- [x] A test where an existing PR body holds a Problem derived from an earlier
      intent and a newer intent bound to the current head replaces it. It fails
      on `origin/main` and passes on this PR
      (`test_a_newer_intent_replaces_an_earlier_intent_problem`,
      `test_an_intent_problem_that_replaced_the_composed_one_is_replaceable_too`).
- [x] A test where human-authored Problem text is preserved unchanged under a
      newer current-head intent (`test_human_problem_text_is_preserved_under_a_newer_intent`,
      `test_human_text_beside_the_intent_problem_survives`).
- [x] A test where an intent whose head is not the current HEAD is ignored and
      the existing Problem is kept
      (`test_an_intent_for_another_head_is_ignored_and_the_problem_kept`).
- [x] The existing compose_pr_body tests all pass; no test is skipped, weakened
      or deleted.

Tests: `ops/scripts/tests/test_compose_pr_problem_intent.py`.
