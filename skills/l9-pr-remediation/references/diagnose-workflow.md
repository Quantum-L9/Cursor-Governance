<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: diagnose_workflow
tags: [pr, diagnose, review, blockers, readiness]
owner: igor_beylin
status: active
version: 1.7.0
updated: 2026-12-18
/L9_META -->

# Diagnose Workflow (read-only)

Read-only PR readiness. **Never** commit, push, or edit the worktree for fixes.
**Forbidden:** alignment %, gap matrix, deep-eval scores, repo-index theater, babysit loops.

When Converge loads this file it is the **per-PR ingest** half of [remediation-plan.md](remediation-plan.md) after [run-contract.md](run-contract.md). Diagnose-only still presents the slim verdict below, plus an overlap advisory across open PRs, and stops. Never merge.

## Entry (moved from `SKILL.md` at pack 6.0.0)

`/pr` and Diagnose-only invokes read the PR's audit state (`scripts/require_audit.py`: its review comments first, then an audit file; `skills/l9-pr-audit` owns the comment format and the file contract `l9.pr-audit.remediation-handoff`). No audit is not STOP. Then run `scripts/ingest_signals.py` for that PR (`--audit` when a handoff path is bound; do not reconstruct `gh api` review loops) and follow the steps below. Optional focused lenses: [review-angles.md](review-angles.md). List unanswered **code-review agent** comments (`github-code-quality[bot]`, Copilot) as review blockers — [code-review-agents.md](code-review-agents.md). Report file-overlap across open PRs as advisory (`pr_fleet.py plan --json` is the fastest way to get it). Do not merge. Consume bound audit units; do not re-invent intent the handoff already bound.

**Forbidden in Diagnose:** commit, push, force-push, edit worktree for fixes, alignment %, gap matrix, deep-eval, index theater, babysit loops, `gh pr merge`.

## Usage

```text
/pr #45
# or: review PR readiness / merge blockers
```

## Steps

1. **Identify PR** — number/URL from user, else list open PRs and diagnose them.
2. **Audit state.** `scripts/require_audit.py` reads it from the PR's comments, then from a `remediation-handoff.json` when one exists. No audit is not STOP.

```bash
python3 skills/l9-pr-remediation/scripts/require_audit.py \
  --repo {owner}/{repo} --fleet .l9/pr/fleet.json \
  --output .l9/pr/audit-bind.json
```

Carry bound `mutation_eligible` units into the verdict. Do not load `_emit*.py` generators.
3. **Discovery (mandatory reviews)** — identity from `gh pr view` / `gh pr diff --stat`; **retrieve** is `scripts/ingest_signals.py` (CI + reviews + CRA + unresolved threads; `--audit` when a handoff path is bound). Do not reconstruct `gh api` comment loops.

```bash
gh pr view {number} --json title,author,files,additions,deletions,baseRefName,headRefName,mergeable,reviewDecision,statusCheckRollup
gh pr diff {number} --stat
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-pr-remediation/scripts/ingest_signals.py \
  --repo {owner}/{repo} --pr {number} --output findings.json
```

GATE: `findings.json` exists before any verdict. Attribute `github-code-quality[bot]` and Copilot as [code-review agents](code-review-agents.md) and list every unanswered member comment under Review Comments / Merge Blockers.

4. **Optional policy** — if present, load `config/policies/pr_merge_policy.yaml`, `config/policies/protected_files.yaml`, `.github/pr_review_config.yaml` for size/protected notes. Skip with `Unknown` when absent.
5. **Optional angles** — when user asks for focused review, load [review-angles.md](review-angles.md).
6. **Synthesize blockers** — from unresolved reviews (humans + all bots + code-review agents), failing checks + failed-job logs, protected files, merge conflicts, and bound audit units. Also list file-overlap across other open PRs (advisory). For Converge, after `RUN_CONTRACT`, ingest only the PR about to be edited (`--audit` when bound).
7. **Present inline** — format below. Load `l9-ynp` for yes/no/proceed when useful. Diagnose YNP must not emit `gh pr merge`.
8. **Stop.** Diagnose never merges. If the user wants merge, tell them to invoke `/l9-pr-remediation` (Converge). Load [merge-advise.md](merge-advise.md) only as advise.

## Inline output

```markdown
## PR #{number} Diagnose: {title}

**Author:** @{author} | **Files:** {count} | **+/-:** {additions}/{deletions}
**Base/Head:** {base} ← {head} | **Mergeable:** {mergeable} | **Review:** {reviewDecision}

### Review Comments
- **Reviews:** {review_count}
- **Unresolved / key concerns:** {bullets}
- **Code-review agents:** {github-code-quality / Copilot comment count, unanswered count}

### CI / Checks
- {pass/fail/pending summary — only from `gh pr checks` / run logs this run}

### Audit
- **State per PR:** {findings_open|findings_resolved|audit_clean|unaudited|unknown} | **hold_merge:** {true|false} | **file:** {path or none}
- **Eligible PRs:** {numbers or none}

### State (Diagnose First)
- **Observed:** {head SHA, mergeable, failing checks, unresolved thread count}
- **Expected:** {required checks success, zero unresolved threads, stack-safe}
- **Root cause:** {verified cause or Unknown}
- **Unknowns:** {list or none}
- **Evidence:** {commands actually run}

### Protected Surface (if policy present)
- `{path}` — {note}

### Overlap (advisory)
- {shared files / generated outputs with other open PRs, or none}

### Merge Blockers ({count})
| # | Blocker | Source | Severity | Resolution |

### Merge Warnings ({count})
| # | Warning | Source | Notes |

**Merge Verdict:** READY | READY WITH CONDITIONS | BLOCKED
(Diagnose verdict is advisory. It is not merge authority.)

### YNP
**YES:** Ready for Converge (`/l9-pr-remediation`) — do not merge from Diagnose
**NO:** Block — list resolutions
**PROCEED:** stay in Diagnose; if merge is wanted, invoke `/l9-pr-remediation`
```

## Enforcement

| Rule | Severity |
|------|----------|
| Skip require_audit.py when a fleet receipt exists | HIGH — read the state or record `unknown` |
| Skip review comments | HIGH — block verdict |
| Commit/push/merge during Diagnose | CRITICAL |
| Emit `gh pr merge` from Diagnose YNP (forbidden) | CRITICAL |
| Alignment/gap/deep-eval theater | HIGH — do not emit |
| Manual file write from PR diff | CRITICAL — see merge-advise.md |

## Final Status (required)

Verdict · blockers · warnings · key review concerns · overlap advisory · YNP (Diagnose YNP must not emit a merge command)

Failure handling for Diagnose is in [defaults-and-failures.md](defaults-and-failures.md#diagnose).
