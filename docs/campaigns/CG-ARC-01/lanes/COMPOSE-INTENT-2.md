# Lane COMPOSE-INTENT-2 — migrate a pre-#1574 intent-written Problem

Repository: `Quantum-L9/Cursor-Governance`. Base: `origin/main` @ `f06b632`.
Authority: CTO ASSIGN (00:20 EST) and CTO ANSWER (00:30 EST), 2026-12-07.
Write paths: `ops/scripts/compose_pr_body.py` and its tests, this lane spec.
No merge.

## Repro (compiler CTO)

`Quantum-L9/l9-semantic-compiler-engine#126` at `d8ab80eb`, governance clone
at `257dc36b` (after #1574). A HEAD-bound `pr-intent.json` with a new
`problem`, then `PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr WS=$PWD`:
`REFRESH-STATUS: updated`, `REVIEWER-FOCUS-INTENT` updated, but `## Problem`
kept "MEMBERSHIP_CLOSURE_ADMISSION (None until the merged revision is relayed)"
and "#315 @ad53cb1 (not merged: …)".

## Root cause

That Problem was written by an intent before #1574 introduced the
`PROBLEM-INTENT` region. It carries no marker, so `refresh_body` cannot tell it
from a person's text and keeps it (rule 48). Bodies composed after #1574 are
not affected: a newer intent replaces their stamped region, including the
repro's exact shape after GitHub's CRLF storage (tests below).

## Evidence available in a pre-#1574 body

A body composed before #1574 carries `COMPOSER_MARKER` and the composer's
`<!-- l9-derived: head=… -->` stamp, written only by this composer. Neither
records the Problem text or the intent that wrote it; the derived stamp
digests Type of Change, Fix, Risk, Gates and Semantic change only. The local
receipts (`.l9/pr/pr-body.md`, `.l9/pr/pr-body-completion.json`) are rewritten
by every run, including the run that failed to replace the text. Nothing the
composer produced therefore proves the Problem is intent text.

## Evidence rule (the narrowest that covers #126)

A newer HEAD-bound intent may name the exact text it supersedes in a new
optional `pr-intent.json` field, `supersedes_problem`. The composer replaces a
legacy Problem with the stamped `PROBLEM-INTENT` region only when all hold:

1. the body is composer-managed: `COMPOSER_MARKER` and an `l9-derived` stamp;
2. the Problem section holds exactly the quoted text (line-ending and trailing
   whitespace normalized) and nothing else besides the template's HTML
   comments and a measured `Closes #n` line;
3. the section holds no `PROBLEM-INTENT` region (a stamped region follows
   #1574's digest rule) and the commit-derived Problem match did not apply.

Otherwise the text stays as written. A person's added or edited words break
the exact match (fail-safe). Once migrated, the region is stamped, so later
intents replace it without a quote. The field is optional and absent from
every existing intent, so `l9.pr_intent.v1` readers are unaffected.

`reviewer_focus` and `title` do not share this defect: `REVIEWER-FOCUS-INTENT`
dates from #912 and is replaced by every newer intent (its in-place-edit gap is
the deferred session debt `reviewer-focus-intent-overwrite`), and the title is
retitled from the current intent on every run.

## Acceptance criteria

1. [x] A legacy (pre-#1574) machine-written Problem plus a newer intent that
   quotes it is replaced by the stamped region
   (`test_legacy_machine_problem_is_replaced_when_the_newer_intent_quotes_it`,
   `test_load_intent_reads_supersedes_problem`).
2. [x] Person text stays: a non-composer body, person text beside the legacy
   Problem, a near-miss quote, and no quote at all each keep the Problem
   (`test_person_written_problem_in_a_non_composer_body_is_kept`,
   `test_person_text_added_beside_the_legacy_problem_is_kept`,
   `test_a_quote_that_does_not_match_exactly_keeps_the_legacy_problem`,
   `test_without_a_supersedes_quote_the_legacy_problem_is_kept`).
3. [x] The #126 body shape as a fixture:
   `ops/scripts/tests/fixtures/compose_intent_2/sce126_pre1574_body.md`, composed
   by `compose_pr_body.py` at `1e3ec864^` from the repro's Problem text.
4. [x] A post-#1574 body in the repro shape round-trips through GitHub and is
   replaced by newer intents; a person's in-place edit survives
   (`test_newer_intent_replaces_the_older_intent_problem_after_a_github_round_trip`,
   `test_a_second_newer_intent_replaces_the_first_replacement`,
   `test_a_person_edit_of_the_repro_problem_survives_a_newer_intent`).
5. [x] No existing test is skipped, weakened or deleted; all of
   `ops/scripts/tests` passes.

Tests: `ops/scripts/tests/test_compose_pr_problem_intent.py` (already in
`Repo.mk` `REPO_TEST_FAST_PATHS`).

## CTO ruling and residual risk (2026-12-07, 01:35 EST)

The CTO accepted the evidence rule: replacement on the intent author's exact
quote, combined with `COMPOSER_MARKER` and the `l9-derived` stamp.

Residual risk: the quote is the author's assertion, not a record the composer
produced. If a person rewrote a pre-#1574 Problem and the intent author then
quotes that person's exact text in `supersedes_problem`, the composer replaces
it. The exact match bounds this to text the author deliberately named in full;
it can never reach text the author did not quote, a section with anything
added, or a body the composer did not write.

## Rule 48 (CTO widening, 01:35 EST)

`rules/48-make-pr-remediation.mdc` ("Write the PR's prose before `make pr`")
documents `supersedes_problem`: what it is for, and that it never replaces
non-matching text or a body the composer did not write. Projections
regenerated with `ops/scripts/sync_generated_artifacts.py --force`
(`environment/generated/llm-rules/48-make-pr-remediation.md`, its MANIFEST and
`rules/RULES-MANIFEST.*`).
