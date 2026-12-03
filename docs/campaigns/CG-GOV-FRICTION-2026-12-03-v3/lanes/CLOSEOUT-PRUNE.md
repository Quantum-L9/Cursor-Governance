# Lane CLOSEOUT-PRUNE

Campaign: CG-GOV-FRICTION-2026-12-03-v3 · Repository: Quantum-L9/Cursor-Governance ·
Base: fetched `origin/main` · One bounded change, one PR.

## Problem

Observed 2026-12-03 in the master CTO session. Routine close-out deletions had
no sanctioned, mechanical command, so an agent reached for a raw `rm`,
`git branch -D` or `git worktree remove`, and the host's permission classifier
refused it as undermining oversight. Two cases:

1. A STOP LOOPING receipt (`.l9/pr/gate-failure.json`) written for an
   environmental failure (`failed_nodes=[]`, `failed_hooks=[]`; a ci-parity lane
   that timed out) pinned a green tree, and deleting it by hand was refused.
   The misclassification itself is fixed separately in `run_pr_gate.sh` on
   branch `claude/determined-pascal-tqnjoh-ci-parity-no-codeql`. This lane does
   not edit `run_pr_gate.sh`.
2. Merged task branches (`agent/*`, `claude/*`) and their worktrees pile up
   after their PRs merge.

## Required change

One script, `ops/scripts/closeout_prune.py` (stdlib, `python3 -I` safe), with a
make target in an `ops/make/*.mk` fragment (the root Makefile and `Repo.mk` are
additive-only and are not rewritten), documented in the nearest existing
close-out doc.

- `receipt --workspace W [--apply] [--reason TEXT]`: removes
  `W/.l9/pr/gate-failure.json` only when its recorded failure has no failed node
  and no failed hook (an environment or routing block), or when `--reason` is
  given. The reason goes into an audit line in `W/.l9/pr/closeout-ledger.jsonl`
  with the receipt's content digest. No other file is touched.
- `branches --repo R [--apply]`: lists local branches whose tip is an ancestor
  of the fetched origin default branch (merged), or whose PR is merged per
  `gh api repos/{o}/{r}/pulls?head=...&state=closed` (REST only), and the
  worktrees checked out on them. With `--apply` it removes a worktree only
  when it is clean (no tracked or untracked changes), then deletes the branch
  with `git branch -d` (never `-D`). Unmerged, dirty, current and default
  branches are always kept and listed with the reason.
- The default is a dry run that prints exactly what would be removed. Every
  `--apply` action is recorded in the ledger.

## Acceptance

- `closeout_prune.py receipt` removes an environment-block receipt (no failed
  node, no failed hook) and refuses a red one unless `--reason` is given. Every
  removal is ledgered with the receipt digest.
- `closeout_prune.py branches` deletes only merged branches (`git branch -d`,
  never `-D`) and removes only clean worktrees on them. Unmerged, dirty, current
  and default branches are kept and listed with the reason.
- The default is a dry run. `--apply` is required to delete anything.
- A make target in an `ops/make/*.mk` fragment runs it. The root Makefile is not
  rewritten.
- Tests use real temporary git repositories through the CLI.

## Verification

Targeted pytest on `tests/ops/scripts/test_closeout_prune.py`, plus the existing
tests that enumerate make targets or `ops/scripts`. `ruff check` and
`ruff format --check` on the changed Python.

## Implementation decisions (builder, lane-local)

- **Environment block is narrower than "no node, no hook".** A receipt is
  removable without `--reason` only when `failed_nodes`, `failed_hooks` **and**
  `dirty_paths` are all present as empty lists. A `source_dirty` or
  `generated_heal` receipt names dirty paths and is not environmental. A
  missing or non-list field, invalid JSON or a non-object is `unknown`
  (L9-UNKNOWN-001) and is treated like a red receipt.
- **Refusals under `--apply` are ledgered too** (`action: refused`). A removal is
  ledgered before the file is unlinked. If the ledger cannot be written,
  nothing is removed. The receipt is re-read just before the unlink, and if its
  bytes changed during evaluation nothing is removed.
- **A PR-merged branch counts only if the PR head is the local tip.** A merged PR
  whose head differs from the local tip means the branch has later commits, so
  it is kept. When `gh api` fails, the merge state is UNKNOWN and the branch is
  kept. The PR lookup runs only for a `github.com` origin or an explicit
  `--github-repo`.
- **`git branch -d` is predicted before anything is removed.** Git accepts `-d`
  only for a tip merged into the branch's upstream, or into `HEAD` when no
  upstream is set. When `-d` would refuse (typically a squash merge without a
  matching upstream), the branch and its worktree are both kept, with that
  reason. A worktree is never removed for a branch that would then survive.
- **Locked worktrees, and branches in the main worktree, are kept.** A missing
  worktree directory is kept and reported (`git worktree prune` is the fix).
- **Make targets** are `closeout-prune-receipt` and `closeout-prune-branches` in
  `ops/make/maintenance.mk`, driven by `WS`, `CLOSEOUT_APPLY=1` and
  `CLOSEOUT_REASON`. They are not consumer-safe (`l9 closeout-prune-*`):
  adding them there means appending to `Repo.mk`'s CONSUMER_SAFE list, which is
  outside this lane. Consumers reach them with
  `make -C "$HOME/.cursor-governance" closeout-prune-* WS="$PWD"`.
- **The fetch failure is a warning.** Ancestry against the last fetched tip is
  still sound, because the default branch does not rewind.
