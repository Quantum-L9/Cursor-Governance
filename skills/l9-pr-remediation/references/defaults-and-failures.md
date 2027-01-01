<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: defaults_and_failure_handling
tags: [pr, converge, defaults, failure-handling]
owner: igor_beylin
status: active
version: 1.2.0
updated: 2026-12-19
/L9_META -->

# Defaults and failure handling

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.converge` (intent is Converge) and `optional_load.failure` (a command, helper or gate failed in either intent). Moved out of `SKILL.md` at pack 6.0.0; this file is the only home of the text below. The strict-only keys and failure rules (grants, transcription, `authorize_merge.py`) are in [merge-authority-strict.md](merge-authority-strict.md).

## Defaults

```yaml
max_cycles: 3
one_and_done: true
max_local_verify_iterations: 5
fleet_owner: ops/autonomy/pr_fleet.py
fleet_receipt: .l9/pr/fleet.json
ci_runs: once                           # never duplicated; ops/autonomy/ci_receipts.py says what CI already proved
catch_up: where_github_needs_it         # a base that requires an up-to-date head, or a conflict; behind alone keeps its CI result
catch_up_owner: scripts/catch_up.py     # receipt .l9/pr/catch-up.json
ci_wait: never                          # fix from the evidence now; a running check blocks nothing
merge_several: one_call_per_base        # merge_commands: --train with a merge queue, --batch without
merge_mode: merge                       # merge | no_merge ("do not merge", "no merge", --no-merge → pr_fleet.py plan --no-merge)
github_output: thread_replies_only      # plus the code push and make pr's own title/body refresh; no summary or ad-hoc comment
replies_when: own_push_landed           # per lane, never batched across lanes, never after acceptance
replan_on: fingerprint_change          # a head moved, a PR opened or merged
wave_launch: merge_now_plus_remediate   # one message; execution-profile caps
concurrency_caps_owner: ops/autonomy/pr_fleet.py skill_caps
execution_profile_owner: ops/autonomy/execution_profile.py
skill_caps_pass_through: true
max_mutation_lanes: 128
max_parallel: 480
native_subagent_limit: 480
audit_bind: scripts/require_audit.py
audit_source: pr_comments_then_file       # review comments first; an audit file is optional
audit_holds: [findings_open, unknown]     # only the PRs they name
unaudited: reported_not_blocking          # no comment, no file, no CI failure (founder rule, 2026-12-24)
subagent_prefetch: ops/hooks/graphiti-prefetch.sh
subagent_close: ops/hooks/graphiti-session-end.sh
merge_now_owner: ops/autonomy/pr_fleet.py
remediator_must_poll: true
result_acceptance: pr_fleet.py accept   # never narrative
ci_pipeline_policy: fix_in_place        # workflows/actions are fixed like any file (§6.2.24); never the secret plane
human_policy: decide_and_resolve        # the remediator decides, implements, replies `decided`, resolves
threads_policy: resolve_every_thread    # reply_threads.py --converge; `deferred` refused
new_pr_policy: conflict_only            # a stacked PR only when the gate names a conflicting open PR
board_authority: ops/autonomy/pr_board.py
board_values: [merge, fix, wait, leftover]
board_from_rollup_alone: false
leftover_requires_declaration: true
done_predicate: open_prs=0 or every open PR green, conflict-free, zero unresolved threads, held only by MERGE_PENDING (no_merge: every open PR merge-ready, or MERGE_READY_PENDING_CI)
commit: scripts/publish_cycle.py          # the one commit + .l9/pr/cycle-{pr}.json
verify: make pr                         # its gate, once, at publish
publish: make pr (on the PR: in footprint or conflict-free) | PR_STACK=auto PR_REMEDIATE=0 make pr (named conflict only)
improve: make improve                   # optional L4 begin / authorize-release; not publish
own_until_merged: true
subscribe_open_prs: true
watcher_role: watch                     # live observation lane per waiting PR; runs pr_watch.py
forbid_reinvoke_handoff: true
merge_executor: ops/autonomy/stack_safe_merge.py  # the only merge and enqueue route, in any merge-authority mode
merge_kind: merge                       # assigned stack_safe_merge --head-sha only; watchers never merge
merge_queue_mode: stack_safe_merge --queue PR@SHA...  # base rules carry merge_queue; one enqueue pass in merge_order, one watcher; never armed auto-merge
sonarcloud:
  when: sonar-project.properties exists
  token: SONAR_TOKEN via capability_bind (never printed, never pasted)
  merge_blocking: false
  resolve: all confirmed issues on the head, same commit
semgrep:
  when: Semgrep / L9 Analysis / pr-security check failing or findings present
  fetch: scripts/semgrep_fetch.py
  token: SEMGREP_APP_TOKEN via capability_bind (never printed, never pasted)
  scan: local CE via ops/scripts/run_pr_security.sh (child unsets the token)
  merge_blocking: false
  resolve: all confirmed findings on the head, same commit
local_verify:
  prefer_makefile: true
  makefile_primary: pr
  cited_paths_required: true
  require_precommit_all_files: false
  require_precommit_all_hooks: false
  forbid_no_verify: true
  forbid_workflow_run_replay: true
merge:
  first_merge_gate: true
  oldest_created_at_default: true
  stack_safe: true
  squash_when_unstacked: true
issue_handoff: true
issue_handoff_skill: l9-issue-remediation
issue_handoff_script: scripts/issue_handoff.py
forbid_ask_human_to_unblock: true
ingest_signals: scripts/ingest_signals.py
plan_validator: scripts/validate_plan.py
gate_receipt: scripts/gate_receipt.py
edit_axis_owner: scripts/protocol.py
```

## Failure Handling

### Diagnose

- PR number missing → list open PRs (`gh api repos/{owner}/{repo}/pulls?state=open`) and diagnose them; ask only which repository if the repo is ambiguous
- Skip review comments → BLOCK verdict; fetch comments first
- CI logs unavailable → note `Unknown` for CI; still report reviews/blockers
- User asks to merge during Diagnose → refuse; point at Converge

### Converge

- `pr_fleet.py plan` fails (`FAIL:`) → no wave; fix the telemetry (REST route, repo slug) — never plan by hand
- Native-ext / cryptography import fail → `ENVIRONMENT`; run venv preflight once; do not edit source; do not unpin lock pins; do not use `uv python find --system`
- `make pr` refuses the update because another open PR conflicts on a file outside the PR's footprint (the reason names it, §6.2.24) → `publish_cycle.py` already routes such a fix to `{branch}--fix`; when the reason is an unreadable probe instead, re-run once after the telemetry recovers rather than opening a stacked PR; the footprint changed after it ran → re-run the cycle, never push by hand
- `publish_cycle.py` refused (unpublished commit, repeated trailer, unfixed planned path, foreign dirty path) → act on its reason; never commit by hand
- `make pr` gate red on a real finding → repair, `publish_cycle.py --amend`, `authorize-release`, `make pr`
- Result document rejected (`pr_fleet.py accept`) → the lane did not complete; re-assign with the reason or take the PR into the main lane
- Head SHA moved under a lane → its document is `blocked`; re-plan the fleet (fingerprint) and re-assign
- `SONAR_TOKEN` unbound after `capability_bind` (env or the Infisical machine profile `l9-machine.json` over HTTP; the CLI keyring and AWS are not bind paths) → fetch runs unauthenticated and says so; record `authenticated: false`, resolve what is visible, note the gap in status — do not paste a token
- `SEMGREP_APP_TOKEN` unbound after `capability_bind` → App fetch is BLOCKED; record `authenticated: false`, continue other clusters, local CE confirm still available — do not paste a token
- CI logs missing → retry annotations/job logs once; if ownership unknown, note and continue other clusters
- Rate limit → honor reset, retry once, continue
- Fix breaks a gate → revert that fix, defer with reason, keep the rest of the batch (still one commit)
- Local `Passed` / remote `Failed` → classify from logs; environment delta or new post-push comments → next cycle; unrun local gate → protocol failure
- Poll worker / watcher `merge_eligible` on a stale SHA → ignore; never merge from it
- `stack_safe_merge.py` exit 3 / `merge_gate` MERGE_PENDING → the tool did not merge; record its MERGE_PENDING reason line and continue independent PRs; never retry with another transport
- `stack_safe_merge.py` exit 4 (UNVERIFIED) → the merge call returned but GitHub does not show the PR merged; read the PR state before claiming anything
- `catch_up.py` records a PR `conflicted` (update-branch 422) → that lane's first cycle item is `git merge origin/<base>` with the conflicts resolved properly (generated paths via `ops/autonomy/regen_refresh.py`), published alone as cycle 0, then the fix cycle
- `catch_up.py` skipped a PR "head moved" → re-plan (fingerprint), then run catch-up again for that PR
- `catch_up.py` FAIL (census or live state unreadable) → no catch-up; fix the telemetry, never update a branch by hand
- PR subscription refused (GraphQL blocked) → watcher lanes and scheduled checks own observation; never wait for events
- No `l9-pr-remediation` agent type on the host → a general-purpose agent with the `--prompt` output verbatim
- `reply_threads.py` Gate E refusal after a catch-up → the head carries something other than base merges above the cycle commit; read the PR's commits, never post by hand
- Squash denied because head is a stack parent → merge children first, retarget, or `--merge`; do not `update-branch`
- Unpredicted `CONFLICTING` after a merge → re-plan; do not continue the train blindly
- Max cycles → report remaining items; do not start cycle 4
- `ingest_signals.py` FAIL → do not classify by hand; fix the fixture/telemetry
- `validate_plan.py` / `gate_receipt.py` FAIL → STOP; do not edit
- HUMAN → decide it, implement it, reply `decided`, resolve (§6.2.24). CI_PIPELINE → fix it on the PR. Only ENVIRONMENT still broken after the one preflight, or a required check only a settings / secrets / third-party change can fix → `scripts/issue_handoff.py --create`, launch `l9-issue-remediation`, reply `acknowledged` with the evidence and resolve, continue independent PRs
