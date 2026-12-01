# Merge-queue readiness of Cursor-Governance `main` (held design input)

Source: memory master session_013kCcgPfPw3xp9K6NJXpS62, relayed by the master CTO on 2026-12-01 at 18:29Z.
**Reported, not verified by us**, except the function line numbers marked "checked" (on `main` @ `78cc3748`).
The operator confirmed the queue decisions on 2026-12-01 (M10: MQ1 merge method MERGE; MQ2 the operator deletes the
orphan ref; MQ3 `stack_safe_merge.py --queue/--run` is the sole sanctioned enqueue; the operator activates the queue last).

| # | Item | Owner |
|---|---|---|
| 1a | `stack_safe_merge.py` REST dequeue (`DELETE …/ccr/auto_merge`; `disarm_call` 837, `dequeue_call` 850, `withdraw` 1001 checked) does not dequeue (their F6, #1145) | MQ-a |
| 1b | `_withdrawn` (988, checked) treats `queued=None` as withdrawn; `pulls/{n}.auto_merge` is null while queued | MQ-a |
| 1c | `queue_state` (768, checked) timeline read is one page | MQ-a |
| 1d | `MERGED` records (~1021, ~1078) lack `merge_commit_sha` and `merged_by` | MQ-a |
| 1e | `--run` queue path prints no top-level status (~1250) | MQ-a |
| 1f | `admit_for_queue` (936, checked) skips `select_merge_method` (471, checked): a SQUASH queue squashes stack parents | MQ-a |
| 2 | `cto_train.py` (~421-455, 681) rejects the queue output shape (DEFERRED on a real merge) | MQ-b |
| 3 | `merge_gate.py`: GraphQL `enqueuePullRequest` unrecognised; `gh pr merge` on a queue base enqueues; raw `PUT ccr/auto_merge` allowed while enforcement is disabled | MQ-c (G19 later absorbs it) |
| 4 | CANONICAL_LAW §6.2.12 item 4 (~1368) and rule 48 (~108) deny auto-merge enablement, which on REST is the enqueue | MQ-d (root law; drafted for the master, not released for publication) |
| 5a | `open_pr_after_gate.sh` (~294-316) treats "queued for merging cannot be updated" as non-fast-forward | MQ-e |
| 5b | `branch-hygiene.yml` should skip `gh-readonly-queue/*` | MQ-e |
| 5c | `pr_board` BEHIND→FIX under a queue | MQ-e |
| 5d | `l9-pr-remediation` docs stale on dequeue | MQ-e (G22 follows on the same file) |
| — | G34's "behind under a strict rule" check changes meaning under a queue | MQ-f |

History, as reported: the 2026-11-21/22 queue stalled on full-suite `merge_group` runs; two bypass merges happened during
that queue; the orphan ref `gh-readonly-queue/main/pr-1140-…` still exists (operator deletes it, MQ2).

Proof after activation (proposed by the memory master): one PR through `stack_safe_merge --run`, then a two-PR `--queue` set.

## Verified 2026-12-01 ~21:05Z (Cursor-Governance CTO)

"Stalled on full-suite `merge_group` runs": the November `merge_group` runs of Test Suite ran the full suite (about 8500
tests, 741 s average) and Core took 1283 s average; that is the slowness. The 8 failed entries were real
(`tests/ops/memory/test_egress_boundary.py`), not a stall. Since #1162 the queue runs the bounded `make test-fast`.
Detail, trigger coverage and job ids: [merge-queue-activation-runbook.md](merge-queue-activation-runbook.md).
