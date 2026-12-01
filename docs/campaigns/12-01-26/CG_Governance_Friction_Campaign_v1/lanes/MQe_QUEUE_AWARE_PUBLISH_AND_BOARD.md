# Lane MQ-e: publish path, hygiene, board and remediation docs are queue-aware

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. Released by the master's GATE of 2026-12-01 (M10).
- Order: in parallel with MQ-a/MQ-b (disjoint paths). Lands before G22, which owns other merge text in `skills/l9-pr-remediation/references/run-contract.md`; G22 merges `origin/main` after this lane.

## Objective

1. `ops/scripts/open_pr_after_gate.sh` recognises GitHub's "queued for merging cannot be updated" refusal. It fails fast with that reason instead of treating it as a non-fast-forward (reported around lines 294-316, not verified by us).
2. `.github/workflows/branch-hygiene.yml` skips `gh-readonly-queue/*` refs.
3. `ops/autonomy/pr_board.py`: under a merge queue, `BEHIND` is `wait` (the queue rebuilds the merge group), not `fix`. Without a queue the current behaviour is unchanged.
4. `skills/l9-pr-remediation/SKILL.md` and `references/run-contract.md`: dequeue and queue text corrected to match MQ-a. These are text only.

## Paths (exclusive)

- `ops/scripts/open_pr_after_gate.sh`
- `.github/workflows/branch-hygiene.yml`
- `ops/autonomy/pr_board.py`
- `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/references/run-contract.md`
- tests, new, auditor first, builder never edits: `tests/ops/scripts/test_open_pr_after_gate_queue.py`, `tests/github_workflows/test_branch_hygiene_queue_refs.py`, `tests/ops/autonomy/test_pr_board_queue.py`

## Non-goals

Any change to `make pr` gating or to merge authority; G22's single-merge-path redirect.

## runtime-impact

Every session's `make pr` changes only in the queued-PR case, which cannot happen until a queue exists. `pr_board` changes only where a queue is detected. Hygiene runs on schedule.

## What breaks if the queue is activated without it

`make pr` on a queued PR misreports a non-fast-forward. Hygiene flags queue refs. Agents catch up PRs the queue would rebuild anyway, which is today's churn.
