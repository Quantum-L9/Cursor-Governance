<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: convergence_loop
tags: [issues, converge, open_issues, pr-remediation]
owner: igor_beylin
status: active
version: 1.3.0
updated: 2026-12-24
/L9_META -->

# Convergence Loop

Re-ingest after each cycle. Drain the **leverage-ranked queue** (all
automatable clusters). Refresh changed issues between cycles. Do not
renumber stable clusters. Re-count open issues after every close.

PR green/merge is owned by `l9-pr-remediation` and may start for the PRs
this issue run created. A mutation Converge checks completeness unless
`--dry-run` is explicit or the intent is diagnose. `ask_human`,
`leave_standing`, `leave_ci`, and `leave_contract` count as drained. An
automatable patch with no close or landed PR is `INCOMPLETE_CONVERGE`; a commit
that is on no pull request is unfinished. An issue that names independent defects splits into
finding units. The parent stays open until every unit is resolved, held, or
left as a contract hold. HUMAN, EXTERNAL, and CI_PIPELINE leftovers stay
open and reported. See [handoff-to-pr-remediation.md](handoff-to-pr-remediation.md).

## After each cycle

1. Re-run `issue_ingest --fetch-linked` for the bound target (fleet or named repo).
2. Re-run `converge_run.py` so changed issues are classified, clustered by
   shared defect, and given a next action. Unchanged membership keeps its
   stable id. Continue with the next automatable cluster (highest remaining
   leverage). Per-cluster cycles still cap at 3.
3. Close resolved issues (`close_resolved_issue.py`) when evidence names
   the issue and the owning revision contains the fix.
4. Re-count open issues. Decide:

| State | Action |
|-------|--------|
| PRs this run created and only leftovers remain (intent=converge) | **Chain** `/l9-pr-remediation` for those PRs; report leftovers |
| complete inventory and `open_issues == 0` | **Chain** `/l9-pr-remediation` |
| automatable clusters remain | Next cluster / next cycle |
| automatable `exists` issues with no close or landed PR, committed or not | `INCOMPLETE_CONVERGE`; do not finish as a report |
| automatable already-fixed issue whose next action is close and that was not closed | `INCOMPLETE_CONVERGE`; do not finish as a report |
| only HUMAN / ARCHITECTURE / EXTERNAL / CI_PIPELINE remain | Each is BLOCKED in the receipt with its blocker, owner and unblocking action ([human-blocker-mcq.md](human-blocker-mcq.md)). The run is finished; it does not wait. |
| a verified workflow defect (`handoff_pr_remediation`) | Hand it off and pass the receipt back; `handoff_not_accepted` until `l9-pr-remediation` answers ACCEPTED |
| a pull request of this run merged | `post_merge.py --merged-pr {url} --actions actions.json --apply`, then `converge_run.py --post-merge` |
| a resolved verdict without its evidence flags | `UNVERIFIED`: finish the verification record; `INCOMPLETE_CONVERGE` |
| partial or errored inventory | `INCOMPLETE_CONVERGE` (`inventory_incomplete`); do not chain; do not report CLEAN |
| a tracker states more findings than it lists readably | `INCOMPLETE_CONVERGE` (`findings_unread`); read them where the tracker points |
| Memory write failed | report failure; verified resolution stays resolved |
| Cluster cycles == 3 with remaining codebase work | Stop that cluster; continue others |

```bash
python3 skills/l9-issue-remediation/scripts/open_issues_gate.py \
  --intent converge --issues converge-actions.json --pr {url}
```

`--pr` reads each pull request this run opened live, once per pull request.
The issue stays open until the fix lands. Coverage is the pull request
identity, not the count of pull requests this run created. The gate reads the
file `converge_run.py` or `issue_ingest.py` wrote, unchanged.

`chain: true` is the allow for `/l9-pr-remediation`. Diagnose never
evaluates this for the purpose of starting remediator.

## Early stop vs chain

Do not burn cycles on HUMAN product forks, ARCHITECTURE approval, or
EXTERNAL secret provisioning. Record the blocker and drain every other
automatable cluster. Blocked issues stay OPEN. Do not
close them to force a handoff. Do not idle the invoke waiting on one
blocker while other clusters can still move.
