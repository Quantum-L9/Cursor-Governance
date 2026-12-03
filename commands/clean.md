---
name: clean
version: "1.0.0"
description: "Ship leftover git work to scoped PRs in the owning repo, prune merged locals, prime main"
auto_chain: ynp
---

# /clean — Workspace ship + reset

Delegates to `make clean` / `ops/scripts/workspace_clean.py`.

## WHAT IT DOES

1. Inventory dirty, untracked, and unpushed work in `WS`.
2. Route each path with `ops/config/workspace-clean-routing.yaml` (fail-closed).
3. Extract unique work into a dedicated worktree per destination repo.
4. Push a scoped feature branch and open a PR (never `main`).
5. Prune local branches that are already ancestors of `origin/main` and not checked out elsewhere.
6. Prime `$HOME/.l9/primed/<dest>` at `origin/main` for the next task.

## EXECUTION

```bash
# preview
CLEAN_MODE=plan make -C "$HOME/.cursor-governance" clean WS="$(pwd)"

# ship
make -C "$HOME/.cursor-governance" clean WS="$(pwd)"
```

Uses skill `l9-git-work-preserve` inventory rules: no `git add -A`, no force-push, no checkout on a dirty shared clone, no delete of unique work.

## CLOSE-OUT PRUNE

`make clean` ships work; it does not clear the two close-out leftovers below.
Do not delete either by hand (raw `rm`, `git branch -D`, `git worktree remove
--force`). Use `ops/scripts/closeout_prune.py`. It is a dry run unless
`CLOSEOUT_APPLY=1` / `--apply`, and every applied action is appended to
`.l9/pr/closeout-ledger.jsonl`.

```bash
# A STOP LOOPING receipt (.l9/pr/gate-failure.json) recording no failed node,
# hook or dirty path: an environment/routing block. Removed as is.
make -C "$HOME/.cursor-governance" closeout-prune-receipt WS="$(pwd)" CLOSEOUT_APPLY=1
# A red or unreadable receipt is kept unless a reason is given; the reason and
# the receipt's sha256 go to the ledger.
make -C "$HOME/.cursor-governance" closeout-prune-receipt WS="$(pwd)" CLOSEOUT_APPLY=1 \
  CLOSEOUT_REASON="test fixed in <sha>; receipt describes a superseded tree"

# Merged branches: tip an ancestor of the fetched origin default branch, or a
# merged PR at exactly that tip (REST gh api). Clean worktrees on them are
# removed, then `git branch -d` (never -D).
make -C "$HOME/.cursor-governance" closeout-prune-branches WS="$(pwd)"            # preview
make -C "$HOME/.cursor-governance" closeout-prune-branches WS="$(pwd)" CLOSEOUT_APPLY=1
```

Always kept, with the reason printed: unmerged branches, the default branch,
the current branch, a branch in the main worktree, a branch with a dirty or
locked worktree, a branch `git branch -d` would refuse, and any branch whose
merge state is UNKNOWN (gh api failed). The CLI adds `--pattern <glob>`,
`--github-repo OWNER/NAME`, `--no-pr-lookup`, `--no-fetch` and `--json`.

## FORBIDDEN

- Committing `.env.local` / secrets / `.cursor-commands` / IDE residue
- Pushing to `main` / `master`
- Touching a branch checked out in another agent's worktree
- Guessing a destination when a path matches zero or many repos
- Hand-deleting a gate receipt, a merged branch or its worktree instead of `closeout_prune.py`
