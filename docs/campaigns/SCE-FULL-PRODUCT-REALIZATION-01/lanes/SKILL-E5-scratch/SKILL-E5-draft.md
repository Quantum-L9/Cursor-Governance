# SKILL-E5 preparation (draft, no brief yet, nothing published)

Measured on the skill of `99cf6ee25` (E4, local) and compiler `6d60871`. Synthetic packs only.

## Disposition table

| Finding | Reproduced | Proposed disposition |
|---|---|---|
| SX-9 | yes | fixable in the skill |
| SX-11, no check in qualification | yes | fixable in the skill for contracts without ports |
| SX-11, nested expected value | yes, by reading: `member()` looks up `directive.revision` as one key | not inherited, if no second evaluator is written |
| SX-11, operations with ports | not checked | needs a decision: see below |

## SX-9

| Test calls added | Rows in `values_absent_from_their_evidence` | of them in the fixture cases | Report | Time |
|---|---|---|---|---|
| 0 | 222 | 46 | 0.09 MB | 6.8 s |
| 100 | 1,922 | 1,746 | 0.70 MB | 8.9 s |
| 400 | 7,022 | 6,846 | 2.55 MB | 14.0 s |

17 rows per test call; the 176 rows that are decisions never change.

Direction: follow test data through the law its case cites; group the rest by claim and file; keep every exact row in a
machine file beside the report. A test value no cited law covers stays visible.

## SX-11

A limit weakened from `le` to `lt` in the example with a store leaves the pack `QUALIFIED_FOR_COMPILATION`, without a finding.

Direction: weaken one condition at a time, let the compiler generate the operation from the weakened contract, and give it
the pack's own cases. No evaluator of the skill's own, so the sibling's defect cannot come back.
Tried on `guarded-decision.yaml`: 0.03 s for all changes; `le` to `lt` is not noticed with three calls, and is noticed once a
call at the limit is added.

## Open for the brief

1. Operations with ports are proven by functions of the product's suite. Noticing a weakening there means running that
   code. Today the skill reads it and never runs it. Run it through l9-conformance, or report these as not checked?
2. Is an unnoticed weakening a finding that blocks, or a review item? A change that is equivalent cannot be told apart
   by a tool in every case.
3. SX-9 changes the shape of one review topic. The report's schema is a contract: new topic beside the old one, or v2?
