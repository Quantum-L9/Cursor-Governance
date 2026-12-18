<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: review_replies
tags: [pr, review, replies, threads, resolution, leverage]
owner: igor_beylin
status: active
version: 2.6.0
updated: 2026-12-08
/L9_META -->

# Review Reply Protocol

## Purpose

After sanctioned publish, reply to every review thread with a canonical response that resolves the thread. Do not treat replies as proof the PR is mergeable.

## Non-Negotiable Rules

1. **Every thread gets a reply.** No silent fixes. No ignored comments. This includes every [code-review agent](code-review-agents.md) thread (`github-code-quality[bot]`, Copilot) — volume, Note severity, and `skip_bot_discussions` are not exemptions.
2. **Replies follow canonical format.** No freeform prose — structured responses only.
3. **Resolve every thread after replying.** Re-check repository, pull request, live head, live thread identity, and current disposition before the write, then read the thread result back. In Converge `reply_threads.py --converge` resolves every replied thread and refuses `deferred` (CANONICAL_LAW §6.2.24).
4. **A decision thread is decided, not deferred.** The remediator takes the narrowest decision consistent with repository law, implements it in the cycle, replies with Format E (Decided) and resolves. Format B (Deferred) is outside Converge only. Never invent issues for bot chatter.
5. **Batch summary posted as final PR comment.** One comment summarizing all actions taken.

## Canonical Reply Formats

### Format A: Fixed

Use when the finding was addressed in this cycle's commit.

```markdown
**Fixed** in {commit_sha_short}

{one-line description of what was changed}

`{file}:{line}` — {before → after summary}
```

**Example:**

```markdown
**Fixed** in `a3f8c21`

Wrapped fetch in try-catch to handle network errors gracefully.

`src/services/llm.ts:47` — bare fetch → try/catch with retry on 5xx
```

After posting → **resolve the thread**.

### Format E: Decided (Converge)

Use when the finding needs a product, architecture or policy choice. The remediator makes it (CANONICAL_LAW §6.2.24): the narrowest option consistent with repository law and the PR's intent, implemented in this cycle. The ledger row carries `disposition: decided` and `decision: "<one line>"`.

```markdown
**Decided** in {commit_sha_short} — {the decision, one line}
Why: {the law section, invariant or evidence it follows}
Alternative: {the option not taken, so a reviewer can choose it instead}
```

After posting → **resolve the thread**.

### Format B: Deferred (outside Converge only)

Not a Converge outcome: `reply_threads.py --converge` refuses it. Use only in a non-converging run, when the finding requires a decision this run may not take.

```markdown
**Deferred** → #{issue_number}

Reason: {why this can't be fixed in this cycle}
Scope: {what would need to change}
Proposed resolution: {suggested approach for the issue}
```

**Example:**

```markdown
**Deferred** → #14

Reason: Express vs Fastify is an architectural decision requiring owner input.
Scope: Migrate src/index.ts to Fastify OR delete src/api/ (Fastify dead code).
Proposed resolution: Consolidate on Fastify in Phase 3 — it's more feature-complete in this codebase.
```

After posting → **create the issue first**, then reply with link, then **resolve the thread**.

### Format C: Acknowledged (Discussion)

Use when the comment is a question, suggestion for future consideration, or non-actionable feedback.

```markdown
**Acknowledged** — not actioned this cycle

{brief response to the question or consideration}

Tracking: {where this is captured, if anywhere}
```

**Example:**

```markdown
**Acknowledged** — not actioned this cycle

Good point about batching the DataForSEO requests. Current implementation handles up to 50 keywords which is within their rate limit, but worth revisiting if we scale past 200.

Tracking: Added to performance backlog in #15
```

After posting → **resolve the thread** (it's been acknowledged and tracked).

### Format D: Disagreed

Use when the review comment is incorrect, a false positive, or conflicts with project requirements.

```markdown
**Disagree** — {reason category}

{explanation of why the suggestion is not applicable}

Evidence: {link to docs, type definition, or code that proves the point}
```

Reason categories:
- `false positive` — bot misread the code
- `intentional design` — the current approach is deliberate
- `conflicts with {X}` — another requirement takes precedence
- `already handled` — the concern is addressed elsewhere

**Example:**

```markdown
**Disagree** — false positive

`ctx` appears unused at declaration but is captured in the closure on line 47 and used in the async callback. The bot's scope analysis doesn't trace into closures.

Evidence: `src/pipeline/PipelineRunner.ts:47` — `ctx` referenced in `stage.run(ctx)`
```

After posting → **resolve the thread**.

## How to Post Replies

**Required remediator path** is `scripts/reply_threads.py` (not a per-thread
`gh` loop). Inspect the cited file first. Then:

```bash
# TEMPLATE — substitute after inspect. python3 -u so progress is visible.
python3 -u skills/l9-pr-remediation/scripts/reply_threads.py \
  --repo {owner}/{repo} --input {threads.json}
```

The helper:

- refuses any thread without `inspected: true` (Law 9)
- refuses to post when any reply body or batch summary cites a commit origin
  does not carry (#1473). Before any GitHub write it runs
  `ops/scripts/validate_cited_commits.py` over every text it would post,
  judged in the checkout named by `--repo-path` (default: the current
  directory) against what origin advertises now (`git ls-remote origin`). A
  commit counts as published only when it is, or is an ancestor of, a tip
  origin serves; a local branch, `HEAD`, or a hand-made remote-tracking or
  `refs/l9/evidence/*` ref vouches for nothing. A `--evidence-ref <ref>` must
  itself be served by origin. A check that cannot run (not a git repository,
  origin unreachable, an evidence ref origin does not serve) refuses too:
  nothing is posted.
  Push the commit, `git fetch origin`, then rerun. A single hand-written reply
  is checked the same way:
  `python3 ops/scripts/validate_cited_commits.py --live-origin --body-file reply.md`
  (or `--stdin`)
- **selects its transport itself** — `protocol.rest_only()` — and prints it
  as the first line (`transport: GraphQL (batched)` or
  `transport: REST (ccr routes)`); never set the transport by hand
- times out each `gh` spawn at 30s
- flushes every progress line
- posts the per-PR batch summary as a native REST issue comment
  (`POST /repos/{o}/{r}/issues/{n}/comments`) on **every** surface, unless
  `--no-summary`

### Two transports, one helper

| Surface | Signal | Reply | Resolve | Ledger key |
|---|---|---|---|---|
| Local CLI / Desktop (GraphQL reachable) | none of the REST-only signals set | batched GraphQL `addPullRequestReviewThreadReply`, chunks of 6 | batched GraphQL `resolveReviewThread`, chunks of 6 | `thread_id` (`PRRT_…` node id) |
| Claude Code Web / Mobile (REST-only gateway) | `L9_GITHUB_GRAPHQL_MODE=rest-only`, `CLAUDE_CODE_REMOTE=true`, or `GH_GRAPHQL_UNSUPPORTED=1` | `POST /repos/{o}/{r}/pulls/{n}/comments/{cid}/replies`, one call per thread | `POST /repos/{o}/{r}/pulls/{n}/ccr/comments/{cid}/resolve`, one call per thread; the helper fails unless the response says `resolved: true` | `comment_id` (REST comment id) |

On both surfaces the **reply phase completes before the resolve phase**, so a
resolve failure never leaves a thread silently closed with no reply on it.

The REST-only gateway answers `gh api graphql` with 403 and names its `ccr/*`
replacements (`rules/62-github-openclaw-authority.mdc`,
`docs/DEGRADED_MODE_CONTRACT.md` 2026-09-19 row). Those routes key on
`comment_id`, and `ccr/review_threads` emits **no** GraphQL node id — so a
`thread_id` is unobtainable there, and any tool that demands one
(`mcp__github__resolve_review_thread` included) cannot be made to work on that
surface. The helper therefore demands the key its surface can use: a ledger
carrying only `thread_id` is refused on a REST surface and vice versa. Ledgers
come from `scripts/ingest_signals.py`, which sources `comment_id` from
`ccr/review_threads` on REST surfaces and from `databaseId` on GraphQL ones;
regenerate the ledger there rather than hand-editing keys.

Per-thread REST calls (2N cold `gh` starts) are the cost of a surface with no
batch form, not a regression: the helper bounds each spawn at 30s and flushes
progress after every call, so it does not look hung the way the 2026-08-30
hand-rolled loop did (18 threads / 107s / no output until exit). What remains
forbidden is a **hand-rolled per-thread `gh` loop outside the helper** on any
surface, and any `gh pr …` / `gh api graphql` call on a REST-only surface.

Single-thread writes go through `ops/scripts/pr_threads.py`. That command is
the standing Claude Code allow: `python3 ops/scripts/pr_threads.py` inside the
governance clone, `python3 ~/.cursor-governance/ops/scripts/pr_threads.py`
from any other checkout (a consumer repository, including a native publish
route). It posts only to this checkout's open PR: the one named by
`.l9/pr/pr-summary.json` when that receipt exists, otherwise the open PR whose
head repository is origin, whose head branch is the checked-out branch, and
whose head commit is HEAD or an ancestor of it (read live; any unreadable fact
refuses). It appends the attribution footer itself. `reply` applies the same
cited-commit check as the batch helper: a body that names a commit origin does
not carry is refused, lines marked `container-local` are exempt, and a body
that cites a commit-id-shaped token where the check cannot run (no git
repository, no origin ref) is refused too (#1473). Discover comment ids with
GET; do not hand-roll `gh api --method POST`.
The examples below use the home-relative form, which works from every
checkout; inside the governance clone the relative form is the same command.

### Reply to inline (diff) comments

```bash
python3 ~/.cursor-governance/ops/scripts/pr_threads.py reply --pr {pr_number} --comment-id {comment_id} <<'EOF'
{canonical_reply}
EOF
```

### Status comment (review-level)

`gh pr comment` is GraphQL-backed and 403s on a REST-only gateway while looking
allowed. A PR comment is an issue comment. The helper posts that route:

```bash
python3 ~/.cursor-governance/ops/scripts/pr_threads.py comment --pr {pr_number} <<'EOF'
{reply}
EOF
```

### Resolve a thread

`ccr/review_threads` emits no GraphQL node id. Resolve by comment id. The
helper fails unless the response says `resolved: true`.

```bash
gh api --method GET /repos/{owner}/{repo}/pulls/{pr_number}/ccr/review_threads
# → [{resolved, outdated, path, line, comment_ids: [...]}, …]; bodies come from
gh api --method GET /repos/{owner}/{repo}/pulls/{pr_number}/comments

python3 ~/.cursor-governance/ops/scripts/pr_threads.py resolve --pr {pr_number} --comment-id {comment_id}
```

### Resolve a thread — local CLI / Desktop (GraphQL reachable)

```bash
timeout 30s gh api graphql -f query='
  mutation($threadId: ID!) {
    resolveReviewThread(input: {threadId: $threadId}) {
      thread { isResolved }
    }
  }
' -f threadId="{thread_node_id}"
```

To get the thread node ID:

```bash
gh api graphql -f query='
  query($owner: String!, $repo: String!, $pr: Int!) {
    repository(owner: $owner, name: $repo) {
      pullRequest(number: $pr) {
        reviewThreads(first: 100) {
          pageInfo { hasNextPage endCursor }
          nodes {
            id
            isResolved
            comments(first: 1) {
              nodes { body author { login } databaseId }
            }
          }
        }
      }
    }
  }
' -f owner={owner} -f repo={repo} -F pr={pr_number}
```

Match threads to findings by comment body content, then resolve using the `id` field.
Repeat with `after: $cursor` until `pageInfo.hasNextPage` is false. A first-page-only
query is a protocol failure when more than 100 threads exist.

### Create a deferred issue (HUMAN Deferred only)

```bash
gh issue create --repo {owner}/{repo} \
  --title "Deferred from PR #{pr_number}: {short description}" \
  --body "{full context from review comment + proposed resolution}" \
  --label "deferred,from-review"
```

## Batch Summary Comment

After all individual thread replies, post ONE summary comment on the PR:

```markdown
## PR Remediation — Cycle {N} Summary

**Commit:** `{sha_short}` | **Findings processed:** {total} | **CI gates:** {count} passed locally

### Fixed ({count})
| Finding | File | Change |
|---------|------|--------|
| {id} | `{file}:{line}` | {one-line} |
| {id} | `{file}:{line}` | {one-line} |

### Deferred ({count})
| Finding | Reason | Issue |
|---------|--------|-------|
| {id} | {reason} | #{issue_number} |

### Acknowledged ({count})
| Finding | Response |
|---------|----------|
| {id} | {one-line} |

### Disagreed ({count})
| Finding | Reason |
|---------|--------|
| {id} | {reason category}: {one-line} |

---
*Local verify: {N} gates, all exit 0 | Threads resolved: {count}/{total}*
```

## Downstream Leverage Created

Each reply creates specific downstream value:

| Reply Type | Leverage |
|-----------|----------|
| **Fixed** | Searchable commit-to-comment link; future grep finds the decision |
| **Deferred** | Backlog item with full context; prioritizable; traceable |
| **Acknowledged** | Bot training signal (Code Quality / Copilot / CodeRabbit); knowledge captured |
| **Disagreed** | Bot training signal (reduces future false positives); documents intentional design |
| **Batch summary** | Release note fragment; audit trail; merge confidence signal |

## Ordering

1. Reply to all **Fixed** threads first (quick, no decisions needed).
2. Reply to **Decided** threads (the decision is already implemented in the cycle commit).
3. Reply to **Acknowledged** threads.
4. Reply to **Disagreed** threads (most thought required).
5. Post the batch summary comment last.
6. Resolve all threads.

## Validation

Before proceeding to convergence check:
- [ ] Every unresolved thread has a reply posted
- [ ] Every `github-code-quality[bot]` / Copilot thread has a canonical reply
- [ ] Every thread is resolved through the helper's transport — GraphQL `resolveReviewThread` locally, `ccr/comments/{cid}/resolve` on a REST-only surface — including every decision thread, replied Decided
- [ ] Zero unresolved threads on the PR at its final head
- [ ] Review-thread discovery complete (GraphQL: `hasNextPage` false; REST: every `ccr/review_threads` entry had retrievable comments)
- [ ] Batch summary comment posted on the PR
- [ ] Reply count matches finding count
