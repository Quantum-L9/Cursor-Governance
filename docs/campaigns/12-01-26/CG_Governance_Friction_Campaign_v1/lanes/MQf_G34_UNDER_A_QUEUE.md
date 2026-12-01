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
