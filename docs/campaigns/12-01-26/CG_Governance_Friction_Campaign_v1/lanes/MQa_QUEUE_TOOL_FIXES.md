# Lane MQ-a: `stack_safe_merge.py` queue fixes

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. Released for build by the master's GATE of 2026-12-01 (operator decision M10, "MQ: confirmed": MQ1 merge method MERGE; MQ2 orphan queue ref deleted by the operator; MQ3 `stack_safe_merge.py --queue/--run` is the sole sanctioned enqueue; the operator activates the queue last).
- Order: after G34 merges (same file, one writer). MQ-f follows this lane on the same file.
- Source: merge-queue readiness audit, `facts/merge-queue-readiness.md` (reported by the memory master, not verified by us). Function line numbers checked on `main` @ `78cc3748`: `select_merge_method` 471, `queue_state` 768, `disarm_call` 837, `dequeue_call` 850, `admit_for_queue` 936, `_withdrawn` 988, `withdraw` 1001, `main` 1163.

## Objective

The queue path of `ops/autonomy/stack_safe_merge.py` reports what actually happened and uses the declared merge method.

1. Dequeue is honest: on a surface where the REST call (`DELETE …/ccr/auto_merge`) does not remove a PR from the queue, `withdraw` re-reads the queue and reports `DEQUEUE_UNSUPPORTED` (non-zero exit), never success.
2. `_withdrawn` does not treat `queued=None` as withdrawn: `pulls/{n}.auto_merge` is null while a PR sits in a merge queue. Unknown queue membership is unknown, not withdrawn.
3. `queue_state` reads the whole issue timeline (paginated `per_page=100&page=N` until empty) and re-reads once before a decision.
4. Every `MERGED` record carries `merge_commit_sha` and `merged_by`, read back from the API.
5. `--run` on the queue path prints one top-level status line (`QUEUED`, `MERGED`, `REFUSED <reason>`, `DEQUEUE_UNSUPPORTED`) as the last line of output.
6. `admit_for_queue` goes through `select_merge_method`: a queue whose method is SQUASH never squashes a stack parent. The parent is refused with the reason, and the same rule applies as on the direct path.

## Paths (exclusive)

- `ops/autonomy/stack_safe_merge.py` (builder)
- `tests/ops/autonomy/test_stack_safe_merge_queue.py` (new; auditor writes it first; the builder never edits it)

## Tests first (auditor)

One failing case per objective item, through the module's existing seams with the `gh` transport mocked. Red evidence is recorded against `origin/main` before the builder starts.

## Non-goals

G34's rules check (kept as is); G02's declared-method and stacked-child design (G02 builds on this); `cto_train.py` (MQ-b); `merge_gate.py` (MQ-c, G19).

## runtime-impact

Every session on the account runs this tool. After merge, the only queue-path behaviour that changes is that the tool now reports failures it used to report as success. A session that relied on a silent dequeue sees `DEQUEUE_UNSUPPORTED`. The direct (non-queue) merge path is unchanged apart from the added `merge_commit_sha`/`merged_by` fields.

## What breaks if the queue is activated without it

A dequeue reports success while the PR stays queued. A queued PR reads as withdrawn. A long timeline is misread. Merge records lack their sha. Queue `--run` gives no status. A stack parent can be squashed.
