# Lane MQ-c: `merge_gate.py` denies every enqueue route except the merge tool

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. Released by the master's GATE of 2026-12-01 (M10; the master's answer to the CTO-QUESTION on touching `merge_gate.py`: yes, narrowly).
- Order: independent of MQ-a/MQ-b/MQ-e; before MQ-d (the law describes the enforced behaviour).

## Objective

`ops/autonomy/merge_gate.py` denies the following outside `stack_safe_merge.py`, in **both** enforcement modes (`ops/config/merge-authority.json` `disabled` and `strict`):

1. GraphQL `enqueuePullRequest` (any `gh api graphql` body naming it);
2. `gh pr merge` whose base branch has a merge queue (the command enqueues there);
3. raw REST `PUT …/pulls/{n}/ccr/auto_merge` and its `curl` spelling.

The denial names the sanctioned route: `stack_safe_merge.py --queue/--run`.

## Relation to G19

G19 (single merge path, design-first, held) will own `merge_gate.py`. MQ-c is a narrow deny-list addition that lands first, and G19 absorbs it when built. MQ-c adds no single-path, verdict or policy logic and does not anticipate G19.

## Paths (exclusive)

- `ops/autonomy/merge_gate.py` (builder)
- `tests/ops/autonomy/test_merge_gate_enqueue.py` (new; auditor first; builder never edits it)

## Tests first (auditor)

Each of the three routes is denied in both modes. `stack_safe_merge.py --queue` and `--run` are still allowed. Existing allow cases are unchanged, which the existing `test_merge_gate*.py` suites prove by passing unedited.

## runtime-impact

Commands that work today and will be denied for every session, in both modes: `gh api graphql` with `enqueuePullRequest`; `gh pr merge` on a branch with a merge queue (none exists today, so nothing changes until the operator activates one); raw `PUT …/ccr/auto_merge` (today allowed while enforcement is `disabled`). The ready line names these exactly.

## What breaks if the queue is activated without it

Any session can enqueue around the tool, and the MQ3 carve-out is unenforced.
