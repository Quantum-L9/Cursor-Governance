<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: merge_advise
tags: [pr, merge, diagnose, git, stack-safe]
owner: igor_beylin
status: active
version: 2.5.0
updated: 2026-10-16
/L9_META -->

# Merge (Diagnose advise vs Converge action)

**CRITICAL:** Adoption = merge via git. NEVER manually write PR files from a diff.

```text
MERGE THE PR = ADOPT THE FILES
Git handles file transfer. NEVER unpack / copy / rewrite files from `gh pr diff`.
```

Violation: Manual file write from PR diff = CRITICAL — revert and re-merge via git.

## When

- **Diagnose (`/pr`):** advise only. **Never merge.** If the user wants merge, tell them to invoke `/l9-pr-remediation` (Converge). Do not run `gh pr merge` from Diagnose even after a verbal “looks good.”
- **Converge (`/l9-pr-remediation`):** remediates to merge readiness and
  merges each ready PR under human authorization, else stops at
  **MERGE_PENDING**. The operator typing `/l9-pr-remediation` is that
  authorization for the repository's open PRs (CANONICAL_LAW §6.2.15); an
  agent's own Skill call is not. A PR merges only when FIRST_MERGE_GATE holds
  (full open-PR inventory, overlap matrix, stack probe, remediations
  published) **and** human authorization covers that PR at its current
  head. Then MERGE_TRAIN **oldest `createdAt` first (bottom-up)**. Do not merge
  the first green PR. Zero unresolved `reviewThreads` (any author, paginated)
  immediately before each merge.

The authorization is the human's act, never the agent's. No terminal
transcription. Three records count (CANONICAL_LAW §6.2.13–§6.2.15):

0. **Direct invocation.** The operator typed `/l9-pr-remediation [repo]`.
   The host's `UserPromptExpansion` hook — fired only for a typed command,
   never for a model Skill call — recorded the repository's open-PR snapshot,
   each member merging once `pr_board.py` says `merge` at its live head. No PR
   numbers and no further approval are asked for. A stacked successor this
   remediation opened on a member's branch is covered once
   `authorize_merge.py` proves its lineage on GitHub (opened after the
   invocation, by the authorizing operator's account, on a member's branch);
   any other later PR is not. Transcribe it exactly like item 2.

1. **GitHub.** The human submits an APPROVED review on the current head or
   posts this exact line on the pull request:

   ```text
   authorize merge {owner}/{repo}#{number}@{sha}
   ```

2. **Operator prompt.** The operator asked for the merge in their own words
   in chat — "merge these PRs", "fix and merge #{number} when green", "merge
   all open PR’s in https://github.com/{owner}/{repo}", "finish and land the
   open PRs", "get them into main" — and the host prompt hook recorded it at
   submission (CANONICAL_LAW §6.2.14). Once the PR is green, mergeable and
   thread-clean, **the invoking (parent) agent** transcribes it — a merge
   worker never does (`merge_gate.py` denies a subagent) and runs only
   `stack_safe_merge.py --run` against the parent's grant:

   ```bash
   "$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo {owner}/{repo} --pr {number} --head-sha {sha}
   ```

   It refuses a moved head (re-run for the live head after readiness), a
   closed PR, a PR the instruction does not cover (a cohort covers only PRs
   open when it was spoken), and an operator without admin, maintain or write
   authority over the repository. The refusal names the
   prerequisite; it is MERGE_PENDING, not a reason to try another transport.

The operator may be the PR author and the PR may touch L9-ORG-007 paths: an
authorized owner's own instruction is the authorization (CANONICAL_LAW §6.2.14,
policy 4.0.0). Never ask them to repeat a recorded instruction, to use special
wording, or to post a GitHub comment. A head that moves after the record returns the PR to
MERGE_PENDING; a still-live instruction re-grants the verified final head
without asking the operator again. The agent does not post the line, does
not approve, and never writes the grant file or the instruction receipt.

## Preferred — GitHub merge (stack-safe)

Do **not** choose `--squash` or `--merge` by hand. The helper probes whether
this head is the `baseRefName` of another open PR and emits the only safe
flags (`--merge` for a parent, `--squash` for a leaf). `--json` also reports
the live head and whether human authorization (a grant or a GitHub record) covers it (`AUTHORIZED` /
`MERGE_PENDING`); `--run` rechecks the live head, merges only under that
grant, and binds the merge to the SHA:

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

## Local merge when GitHub merge is infra-blocked

Do **not** check out `main` in the remediation worktree and `make pr` from
there — `make pr` refuses `main`/`master`.

```bash
# only when GitHub merge is blocked by infra AND the user asked to land locally
# stay on a feature branch; do not publish from main
```

Remediation publish is `git push` (in-scope) or `PR_STACK=auto PR_REMEDIATE=0 make pr` (scope expansion), never from `main`.

## Merge queue (base rules carry `merge_queue`)

A queue-protected base refuses a direct merge, so the authorized set goes to
GitHub's merge queue in one step. `stack_safe_merge.py --run` detects the rule
itself and enqueues that one PR; for a whole set use `--queue`.

**One command, every repository (2026-12-03).** Run the same
`stack_safe_merge.py ... --run` everywhere; never pick a transport by hand.
Today only Quantum-L9/Cursor-Governance's `main` carries a `merge_queue` rule
(and the queue is still being proven there): on it `--run` enqueues; on every
other repository's base it is the direct merge it always was, judged exactly
as before. On a queue base a head behind its base is not refused (the queue
builds each merge group on the latest base); a failed or absent required check
and an unresolved thread still are. Do not run `pr_board.py` or the tool from
anywhere but the governance clone, and do not hand-build `ccr/auto_merge`,
`merge-async`, `gh pr merge` or a GraphQL enqueue (merge_gate denies each outside
the tool):

```bash
# every merge_now PR at board=merge with a grant for its live head, in merge_order
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" \
  --repo {owner}/{repo} --queue {n1}@{head1} {n2}@{head2} ...
# exit 0 every PR MERGED; 3 one or more MERGE_PENDING / EJECTED; 5 UNBOUND_QUEUE_ENTRY
```

Per item it re-checks the queue rule, authorization for that exact head (switch
disabled or strict alike), `board=merge` and the live head, then enqueues
(GraphQL `enqueuePullRequest` with `expectedHeadOid`; on the REST-only gateway
`PUT pulls/{n}/merge-async` with `sha=<granted head>`, `merge_action=merge_queue`,
`bypass_rules=false`, sent only for a PR based on the default branch because
merge-async includes open downstack PRs). A 202 or 409 is reconciled through
`GET pulls/{n}/merge-async/{uuid}`; a request still pending, or bound to another
head, is `UNBOUND_QUEUE_ENTRY`. The enqueue counts only when the PR is then
observed in the queue at the granted head (or the request's documented result is
`enqueued` at it); otherwise it is withdrawn and reported MERGE_PENDING, so
auto-merge is never left armed. One watcher then polls the set:

| Outcome | Next |
|---|---|
| `MERGED` | done |
| `EJECTED` | remediate; once green the parent re-grants the new head from the same instruction and re-enqueues |
| `MERGE_PENDING` (head moved, dequeued) | same as ejected |
| `UNBOUND_QUEUE_ENTRY` | the dequeue failed: report it loudly; no further enqueue for the repository until that entry has left the queue |

Whether GitHub itself drops a queued PR on a push, and whether `DELETE
ccr/auto_merge` dequeues, are UNKNOWN; the watcher's head check is what binds
the grant. A base without the rule keeps `--run`.

## Forbidden

- `git apply` / hand-copy from `gh pr diff` to adopt the PR
- Force-push to main
- `--admin` / bypass rules
- Merge during Diagnose (including “after user confirm” from Diagnose)
- Merge without human authorization for the PR's current head (CANONICAL_LAW §6.2.13)
- An agent running the terminal mode of `authorize_merge.py`, writing `merge-authorization.json` or `operator-merge-instructions.json`, inventing an operator instruction, posting `authorize merge`, submitting an approving review, or enabling auto-merge (the only enqueue is `stack_safe_merge.py --queue` / `--run` on a queue-protected base)
- Reporting a merge before `stack_safe_merge.py` prints `MERGED` with GitHub's merge commit
- Merge a red or conflicted PR
- Merge before FIRST_MERGE_GATE
- Squash/rebase a head that is the base of another open PR
- `gh pr update-branch` after squash-merging a parent
- In-place `git push` to an existing PR branch of a fix that touches a file outside its PR diff (publish that as a stacked PR via `make pr` — ADR-0052)
- Publish from the default branch (`make pr` refuses `main`/`master`)
