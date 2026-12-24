---
name: issues
version: "2.3.0"
description: "Issues remediator — run Converge through the shared-defect runner, close already-fixed issues with observed confirmation, and chain /l9-pr-remediation for PRs this run created"
before_chain: rules
strict_mode: true
---

# /issues — Issue remediator (Converge)

Delegates to skill **`l9-issue-remediation`** in **Converge** intent.

Claude Code: invoke skill **`/l9-issue-remediation`** directly (no `commands/` duplicate).
Cursor: this command or the skill name; both load the same SSOT pack.

## Usage

```text
/issues
/issues Quantum-L9/SEO-Bot
/issues Quantum-L9/SEO-Bot#5
/issues diagnose
/issues diagnose Quantum-L9/SEO-Bot
```

## Contract (Converge — default)

1. Read `skills/l9-issue-remediation/SKILL.md` and follow **Converge**.
   Use the pack whose `SKILL.md` version equals `CONTRACT_VERSION` in its
   `scripts/ownership.py`; the load path refuses any other. For a pack that
   is not on `main` yet, name the execution checkout that contains it.
2. Fleet default: all non-archived `Quantum-L9/*` via `scripts/fleet_discover.py`.
   Page until a short or empty following page. A partial inventory cannot look
   empty, CLEAN, or handoff-eligible.
3. Drain **all** automatable clusters, highest leverage first
   (`scripts/cluster_rank.py`). Critical severity and credential exposure rank
   first. Do not stop between issues.
4. Fetch linked Quantum-L9 issues (`issue_ingest.py --fetch-linked`), then
   verify each issue is real (`references/issue-verify.md`) before a patch.
   Run `scripts/converge_run.py` to classify after verification, cluster
   linked issues only when they share one defect, and choose the next action.
   An unlabeled source, test, pin, or script defect becomes CODEBASE when the
   repair does not edit workflows. Close verified already-fixed, duplicate,
   superseded, and disproved defects. Keep unreproducible failures under
   missing conditions open. Remediate only `exists`. After verification the
   next action is close or patch.
5. Land each fix on the matching open PR by exact same-repo issue identity,
   else a new PR against `origin/main`. Stack only when this fix depends on an
   unmerged parent. Publish with the command `scripts/pr_landing.py` prints for
   this session's registered role: `PR_REMEDIATE=1 make pr` for a CTO swarm
   child, `PR_REMEDIATE=0 make pr` otherwise.
6. Close resolved issues **in the same turn**
   (`scripts/close_resolved_issue.py`). An already-fixed issue closes when a
   merged PR or default-branch commit names that issue and current-code
   confirmation bound to the current default-branch tip shows the defect is
   gone. Do not close because a fix is only on an open PR. `status=fixed`
   with qualifying evidence must not stay OPEN. A Converge mutation run with
   automatable `exists` issues and no close, commit, or landed PR is
   incomplete.
7. HUMAN/ARCHITECTURE/EXTERNAL leftover → record the blocker, its owner and the
   unblocking action in the run receipt, and go on with every other issue. Never
   prompt or wait. HUMAN/EXTERNAL/CI_PIPELINE leftovers stay open and reported.
8. Hand the PRs this run created and any workflow defect to
   `/l9-pr-remediation`: run the gate, then the `next` command it prints:

```bash
python3 skills/l9-issue-remediation/scripts/open_issues_gate.py \
  --intent converge --issues converge-actions.json --pr {url}
```

Do not wait for every HUMAN/EXTERNAL/CI_PIPELINE issue to close. Report those
leftovers. This skill never `gh pr merge`.

## Auditor opt-out

`/issues diagnose` (or “what’s blocking?”) is Diagnose only:
[references/diagnose-workflow.md](../skills/l9-issue-remediation/references/diagnose-workflow.md).
Already-resolved close is allowed only when the corrected evidence rules pass.
Diagnose **never** invokes `/l9-pr-remediation`.

## Forbidden

- Alignment %, gap matrix, deep-eval theater
- Merging PRs from this slash
- Chaining `/l9-pr-remediation` from Diagnose
- Inventing root `TODO.md` files
- Mass-closing HUMAN/EXTERNAL without superseded/duplicate/already-fixed/not-reproducible/does-not-exist proof
