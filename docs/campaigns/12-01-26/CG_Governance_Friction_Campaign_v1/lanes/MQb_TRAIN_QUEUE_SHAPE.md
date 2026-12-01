# Lane MQ-b: `cto_train.py` accepts the queue output shape

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. Released by the master's GATE of 2026-12-01 (M10).
- Order: after MQ-a (MQ-a defines the queue output). G02's train design (`cto_train.py`, S33) follows this lane.

## Objective

`ops/autonomy/cto_train.py` parses `stack_safe_merge.py`'s queue-path output as produced after MQ-a. A real queued merge ends the step as `MERGED`, with sha and merger, or as `QUEUED` and waiting, never `DEFERRED`. The readiness audit reports the rejection at about lines 421-455 and 681 (reported, not verified by us).

## Paths (exclusive)

- `ops/autonomy/cto_train.py` (builder)
- `tests/ops/autonomy/test_cto_train_queue.py` (new; auditor first; builder never edits it)

## Tests first (auditor)

Each of the MQ-a status lines (`QUEUED`, `MERGED`, `REFUSED`, `DEQUEUE_UNSUPPORTED`) maps to the right train state. A `MERGED` record without `merge_commit_sha` is an error, not success.

## Non-goals

G02 items (declared method, S33 tree-hash check); `stack_safe_merge.py`.

## runtime-impact

Only CTO sessions that run `cto_train.py run` see a change: queued merges stop stalling the train.

## What breaks if the queue is activated without it

A train reports `DEFERRED` on a merge that happened and stops.

## Amendment 2026-12-01: non-queue merging stays byte-identical

Operator constraint (2026-12-01, verbatim, binding on MQ-a/b/c/e/f and G34): "it's important to NOT break merging without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other repo's stay as they are".

1. Queue detection is per repository and base branch, read live.
2. A non-queue base behaves byte-identically to today. `--queue` on a non-queue base refuses: no silent fallback, no auto-merge.
3. A detection failure fails closed for that one merge only.
4. MQ-c denies enqueue routes only.
5. Regression fixtures for every non-queue repository shape (organization rules only: CEG, Constellation.Gate, .github, Gate_SDK; l9-ci-core; EIE; l9-ci-sdk strict with two checks; Cursor-Governance strict with several checks and no queue) give identical decisions and merge calls before and after; the auditor generates the expected values from the pre-change tree.
6. G34: on a non-strict base, behind plus `mergeable`/`unstable` still merges (fixture).
7. Only the operator activates the queue, on Cursor-Governance `main` only ([runbook](../facts/merge-queue-activation-runbook.md)).
