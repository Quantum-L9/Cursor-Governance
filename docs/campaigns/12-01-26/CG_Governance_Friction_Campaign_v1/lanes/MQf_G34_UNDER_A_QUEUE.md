# Lane MQ-f: G34's rules check adapted to a merge queue

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. Released by the master's GATE of 2026-12-01 (M10).
- Order: after G34 and MQ-a (same file, one writer in sequence).

## Objective

When the target branch has a merge queue and strict up-to-date is off, `stack_safe_merge.py --queue/--run` treats `behind` as enqueue, not refusal. These still refuse:

- a required status context absent, pending or not success at the exact head;
- unmet review-thread resolution;
- `mergeable_state` `blocked` for any reason other than queue membership;
- unreadable rules (fail closed, as in G34).

## Paths (exclusive)

- `ops/autonomy/stack_safe_merge.py` (builder)
- `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py`: the **auditor** amends its own G34 test file; the builder never edits it

## runtime-impact

None until a queue exists on a branch. After activation, `--queue` on a behind PR enqueues instead of being refused.

## What breaks if the queue is activated without it

Depending on the rule set read, `--queue` on a behind PR is refused, so the queue never fills, or a failing head is let through.

## Amendment 2026-12-01: non-queue merging stays byte-identical

Operator constraint (2026-12-01, verbatim, binding on MQ-a/b/c/e/f and G34): "it's important to NOT break merging without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other repo's stay as they are".

1. Queue detection is per repository and base branch, read live.
2. A non-queue base behaves byte-identically to today. `--queue` on a non-queue base refuses: no silent fallback, no auto-merge.
3. A detection failure fails closed for that one merge only.
4. MQ-c denies enqueue routes only.
5. Regression fixtures for every non-queue repository shape (organization rules only: CEG, Constellation.Gate, .github, Gate_SDK; l9-ci-core; EIE; l9-ci-sdk strict with two checks; Cursor-Governance strict with several checks and no queue) give identical decisions and merge calls before and after; the auditor generates the expected values from the pre-change tree.
6. G34: on a non-strict base, behind plus `mergeable`/`unstable` still merges (fixture).
7. Only the operator activates the queue, on Cursor-Governance `main` only ([runbook](../facts/merge-queue-activation-runbook.md)).
