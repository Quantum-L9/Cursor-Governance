<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: fix_engine
tags: [issues, fix, verify, commit]
owner: igor_beylin
status: active
version: 1.4.0
updated: 2026-12-24
/L9_META -->

# Fix Engine

Concurrent safe codebase fixes for one cluster → local verify → land on a PR.

## Lesson Recall (before inventing a fix)

Do not patch an architecture hold or a required contract hold. A workflow
read stays a source repair when the defect is in source, tests, pins, or
scripts. Never edit `.github/workflows/**`.

Before proposing a new patch, search the governance learning corpus for a matching known pattern:

```bash
rg -i "<error class or key phrase>" \
  "$HOME/.cursor-governance/learning/failures/repeated-mistakes.md" \
  "$HOME/.cursor-governance/learning/patterns/quick-fixes.md"
```

- If a match is found, apply that template (smallest diff that implements it).
- If no match, proceed with the smallest original fix.
- Do **not** auto-apply unmatched regex patches.
- Do **not** write `memory_log.json` or `session_status.md` (retired; Graphiti is a projection memory owns).

## Steps

1. Clone or open the **owning repo** worktree (never invent paths).
2. **Verify the issue** — [issue-verify.md](issue-verify.md). Recreate the
   live GitHub record. If 404 or already CLOSED, stop this item. If the
   defect is verified already-fixed, duplicate, superseded, or disproved,
   close with issue-bound evidence and do not patch. Keep unreproducible
   failures under missing conditions open. Continue only on `exists`.
   After verification, `scripts/converge_run.py` classifies, clusters by
   shared defect, and chooses close or patch. `--apply` does not patch. An
   `exists` codebase issue returns `patch` with the owning repository, so
   the fix engine still opens the worktree.
   An `exists` codebase issue is patched: open a worktree with
   `agent_worktree_start.sh` or `worktree_add_wired.sh`, apply the smallest
   fix, verify locally, commit once, and land on a matching open PR or a
   new PR against `origin/main`.
3. **Lesson recall** — run the search above; apply a matching template only when the current failure matches.
3. Implement the smallest change that removes the root cause.
4. Prefer shared contracts/tests that would fail if the audited bug returned.
5. Run every locally reproducible required gate for that repo (lint/type/test).
6. On fail: fix and re-run all (≤5 iterations). If a fix breaks a gate, revert that
   fix and defer with reason.
7. One conventional commit with trailer:

```text
Issue-Remediation-Cycle: {owner}/{repo}#{issue}/cycle-{N}
```

8. Land the commit per [pr-landing.md](pr-landing.md) (`scripts/pr_landing.py`):
   matching open PR by exact same-repo issue identity → `git push` that
   branch; else the `publish` command it prints, against `origin/main`; stack only
   when this fix depends on an unmerged parent. PR body carries the
   `pr_references` lines `converge_run.py` prints.
9. Close the issue only when evidence names that issue and the owning
   revision contains the fix (`scripts/close_resolved_issue.py`). An open
   PR alone is not closure. `/l9-pr-remediation` may start for PRs this run
   created ([handoff-to-pr-remediation.md](handoff-to-pr-remediation.md)).

## Forbidden

- Gate weakening, blanket suppressions, skipped tests
- Editing `.github/workflows/**` or branch protection
- Force-push / history rewrite
- Merging PRs from this skill
- Secret values in commits or issue comments
