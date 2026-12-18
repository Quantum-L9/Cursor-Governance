# Merge queue proof log

Dated observations for the proofs in
[merge-queue-activation-runbook.md](merge-queue-activation-runbook.md) §4 and
the rollout bar in §7. Each entry says what was read, from where, and when.

## 2026-12-16: GitHub reports `behind` on a queue base under strict

- **Observed.** `GET repos/Quantum-L9/Cursor-Governance/pulls/2136` returned
  `mergeable_state: "behind"` with base `main`. That base carries the
  `merge_queue` rule of ruleset 20855699.
- **Strict at that time.** It was on at two levels, read from
  `rules/branches/main`:
  - the organization ruleset 21895545;
  - the repository ruleset 20855699, beside its queue rule.
- **Consequence.** A green PR in that state gets `board=wait` from
  `ops/autonomy/pr_board.py`, in the `queue_behind` branch. Enqueueing needs
  `board=merge` (`stack_safe_merge.py` `admit_for_queue`), so nothing enqueues
  such a PR.
- **Effect of the #2136 case.** That PR was red (`Analyze (central Core)`
  failing), so it was `board=fix` and no green PR was stalled.
- **Rollout bar (§7) item 2, strict policy off.** Not met on either queue
  repository while the organization ruleset keeps strict on.

## 2026-12-17: Core reuses a passing receipt on an identical tree

- **Change.** Quantum-L9/l9-ci-core#655 merged as `8e51b0d`
  (`docs/receipt-reuse.md`, AGENTS.md §76 there).
  - It adds the step "Reuse a passing receipt" to the analyze job of
    `org-ci.yml`.
  - That step can skip repository verification on a `pull_request` or
    `merge_group` run whose tree equals a tree this pull request has already
    passed on.
- **First consumer runs.** The step ran on Cursor-Governance Organization CI
  runs 49947818521 (#2178) and 49948387403 (#2179). Both were the first run of
  their pull request, so nothing was reused and verification ran in full.
