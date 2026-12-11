# Lane AUD-STACK-CONVERGE — campaign cg-consolidation-12-11

Copy of the CTO lane spec (`.l9/cto-mode/lanes/AUD-STACK-CONVERGE.md` in the
CTO workspace, session `session_017xwbxvJ7QdzetnFhzKPGCJ`), carried on #1920's
branch.

## Spec

- **#1920**: merge `origin/main` into `agent/claude-code/AUD-SUCC-VERDICT`
  (merge commit, no rebase), push, and get CI fully green on the new head. The
  111 previously failing tests in `tests/ops/autonomy/test_merge_policy_audit_tests.py`
  and `test_supersede_verify.py` pass after the operator's patch commit
  `de8db4029`.
- **Each child in stack order** (#1930, #1939, #1941, #1942, #1943, #1952,
  #1954): merge its parent's current branch head (merge commit) and push. CI is
  fully green on each new head, with no cancelled checks left. A cancelled job
  is re-run once through `rerun-failed-jobs` if pushing does not re-run it.
- Auditor-authored files stay byte-identical to their newest auditor or
  operator commit. That check is recorded per PR.
- Holds preserved: `ops/config/merge-policy.json` stays in report mode,
  merge-authority stays disabled, and the legacy auditor stays suspended.
  NO_FINDINGS is never claimed; F-AUD-DCB stays upstream in `.github`.
- If the coding-agent binding gate refuses bringing auditor-trailered commits
  into history, stop and report CTO-BLOCKER with the exact refusal text.

## Stack

Each PR's base is the branch below it (all under `agent/claude-code/`):

| PR | Branch | Base |
|---|---|---|
| #1920 | `AUD-SUCC-VERDICT` | `main` |
| #1930 | `AUD-SUCC-VERDICT-PROFILE` | #1920 |
| #1939 | `AUD-SUCC-VERDICT-FIXTURES` | #1930 |
| #1941 | `AUD-SUCC-VERDICT-CNV25` | #1939 |
| #1942 | `AUD-SUCC-VERDICT-LIVENESS` | #1941 |
| #1943 | `AUD-SUCC-VERDICT-ENFORCE` | #1942 |
| #1952 | `AUD-SUCC-VERDICT-PATCHES` | #1943 |
| #1954 | `AUD-SUCC-VERDICT-W1` | #1952 |

One fresh worktree per branch; each push is `git push origin HEAD:<branch>` as
its own command; targeted tests only, never the full suite. Never merge.

## Report

One `CTO-STATUS` line per PR as it goes green (new head, CI, byte-identity
result), then `CTO-STATUS: ready-to-merge` for #1920 and each child in order,
then `CTO-STATUS: idle`.
