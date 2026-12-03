# Lane GV2-04: Shared-worktree isolation does not apply to disposable scratch clones

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-04`, priority P2.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` (V2-BASE; not `origin/main`).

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
inside one verified session scratch root. A verified root is a directory named by the existing
scratch-root environment (`L9_SCRATCH_ROOT`, `CLAUDE_SCRATCHPAD`, or `CLAUDE_SCRATCHPAD_DIR`, the
same set as `git_guardrails.SCRATCH_ROOT_ENV`) that:

- resolves to a strict descendant of `tempfile.gettempdir()` (the temporary directory itself is never a root),
- contains a direct child marker file `.l9-scratch-owner` whose single line equals the calling session id,
- and is that session's own directory. A path that merely lives under the temporary directory is not enough.

Anything unresolvable, any path under the temporary directory outside that marked root, a marker whose
session id does not match the caller, and a symlink that realpaths outside the marked root are not
exempt. Another session's clone or worktree under the temporary directory stays denied.

## WRITE PATHS

- `ops/autonomy/worktree_isolation_gate.py`
- `tests/ops/autonomy/test_worktree_isolation_scope.py` (new)
- `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/GV2-04_ISOLATION_SCOPE.md` (this spec)

## ACCEPTANCE

- `git -C <scratch>/clone worktree add <scratch>/wt <sha>` is allowed when `<scratch>` is that session's marked root (the env names it, the marker matches the caller, and the root is a strict child of the temporary directory).
- A dirty branch switch inside a repository under that same marked root is allowed.
- The same two commands targeting the governance clone, a workspace under `/home/user`, any path outside the marked root, or a path under `tempfile.gettempdir()` that is not under the marked root (including another session's directory) are still denied with the existing message.
- A worktree add from a marked-root repository to a path outside that root is denied.
- A symlink inside the marked root that resolves outside it is not exempt.
- `tempfile.gettempdir()` itself, or an env value that resolves to it, is not a scratch root and grants no exemption.
- A missing env value, a missing marker, or a marker naming a different session is not exempt.
- `git revert`, dirty `git reset`, broad `git add` and the name-only-diff scoop stay denied everywhere, the marked root included.
- An unresolvable target (missing `-C` directory, unparseable command) is denied.
- Existing tests for this gate pass unchanged.

## NON-GOALS

- No change to the reset, revert, broad-add or scratch-hold rules. No new environment variable.

## PUBLISH

`PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2 PR_STACK= PR_REMEDIATE=0 make pr`; one PR against the campaign integration branch, not `main`; own it to ready-to-merge.
