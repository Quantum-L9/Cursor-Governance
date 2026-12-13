<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: convergence_loop
tags: [issues, converge, open_issues, pr-remediation]
owner: igor_beylin
status: active
version: 1.2.0
updated: 2026-12-12
/L9_META -->

# Convergence Loop

Re-ingest after each cycle. Drain the **leverage-ranked queue** (all
automatable clusters). Refresh changed issues between cycles. Do not
renumber stable clusters. Re-count open issues after every close.

PR green/merge is owned by `l9-pr-remediation` and may start for the PRs
this issue run created. A mutation Converge checks completeness unless
`--dry-run` is explicit or the intent is diagnose. `ask_human`,
`leave_standing`, `leave_ci`, and `leave_contract` count as drained. An
automatable patch with no close, commit, or landed PR is
`INCOMPLETE_CONVERGE`. An issue that names independent defects splits into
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
| automatable `exists` issues with no close, commit, or landed PR | `INCOMPLETE_CONVERGE`; do not finish as a report |
| automatable already-fixed issue whose next action is close and that was not closed | `INCOMPLETE_CONVERGE`; do not finish as a report |
| only HUMAN / ARCHITECTURE / EXTERNAL / CI_PIPELINE remain | Present [human-blocker-mcq.md](human-blocker-mcq.md) (**A** = recommended). Report leftovers. Resume the queue after the answer. |
| partial or errored inventory | Do not chain; do not report CLEAN |
| Memory write failed | report failure; verified resolution stays resolved |
| Cluster cycles == 3 with remaining codebase work | Stop that cluster; continue others |

```bash
python3 skills/l9-issue-remediation/scripts/open_issues_gate.py \
  --intent converge --issues issues.json --created-prs {n} \
  --corrective-prs corrective-prs.json
```

When Converge has published a corrective pull request for a CODEBASE issue,
write that pull request's identity, state, and covered issue into
`corrective-prs.json` and pass `--corrective-prs`. The issue stays open
until the fix lands. Coverage is the pull request identity, not the count
of pull requests this run created.

`chain: true` is the allow for `/l9-pr-remediation`. Diagnose never
evaluates this for the purpose of starting remediator.

## Early stop vs chain

Do not burn cycles on HUMAN product forks, ARCHITECTURE approval, or
EXTERNAL secret provisioning. Drain every other automatable cluster first.
Then ask the recommended-A questions. They keep those issues OPEN. Do not
close them to force a handoff. Do not idle the invoke waiting on one
blocker while other clusters can still move.
