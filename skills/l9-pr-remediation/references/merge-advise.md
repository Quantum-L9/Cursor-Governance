<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: merge_advise
tags: [pr, merge, diagnose, git, stack-safe]
owner: igor_beylin
status: active
version: 3.2.0
updated: 2026-12-19
/L9_META -->

# Merge (Diagnose advise vs Converge action)

**CRITICAL:** Adoption = merge via git. NEVER manually write PR files from a diff.

```text
MERGE THE PR = ADOPT THE FILES
Git handles file transfer. NEVER unpack / copy / rewrite files from `gh pr diff`.
```

Violation: Manual file write from PR diff = CRITICAL — revert and re-merge via git.

## The one merge rule

Every merge or enqueue is `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {number} --head-sha {live} --run`, nothing else, in any mode. "Any mode" means every value of `ops/config/merge-authority.json` (`disabled`, `strict`, `scoped`) and every base (a base whose rules carry a merge queue is enqueued by that same command). No other merge transport is ever typed, built or called by this skill: the tool chooses the method and the transport in code. Its batch forms (`--queue` and `--train` on a merge-queue base, `--batch` on any other, below) are the same executor, not a second route.

## Batch (no merge queue)

Several ready PRs on a base without a merge queue merge in one call:

```bash
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --batch {n}@{head} {n}@{head} ...
```

Take the items from `merge_commands` in the fleet plan: exact heads, parents before children,
nothing an audit finding holds. Run it from a clone of the target repository (or set
`L9_QUEUE_REPO_PATH`), because the conflict check is git.

- It refuses before merging anything when a child is listed before its parent, when a base has
  a merge queue (use `--train`), or when the rules cannot be read.
- Each PR is merged by the same `--run`: board, grant, thread, check and stack rules still decide.
- It changes no branch, runs no test and starts no CI run. The proof is the CI result already
  on each head, read by `ops/autonomy/ci_receipts.py`.
- `LEFT_OUT` is per PR with its reason; only the PRs stacked on it are left out with it.
- `base_has_the_checked_tree: false` means the base had moved, so the combined code is first
  checked after the merge. `tests` is `proven` only by a nightly full-suite receipt for that
  exact commit.

## When

- **Diagnose (`/pr`):** advise only. **Never merge.** If the user wants merge, tell them to invoke `/l9-pr-remediation` (Converge). Do not run `gh pr merge` from Diagnose even after a verbal “looks good.”
- **Converge (`/l9-pr-remediation`):** remediates to merge readiness and
  merges each ready PR. A PR merges only when FIRST_MERGE_GATE holds
  (full open-PR inventory, overlap matrix, stack probe, remediations
  published). Then MERGE_TRAIN **oldest `createdAt` first (bottom-up)**. Do not merge
  the first green PR. Zero unresolved `reviewThreads` (any author, paginated)
  immediately before each merge.

When `ops/config/merge-authority.json` says `strict` (a missing or unknown value reads as `strict`), a merge also needs human
authorization for the PR's current head: the records that count, who
transcribes them and the MERGE_PENDING end state are in
[merge-authority-strict.md](merge-authority-strict.md), loaded only in that mode.

## The merge command (stack-safe)

Do **not** choose `--squash` or `--merge` by hand. The helper probes whether
this head is the `baseRefName` of another open PR and emits the only safe
flags (`--merge` for a parent, `--squash` for a leaf). `--json` also reports
the live head and the status the run would have; `--run` rechecks the live
head and binds the merge to the SHA. Exit 3 is MERGE_PENDING: the tool did
not merge and its last line says why.

`--json` read without `--head-sha` under a disabled merge-authority switch reports
`UNBOUND` (bind a head), never a human step. On a queue-protected base its
`merge_queue` block names the queue's method, `effective_method` is what will
merge, and `argv` is the enqueue; the direct merge commands are under
`direct_argv`, labelled `not used: base is queue-protected`. `hidden_stack: true`
marks a PR contained in another open PR on the same base: that PR merges after
this one. `--queue` prints each PR's state changes and a heartbeat
(`L9_STACK_SAFE_MERGE_HEARTBEAT_SECONDS`, default 300) to stderr. It notes an
earlier removal from the queue (`previous_eject`, also `earlier_queue_removal`),
and refuses one caused by a conflict or a red check at the same head unless
`--requeue N` is given. `--requeue N` also retries a watcher ejection with
`no_visible_cause`. It refuses a set that lists a container before a PR it
contains. After a stack parent merges, it retargets the parent's children onto
the parent's base (`children_retargeted`; `--run` MERGED `retargeted` remains
the merge-commit plan list).

```bash
# absolute paths: runs from any directory, consumer worktrees included
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {number} --json
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {number} --head-sha {sha} --run
```

Hand-typed `gh pr merge --squash` of a stack parent is denied by
`ops/autonomy/merge_gate.py` on Shell and MCP (unless human
`L9_STACK_CHECK_BYPASS` / `L9_MERGE_AUTHORIZED`).

Never `git merge origin/main` to "fix" a failing required check. After a
**parent squash**, never `gh pr update-branch` and never merge `main`
into the child. Rebase the child onto the new base:

```bash
git fetch origin
git rebase --onto origin/main <old-parent-tip> <child-branch>
```

Then publish the child with `PR_STACK=auto PR_REMEDIATE=0 make pr`. Do not `git push` the rebased branch in place: that needs a force push, which stays forbidden.

## No local merge route

There is no local landing path. When GitHub refuses the merge for an
infrastructure reason, report the tool's line and continue independent PRs.
Never land a PR by merging it into the default branch locally, and do **not**
check out `main` in the remediation worktree and `make pr` from there —
`make pr` refuses `main`/`master`.

Remediation publish is the `publish_cycle.py` receipt's `make pr` (on the PR itself) or `PR_STACK=auto PR_REMEDIATE=0 make pr` (only when the fix conflicts with another open PR, CANONICAL_LAW §6.2.24), never from `main`.

## Merge queue (base rules carry `merge_queue`)

A queue-protected base refuses a direct merge, so the set goes to
GitHub's merge queue in one step. `stack_safe_merge.py --run` detects the rule
itself and enqueues that one PR; for a whole set use its batch form `--queue`.

**One command, every repository (2026-12-03).** Run the same
`stack_safe_merge.py ... --run` everywhere; never pick a transport by hand.
Today only Quantum-L9/Cursor-Governance's `main` carries a `merge_queue` rule
(and the queue is still being proven there): on it `--run` enqueues; on every
other repository's base it is the direct merge it always was, judged exactly
as before. On a queue base a head behind its base is not refused (the queue
builds each merge group on the latest base); a failed or absent required check
and an unresolved thread still are. Do not run `pr_board.py` or the tool from
anywhere but the governance clone, and never hand-build an enqueue or a merge
call of any kind:

```bash
# every merge_now PR at board=merge at its live head, in merge_order
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" \
  --repo {owner}/{repo} --queue {n1}@{head1} {n2}@{head2} ...
# exit 0 every PR MERGED; 3 one or more MERGE_PENDING / EJECTED; 5 UNBOUND_QUEUE_ENTRY
```

Per item it re-checks the queue rule, authorization for that exact head (switch
disabled or strict alike), `board=merge` and the live head, then enqueues
through the transport it selects itself. The enqueue counts only when the PR is then
observed in the queue at the granted head; otherwise it is disarmed and reported
MERGE_PENDING, so auto-merge is never left armed. One watcher then polls the set:

| Outcome | Next |
|---|---|
| `MERGED` | done |
| `EJECTED` | remediate; once green re-enqueue at the new head |
| `MERGE_PENDING` (head moved, dequeued) | same as ejected |
| `UNBOUND_QUEUE_ENTRY` | the dequeue failed: report it loudly; no further enqueue for the repository until that entry has left the queue |

Whether GitHub itself drops a queued PR on a push, and whether the tool's
dequeue call takes effect, are UNKNOWN; the watcher's head check is what binds
the enqueue to its head. A base without the rule keeps `--run`.

## Forbidden

- Any merge or enqueue that is not `stack_safe_merge.py` (never `gh pr merge`, never the REST or GraphQL merge and auto-merge calls, never an MCP merge tool)
- `git apply` / hand-copy from `gh pr diff` to adopt the PR
- Force-push to main
- Never `--admin` and never any other rule bypass
- Merge during Diagnose (including “after user confirm” from Diagnose)
- Enabling auto-merge by hand (the only enqueue is `stack_safe_merge.py --run`, or its batch form `--queue`, on a queue-protected base)
- Reporting a merge before `stack_safe_merge.py` prints `MERGED` with GitHub's merge commit
- Merge a red or conflicted PR
- Merge before FIRST_MERGE_GATE
- Squash/rebase a head that is the base of another open PR
- `gh pr update-branch` after squash-merging a parent
- An update to an existing PR of a fix that conflicts with another open PR (`publish_cycle.py` routes it to a stacked PR via `make pr` — CANONICAL_LAW §6.2.24, ADR-0060)
- Publish from the default branch (`make pr` refuses `main`/`master`)
