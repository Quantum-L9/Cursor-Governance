<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: converge_hot_path
tags: [pr, converge, hot-path, waves, merge-train, merge-queue, done-when, final-status]
owner: igor_beylin
status: active
version: 1.0.0
updated: 2026-12-18
/L9_META -->

# Hot Path (Converge)

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.converge`: intent is Converge. Moved out of `SKILL.md` at pack 6.0.0; this file is the only home of the text below. Each of steps 3–9 names a manifest entry (`converge_step_3` … `converge_step_9`); load that entry's artifacts when the step runs, not before. Law numbers are those of [converge-laws.md](converge-laws.md). When `ops/config/merge-authority.json` says `strict`, [merge-authority-strict.md](merge-authority-strict.md) adds the authorization parts of steps 0, 2 and 10.

0. **Plan the fleet (read-only).** Load [run-contract.md](run-contract.md). Cache remediator verbs, fingerprint the venv (`UV_PYTHON` = uv-managed **native** CPython; never `uv python find --system`). Then one planner call; subscribe every PR it lists (`ops/scripts/lib/gh_subscribe_pr.sh`, runs in parallel; a classified GraphQL refusal does not waive ownership). Reuse a worktree that already holds a branch (`git worktree list`); `worktree_add_wired.sh` only when none exists. Bind the audit packet and overlay the wave. Do not edit a PR in this step. For every PR about to be edited, ingest with `--audit` when `path` is bound. Same-head `mutation_eligible` units enter remediation first, concurrently when claims do not conflict.

```bash
# TEMPLATE — substitute owner/repo from the verified gh target in this run
GOV_PY="${GOV_PY:-$PWD/.venv/bin/python}"
"$GOV_PY" ops/autonomy/pr_fleet.py plan --repo {owner}/{repo} --board --json
"$GOV_PY" skills/l9-pr-remediation/scripts/require_audit.py \
  --repo {owner}/{repo} --fleet .l9/pr/fleet.json \
  --output .l9/pr/audit-bind.json
"$GOV_PY" ops/autonomy/pr_fleet.py apply-bind --repo {owner}/{repo} --json \
  --audit-bind .l9/pr/audit-bind.json
#   → .l9/pr/fleet.json: prs, waves, hold_merge, merge_now
```

Emit `RUN_CONTRACT` from the receipt including `hold_merge`.

1. **Discover gates (read-only).** Cache verify=`make precommit-repo`, publish=`git push` (in-scope: every touched file is already in the PR diff) and publish_scope_expansion=`PR_STACK=auto PR_REMEDIATE=0 make pr` (a file outside the PR diff). Do not edit CI surfaces.
2. **Launch wave 1 in one message (profile caps).** If `hold_merge` is true, skip `--kind merge`. Launch `--kind remediate` for every PR in `waves.first_wave.remediate` in **one** message. Otherwise, for every PR in `waves.first_wave.merge`: `pr_fleet.py assign --kind merge --pr {n} --record --prompt`, then launch the managed `l9-pr-remediation` Task (background) to run `stack_safe_merge.py --head-sha {head} --run`; a MERGE_PENDING result (exit 3) is the lane's report. `--record` must write `.l9/pr/assignments/` before Task launch. For every PR in `first_wave.remediate`: `--kind remediate`. For every PR in `first_wave.recon`: `--kind recon` → `l9-recon`. For every PR in `first_wave.watch`: `--kind watch` → `l9-recon` watcher. Each Task MUST set `subagent_type` to `l9-pr-remediation` (recon/watch: `l9-recon`) and the prompt MUST be that `--prompt` output verbatim, containing `assignment_id: <id>` from the recorded assignment. A prose-only Task with no type and no `assignment_id` is denied by host-native admission — do not weaken that gate. Host `subagentStart` runs `graphiti-prefetch.sh` before write; host `subagentStop` runs `graphiti-session-end.sh`. Then the remediator polls `first_wave.poll` and launches the next merge the moment `hold_merge` is false and `merge_now` grows. [fleet-waves.md](fleet-waves.md).
3. **Per PR (inside a lane): diagnose.** Run `scripts/ingest_signals.py` for this head (CI + reviews + CRA + scanners; `--audit` when a handoff is bound). Complete census before the first edit: when `sonar-project.properties` exists, Sonar is included without `--sonar`. Read cited files at the current head. Record observed / expected / root cause / Unknown. No edits yet. [signal-ingestion.md](signal-ingestion.md) + [code-review-agents.md](code-review-agents.md).
4. **Classify + write that PR's plan.** Path ownership and required-check severity come from `scripts/protocol.py`. Disposition, HUMAN, and FALSE_POSITIVE stay judgment. `scripts/validate_plan.py --findings` must PASS before any edit (required on Converge). Cycle 2 is rejected when finding ids were already in the plan-time ingest. `scripts/gate_receipt.py --gate B`. Companions if touching `pec/*`, `skills/*`, or `rules/*`. [finding-classifier.md](finding-classifier.md) + [remediation-plan.md](remediation-plan.md).
5. **Fix the planned batch.** All `disposition: fix` clusters, Sonar issues included, inside the assignment's allowed paths. Skip HUMAN / CI_PIPELINE / ENVIRONMENT after best-effort — open the issue handoff, continue. [fix-engine.md](fix-engine.md) + [issue-handoff.md](issue-handoff.md).
6. **Local verify (blocks commit).** `L9_REMEDIATOR=1 PR_STACK= PR_BASE=origin/main make precommit-repo`. If hooks rewrite files, commit the rewrite and re-run once. ≤5 iterations. Never `--no-verify`, `OPEN_PR=0 make pr`, `make precommit`, `--all-files`. Never merge `origin/main` as a CI fix. [validation-gates.md](validation-gates.md).
7. **One commit, one scope-invariant remediation publish.** Explicit `git add` of planned files only. Never `-u` / `-A`. Never `git reset --hard`. When every touched file is already in the PR diff, commit on the PR branch and publish via `git push` after `make precommit-repo`. When the fix touches a file outside the PR diff, in-place push is forbidden (ADR-0052): commit on the remediation child branch (`{branch}--fix` or stacked chain tip) and publish via `PR_STACK=auto PR_REMEDIATE=0 make pr`. Trailer `Remediation-Cycle: {repo}#{pr}/cycle-1`.
   **Live check (before this publish, and before any test run of 2 minutes or more).** `"$GOV_PY" skills/l9-pr-remediation/scripts/pr_live.py check --repo {owner}/{repo} --pr {n} --head {sha}`. Exit 3 = stop that PR. Exit 4 = re-plan.
   **Stacked PR.** When the fixed PR has PRs stacked on it, propagate a parent fix with `"$GOV_PY" skills/l9-pr-remediation/scripts/stack_propagate.py --repo {owner}/{repo} --from {n} --proves {proves.json}`; never hand-merge layers; test layers concurrently (the tool does). `{proves.json}` maps each stacked PR number to the "Proves the fix" commands you read and accept for it. Then run the printed `git push` commands in order.
8. **Reply + resolve.** Every thread, any author. Inspect cited files first. `python3 -u skills/l9-pr-remediation/scripts/reply_threads.py --repo {owner}/{repo} --input {threads.json}`. [review-replies.md](review-replies.md).
9. **Return the document; accept it.** A lane ends by writing its `l9.cursor-subagent.result.v1` document. The main agent runs `pr_fleet.py accept --assignment {id} --result {doc.json}`; `ACCEPTED` closes the lane, `ACCEPTED_INCOMPLETE` keeps the PR in the next wave, `REJECTED` re-assigns. Then launch the next wave (`mutation_waves[k]`) the same way, re-plan only if the fingerprint changed. [convergence-loop.md](convergence-loop.md).
10. **MERGE_TRAIN starts from MERGE_NOW in parallel with remediation.** Walk `merge_now` (not the whole fleet). Immediately before each merge re-run `pr_board.py` for that head, re-query `reviewThreads`, and let `stack_safe_merge.py` probe children. `board=merge` and in `merge_now` → launch `--kind merge`; a MERGE_PENDING result → record the tool's reason line and continue. `board=fix` → back to step 3 for that PR. `board=wait` → poll until `board=merge`. `board=leftover` → that PR only, with its declaration and issue handoff; independent trains continue. After any merge that touched generated paths, heal per [generated-heal.md](generated-heal.md). Re-plan when the fingerprint changes (a merge moves heads).
    **Merge queue.** When the base branch's rules carry `merge_queue`, the same executor enqueues instead of merging directly, and a set of PRs goes in one batch call, not PR by PR: take every PR in `merge_now` whose board is `merge` at its live head, and run ONE `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --queue {n}@{head} ...` in `merge_order` (bottom-up). It enqueues each PR, accepts it only when GitHub shows it queued at the granted head (otherwise disarms it: auto-merge is never left armed), then watches the set. The last output line is the run's status: `QUEUED`, `MERGED`, `REFUSED <reason>` or `DEQUEUE_UNSUPPORTED`. `MERGED` carries `merge_commit_sha` and `merged_by` read back from GitHub; `EJECTED` → back to remediation, then re-enqueue once green; a head that moves while queued is dequeued and reported MERGE_PENDING. A dequeue is never assumed: when GitHub still shows the PR queued after the dequeue call, the tool reports `DEQUEUE_UNSUPPORTED` (non-zero), and `UNBOUND_QUEUE_ENTRY` (exit 5) means no further enqueue runs for that repository until it leaves the queue. Unknown queue membership is unknown, never "withdrawn". A queue whose method would squash a stack parent refuses that parent with the reason, as the direct path does. While a PR is queued: never push to its branch (a push ejects the entry; `make pr` refuses it), and a `BEHIND` head is `board=wait` — the queue rebuilds the merge group, so do not catch it up by hand. A base without the rule keeps `--run`, byte-identical to today. Before enqueuing, `--queue` probes each PR against the queue tip the way GitHub merges (no custom merge driver: `ops/autonomy/github_merge_probe.py`); a PR that would collide with an entry ahead is held `MERGE_PENDING` with `held: true`, the blocking PR and the paths, instead of being enqueued and ejected. An `EJECTED` record carries `eject_cause` (`conflict`, `check_failed`, `no_visible_cause`, `undetermined`); `--requeue N` re-enqueues `no_visible_cause` up to N times. A conflict that is generated-only is repaired with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/regen_refresh.py" --repo {owner}/{repo} --pr {n}`, never by hand. Where no per-head grant is required (merge authority disabled, or every PR routine), `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --train {n} ...` runs board, refresh, enqueue and eject handling to merged or stopped. `--queue` and `--train` are batch forms of the one executor, not a second merge route. [merge-advise.md](merge-advise.md).

```bash
# NEVER type --squash yourself. The helper emits --merge for a stack parent and
# for a long-lived head (a promotion such as Staging -> Production: default,
# protected or deletion-ruled branch), never deletes such a head, and emits
# --squash only for an unstacked feature leaf. When it does not merge it prints
# MERGE_PENDING with the reason and exits 3.
# Absolute paths: a merge lane may run in a consumer worktree, where neither
# ops/autonomy/ nor $PWD/.venv belongs to governance.
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {head} --run
```

Never `--admin`. Never unpack diffs. Never merge-as-you-go. An unpredicted `CONFLICTING` after a merge means the head moved — re-plan (fingerprint) before the next merge.

## Done When (Converge)

Mission is `open_prs=0` — an empty `gh pr list --state open` on the target repo — or every PR still open is reported MERGE_PENDING (with the tool's reason line) or `board=leftover`. Anything short of that names the PRs still open and the `pr_board.py` receipt or MERGE_PENDING record that keeps each one open.

- every remediation published via `git push` (in-scope) or stacked PR via `make pr` (scope-expansion); every delegated result accepted (no lane closed on narrative)
- every open PR carries a fresh `pr_board.py` verdict at its final head; only `board=leftover` stays unmerged, each with its declaration **and** an opened issue handed to `l9-issue-remediation`
- no unpredicted merge conflict; no unresolved GraphQL `reviewThreads` (any author; pagination complete)
- SonarCloud: every confirmed issue on each converged head fixed; remote closure claimed only when observed after analysis; residue deferred with an issue, never left silent
- green mergeable PRs merged oldest first, stack-safe — or reported MERGE_PENDING; worktrees clean
- status names remaining blockers, the fleet fingerprint, and the six timing counters

## Final Status (required)

`RUN_CONTRACT` summary (fleet fingerprint, wave sizes, caps owner) · plan finding counts · commits this PR (must be 1 on success) · `make precommit-repo` result · head SHA · fixed clusters (Sonar included) · accepted / rejected result documents · PRs merged · MERGE_PENDING records (PR, head SHA, the tool's reason line, stack order) · `open_prs` remaining with each one's `pr_board.py` verdict (quote the receipt) · remaining CODEBASE / CI_PIPELINE / HUMAN / ENVIRONMENT edit-axis notes · counters:

- `time_to_first_useful_action`
- `blocked_command_attempts`
- `environment_repair_count`
- `ci_run_count`
- `merge_conflict_count`
- `repeated_command_count`

The Diagnose final status is in [diagnose-workflow.md](diagnose-workflow.md).
