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

## Amendment 2026-12-01: non-queue merging stays byte-identical

Operator constraint (2026-12-01, verbatim, binding on MQ-a/b/c/e/f and G34): "it's important to NOT break merging without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other repo's stay as they are".

1. Queue detection is per repository and base branch, read live.
2. A non-queue base behaves byte-identically to today. `--queue` on a non-queue base refuses: no silent fallback, no auto-merge.
3. A detection failure fails closed for that one merge only.
4. MQ-c denies enqueue routes only.
5. Regression fixtures for every non-queue repository shape (organization rules only: CEG, Constellation.Gate, .github, Gate_SDK; l9-ci-core; EIE; l9-ci-sdk strict with two checks; Cursor-Governance strict with several checks and no queue) give identical decisions and merge calls before and after; the auditor generates the expected values from the pre-change tree.
6. G34: on a non-strict base, behind plus `mergeable`/`unstable` still merges (fixture).
7. Only the operator activates the queue, on Cursor-Governance `main` only ([runbook](../facts/merge-queue-activation-runbook.md)).

## Amendment 2026-12-01: item 1 refuses a push to a queued PR (master ruling, 20:58Z)

A push to a queued PR's branch silently ejects the entry. `open_pr_after_gate.sh` recognises the queued state and
refuses the publish with the reason before pushing. This lives here, where publication already lives, not as a new
`merge_gate.py` denial; MQ-c stays limited to enqueue routes. If the check cannot see queue membership before the push,
that is a CTO-QUESTION.

## Amendment 2026-12-01: item 5, `pr_board` false wait (F-BOARD-WORKFLOW-WAIT)

`ops/autonomy/pr_board.py:379-406` resolves required workflow names through `repositories/{repo_id}/…` (:395); the
agent proxy refuses numeric-ID paths (403, probed 2026-12-01T19:55Z); the `except` at :401-402 swallows it, and
`decide` (:713-728) then reports the unmatched required workflow as pending, a false "wait" (#1283, #1287, #1292,
#1294). Fix: an unresolvable required-workflow name is a distinct named state, "cannot resolve required workflow:
<reason>", never pending. On a non-queue base the merge tool does not block a merge GitHub reports clean/unstable with
the required contexts green (today's behaviour); under a queue base it refuses with the reason.
`stack_safe_merge.py:861-863` imports `pr_board.board_for`, so this needs the non-queue consumer fixtures and lands
after G34. `pr_board.py:395` is the only `repositories/{id}/` caller in `ops/`. DEGRADED_MODE row: the proxy refuses
`repositories/{id}/` paths.
