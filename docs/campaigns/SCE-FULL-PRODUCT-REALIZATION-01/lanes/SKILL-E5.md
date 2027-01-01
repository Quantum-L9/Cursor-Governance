# SKILL-E5 — a readable report, and test calls that notice a weaker rule (DRAFT, unfinished)

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, work package E5 of the expression skill, the last one.
Brief-SHA256: e215e200f5e4a68008d7eb4927fb2ea4bfc24b305f23da0e1c03bf4304a89869

Base of this draft: `99cf6ee258fbe0cc30f73710591b764b81ab8748` (SKILL-E4, #2530).
Scope: `skills/l9-architecture-expression/**` and this file. No merge authority.

## Disposition (AC-1, provisional)

| Finding | Reproduced | Disposition |
|---|---|---|
| SX-9 | yes: 17 rows per test call, 222 rows become 7,022 with 400 calls, 2.55 MB, 14 s | to be fixed here |
| SX-11, no check in qualification | yes: a limit weakened from `le` to `lt` stays `QUALIFIED_FOR_COMPILATION` without a word | to be fixed here, contracts without ports |
| SX-11, nested expected value | yes, by reading: a sibling checker looks up `directive.revision` as one key | not inherited: the compiler's own `evaluate_assertion` reads the path |
| SX-11, operations with ports | | not checked, counted and named (decision 1); running them through l9-conformance is a later package |

# Hand-over

## Done (in this commit, not finished, no test written yet)

- `scripts/weakened_rules.py`. Changes one rule at a time (guard removed, refuses as another outcome, comparison moved by
  one, part of `and`/`or` removed, written value of a result changed), lets the compiler lower and render the operation
  (`python_behavior`), and asks the lowered cases of `fixture-ir.json` again with the compiler's `when_steps`,
  `resolve_path`, `evaluate_precondition` and `evaluate_assertion`. The unchanged contract is asked first; if a case
  fails, the result is `void`. Report: `operations` (changes, noticed, `not_noticed`, `no_difference` with proof,
  `not_built`, `not_asked`), `not_checked` with reason, `every_change_was_noticed`. Bounds: 4,000 changes, 400,000 runs.
- Wired: the bridge calls it after the conformance closure (`weaker_rules`), the report has the field `weakened_rules`, and
  `for_review` the topic `weaker_rules_no_call_notices`. The three synthetic packs still qualify, and their operations
  are named as not checked.
- `scripts/evidence_groups.py`. `grouped(rows, TestData(pack.visible, operations))` gives groups by claim and file and every
  row with its group. Not called by the qualifier yet.

Measured with the scripts in `SKILL-E5-scratch/`:

| | Result |
|---|---|
| `guarded-decision.yaml`, 3 calls | 6 of 12 changes not noticed, the moved limit among them |
| the same with 7 calls, one at the limit | all 12 noticed |
| the same with 1,400 calls | about 0.13 s |
| 400 extra calls, one value hidden in one of them | 7,023 rows, 53 groups (52 without them), no row lost, the hidden value alone in a group with its reason |

## Open

1. `qualify --out DIR`: `report.json` with everything and the old topic unchanged, `rows.jsonl` with each row and its group,
   and a printed part without the old topic's rows. Each group says how to find its rows (file and group name). `DIR`
   must be outside the pack. Without `--out` the output stays as today plus the new topic beside the old one.
2. Points of a blind review (work item 5): in `validate_expression.py`, beside `OMISSION_REVIEW_GAP`, a list with every point
   (message, key): reconciled with its claims, or unresolved with the reason (no claim carries it; the reviewer never
   saw this claim; they disagree on materiality). A pack that says `external_omission_review: completed` without a
   review given: unresolved.
3. A synthetic pack with a behavior contract without ports, for AC-4 to AC-6. Plan: add `decide_loan` from
   `references/contract-examples/guarded-decision.yaml` to the lending specimen, in the tests only, with fixture cases and
   `local_call_surfaces`.
4. Tests for AC-2 to AC-7, the cost of the new CI tests, the added time of a qualification (AC-7).
5. The proof "an earlier guard already required exactly this" is untested.
6. Reference documents, `SKILL.md`, version 1.8.0 and the generated registries, this spec.
7. Added by the CTO (SCEF-M179): a witness whose body is only `pass` blocks (`WITNESS_RUNS_NO_OPERATION`) also when a plain
   registering decorator registers it. `registers()` in `closed_code.py` already proves that such a decorator does nothing
   else. Today `runs_nothing()` counts every decorator as a call, so such a witness is only listed for review.
   Where: `Suite.shows` in `law_chain.py`, after the closed list accepted the witness. Look at the function without the
   decorators that `registers()` accepts; any other decorator keeps it in the review list. Tests to change with it, both of
   this lane's builder: `test_witness_in_name_only` (the decorated `pass` blocks again) and the case `@witness('w')` in
   `test_code_that_can_be_judged_without_following_anything`. The reference document and SKILL-E3.md describe the old state.
8. #2512 is on main (`cd1debe7`). #2530 holds main at `3b6d76e99`. After #2530 is merged: apply this patch on its base, then
   merge main. #2512 changed `law_chain.py`, `expression_fidelity.py` and their tests.
9. One lint error: a local name `table` in `native_compiler_bridge.py` hides the import this draft adds.

## Decided

- No evaluator of the skill's own. A changed contract the compiler does not lower is `not_built`, never "noticed".
- The product's own entry point decides the form of an answer, and that code is never run. Two forms are tried: the value
  beside the outcome, and spread into it. The one in which the unchanged contract passes is used and named
  (`answers_read_as`). If neither passes, the result is `void`.
- A test value is explained when its case cites only laws the pack declares and a contract or such a law names its field. A
  text that is expected must itself be named there or stand in the request. This compares names; whether the law is
  about the value, only a reader sees. The spec has to say so.
- Groups of unexplained test values are made by kind of reason, not by name, so their number does not grow with the calls.
- A weaker rule nobody notices is a review item, never a finding (decision 2 of the brief).
