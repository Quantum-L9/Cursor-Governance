<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: converge_hot_path
tags: [pr, converge, hot-path, waves, merge-train, merge-queue, done-when, final-status]
owner: igor_beylin
status: active
version: 1.2.0
updated: 2026-12-19
/L9_META -->

# Hot Path (Converge)

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.converge`: intent is Converge. Moved out of `SKILL.md` at pack 6.0.0; this file is the only home of the text below. Each of steps 3–9 names a manifest entry (`converge_step_3` … `converge_step_9`); load that entry's artifacts when the step runs, not before. Law numbers are those of [converge-laws.md](converge-laws.md). When `ops/config/merge-authority.json` says `strict`, [merge-authority-strict.md](merge-authority-strict.md) adds the authorization parts of steps 0, 2 and 10.

0. **Plan the fleet (read-only).** Load [run-contract.md](run-contract.md). Cache remediator verbs, fingerprint the venv (`UV_PYTHON` = uv-managed **native** CPython; never `uv python find --system`). Then one planner call; subscribe every PR it lists (`ops/scripts/lib/gh_subscribe_pr.sh`, runs in parallel; a classified GraphQL refusal does not waive ownership). Each lane works in the `worktree` path its assignment records (`pr_fleet.py assign`); `ops/scripts/worktree_add_wired.sh -b {head_ref} {worktree} origin/{head_ref}` only when that path is absent. Read every PR's audit state (its comments first, a file second) and overlay the wave. Do not edit a PR in this step. For every PR about to be edited, ingest with `--audit` when a file is bound. Open audit findings enter remediation first, concurrently when claims do not conflict. No comment and no file: a CI failure is fixed like any other; with none, the PR is `unaudited`, reported, not held.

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

Emit `RUN_CONTRACT` from the receipt including `hold_merge`. A PR whose audit is not ready yet does not hold the others: step 2's poll binds it the moment its audit lands. **Converge (no merge)** ("do not merge", "no merge", `--no-merge`): plan with `pr_fleet.py plan --board --no-merge`; the receipt records `merge_disabled: true`, every merge lane is empty, and `assign --kind merge` refuses.

**No-CI-wait rule (every step below).** Fix from the evidence available now. Never hold a fix, a publish or a reply for a pending check: a check still running is not a finding and blocks nothing. A PR blocked only by required checks still running is reported `MERGE_READY_PENDING_CI` and gets a watcher.

0.5. **CATCH_UP (after the plan, before wave 1), only where GitHub needs it.** Run `"$GOV_PY" skills/l9-pr-remediation/scripts/catch_up.py --repo {owner}/{repo}` (law 22). It reads `.l9/pr/fleet.json` and each PR live (base refs can be retargeted), then sends update-branch pinned to the live head for each PR whose base requires an up-to-date head, parents before children, base into head. A PR that is only behind is skipped, because every new head is another CI run. It writes `.l9/pr/catch-up.json`: `updated`, `conflicted`, `skipped` (with reason) and `new_heads`. Merge-queue bases and children of a squash-merged parent are skipped by the existing rules. Each `conflicted` PR's lane takes the conflict as its first cycle item: `git merge origin/<base>` in its worktree, every conflict resolved properly (generated files through `ops/autonomy/regen_refresh.py`), committed as the merge commit, then published on its own as **cycle 0** (`l4_local.py begin` / `authorize-release`, then `make -C "$HOME/.cursor-governance" pr WS={worktree}` so the current footprint gate judges the merge), before `publish_cycle.py` runs the fix cycle on the new live head. A catch-up merge commit is the one commit a lane makes outside `publish_cycle.py`. Re-plan once after catch-up (the fingerprint moved).

1. **Discover gates (read-only).** Cache publish=`make pr` (on the PR itself: in footprint, or out of it with no conflicting open PR, CANONICAL_LAW §6.2.24) and publish_conflict=`PR_STACK=auto PR_REMEDIATE=0 make pr` (only when the gate names an open PR the fix conflicts with). The `make pr` gate is the local verify; there is no separate `make precommit-repo` run. Workflows and actions are fixed like any other file; never the secret plane (`protocol.may_patch`).
2. **Launch wave 1 in one message (profile caps).** `waves.first_wave.merge` already leaves out every PR an open audit finding holds; skip `--kind merge` only when the plan is `merge_disabled` (Converge without merging). Launch `--kind remediate` for every PR in `waves.first_wave.remediate` in **one** message. Otherwise, for every PR in `waves.first_wave.merge`: `pr_fleet.py assign --kind merge --pr {n} --record --prompt`, then launch the managed `l9-pr-remediation` Task (background) to run `stack_safe_merge.py --head-sha {head} --run`; a MERGE_PENDING result (exit 3) is the lane's report. `--record` must write `.l9/pr/assignments/` before Task launch. For every PR in `first_wave.remediate`: `--kind remediate --in-place` (the whole tree minus the secret plane; the publish gate decides what lands on the PR). For every PR in `first_wave.recon`: `--kind recon` → `l9-recon`. For every PR in `first_wave.watch`: `--kind watch` → `l9-watch` watcher. Each Task MUST set `subagent_type` to `l9-pr-remediation` (recon: `l9-recon`; watch: `l9-watch`); where the host has no such agent type, a general-purpose agent with the same `--prompt` output is the lane ([fleet-waves.md](fleet-waves.md)). The prompt MUST be that `--prompt` output verbatim, containing `assignment_id: <id>` from the recorded assignment. A prose-only Task with no type and no `assignment_id` is denied by host-native admission — do not weaken that gate. Host `subagentStart` runs `graphiti-prefetch.sh` before write; host `subagentStop` runs `graphiti-session-end.sh`. Then the remediator polls `first_wave.poll` and launches the next merge the moment `merge_now` grows. **On every poll**, for each PR that gained audit comments since its last bind: `require_audit.py --repo {owner}/{repo} --heads '{"{n}": "{head}"}' --output .l9/pr/audit-bind-{n}.json`, then `pr_fleet.py apply-bind --repo {owner}/{repo} --pr {n} --audit-bind .l9/pr/audit-bind-{n}.json --json`; launch `--kind remediate` at once for every PR in its `launch_remediate`. One PR's audit never waits for the fleet. [fleet-waves.md](fleet-waves.md).
3. **Per PR (inside a lane): diagnose.** Run `scripts/ingest_signals.py` for this head (CI + reviews + CRA + scanners; `--audit` when a handoff is bound). Complete census before the first edit: when `sonar-project.properties` exists, Sonar is included without `--sonar`. Read cited files at the current head. Record observed / expected / root cause / Unknown. No edits yet. [signal-ingestion.md](signal-ingestion.md) + [code-review-agents.md](code-review-agents.md).
4. **Classify + write that PR's plan.** Path ownership and required-check severity come from `scripts/protocol.py`. Disposition, HUMAN, and FALSE_POSITIVE stay judgment. `scripts/validate_plan.py --findings` must PASS before any edit (required on Converge). Cycle 2 is rejected when finding ids were already in the plan-time ingest. `scripts/gate_receipt.py --gate B`. Companions if touching `pec/*`, `skills/*`, or `rules/*`. [finding-classifier.md](finding-classifier.md) + [remediation-plan.md](remediation-plan.md).
5. **Fix the planned batch.** All `disposition: fix` clusters, Sonar issues included, inside the assignment's allowed paths. Skip HUMAN / CI_PIPELINE / ENVIRONMENT after best-effort — open the issue handoff, continue. [fix-engine.md](fix-engine.md) + [issue-handoff.md](issue-handoff.md).
6. **Commit once: `publish_cycle.py`.** When every `fix` cluster is applied in the working tree, run `"$GOV_PY" skills/l9-pr-remediation/scripts/publish_cycle.py --repo {owner}/{repo} --pr {n} --plan {plan.json}`. It refuses, changing nothing, on an unpublished commit, a cycle trailer already on the PR, a planned fix with no change, or a foreign dirty path. Otherwise it commits exactly the plan's fix paths with the generated message and trailer, and writes `.l9/pr/cycle-{n}.json` naming the commit and its `publish` command: `make pr` on the PR itself (in footprint, or `conflict_free_expansion`: out of footprint with every other open PR touching the file merging cleanly, CANONICAL_LAW §6.2.24), or `PR_STACK=auto PR_REMEDIATE=0 make pr` on a `{branch}--fix` child only when the gate names a conflicting open PR. The generated message never carries a CI skip marker. Never commit by hand. [fix-engine.md](fix-engine.md).
   **Live check (before this step, and before any test run of 2 minutes or more).** `"$GOV_PY" skills/l9-pr-remediation/scripts/pr_live.py check --repo {owner}/{repo} --pr {n} --head {sha}`. Exit 3 = stop that PR. Exit 4 = re-plan.
7. **Publish once, through `make pr`.** Two separate tool calls: `python3 ops/autonomy/l4_local.py authorize-release` (`begin` first if not begun), then the receipt's `publish` command. The `make pr` gate is the local verify: it runs the hooks, commits hook rewrites, and pushes the update with the merge-queue and footprint refusals. Never `make precommit-repo` first, never `--no-verify`, never merge `origin/main` as a CI fix. A gate failure on a real finding: repair it in the working tree, `publish_cycle.py --repo {owner}/{repo} --pr {n} --amend` (the repair joins the same unpublished commit), then both calls again; ≤5 gate runs, then defer. [validation-gates.md](validation-gates.md).
   **Stacked PR.** A stack is a base edge or a containment edge (`kind: contains`: a PR based on main whose head carries another open PR's head; `pr_fleet.py plan` reads it from REST compare). Fix the lowest PR that carries the defect, then, when the fixed PR has PRs stacked on it, propagate a parent fix with `"$GOV_PY" skills/l9-pr-remediation/scripts/stack_propagate.py --repo {owner}/{repo} --from {n} --proves {proves.json}`; never hand-merge layers; test layers concurrently (the tool does), each with its own proof and never a suite (the push starts each layer's CI). `{proves.json}` maps each stacked PR number to the "Proves the fix" commands you read and accept for it. Then run the printed `git push` commands in order.
8. **Reply + resolve every thread the moment this lane's push landed.** The lane replies right after its own `make pr` push lands; it never waits for other lanes, CI or result acceptance, and the parent never batches replies across lanes. Thread replies and resolutions are the lane's only GitHub output: no summary comment, no issue comment, no ad-hoc PR comment (the code push and `make pr`'s own title/body refresh are the only other writes). Every thread, any author, every one resolved. Inspect cited files first. A decision thread is decided and implemented (law 14) and replied `decided` with its `decision`. `python3 -u skills/l9-pr-remediation/scripts/reply_threads.py --repo {owner}/{repo} --input {threads.json} --converge --push-receipt .l9/pr/cycle-{n}.json`; `--converge` refuses `deferred` and resolves every replied thread; it refuses before posting unless the live head is the receipt's commit (or the gate's writer-rewrite commit on it), optionally followed only by merges from the base (a catch-up after the push), and every `fixed` thread names a finding the commit fixed. It posts no summary comment. [review-replies.md](review-replies.md).
9. **Return the document; accept it.** A lane ends by writing its `l9.cursor-subagent.result.v1` document. The main agent runs `pr_fleet.py accept --assignment {id} --result {doc.json}`; `ACCEPTED` closes the lane, `ACCEPTED_INCOMPLETE` keeps the PR in the next wave, `REJECTED` re-assigns. Then launch the next wave (`mutation_waves[k]`) the same way; a PR whose audit landed since is bound per step 2, not by a fleet re-plan. [convergence-loop.md](convergence-loop.md).
10. **MERGE_TRAIN starts from MERGE_NOW in parallel with remediation.** Walk `merge_now` (not the whole fleet). Immediately before each merge re-run `pr_board.py` for that head, re-query `reviewThreads`, and let `stack_safe_merge.py` probe children. `board=merge` and in `merge_now` → launch `--kind merge`; a MERGE_PENDING result → record the tool's reason line and continue. `board=fix` → back to step 3 for that PR. `board=wait` → poll until `board=merge`. `board=leftover` → that PR only, with its declaration and issue handoff; independent trains continue. After any merge that touched generated paths, heal per [generated-heal.md](generated-heal.md). Re-plan when the fingerprint changes (a merge moves heads).
    **Merge queue.** Base branch rules carry `merge_queue` → load `runtime/MANIFEST.yaml` `optional_load.merge_queue` ([merge-queue.md](merge-queue.md)).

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

Mission is `open_prs=0` — an empty `gh pr list --state open` on the target repo — or every PR still open is **green, conflict-free and thread-clean at its final head** and held only by merge authorization (MERGE_PENDING with the tool's reason line). A red required check, a conflict or an unresolved thread on any open PR means the run is not done: fix it on that PR (CANONICAL_LAW §6.2.24).

- every remediation committed by `publish_cycle.py` and published once through `make pr` on the PR it fixes; no new PR opened by the run except a stacked PR the gate required for a named conflicting open PR; every delegated result accepted (no lane closed on narrative)
- every open PR carries a fresh `pr_board.py` verdict at its final head with no `failing_required`, no `conflicted_paths` and `unresolved_threads: 0`; `board=leftover` is only an `ENVIRONMENT` fault or a secret-plane / branch-protection change, each with an issue handed to `l9-issue-remediation`
- no unpredicted merge conflict; no unresolved GraphQL `reviewThreads` (any author; pagination complete)
- SonarCloud: every confirmed issue on each converged head fixed; remote closure claimed only when observed after analysis; residue deferred with an issue, never left silent
- green mergeable PRs merged oldest first, stack-safe — or reported MERGE_PENDING; under Converge (no merge) nothing is merged and every open PR is reported merge-ready (or `MERGE_READY_PENDING_CI`); worktrees clean
- every PR GitHub needs up to date caught up by `catch_up.py`, every conflict resolved by its lane, and no CI run duplicated; no summary or ad-hoc PR comment posted by any lane
- status names remaining blockers, the fleet fingerprint, and the six timing counters

## Final Status (required)

`RUN_CONTRACT` summary (fleet fingerprint, wave sizes, caps owner) · plan finding counts · commits this PR (must be 1 on success; the `cycle-{n}.json` receipt) · `make pr` gate result · head SHA · fixed clusters (Sonar included) · accepted / rejected result documents · PRs merged · PRs merged `unaudited` · MERGE_PENDING records (PR, head SHA, the tool's reason line, stack order) · `open_prs` remaining with each one's `pr_board.py` verdict (quote the receipt) · remaining CODEBASE / CI_PIPELINE / HUMAN / ENVIRONMENT edit-axis notes · counters:

- `time_to_first_useful_action`
- `blocked_command_attempts`
- `environment_repair_count`
- `ci_run_count`
- `merge_conflict_count`
- `repeated_command_count`

The Diagnose final status is in [diagnose-workflow.md](diagnose-workflow.md).
