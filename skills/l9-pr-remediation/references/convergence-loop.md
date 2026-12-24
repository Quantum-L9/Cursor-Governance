<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: convergence_loop
tags: [pr, convergence, loop, ci, local-verify, board]
owner: igor_beylin
status: active
version: 3.9.0
updated: 2026-12-19
/L9_META -->

# Convergence Loop

## Purpose

After publishing the **single** planned commit (made by `publish_cycle.py`, verified and pushed by the `make pr` gate), continue the next independent PR **and** start MERGE_NOW for any PR already in `merge_now` once `hold_merge` is false. Independent non-overlapping remediations stay concurrent. **Own the subscribed PRs until they are merged through the one merge command or reported MERGE_PENDING (strict mode adds who may cause that merge: [merge-authority-strict.md](merge-authority-strict.md)). Poll remediating PRs.** The human is not watching. Do not stop with a reinvoke YNP because required checks are still running.

**Replies come before acceptance, never after it.** A lane replies to and resolves its PR's threads the moment its own push lands, then writes its result document. Accepting that document (`pr_fleet.py accept`) comes after the lane has replied and never gates the replies: the parent never holds or batches a lane's replies until it accepts, and never waits for all lanes. A lane's only GitHub output is those replies and resolutions.

A second cycle is **not** the normal path. It is only for signals that did not exist at census time. See [remediation-plan.md](remediation-plan.md).

## Key Principle: Local-First, Independently Confirmed

The `make pr` gate is the remediator local gate. Remote CI is an **independent** confirmation, not a discovery loop and not implied by local `Passed`. Pytest and conformance stay on CI. The one local test run is the finding's **Proves the fix** command ([fix-engine.md](fix-engine.md) § Test Fixes); CI runs are never duplicated, and `ops/autonomy/ci_receipts.py` says what CI already proved.

- `make pr` does not push while its gate is `Failed`; a repair joins the same commit (`publish_cycle.py --amend`).
- If a later snapshot already shows a red required check that names a source file this PR owns, classify the delta (`CODEBASE` / `ENVIRONMENT` / `CI_PIPELINE`). That is not automatic protocol failure.
- Document any local/remote delta as a finding for the next cycle.
- Status vocabulary: `Passed` / `Failed` / `Skipped` / `Unknown` / `NotApplicable`. Do not claim remote `Passed` until `gh run view` (or equivalent) shows it on the exact head SHA.

## Loop Architecture

```text
┌─────────────────────────────────────────────────────────┐
│              REMEDIATION CYCLE                            │
│                                                          │
│  census → plan (GATE) → fix ALL → publish_cycle.py (ONE) │
│  authorize-release → make pr (gate = local verify)       │
│  → reply_threads.py --converge at once (lane, per push)  │
│                                                          │
└──────────────────────┬───────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│              NEXT PR + MERGE_NOW                          │
│                                                          │
│  1. Record head SHA; accept the lane's result document   │
│  2. Re-query reviewThreads                               │
│  3. Launch the next wave (pr_fleet.py) + MERGE_NOW       │
│  4. FIRST_MERGE_GATE then merge any PR in merge_now      │
│                                                          │
│  → merge the oldest safe green PR now; do not wait       │
│  → remediator polls the required-check wait; merge CLEAN │
│  → new post-push comments already present: one more      │
│  → skipped census / unrun local gate: protocol failure   │
│  → max cycles: STOP + partial report                     │
└─────────────────────────────────────────────────────────┘
```

## Own until merged

When subscription is refused (GraphQL blocked on this surface), no activity events arrive: watcher lanes and scheduled checks own observation instead ([fleet-waves.md](fleet-waves.md) § Fallbacks).

Subscribe to every in-scope open PR at preflight (`viewerSubscription`; `ops/scripts/lib/gh_subscribe_pr.sh` → GraphQL `updateSubscription` when not `SUBSCRIBED`). Never `PUT issues/{n}/subscription` (that route 404s). A classified GraphQL refusal or subscribe WARN does not waive ownership.

After remediator publish, record the head SHA, launch a background watcher lane (`pr_fleet.py assign --kind watch`, `l9-watch` role — [fleet-waves.md](fleet-waves.md)), and take one status read of that PR. Continue independent work. The watch lane runs `ops/autonomy/pr_watch.py` once; that helper is the only poller and the only writer of that PR's board receipt during the wait. A local receipt is not live GitHub unless `source=live_pr_board`, `head_sha` matches the live head, and `observed_at` is inside the 60-second TTL. If the live probe is denied, the watcher returns `blocked` immediately. The watcher reports the terminal observation (`board=merge` at the assigned head, a required check turning red, a moved head, a closed PR, or timeout); a watcher report does not waive ownership of the terminal result. When the PR enters `merge_now`, assign `--kind merge`. Never tell the human to re-invoke `/l9-pr-remediation` because CI is still running.

If CI is already red on a source file this PR owns:

1. Fetch the failure logs: `gh run view {RUN_ID} --log-failed`
2. Identify the **delta** — what's different between local ruff/hooks and CI.
3. If fixable locally in **source** → fix, then the next cycle's `publish_cycle.py`, `authorize-release` and the receipt's `make pr` (a file outside the PR routes to a stacked child PR, ADR-0052).
4. If environment-only → classify `ENVIRONMENT` or `CI_PIPELINE` on the **edit** axis. Note it. **Do not** edit workflows to skip or weaken the failing job. That classification says you may not patch the file; it does not park the PR.
5. If unfixable → defer with reason "CI environment delta" **and** declare it to the board: `pr_board.py --unfixable-check "{required check name}"`. Only then is that PR `leftover`. An undeclared pipeline note leaves the PR on the train. Required checks **in progress** are `board=wait`, not a finish — keep polling.

## Convergence Gate

This PR is ready for the train when ALL conditions are true:

| Condition | Check Method |
|-----------|-------------|
| Local verify Passed | the `make pr` gate receipt (`.l9/pr/gate-receipt.json`, `l9.pr_gate_receipt.v2`) names this head (`gate_receipt.py --gate D`) |
| Head SHA recorded | the live head (`pr_live.py check`) equals the cycle receipt's commit, or the gate's writer-rewrite commit on it (`gate_receipt.py --gate E`) |
| No new unresolved review comments already present | Compare comment count/timestamps before and after push |
| All review threads resolved | GraphQL `isResolved: false` count is 0 (any author) |
| All code-review agent threads answered | Every `github-code-quality[bot]` / Copilot thread has a canonical reply ([code-review-agents.md](code-review-agents.md)) |
| All blocking findings resolved | Internal tracking: all `blocking` findings have status `fixed` |
| All actionable findings resolved or deferred | Internal tracking |

| Board says merge | `pr_board.py --repo {owner}/{repo} --pr {n} --json` returns `board: merge` at the current head |

Required-check success **is** the remediator wait before `stack_safe_merge.py --run`. Local `Passed` is still not remote `Passed`. "Required" means present in the union of branch protection and repository rulesets — a red check outside that set never held the train.

## Re-Ingestion (When Not Converged)

When convergence gate fails due to new review comments already present, re-ingest only NEW signals:

1. **New CI failures already red:** Only failures on the latest completed run that name a source file this PR owns.
2. **New review comments:** Only comments with `created_at` after the last push timestamp.
3. **Resolved comments:** Remove from finding list if a thread was resolved.

Do NOT re-process findings already fixed or deferred in previous cycles.

## Cycle Tracking

Maintain state across cycles:

```yaml
cycle_state:
  current_cycle: 1
  max_cycles: 3
  push_timestamps: ["2026-06-17T10:00:00Z"]
  findings_fixed: ["ci-1", "review-3"]
  findings_deferred: ["review-7"]
  findings_remaining: ["ci-2"]
  local_verify_gates_count: 1
  local_verify_passed_before_push: true
```

## Convergence Report

When converged OR max cycles reached, emit:

```yaml
convergence_status: converged | partial | blocked
cycles_run: {integer}
max_cycles: 3
cycles_exhausted: true | false
pushes_total: {integer}  # should equal cycles_run
commits_total: {integer}  # should equal cycles_run

findings_summary:
  total_ingested: {integer}
  fixed: {integer}
  deferred: {integer}
  remaining: {integer}

local_verify_iterations: {integer}  # total across all cycles
local_verify_green_before_every_push: true | false

local_verify: Passed | Failed | Unknown
remote_ci: Passed | Failed | Unknown | NotApplicable
new_comments_after_final_publish: {integer}

board: merge | fix | wait | leftover      # ops/autonomy/pr_board.py at this head
board_reason: "{helper reason}"
board_declaration: ""                      # --human-decision / --unfixable-check, required for leftover
open_prs: {integer}                        # mission target is 0

deferred_items:
  - id: "review-7"
    reason: "Requires architectural decision"

protocol_violations:
  - "None" | list of any batch/verify violations that occurred

minimum_safe_next_action: "own_required_checks_then_merge" | "merge_train_oldest_first" | "manual review of deferred items" | "run another cycle"
```

## Stop Conditions

MUST stop the loop when:
- `cycles_run >= max_cycles` → emit `partial`
- Local verify Passed AND no new actionable codebase signals → emit `converged` for **this PR**. Do not merge until FIRST_MERGE_GATE. Then MERGE_TRAIN (own the required-check wait; do not hand off).
- `pr_board.py` returns `leftover` for a PR → that PR is `partial`, and the status must quote the declaration (`--human-decision` or `--unfixable-check`) that produced it **and** the GitHub issue opened for `l9-issue-remediation` ([issue-handoff.md](issue-handoff.md)). Edit-axis notes alone are **not** that declaration and are not a stop condition: attempt the merge first. Do not ask the human to unblock. `fix` means another cycle for that PR; `wait` means keep polling.
- Poll worker `merge_eligible` on a stale SHA → ignore; never merge from it
- A fix causes an unrecoverable regression → emit `blocked`
- GitHub API is rate-limited and retry fails → emit `blocked`
- User sends a stop signal → emit `partial` with current state

## Configuration

Defaults live once, in `SKILL.md` → Defaults. This file does not restate them.
