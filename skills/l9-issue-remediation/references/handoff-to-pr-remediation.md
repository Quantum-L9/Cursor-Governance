<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: pr_handoff
tags: [issues, pr, handoff, l9-pr-remediation]
owner: igor_beylin
status: active
version: 1.5.1
updated: 2026-12-25
/L9_META -->

# Handoff to l9-pr-remediation

This skill **never merges**. Remediator Converge may load `l9-pr-remediation`
for the PRs this issue run created without waiting for every HUMAN, EXTERNAL,
or CI_PIPELINE issue to close, after automatable clusters are drained.
Report those leftovers. Do not close them to clear the gate. A count without
an inventory completeness record is not handoff-eligible. An issue a verified
architecture or contract hold leaves BLOCKED is a leftover too, whatever its
ownership class; a hold on an unbound verification counts for nothing.

Issues opened by `l9-pr-remediation` above-paygrade handoff
(`skills/l9-pr-remediation/references/issue-handoff.md`) are ordinary issues.
Converge drains the automatable ones. HUMAN, EXTERNAL, and CI_PIPELINE
leftovers stay open and reported.

Diagnose / auditor **never** calls this path.

A partial or errored inventory cannot look empty and cannot become
handoff-eligible.

## Hard gate

```bash
python3 skills/l9-issue-remediation/scripts/open_issues_gate.py \
  --intent converge --issues converge-actions.json --pr {url}
```

`--pr` reads one corrective pull request live; repeat it for each pull request
this run opened. `--corrective-prs` takes the same rows from a file
(`schemas/corrective-prs.schema.json`). `--created-prs` alone does not
establish that an issue is covered. With `--pr` the gate also refuses a pull
request that would close a tracker or bot-managed issue at merge
(`CLOSES_KEPT_OPEN_ISSUE`). An issue or commit listing it could not read is in
`unchecked_references`.

## The handoff and its receipt

On `chain: true` the gate writes `pr-handoff.json`
(`schemas/pr-handoff.schema.json`) and prints the command that answers it:

```bash
python3 skills/l9-pr-remediation/scripts/accept_issue_handoff.py --handoff pr-handoff.json
```

| Item | Input | ACCEPTED means | Otherwise |
|------|-------|----------------|-----------|
| `corrective_pr` | repository, number, head, issues | open at that head; the receipt names the audit state and the fleet command | `MERGED` (run `post_merge.py`), `PR_CLOSED`, `STALE_HEAD` |
| `workflow_defect` | repository, inspected tip, workflow files, observed facts | files may be patched and are unchanged; the receipt carries a work order | `PROTECTED_PATH`, `STALE_PATH` |

`UNREAD` means GitHub did not answer. An item without an answer is not handed
off. Pass the receipt back with `converge_run.py --handoff-receipt`: a workflow
defect keeps the run incomplete until its item is ACCEPTED at the tip the plan
names.

- `chain: true` → run the printed `next` command, then invoke
  `/l9-pr-remediation` Converge on each owning repo with an ACCEPTED item.
- `PARTIAL_INVENTORY` → **do not** start that skill.
- `DIAGNOSE_NO_CHAIN` → **do not** start that skill.
- HUMAN / EXTERNAL / CI_PIPELINE leftovers stay OPEN and are reported.

Close verified resolved issues **before** this gate when evidence names the
issue and the owning revision contains the fix. An open PR alone is not
closure.

## How (only after the gate)

1. Load **`l9-pr-remediation`** Converge (`skills/l9-pr-remediation/SKILL.md`)
   for each owning repo that has open PRs this run created.
2. It remediates, then merges each ready PR with `stack_safe_merge.py`. While
   `ops/config/merge-authority.json` says `disabled` (as shipped), a merge outside
   `Quantum-L9/.github` needs the operator's request, in chat or by their own
   `/l9-pr-remediation`; an agent's own call is not one (§6.2.16 item 2). Into
   `Quantum-L9/.github`, a green pull request is then queued with no instruction naming it
   (§6.2.26 item 2). In any other mode, the authorization rules of that mode decide
   instead. In every mode, a listed path of `Quantum-L9/.github` needs the operator's
   recorded instruction (§6.2.26), and a merge that starts a release needs the operator's
   instruction to release that product, which also covers its version pull request
   (CANONICAL_LAW §6.2.25 items 3 and 9), or their general order to release, for a release
   named under it (§6.2.28). This skill does not merge.
3. Do not run a second CI babysit loop inside this skill.
4. Breadcrumb law for issues must already be satisfied (memory + comments +
   close-if-evidence-qualifies + conditional session-ref).

## Forbidden

- `gh pr merge` from `l9-issue-remediation`
- Invoking `/l9-pr-remediation` from Diagnose
- Treating a partial inventory as empty or handoff-eligible
- Closing HUMAN / EXTERNAL / CI_PIPELINE leftovers to force a handoff
- Duplicating Sonar/CodeQL/debt remediation paths here
