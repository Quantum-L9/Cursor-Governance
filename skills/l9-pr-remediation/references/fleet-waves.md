<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: fleet_waves
tags: [pr, fleet, waves, subagents, concurrency, result-contract]
owner: igor_beylin
status: active
version: 1.5.0
updated: 2026-12-19
/L9_META -->

# Fleet waves (parallel remediation without a campaign)

`ops/autonomy/pr_fleet.py` names the largest safe wave; the main agent launches
it natively. Merge-train lanes (`merge_now`) start as soon as the oldest green
PRs are safe — they do not wait for REMEDIATE_ALL. PRs with an open audit finding
(`require_audit.py` state `findings_open`, read from the PR's comments) enter
`first_wave.remediate` first, concurrently when claims do not conflict, and are held:
`merge_now` leaves out exactly those PRs. An `unaudited` PR is not held. Independent
non-overlapping remediations launch in the same wave. Host `subagentStart` runs
`graphiti-prefetch.sh` before the write gate; host `subagentStop` runs
`graphiti-session-end.sh`. No Program Execution, no
campaign, no admission token, no lease store. Safety comes from three things
that already exist:

1. **Conflict isolation** — a PR enters a mutation wave only when its write
   claims (`path:<file>` for every non-generated file, `branch:<head>`) conflict
   with no PR already in that wave, decided by the claim plane's own primitive
   (`autonomy.runtime.claims.claim_scopes_conflict`). Generated-only overlap
   never serializes; it heals after merge.
2. **Bounded scope** — every assignment carries `allowed_paths` (the PR's files
   plus generated companions) and `forbidden_paths` (CI surfaces, secrets).
3. **Fail-closed acceptance** — every lane ends with one
   `l9.cursor-subagent.result.v1` document judged by `pr_fleet.py accept`
   through `result_bridge.validate_result_against_assignment` and the results
   gateway. Wrong base SHA, wrong identity, a changed file outside the grant, a
   read-only role reporting changes, or a non-success host stop is `REJECTED`.

Profile caps are read from `ops/autonomy/execution_profile.py`. `skill_caps` pass through those caps (`max_parallel>=480`, `max_mutation_lanes>=128`).
Safety is `claim_scopes_conflict` plus `waves()`, not a remediator clamp.
There is no tighter hidden Cursor cap this skill should wait on.

## Wave shapes

| Lane | Kind | Role / managed Task | Mutates | When |
|---|---|---|---|---|
| catch-up | (main agent) | `scripts/catch_up.py` | update-branch only (base into head) | once after the plan, before wave 1, only the PRs GitHub needs up to date: `waves.catch_up` (board `catch_up: true`), parents before children |
| merge | `merge` | `pr_remediation` / `l9-pr-remediation` | `stack_safe_merge.py --head-sha {sha} --run` only (exit 3 = MERGE_PENDING, reported, never retried by another transport) | every PR in `waves.first_wave.merge` (`merge_now`); none when `merge_disabled` (Converge without merging) |
| remediate | `remediate` | `pr_remediation` / `l9-pr-remediation` | bounded | every PR in `waves.first_wave.remediate` |
| recon | `recon` | `recon` / `l9-recon` | no | PRs blocked by a claim conflict or the mutation cap: diagnose now, patch next wave |
| watch | `watch` | `watch` / `l9-watch` | no | `board=wait` and merge-blocked greens: run `pr_watch.py` once; live board probe; never merge |
| poll | (main agent) | remediator | no | every PR in `first_wave.poll` until `open_prs=0` |

## Catch-up lane (before wave 1)

`waves.catch_up` is the ordered list `pr_fleet.py plan --board` derives from the
board's `catch_up: true` verdicts. The main agent runs `scripts/catch_up.py --repo
{owner}/{repo}` once (it reads the census and the live base refs itself), then
re-plans: the fingerprint moved. A `conflicted` PR in `.l9/pr/catch-up.json` is
assigned `--kind remediate` with the conflict as its first cycle item
([hot-path.md](hot-path.md) step 0.5). The catch-up lane never merges a PR and
runs under Converge (no merge) as well. When `waves.catch_up` is empty and no PR conflicts,
skip it: an update-branch is a new CI run, and CI runs are never duplicated (law 22).

## Launch (one message)

```bash
GOV_PY="${GOV_PY:-$PWD/.venv/bin/python}"
"$GOV_PY" ops/autonomy/pr_fleet.py apply-bind --repo {owner}/{repo} --json \
  --audit-bind .l9/pr/audit-bind.json
# wave 1, all assignments in one call per kind; --record writes the lifecycle
# assignment the results gateway loads; --prompt renders the Task prompt
# merge_now already leaves out held PRs; skip --kind merge only when merge_disabled
"$GOV_PY" ops/autonomy/pr_fleet.py assign --repo {owner}/{repo} --kind merge --record --prompt --json
"$GOV_PY" ops/autonomy/pr_fleet.py assign --repo {owner}/{repo} --kind remediate --record --prompt --json
"$GOV_PY" ops/autonomy/pr_fleet.py assign --repo {owner}/{repo} --kind recon --record --prompt --json
"$GOV_PY" ops/autonomy/pr_fleet.py assign --repo {owner}/{repo} --kind watch --record --prompt --json
```

Then, in **one** assistant message, launch one background Task per assignment
using its `cursor.managed_task_type` and `prompt` (profile caps). `--record`
must write `.l9/pr/assignments/` before launch. Serializing independent ready
lanes is a protocol violation. Main agent afterwards: one status read of
each PR in `first_wave.poll`, continue independent work, and launch `--kind merge` the moment
`merge_now` grows. On every poll, a PR that gained audit comments (or a
`remediation-handoff.json`) since its last bind is bound alone and launched at once,
without a fleet re-plan:

```bash
"$GOV_PY" skills/l9-pr-remediation/scripts/require_audit.py --repo {owner}/{repo} \
  --heads '{"{n}": "{head}"}' --output .l9/pr/audit-bind-{n}.json
"$GOV_PY" ops/autonomy/pr_fleet.py apply-bind --repo {owner}/{repo} --pr {n} --json \
  --audit-bind .l9/pr/audit-bind-{n}.json
# → launch_remediate: assign --kind remediate --pr {n} --record --prompt, launch now
```

Other PRs' bind entries are kept; the merge hold never relaxes on a per-PR bind. Never `AwaitShell` on a lane. A watcher report does not
waive ownership of the terminal result. One observation owner per wait condition.

**Replies land per lane, at once.** Each remediate lane replies to and resolves
its PR's threads immediately after its own `make pr` push lands
(`reply_threads.py --converge --push-receipt`). It never waits for other lanes,
CI or result acceptance, and the parent never batches replies across lanes. Those
replies are the lane's only GitHub output: no summary or ad-hoc PR comment.

**Fallbacks.**

- *PR subscription refused* (GraphQL blocked on this surface, so no PR activity
  events arrive): the watcher lanes own observation. Every PR in
  `first_wave.poll` gets a `--kind watch` lane or a scheduled check; the run
  never waits on events that cannot come.
- *No `l9-pr-remediation` agent type on this host*: launch a general-purpose
  agent whose prompt is the `--prompt` output verbatim (it carries
  `assignment_id`). The assignment, not the agent type, binds the lane.

Each lane works in the `worktree` path its assignment records, one per branch;
`ops/scripts/worktree_add_wired.sh -b {head_ref} {worktree} origin/{head_ref}` only
when that path is absent. Two lanes
never share a branch — the `branch:<head>` claim guarantees the planner never
admits that.

## Return and accept

A lane's last act is writing its result document (schema:
`environment/agents/cursor-subagents/schemas/cursor-subagent-result.schema.json`,
`result_kind` `PRRemediationReport` for remediation, `ReconReport` for recon and
watch). Identity fields are copied verbatim from the assignment. `files_changed`
is truthful. `validations` names the `make pr` gate with `PASS` / `FAIL`, and the
lane's `.l9/pr/cycle-{pr}.json` receipt.
`status` is `completed` only when the plan was executed, verified, published,
and every thread replied to; otherwise `partial`, `blocked` (head moved, lease
of the branch lost), or `failed`.

```bash
"$GOV_PY" ops/autonomy/pr_fleet.py accept --assignment {assignment_id} --result {doc.json} --json
```

| Outcome | Meaning | Main agent does |
|---|---|---|
| `ACCEPTED` | completed and correlated; durable acceptance receipt written | close the lane; PR enters the merge train on its board verdict |
| `ACCEPTED_INCOMPLETE` | `partial` / `blocked` / `failed`, correlated | keep the PR in the next wave with the unresolved items as input |
| `REJECTED` | identity, base SHA, role, scope, or host status failed | re-assign with the reason, or take the PR into the main lane; never trust the narrative |

## Next wave

`mutation_waves[k]` for `k ≥ 1` launches the same way once every lane whose
claims blocked it has returned. Before launching, `pr_fleet.py plan` again:
if the fingerprint is unchanged the receipt is reused; if a head moved the
plan is recomputed and stale assignments are discarded. Watchers persist
across waves until their PR reaches `board=merge` or a red required check.

## Bases without a merge queue

Two or more ready PRs on a base without `merge_queue` are one parent-run
`stack_safe_merge.py --batch {n}@{head} ...`, taken from the plan's `merge_commands`, not one
`--kind merge` lane per PR: each merge moves the base, and lanes racing on it would each need a
new CI run. A PR it leaves out returns to the remediate wave and joins the next batch. A single
ready PR keeps its `--kind merge` lane.

## Merge-queue bases

When `merge_now` PRs target a base whose rules carry `merge_queue`, the merge
wave is one parent-run `stack_safe_merge.py --queue` over the
`merge_now` set in `merge_order`, not one `--kind merge` lane per PR. Its single
watcher replaces per-PR merge lanes; an `EJECTED` PR returns to the remediate
wave and rejoins the next `--queue` call once green. See
[merge-advise.md](merge-advise.md#merge-queue-base-rules-carry-merge_queue).

## Never

- a watch/recon lane that merges, force-pushes, edits CI surfaces, or asks the human
- two mutation lanes on one branch or one non-generated path
- a lane closed on "done" without an accepted document
- waiting for REMEDIATE_ALL before starting `merge_now`
- a lane posting a summary or ad-hoc PR comment, or holding its replies for other lanes
- a merge lane under `merge_disabled`
- inventing a remediator clamp below the execution profile
