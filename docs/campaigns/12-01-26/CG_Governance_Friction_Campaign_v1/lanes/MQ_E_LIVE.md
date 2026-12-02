# Lane MQ-E-LIVE: queue membership before a push, decided by live evidence

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. CTO ASSIGN, master ruling 2026-12-02 15:10Z (MQ-E-DEADLOCK).
- **This lane SUPERSEDES R10-NOEVENTS** (CTO ANSWER 2026-12-02, recorded in
  `tests/ops/scripts/test_open_pr_after_gate_queue_r10_ruled.py`): "a timeline with no merge-queue events is
  unknown on a queue base: no push". Under that ruling, once `ops/config/merge-queue.json` listed
  `Quantum-L9/Cursor-Governance` `main` (#1366), no open pull request that had never been enqueued could be
  updated through `make pr`: every builder repair on the repository was refused.

## Objective

`ops/scripts/open_pr_after_gate.sh` (`_refuse_push_to_queued_pr`) decides whether an open pull request on a queue
base is in the merge queue from **positive, live evidence**, and fails closed only when a read fails.

1. The queue file still decides whether a base is a queue base (MQ-c, unchanged). On a plain base nothing is read.
2. On a queue base, the base's **live** `merge_queue` rule is read over REST through `stack_safe_merge.queue_rule`,
   the merge tool's own read (one implementation, called through the one membership command below, not a copy).
   A failed read refuses the push.
3. No live rule: the pull request cannot be queued, so the push is allowed, with the same drift warning the merge
   tool prints (`stack_safe_merge.queue_drift`: the file declares a queue GitHub does not report).
4. A live rule: the pull request is queued **if and only if** a ref
   `refs/heads/gh-readonly-queue/<base>/pr-<n>-<sha>` exists (REST
   `git/matching-refs/heads/gh-readonly-queue/<base>/pr-<n>-`) **or** the latest merge-queue event on its issue
   timeline is `added_to_merge_queue`. If both reads succeed and neither shows it queued, it is not queued and the
   push is allowed. If either read fails, the push is refused.
5. No override variable.

## One membership command

The read is one command with one implementation, run by everyone who pushes to a PR branch:

    python3 ops/autonomy/queue_membership.py --repo <owner/name> (--pr <n> [--base <branch>] | --branch <head>)

It prints one line. Exit codes: `0` not queued (no open PR for the branch; not a queue base in the file; no live
rule, printed as the merge tool's `WARN:` drift line; or a live rule with neither a ref nor a latest add); `20`
queued; `21` the PR or its base unreadable; `22` the queue file; `23` the live rule; `24` the refs; `25` the
timeline. The implementation is `stack_safe_merge.queue_membership`. The entry is a separate module because the
merge gate treats any `stack_safe_merge.py` invocation by a swarm agent as a merge transport, and the auditor must
be able to run this read. `make pr` calls it, the execution gate calls it, and the auditor runs it before any push
(`AUDIT_AGENT.md`, "Before any push to a PR branch").

## Doctrine

No one pushes to a PR while it is enqueued: a push ejects the entry. A finding after enqueue is handled by dequeuing
through the merge tool (`stack_safe_merge.py`) first, then pushing, then re-auditing at the new head.

## GATE CHANGE (owner-approved 2026-12-02)

`ops/autonomy/local_execution_gate.py` denies a raw `git push` whose target is the head branch of an open PR that is
enqueued. Every push form the first-publication parser reads is covered (`git push`, `git push origin <branch>`,
`HEAD:<branch>`, `<src>:<branch>`, `refs/heads/<branch>`, `-u`, compound and wrapped commands, a URL remote). The
repository and branch are resolved locally. A repository with no entry in `ops/config/merge-queue.json` makes no
network read. Otherwise the membership command answers by `--branch`: no open PR means this check does not apply
(the first-publication gate still governs), exit 0 allows, exit 20 denies with a message naming the PR and saying
to dequeue through `stack_safe_merge.py` first, then push, then re-audit, and every read failure denies. There is no
override variable and force-push stays denied as before. It runs on every surface the gate runs on (Claude
PreToolUse, Cursor beforeShellExecution) and for every agent, the auditor included. The change is one helper
(`queued_push_verdict`) beside the two existing first-publication call sites.

A ref for another pull request never counts: the prefix ends in `pr-<n>-`, and every returned ref must match
`gh-readonly-queue/<base>/pr-<n>-<hex>` exactly, so `pr-12` is not `pr-123`. The stale ref
`gh-readonly-queue/main/pr-1140-6106fece…` that exists today therefore does not refuse any other pull request. For
PR 1140 itself, under a live rule, a push is refused: its ref says it is queued, which is the correct answer from the
evidence available.

## Paths

`ops/scripts/open_pr_after_gate.sh`, `ops/autonomy/stack_safe_merge.py` (the implementation),
`ops/autonomy/queue_membership.py` (the command), `ops/autonomy/local_execution_gate.py` (the gate change),
`docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/AUDIT_AGENT.md` (the procedure line), tests, this spec.

## Tests

- no live rule + no events: allowed, with the drift warning;
- live rule + this PR's ref present: refused;
- live rule + no ref + no events: allowed;
- live rule + last event `removed_from_merge_queue`: allowed;
- live rule + last event `added_to_merge_queue`: refused;
- each read failing (rule, refs, timeline): refused, one case per read;
- a ref for a different PR number (including the `pr-1140` shape) does not refuse this PR.

## R10-NOEVENTS superseded

The auditor amended its own tests to this contract by patch relay (commit `ddb0bc73`, trailer
`L9-Session-Role: auditor`, applied unchanged here; file hashes verified):

- `tests/ops/scripts/test_open_pr_after_gate_queue.py`: the shared harness stub now also serves the live branch
  rules (`rules/branches/main`, a `merge_queue` rule by default) and the PR's `gh-readonly-queue` matching refs
  (none by default), and can fail any named read. The test functions are unchanged; with the live reads served,
  `test_push_to_a_queued_pr_is_refused_before_pushing`, `test_a_dequeued_pr_pushes`,
  `test_github_queued_refusal_fails_fast_with_that_reason` and
  `test_membership_that_appears_before_the_retry_refuses_the_second_push` pass as written.
- `tests/ops/scripts/test_open_pr_after_gate_queue_r10_ruled.py`: the two no-events tests
  (`test_r10_empty_timeline_on_a_queue_base_is_unknown_and_not_pushed`,
  `test_r10_timeline_without_queue_events_is_unknown_and_not_pushed`) are rewritten, not deleted:
  `test_r10_live_rule_with_no_ref_and_no_queue_event_pushes` (empty timeline; timeline without queue events),
  `test_r10_no_live_rule_pushes_with_the_drift_warning`, and
  `test_r10_live_rule_and_a_failing_read_is_not_pushed` (rule, refs and timeline reads).

The refusal cases still hold: a live rule with positive evidence (this PR's ref, or a latest add) refuses, and every
failed read refuses.
