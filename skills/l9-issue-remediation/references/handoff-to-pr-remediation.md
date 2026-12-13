<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: pr_handoff
tags: [issues, pr, handoff, l9-pr-remediation]
owner: igor_beylin
status: active
version: 1.3.0
updated: 2026-12-12
/L9_META -->

# Handoff to l9-pr-remediation

This skill **never merges**. Remediator Converge may load `l9-pr-remediation`
for the PRs this issue run created without waiting for every HUMAN, EXTERNAL,
or CI_PIPELINE issue to close, after automatable clusters are drained.
Report those leftovers. Do not close them to clear the gate. A count without
an inventory completeness record is not handoff-eligible.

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
  --intent converge --issues issues.json --created-prs {n} \
  --corrective-prs corrective-prs.json
```

`--corrective-prs` is the JSON list of corrective pull requests whose
identities cover CODEBASE issues that stay open until the fix lands. Each
row names the pull request repository, number, state, and the issue it
fixes. Pass that file whenever a corrective pull request is still open or
already merged and the covered issue remains open. `--created-prs` alone
does not establish that coverage. Omit `--corrective-prs` only when no
issue is awaiting that landing.

- `chain: true` → invoke `/l9-pr-remediation` Converge on each owning repo
  that has the PRs this run created.
- `PARTIAL_INVENTORY` → **do not** start that skill.
- `DIAGNOSE_NO_CHAIN` → **do not** start that skill.
- HUMAN / EXTERNAL / CI_PIPELINE leftovers stay OPEN and are reported.

Close verified resolved issues **before** this gate when evidence names the
issue and the owning revision contains the fix. An open PR alone is not
closure.

## How (only after the gate)

1. Load **`l9-pr-remediation`** Converge (`skills/l9-pr-remediation/SKILL.md`)
   for each owning repo that has open PRs this run created.
2. It remediates, then merges each PR with `stack_safe_merge.py` only under a
   human authorization bound to that PR and head (CANONICAL_LAW §6.2.15: an
   agent's own invocation is not one). This skill does not merge.
3. Do not run a second CI babysit loop inside this skill.
4. Breadcrumb law for issues must already be satisfied (memory + comments +
   close-if-evidence-qualifies + conditional session-ref).

## Forbidden

- `gh pr merge` from `l9-issue-remediation`
- Invoking `/l9-pr-remediation` from Diagnose
- Treating a partial inventory as empty or handoff-eligible
- Closing HUMAN / EXTERNAL / CI_PIPELINE leftovers to force a handoff
- Duplicating Sonar/CodeQL/debt remediation paths here
