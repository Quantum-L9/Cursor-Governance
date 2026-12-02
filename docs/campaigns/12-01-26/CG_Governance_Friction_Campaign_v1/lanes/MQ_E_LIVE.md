# Lane MQ-E-LIVE: queue membership before a push, decided by live evidence

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. CTO ASSIGN, master ruling 2026-12-02 15:10Z (MQ-E-DEADLOCK).
- **This lane SUPERSEDES R10-NOEVENTS** (CTO ANSWER 2026-12-02, recorded in
  `tests/ops/scripts/test_open_pr_after_gate_queue_r10_ruled.py`): "a timeline with no merge-queue events is
  unknown on a queue base: no push". Under that ruling, once `ops/config/merge-queue.json` listed
  `Quantum-L9/Cursor-Governance` `main` (#1366), no open pull request that had never been enqueued could be
  updated through `make pr`: every builder repair on the repository was refused.

## Objective

`ops/scripts/open_pr_after_gate.sh` (`_refuse_push_to_queued_pr`) decides whether an open pull request on a queue
base is in the merge queue from **positive, live evidence**, and fails closed only when a read fails.

1. The queue file still decides whether a base is a queue base (MQ-c, unchanged). On a plain base nothing is read.
2. On a queue base, the base's **live** `merge_queue` rule is read over REST through `stack_safe_merge.queue_rule`,
   the merge tool's own read (one implementation, called from the shell through a small Python entry, not a copy).
   A failed read refuses the push.
3. No live rule: the pull request cannot be queued, so the push is allowed, with the same drift warning the merge
   tool prints (`stack_safe_merge.queue_drift`: the file declares a queue GitHub does not report).
4. A live rule: the pull request is queued **if and only if** a ref
   `refs/heads/gh-readonly-queue/<base>/pr-<n>-<sha>` exists (REST
   `git/matching-refs/heads/gh-readonly-queue/<base>/pr-<n>-`) **or** the latest merge-queue event on its issue
   timeline is `added_to_merge_queue`. If both reads succeed and neither shows it queued, it is not queued and the
   push is allowed. If either read fails, the push is refused.
5. No override variable.

A ref for another pull request never counts: the prefix ends in `pr-<n>-`, and every returned ref must match
`gh-readonly-queue/<base>/pr-<n>-<hex>` exactly, so `pr-12` is not `pr-123`. The stale ref
`gh-readonly-queue/main/pr-1140-6106fece…` that exists today therefore does not refuse any other pull request. For
PR 1140 itself, under a live rule, a push is refused: its ref says it is queued, which is the correct answer from the
evidence available.

## Paths

`ops/scripts/open_pr_after_gate.sh`, `ops/autonomy/stack_safe_merge.py` (the shared entry point), tests, this spec.

## Tests

- no live rule + no events: allowed, with the drift warning;
- live rule + this PR's ref present: refused;
- live rule + no ref + no events: allowed;
- live rule + last event `removed_from_merge_queue`: allowed;
- live rule + last event `added_to_merge_queue`: refused;
- each read failing (rule, refs, timeline): refused, one case per read;
- a ref for a different PR number (including the `pr-1140` shape) does not refuse this PR.
