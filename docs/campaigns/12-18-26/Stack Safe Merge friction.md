Plan: fix six Stack Safe Merge friction points

STATUS: DONE. Published as https://github.com/Quantum-L9/Cursor-Governance/pull/2225 (head 5b9f25e0, 2 commits, 6 files). Published with PR_REMEDIATE=0; not subscribed to PR activity, as instructed. Nothing remains to execute: stand down.

Context

The 2026-12-18 merge campaign (#2212, #2213, #2219, #2220, then #2215/#2222/#2223/#2224) found six points where ops/autonomy/stack_safe_merge.py misreported its state, said nothing, or left work to the operator. The operator has asked for the fixes. This work is separate from the merge campaign. State at planning time: origin/main = e2729a04. #2212, #2213, #2220, #2222, #2223 and #2224 are merged and #2219 is open. The file belongs to the validators governance class, but merge-authority enforcement is disabled (ops/config/merge-authority.json), so no human grant is needed to merge.

Branch agent/claude/ssm-friction-fixes, cut from the fetched origin/main with ops/scripts/agent_worktree_start.sh. One PR, one commit per finding. Tests go in a new tests/ops/autonomy/test_stack_safe_merge_friction.py, offline, built on the existing L9_STACK_PROBE_FILE fixtures and the monkeypatch patterns in test_stack_safe_merge_queue.py.

Changes (all in ops/autonomy/stack_safe_merge.py unless noted)
Authorization text when enforcement is disabled (authorization_status, ~L336-446). With no --head-sha and merge_authority_switch.disabled() true, return status: "UNBOUND", channel: "enforcement_disabled", and the reason "enforcement disabled: --run/--queue authorize the live head; pass --head-sha to bind". Leave out grant_command and missing_prerequisite, which describe a human step that does not exist in this mode. Under strict or scoped mode the output stays byte-identical. --run still refuses when no head is bound, because the record is not AUTHORIZED.
Merge-queue information in --json (main, selection block ~L2966-3110). For --json, read queue_rule(repo, pr_base(...), pr) (it already exists) and add a merge_queue object: {"queued_base": bool, "queue_method": "MERGE", "effective_method": ...}. When the base has a queue, argv and rest_argv should be the command that will actually run: stack_safe_merge.py --repo R --queue N@SHA, the same route --run takes through run_queue. The direct gh pr merge/REST argv moves to direct_argv, labelled "not used: base is queue-protected". Set effective_method to the queue's method. If that differs from method, add a note. An unreadable rule gives merge_queue: {"queued_base": null, "error": ...}, never a guess.
Progress output from the --queue watcher (run_queue, ~L2704-2805). Write a stderr line whenever a PR's state changes (QUEUED → in group, MERGED, EJECTED, WITHDRAWN). Add a heartbeat every QUEUE_HEARTBEAT_SECONDS (300, settable by environment variable) that gives elapsed time and, for each watched PR, its merge-group ref (from queue_refs) and pending/failed check counts on that ref's sha (from _context_states). A failed read prints "progress unreadable" and never changes an outcome. The merge_precondition report-mode output (merge_policy.report_lines) shrinks to one line per PR, "precondition report: would refuse (VERDICT_MISSING); report mode, merging", in place of two.
Report an earlier ejection before enqueueing (run_queue._admit_and_enqueue, plus a new helper next to _latest_queue_event ~L1603). Add _last_queue_removal(repo, pr), which reads the timeline (same paging) and returns the last removed_from_merge_queue event (actor, created_at). If one exists, call eject_cause(repo, pr, head). Attach {"previous_eject": {...}} to the outcome and print NOTE #N was removed from the queue at <t> by <actor>: <eject_detail>.
conflict / check_failed at the same head: refuse (_pending) unless the run passes --requeue.
no_visible_cause (for example the "Checkout immutable event revision" failure after an invalidated group): enqueue and print the note.
Retarget stacked children after a merge (new retarget_children(repo, pr, selection), called after _merged_record confirms MERGED in the --run path and in watch_step/run_queue). For each open PR whose base is the merged head branch (_open_prs_for_branch, or a fresh _stacked_children read), PATCH its base to the merged PR's base with the existing retarget_argv. Record retargeted: [{pr, from, to, rc}] in the outcome. A failed retarget is reported, never fatal, because the merge already happened. Keep the head branch (same keep_head_reason). Honour L9_STACK_SAFE_MERGE_DRY_RUN (print, don't call).
Make hidden stacks visible (behaviour was already correct). select_merge_method already finds containers. Additions:
hidden_stack: true in --json when containers is non-empty and every container targets the same base as this PR.
In --queue: refuse a set that lists a container before a PR it contains ("enqueue #2220 before #2222"). If a container is not in the set, print a note that it must follow.

Docs: update the module docstring sections for --json / Merge queue, and skills/l9-pr-remediation/references/merge-advise.md where it describes the --json fields. Read that file first and edit only the lines that apply.

Reused utilities

queue_rule, pr_base, queue_refs, _context_states, eject_cause, _gh_rest_json timeline paging (as in _latest_queue_event), _stacked_children, _open_prs_for_branch, retarget_argv, _run, _pending, merge_authority_switch.disabled().

Verification
New tests, one or more per finding: disabled-switch auth record without a human prerequisite; strict-mode record unchanged; --json on a queue base shows merge_queue, the queue argv and effective_method=MERGE; heartbeat and state-change lines printed with an injected clock and sleep; an earlier removed_from_merge_queue + check_failed refuses, no_visible_cause notes and enqueues; a child PR is retargeted after the parent merges (and printed only in a dry run); an out-of-order container is refused.
Scoped run: pytest tests/ops/autonomy/test_stack_safe_merge*.py -n auto. Full suite NOT RUN (gate); CI covers it.
Read-only live check: stack_safe_merge.py --repo Quantum-L9/Cursor-Governance --pr 2219 --json shows a merge_queue block and no human prerequisite.
Publish: l4_local.py begin / authorize-release, then PR_REMEDIATE=0 make pr as a separate call. Do not remediate after publishing, and do not subscribe to PR activity. Report the PR from .l9/pr/pr-summary.json, then stand down.

Shipped contract (lockstep after #2225)

The six capabilities landed in #2225. This follow-up aligns operator strings and documents the names that shipped:

- UNBOUND reason starts with `enforcement disabled: --run/--queue authorize the live head; pass --head-sha to bind`.
- `--json` `direct_note` contains `not used: base is queue-protected`. Extra keys `merge_queue.base`, `direct_rest_argv`, and lowercase `effective_method` stay.
- Report-mode unmet precondition prints one line that starts `precondition report: would refuse (VERDICT_MISSING); report mode, merging` and keeps each finding's detail and `merges as before` (`— <repo>#<n>@<sha>: <CODE>: <detail>; merges as before`), as `tests/ops/autonomy/test_merge_policy.py` pins.
- Admit-time outcomes dual-emit `earlier_queue_removal` and campaign alias `previous_eject`. Watcher requeue failure still uses `previous_eject` for the failed re-admit payload.
- NOTE lines use `NOTE #<n> was removed from the queue at <t> by <actor>:`.
- `--requeue N` stays an integer: it unblocks a same-head `conflict`/`check_failed` removal and retries watcher `no_visible_cause` ejections.
- Child retargets stay `children_retargeted`. `--run` MERGED `retargeted` remains the merge-commit plan list.
- Heartbeat env stays `L9_STACK_SAFE_MERGE_HEARTBEAT_SECONDS`. `QUEUE_HEARTBEAT_SECONDS` is the 300s default.
- `--json` argv stays `python3` plus the absolute helper path plus `--queue N@SHA`.
- A container outside the `--queue` set prints `NOTE #<n> is contained in open PR(s) #<c>; that container must follow`.
- Withdrawals stay `MERGE_PENDING` on stderr. There is no separate `WITHDRAWN` status.
