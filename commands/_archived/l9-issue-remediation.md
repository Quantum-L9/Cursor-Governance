---
name: l9-issue-remediation
version: "1.2.0"
description: "Issue remediator Converge — drain open issues, land on PRs, close resolved with issue-bound evidence, chain /l9-pr-remediation for PRs this run created"
before_chain: rules
strict_mode: true
---

# /l9-issue-remediation — Converge then chain remediator

Delegates to skill **`l9-issue-remediation`** in **Converge** intent.
Same contract as bare `/issues`. Diagnose is `/issues diagnose` only.

## Usage

```text
/l9-issue-remediation
/l9-issue-remediation Quantum-L9/Cursor-Governance
/l9-issue-remediation Quantum-L9/Cursor-Governance#377
```

## Contract

1. Read `skills/l9-issue-remediation/SKILL.md` and follow **Converge**.
   Use the pack whose `SKILL.md` version matches this contract. Until
   `1.7.0` is on `main`, name the execution checkout that contains it.
   Refuse a `1.3.0`, `1.5.0`, or `1.6.0` copy for this contract.
2. Drain all automatable clusters, highest leverage first. Do not stop
   between issues. Fetch linked Quantum-L9 issues, verify each issue is real
   (`references/issue-verify.md`) before a patch, and run
   `scripts/converge_run.py` to classify after verification and cluster by
   shared defect. Close verified resolved defects with issue-bound evidence.
3. Land fixes on the matching open PR by exact same-repo issue identity, or
   a new PR against `origin/main`. Stack only when this fix depends on an
   unmerged parent. `make_pr: true` means the fix is on a GitHub PR.
4. Close an already-fixed issue when a merged PR or default-branch commit
   names the issue and current-code confirmation shows the defect is gone
   (`scripts/close_resolved_issue.py`). An open PR alone is not closure.
5. When only HUMAN/ARCHITECTURE/EXTERNAL remain, ask a recommended
   multiple-choice (**A** first) and resume after the letter. Report
   leftovers; do not close them to force a handoff.
6. Invoke `/l9-pr-remediation` for PRs this run created:

```bash
python3 skills/l9-issue-remediation/scripts/open_issues_gate.py \
  --intent converge --issues issues.json --created-prs {n}
```

7. Never `gh pr merge` from this command. Merge stays on
   `/l9-pr-remediation` after the gate.

## Forbidden

- Diagnose-only stop
- `/l9-pr-remediation` from Diagnose
- Admin merge / force-push / history rewrite
- Mass-close HUMAN/EXTERNAL without proof
