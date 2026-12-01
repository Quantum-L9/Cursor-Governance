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
