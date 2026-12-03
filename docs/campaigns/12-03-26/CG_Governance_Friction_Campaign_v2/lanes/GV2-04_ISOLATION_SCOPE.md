# Lane GV2-04: Shared-worktree isolation does not apply to disposable scratch clones

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-04`, priority P2.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: fetched `origin/main`.

## OBJECTIVE

The shared-worktree gate exists to protect a clone other agents share (2026-08-12 incident). It also
refuses a raw `git worktree add` and a dirty branch switch inside a throwaway clone under the
session's temporary directory, where nothing is shared and the stated reason ("the new folder has no
.cursor links") does not apply.

## EVIDENCE (origin/main `62b1a635`)

- `ops/autonomy/worktree_isolation_gate.py:238-247` `_deny_raw_worktree_add` ignores which repository
  the command targets; `:280-305` dirty branch-switch denial likewise.
- C9 friction brief row 3: "Shared-worktree gate blocks branch switches in a scratch clone ... a
  throwaway clone with two untracked files".
- 2026-12-03, this campaign's CTO session: `git -C <compiler clone> worktree add <scratchpad>/compiler <sha>`
  refused with "raw git worktree add denied — the new folder has no .cursor links".

## CHANGE

Resolve the repository the command targets (`-C <dir>`, `--git-dir`, `--work-tree`, or the cwd)
and, for the raw-worktree-add rule and the dirty branch-switch rule only, allow the command when that
repository's top level AND (for worktree add) the new worktree path both resolve, after `realpath`,
inside the system temporary directory (`tempfile.gettempdir()`, which holds the session scratchpad).
Anything unresolvable is not exempt.

## WRITE PATHS

- `ops/autonomy/worktree_isolation_gate.py`
- `tests/ops/autonomy/test_worktree_isolation_scope.py` (new)
- `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/GV2-04_ISOLATION_SCOPE.md` (this spec)

## ACCEPTANCE

- `git -C <tmp>/clone worktree add <tmp>/wt <sha>` where both resolve under the temporary directory is allowed.
- A dirty branch switch inside a repository under the temporary directory is allowed.
- The same two commands targeting the governance clone, a workspace under `/home/user`, or any path outside the temporary directory are still denied with the existing message.
- A worktree add from a temporary-directory repository to a path outside it is denied.
- A symlink inside the temporary directory that resolves outside it is not exempt.
- `git revert`, dirty `git reset`, broad `git add` and the name-only-diff scoop stay denied everywhere, the temporary directory included.
- An unresolvable target (missing `-C` directory, unparseable command) is denied.
- Existing tests for this gate pass unchanged.

## NON-GOALS

- No change to the reset, revert, broad-add or scratch-hold rules. No new environment variable.

## PUBLISH

`PR_REMEDIATE=0 make pr`; one PR; own it to ready-to-merge.
