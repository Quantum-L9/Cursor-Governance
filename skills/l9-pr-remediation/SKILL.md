---
name: l9-pr-remediation
description: diagnose or converge github prs — bind same-head /l9-pr-audit findings first, publish remediations as stacked PRs via make pr, launch capped concurrent remediations when claims do not overlap, poll, then merge each ready PR stack-safe under human authorization bound to its exact head (a typed /l9-pr-remediation is that authorization for the repo's open PRs), else MERGE_PENDING. use when /l9-pr-remediation, fix, babysit, or merge failing prs.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, pr, ci, code-review, github-code-quality, copilot, diagnose, sonarcloud, codeql, debt, remediation, concurrent, subagents, github, makefile]
  owner: igor_beylin
  status: active
  version: 5.15.0
  updated: 2026-12-12
  tier: exemplary
---

# PR Remediation

> **Merge-authority switch (CANONICAL_LAW §6.2.16) — read first.** While
> `ops/config/merge-authority.json` says `"enforcement": "disabled"` (the
> shipped default), merge authorization is **not checked** on any surface —
> Cursor and Claude Code alike. When the operator invokes this skill or asks for
> merges in chat, merge each ready PR (`pr_board.py` says `merge`, oldest-first,
> parents before children) with
> `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {live} --run`.
> That one command is the merge everywhere: on a base whose rules carry a
> merge queue (only Cursor-Governance `main` today) it enqueues the PR; on every
> other base it merges directly, unchanged ([merge queue](references/merge-advise.md#merge-queue-base-rules-carry-merge_queue)).
> Skip `authorize_merge.py`, grants, receipts and MERGE_PENDING; any agent
> (parent or merge worker) may run the merge. `--admin`, force-push and hard
> reset stay denied, and GitHub's required checks and thread resolution still
> apply. Every rule below about human authorization, grants, transcription and
> MERGE_PENDING (including law 19) applies only when the switch says `strict`.

## Purpose

One pack, two intents: **Diagnose** (read-only readiness) or **Converge** (failing → green → merged under human authorization — the operator's direct `/l9-pr-remediation` invocation, their recorded chat instruction, or a GitHub record — else MERGE_PENDING). Straight line, no campaign, no Program Execution, no packaging theater.

Converge is **PLAN → AUDIT-BIND → WAVES (remediate, then MERGE_NOW)**. Same-head `/l9-pr-audit` `mutation_eligible` units land first, concurrently when claims do not conflict. Independent non-overlapping remediations launch together even when no audit packet exists. Merge trains start after `hold_merge` clears **and** a human authorization covers the PR at its current head (a direct operator invocation covers every PR in its snapshot); otherwise the PR is reported MERGE_PENDING. [references/run-contract.md](references/run-contract.md).

| Intent | Mutates | Triggers | Behavior |
|--------|---------|----------|----------|
| **Diagnose** | no | review / readiness / blockers / `/pr` / “ready to merge?” | Bind same-head audit when present; fetch PR+reviews+CI; overlap advisory; slim verdict; **never** commit/push/merge |
| **Converge** | yes | `/l9-pr-remediation` / fix / remediate / babysit / merge failing PRs | Fleet plan → audit-eligible then independent remediations in parallel → oldest-safe merge trains under human authorization (direct operator invocation, recorded chat instruction, or GitHub record), else MERGE_PENDING |

**The operator typing `/l9-pr-remediation` is merge authority for its repository's open PRs (CANONICAL_LAW §6.2.15).** The host's `UserPromptExpansion` hook records it — the event fires only for a command the user typed — as the open-PR snapshot of the target repo (argument, else workspace remote), each member merging once `pr_board.py` says `merge` at its live head. Do not ask the operator for PR numbers or for any further approval; if the repo is ambiguous, ask only which repository. Arguments asking for Diagnose, review-only, dry-run or no merge record nothing. An agent's own Skill call is not merge authority for any PR, nor is Converge reached any other way. A stacked successor PR this remediation opens on a member's branch is covered once `authorize_merge.py` proves its lineage on GitHub; an unrelated later PR is not. **Only the invoking (parent) agent transcribes** (`authorize_merge.py --operator-instruction`, one PR and live head at a time); merge workers never transcribe (`merge_gate.py` denies a subagent) and run only `stack_safe_merge.py --run` against that grant. Otherwise Converge stops at **MERGE_PENDING** until a human authorization covers that PR at its current head. Other records count too: on GitHub, an APPROVED review on that head or the exact line `authorize merge <owner>/<name>#<n>@<sha>` from a human with write access; or the operator's merge instruction in their own words in chat ("merge these PRs", "fix and merge #96 through #99 when green", "merge all open PR’s in https://github.com/<owner>/<name>"), recorded by the host prompt hook at submission and transcribed by the agent with `authorize_merge.py --operator-instruction` once the PR is ready. In chat, "fix", "remediate" or "babysit" without merge intent records no instruction; "finish and land the open PRs", "get these PRs merged", "get them into main" and "run PR remediation on <repo>" do. The operator may be the PR author and the PR may touch L9-ORG-007 paths (CANONICAL_LAW §6.2.14). Never ask the operator to repeat a recorded instruction, to use special wording, or to post a GitHub comment; the hook's `additionalContext` says what was recorded or why nothing was. No terminal transcription. Campaigns and `make pr` only publish. They do not merge. Load [references/merge-advise.md](references/merge-advise.md).

### Intent precedence (hard)

1. If `/l9-pr-remediation` or mutate language is present (`fix`, `remediate`, `babysit`, `push`, `merge` failing PRs, autonomy packet) → **Converge**.
2. Else if review/readiness/blockers/`/pr` → **Diagnose** only.
3. Ambiguous mixed ask without mutate verbs → **Diagnose**; ask one question before Converge.

## Target

All **open** PRs in the target `{owner}/{repo}` when the invocation names the repository or asks to converge the open set. A single `{owner}/{repo}#{pr}` argument stays on that pull request unless the user widens the scope. The fleet is inventoried once before the first merge. If no PR exists and Converge points at baseline debt/alerts: open a PR, then continue.

## Deterministic owners (this host)

Prose never recomputes what these helpers compute. Each one is read-only advice or a bounded executor; none of them is a scheduler, a lease store, or a campaign.

| Concern | Owner | Never |
|---|---|---|
| Fleet inventory, stack edges, path overlap, merge order, safe waves, assignments, result acceptance | `ops/autonomy/pr_fleet.py` (`plan` / `assign` / `accept` / `model`) | edit, push, merge |
| Board verdict per PR (`merge` / `fix` / `wait` / `leftover`) | `ops/autonomy/pr_board.py` | merge |
| Merge execution and stack safety | `ops/autonomy/stack_safe_merge.py --head-sha {sha} --run` behind `ops/autonomy/merge_gate.py` (rechecks the live head; exit 3 = MERGE_PENDING; exit 4 = merge call returned but GitHub does not show it merged) | `--admin`, hand-typed `--squash`, merging without human authorization |
| Human GitHub authorization (repo + PR + exact head) | APPROVED review on that head, or the exact line `authorize merge owner/name#n@sha` | posting the line, `--approve`, `--all-open` (denied by `merge_gate.py`) |
| Operator-prompt authorization (repo + PR, head bound at transcription) | host prompt hook (`UserPromptSubmit` for chat, `UserPromptExpansion` for a typed `/l9-pr-remediation`) → `ops/autonomy/operator_merge_instruction.py` receipt; the invoking (parent) agent — never a subagent — transcribes with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo {owner}/{repo} --pr {n} --head-sha {live}` | running the terminal mode, writing `merge-authorization.json` or `operator-merge-instructions.json`, inventing an instruction, asking the operator to repeat a recorded one |
| Concurrency caps | `pr_fleet.py` `skill_caps` passes through the execution profile | inventing a remediator clamp |
| Subagent roles, result schema, acceptance | `environment/agents/cursor-subagents/` + `environment/agents/results/` (called by `pr_fleet.py accept`) | narrative completion |
| Thread replies | `scripts/reply_threads.py` | per-thread `gh` loops |
| Unified PR ingest (CI + reviews + CRA + scanner snapshots) | `scripts/ingest_signals.py` | reconstructing `gh api` loops |
| Path edit-axis + reviewer class + plan/gate schema | `scripts/protocol.py` | judging HUMAN / FALSE_POSITIVE / disposition from a path |
| Plan gate (every ingested id has a disposition) | `scripts/validate_plan.py` | editing mid-census |
| Gate A–F latch | `scripts/gate_receipt.py` | checklist-only progress |
| Above-paygrade issue body / create | `scripts/issue_handoff.py` | asking the human to unblock |
| Same-head audit bind / merge hold | `scripts/require_audit.py` + `pr_fleet.py apply-bind` | merge while `hold_merge` |
| Is this PR still open at my head (one REST read) | `scripts/pr_live.py check` | test or publish onto a merged, closed, or moved PR |
| Carry a parent fix up its stack | `scripts/stack_propagate.py` | hand-merge layers, or test them in series |
| Subagent hydrate before write | host `subagentStart` → `ops/hooks/graphiti-prefetch.sh` | spawn a mutating Task without prefetch |
| Subagent governed close | host `subagentStop` → `ops/hooks/graphiti-session-end.sh` | skip close / invent a second write path |

### Mutation concurrency

Profile caps pass through `pr_fleet.py skill_caps`. This skill has **no** local raise-bypass.

| Cap | Value | Bypass for this skill |
|---|---|---|
| `max_mutation_lanes` | **128** | None. Raise `ops/autonomy/claude-execution-profiles.json`. `L9_AUTONOMY_MAX_MUTATION_LANES` below 128 is a defect, not a bypass. |
| `max_parallel` / `native_subagent_limit` | **480** | None. Same profile JSON. A denied Task admission is a host gate defect (`rules/07-max-velocity-research.mdc`), not a reason to serialize independent remediations. |

Safety is `claim_scopes_conflict` plus `waves()`. Serializing independent non-overlapping PRs is a protocol violation. Do not restore a remediator-local lane clamp.

## Makefile capability graph (this host)

Remediation publication is governed by the **File-Scope Invariant** (ADR-0052):

1. **In-scope surgical fixes (files already modified or created by the PR):** When replying to review threads, fixing tests, or making surgical repairs in files already part of the PR diff, push the commit directly to the PR being remediated via `git push` after `make precommit-repo`.
2. **Scope-expanding fixes (new files touched):** If remediation requires touching or adding any file *outside* the original PR's file scope, direct `git push` to that PR is **strictly forbidden** (to prevent uncoordinated conflicts with newer open PRs). It must be published as a **new stacked PR** via `PR_STACK=auto PR_REMEDIATE=0 make pr`.

**Remediator PUBLIC** (only these as shipping verbs):

| Verb | Meaning | This skill |
|------|---------|------------|
| `make precommit-repo` | Changed-file hooks plus locked `ruff check` / `ruff format --check`. | **Local verify.** Blocks commit. |
| `git push` | Update the already-open PR branch for in-scope surgical fixes only. | **In-scope publish.** Files already in PR. |
| `PR_STACK=auto PR_REMEDIATE=0 make pr` | Opens/updates a new stacked PR when touching files outside the PR. | **Scope-expansion publish.** New files touched. |
| `make improve` | Kernel revision. | Optional, when kernels apply. |

Failure loop: diagnose → fix in-scope files → `make precommit-repo` → commit → `git push` **once**. If new files outside the PR are needed: branch child → fix → `PR_STACK=auto PR_REMEDIATE=0 make pr`.

## Diagnose

`/pr` and Diagnose-only invokes bind a same-head `/l9-pr-audit` packet when one exists (`scripts/require_audit.py`). Absent or stale is not STOP. Then run `scripts/ingest_signals.py` for that PR (`--audit` when a handoff path is bound; do not reconstruct `gh api` review loops) and load [references/diagnose-workflow.md](references/diagnose-workflow.md). Optional focused lenses: [references/review-angles.md](references/review-angles.md). List unanswered **code-review agent** comments (`github-code-quality[bot]`, Copilot) as review blockers — [references/code-review-agents.md](references/code-review-agents.md). Report file-overlap across open PRs as advisory (`pr_fleet.py plan --json` is the fastest way to get it). Do not merge. Consume bound audit units; do not re-invent intent the handoff already bound.

**Forbidden in Diagnose:** commit, push, force-push, edit worktree for fixes, alignment %, gap matrix, deep-eval, index theater, babysit loops, `gh pr merge`.

## Converge — Inputs → Actions

| Signal | Source | Action |
|--------|--------|--------|
| Audit handoff | `scripts/require_audit.py` + `ingest_signals.py --audit` | Same-head `mutation_eligible` work units are the first remediations. `hold_merge: true` blocks `--kind merge` until those units are published. Where an audit is required, absent or stale same-head evidence holds merge. An explicit `no_audit_required` declaration does not hold. Absence is never that declaration. Independent eligible PRs launch together. |
| Fleet | `pr_fleet.py plan --board` | One receipt: inventory, topology, merge order, waves, board per head |
| CI + reviews + CRA | `scripts/ingest_signals.py` | One findings snapshot; then classify. Do not re-type `gh api` loops. |
| CI failures | ingest `source: ci` (+ `gh run view --log-failed` for root cause) | Fix codebase root cause |
| Review + inline | ingest `source: human\|bot\|github-code-quality\|copilot` (`surface` inline/general) | Validate against current code; fix or reply |
| Code-review agents | ingest `reviewer_class: code_review_agent` | Inspect **every** comment; fix if validated; reply to all — [references/code-review-agents.md](references/code-review-agents.md) |
| Workflows | `.github/workflows/*.yml` | Read-only gate discovery |
| SonarCloud | `scripts/sonar_fetch.py` via `capability_bind` (`SONAR_TOKEN`) | **Always when `sonar-project.properties` exists.** Resolve every confirmed issue on the PR head in the same commit. Never a merge blocker. [references/sonarcloud-remediation.md](references/sonarcloud-remediation.md) |
| CodeQL | `scripts/codeql_fetch.py` | Lazy: only if check failing or alerts open |
| Semgrep | `scripts/semgrep_fetch.py` via `capability_bind` (`SEMGREP_APP_TOKEN`) | Lazy: only if check failing or findings present. Read-only App GET (full page set). Never paste a token. Never an authenticated scan. Never a merge blocker unless `pr_board.py` lists the check. [references/semgrep-remediation.md](references/semgrep-remediation.md) |
| Lint/type/test/build debt | `scripts/debt_audit.py` + repo toolchain | Lazy: only if toolchain/baseline red |

## Converge — Outputs (per PR that changes code)

- One fleet receipt for the run (`.l9/pr/fleet.json`; reused until a head moves)
- One structured remediation plan (inline ledger) per PR being edited
- One commit, one remediator publish (success path)
- One accepted result document per delegated assignment (`pr_fleet.py accept`)
- Canonical replies on every thread; all threads resolved
- Short convergence status with timing counters

No tarballs, run-report schemas, issue-file bundles, or exemplary packaging.

## Authority Order

1. Latest user instruction and explicit PR/scope
2. Current repository source and tests
3. Required-check logs and branch-protection evidence (`pr_board.py`)
4. Human review, then **code-review agents** (`github-code-quality[bot]`, Copilot), then other blocking bots, then newer/higher-confidence comments
5. Scanner API evidence confirmed against current source (SonarCloud is work, never a wall)
6. Host Makefile public verbs and the deterministic owners above, then this skill + references
7. Unknown — do not invent; note and continue independent work

## Kernel bind (compressed)

Applies `kernels/Diagnose First Kernel.md`, `kernels/Validate & Repair.md`, and `kernels/Recursive Alignment.md` to this pack. Do not load those files mid-run unless a conflict appears.

| Kernel | Binding |
|--------|---------|
| Diagnose First | Inspect the current PR (head SHA, checks, threads, cited files) before any edit. Verify root cause from trusted evidence. Label missing values `Unknown`. Brace tokens (`{owner}/{repo}`) are templates, not executable. Do not combine opaque diagnose+mutate. |
| Validate & Repair | Smallest source-aligned fix. No stubs, suppressions, or fabricated checks. Report only validation that ran: `Passed` / `Failed` / `Skipped` / `Unknown` / `NotApplicable`. Local `make precommit-repo` is not remote CI. |
| Recursive Alignment | One command surface (Makefile PUBLIC verbs). One venv authority (`UV_PYTHON` native). One merge authority (human authorization — direct invocation, recorded chat instruction or GitHub record — bound to repo, PR and head, enforced by `merge_gate` + `stack_safe_merge`; oldest-first stack-safe). One fleet owner (`pr_fleet.py`). Autonomy doctrine is `environment/contracts/autonomy`; subagent roles and results are `environment/agents/cursor-subagents`. Generated registries are companions, not a second protocol. |

## Laws (Converge)

1. **Diagnose First, then one fleet plan.** One census per unchanged cohort: `pr_fleet.py plan --board` once, then `scripts/require_audit.py --fleet .l9/pr/fleet.json`, then `pr_fleet.py apply-bind --audit-bind .l9/pr/audit-bind.json` on that same receipt. Apply-bind reuses the census boards and does not repeat `plan --board` for unchanged facts. Command surface, venv fingerprint, subscribe each PR. First Converge status line names `merge_order`, `merge_now`, `hold_merge`, and wave sizes. Emit `RUN_CONTRACT` from the receipt and reuse it. Re-plan only when the fingerprint changes (a head moved, a base retargeted, a PR opened or merged) — never by hand. Per PR: ingest + diagnose (observed / expected / root cause / Unknown) **before** any edit of that PR. [references/run-contract.md](references/run-contract.md).
2. **Launch the whole safe wave, then keep working.** If `hold_merge` is true, skip `--kind merge` and launch every `first_wave.remediate` PR in **one** message (audit-eligible plus independent non-overlapping remediations, claim-isolated, up to `max_mutation_lanes`). After those units are published, re-run `require_audit.py`; `hold_merge: false` then starts `merge_now`. That hold is audit-packet work only — not REMEDIATE_ALL and not a serial queue. When there is no same-head eligible audit unit, every PR in `waves.first_wave.merge` gets `--kind merge` and every PR in `waves.first_wave.remediate` gets `--kind remediate`, launched in **one** message (execution-profile caps). PRs blocked by a claim conflict get recon now and remediation in the next wave; `board=wait` and merge-blocked greens get a watcher. The remediator owns the terminal result of every PR in `first_wave.poll` until `open_prs=0`, with one observation owner per wait condition. [references/fleet-waves.md](references/fleet-waves.md).
3. **One-and-done per PR, then a safety valve.** Success path is **one** plan, **one** commit, **one** CI run per PR. Max three cycles; never start cycle 4. Extra cycles are only for signals that did not exist at plan time.
4. **Codebase only.** Repair source, tests, fixtures, package deps. Never edit `.github/workflows/**`, actions, runners, permissions, secrets, OIDC, branch protection, check wiring, or CI-only infra. Never add `continue-on-error` or skip conditions to “heal” CI. Pipeline blockers: record one line in the status and keep remediating everything else. Assignments carry these as `forbidden_paths`; a result that touched one is rejected.
5. **Ownership before edit — and ownership is not the board.** Load [references/ownership-boundary.md](references/ownership-boundary.md). Ownership answers **one** question: may I patch this file? Edit only `CODEBASE`. `ENVIRONMENT` is not a code defect — run the venv preflight once and continue. Ownership never decides what happens to the PR; `edit=CI_PIPELINE` is not `board=leftover`.
6. **Plan the PR, then patch that PR.** No edits on a PR until its ingested findings have dispositions. A locked `Remediation-Cycle` / plan whose files still match is executed, not rewritten.
7. **One commit, one remediator publish (scope-invariant).** Zero if nothing codebase-safe remains. Never commit-per-finding, never publish to probe CI, never `--no-verify`. When all touched files are already part of the PR diff (in-scope surgical fixes, review thread replies), remediator publish is `git push` of the open PR branch after `make precommit-repo`. When remediation requires touching a new file outside the PR diff, in-place push is forbidden (ADR-0052) and the change must be published as a new stacked PR via `PR_STACK=auto PR_REMEDIATE=0 make pr`.
8. **Local verify blocks commit.** Local verify is `make precommit-repo` (hooks plus ruff). Remote CI is independent confirmation — never claim remote `Passed` from local `Passed`. Never `git merge origin/main` to "fix" a failing required check.
9. **Results are documents, not sentences.** Every delegated assignment returns one `l9.cursor-subagent.result.v1` document; `pr_fleet.py accept` judges it against the assignment (identity, base SHA, role, writable scope, read-only roles report no changes) and preserves `partial` / `blocked` / `failed`. "Done" in chat is not completion. A rejected result is re-assigned or taken over by the main agent — never trusted.
10. **Own until merged — one status read, then continue independent work.** Subscribe to every in-scope open PR at preflight. After a publish record the head SHA, launch (or keep) a watcher, and take **one status read** of that PR. Continue independent work. Do not occupy the turn with a foreground 15-second poll. The remediator still owns the terminal result until `board=merge` or a red required check. Poll workers and watchers never merge. Assigned `--kind merge` lanes run `stack_safe_merge.py --head-sha {head} --run`; without human authorization for that head it returns MERGE_PENDING (exit 3) and the lane reports it — it never retries, never self-authorizes, never transcribes. When a recorded operator instruction or direct invocation covers the PR, **the parent remediator** transcribes it first (`authorize_merge.py --operator-instruction`, live head, operator repository authority recheck) and then launches the lane; that grant is what the lane's run is judged by. A head that moves after the grant → the parent re-checks readiness and re-grants the new head from the same instruction; a grant that expires (four hours) → the parent re-grants it; neither asks the operator again. Never finish with “re-invoke `/l9-pr-remediation` when CI turns green.” Mission is `open_prs=0` or every remaining PR reported MERGE_PENDING / `board=leftover`.
11. **Validate suggestions against current code.** Comment snippets are not ground truth.
12. **No gate weakening / suppressions.** No `NOSONAR`, blanket noqa/type-ignore/eslint-disable, CodeQL dismissals/exclusions, skipped tests, or lowered thresholds. Narrow documented suppression only for a *proven* false positive where a code fix is less safe.
13. **SonarCloud: resolve fully, block never.** Always when `sonar-project.properties` exists, `ingest_signals.py` includes Sonar (no `--sonar` flag required), fetch the PR's issue set with the environment `SONAR_TOKEN` on every Converge, confirm each issue against the head, fix every confirmed one in the same commit, and re-query after the head is analysed. A red Sonar check is not in the required set unless `pr_board.py` says so; it never holds the train. Unfixable residue is a Deferred reply plus the issue handoff, not a stopped merge.
14. **Every conversation resolved.** Reply Fixed / Deferred / Acknowledged / Disagreed, then `resolveReviewThread` on **every** GraphQL `reviewThreads` node with `isResolved: false` — any author. Paginate threads (`pageInfo.hasNextPage`). GitHub "a conversation must be resolved" **is** a merge blocker. HUMAN: name the decision, leave the human thread unresolved, and pass it to `pr_board.py --human-decision`. Do not resolve a human decision solely to clear a merge gate. Bots re-file on new lines after a push — those are **new** threads. Re-query after every publish and immediately before each merge.
15. **FIRST_MERGE_GATE + MERGE_NOW, not REMEDIATE_ALL.** Never force-push, rewrite history, expose tokens, or `--admin` merge. When `require_audit.py` `hold_merge` is true, do not merge. After that hold clears, merge as soon as `pr_fleet.py` lists the PR in `merge_now` (oldest green prefix that will not conflict a still-open ancestor or older non-generated overlap). Order is `merge_order` from the receipt (oldest `createdAt`, parents before children). Merge **only** via `ops/autonomy/stack_safe_merge.py --head-sha {head} --run`, and only under human authorization for that head (GitHub record, or a grant transcribed from the operator's recorded prompt instruction); otherwise report MERGE_PENDING (law 19). After a parent squash, never `gh pr update-branch` — rebase `--onto` the new base. When the only blocker is required checks **in progress**, poll until `board=merge` then merge.
16. **No invented evidence.** Do not invent check conclusions, SHAs, thread ids, or `Passed`. `{braces}` in this pack are templates until substituted from `gh` / helper / `file` output observed in this run.
17. **The board is computed, not judged.** `board=merge|fix|wait|leftover` comes from `ops/autonomy/pr_board.py` (required-check identity from branch protection ∪ rulesets ∪ required workflows; conflicted **paths**). Never author it from `mergeStateStatus` alone, from a check conclusion without the required set, or from an issue body. A red check outside the required set does not block merge (`UNSTABLE` is a merge). `leftover` is an evidenced **input**: `--human-decision` or `--unfixable-check`. Unknown telemetry degrades to `wait`, never to `merge`.
18. **Above-paygrade is an issue, not a question.** After best-effort, `HUMAN` / unfixable required `CI_PIPELINE` / unfixable `ENVIRONMENT` → `scripts/issue_handoff.py --create`, launch `l9-issue-remediation`, continue independent PRs. Do not ask the human to unblock. [references/issue-handoff.md](references/issue-handoff.md).
19. **MERGE_PENDING is the autonomous end state of a green PR without human authorization (CANONICAL_LAW §6.2.13–§6.2.15).** An agent's own Skill call, Converge reached without a typed invocation, green CI, `board=merge`, an L4 release, `make pr`, and any agent-written instruction or receipt are **not** merge permission. Three human records are: the operator typing `/l9-pr-remediation` (recorded at `UserPromptExpansion` as the repo's open-PR snapshot, each member when ready), the operator's own explicit merge instruction in chat recorded by the host prompt hook, or a GitHub record (APPROVED review on the head, or the exact `authorize merge` line from a human with write access). With a recorded instruction or invocation, the parent remediator runs `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo {owner}/{repo} --pr {n} --head-sha {live}` once the PR is green, mergeable and thread-clean; it refuses a moved head, a closed PR, a PR the instruction does not cover, or an operator without admin, maintain or write authority over the repository, and a refusal is MERGE_PENDING, not a reason to try another transport. Never run the terminal mode of `authorize_merge.py`, never write `merge-authorization.json` or `operator-merge-instructions.json`, never invent or paraphrase an instruction, never post `authorize merge`, never submit an approving review, never enable auto-merge — `merge_gate.py` denies them. For each merge-ready PR without any record, emit one MERGE_PENDING record — `{repo}#{pr}`, exact head SHA, required-check status, review/thread status, position in `merge_order`, and the missing line `stack_safe_merge.py --json` reports — then keep remediating independent PRs. Authorization is per PR and head; a head that moves after it returns the PR to MERGE_PENDING, and an instruction that still covers the PR re-grants the verified final head without asking the operator again.
20. **Live before long.** Run `scripts/pr_live.py check --repo {owner}/{repo} --pr {n} --head {sha}` before every publish and before any test run of 2 minutes or more. Exit 3 = stop that PR (it merged or closed; the line says who and when). Exit 4 = re-plan (the head moved). Exit 5 = the state was not read; do not treat the PR as open.
21. **Propagate a parent fix with `scripts/stack_propagate.py`; never hand-merge layers; test layers concurrently.** `stack_propagate.py --repo {owner}/{repo} --from {n} --proves {proves.json}` merges the fix into each PR stacked on `{n}`, bottom to top, checks each layer is live and in file scope, regenerates when the merge asks for it, and runs every layer's tests at once. It never pushes, rebases, or resolves a conflict: on exit 0 run each printed `git push` yourself, in the printed order; on any other exit read `.l9/pr/stack-propagate.json` and act on its `stop`.

## Hot Path (Converge)

0. **Plan the fleet (read-only).** A typed `/l9-pr-remediation` is the operator's fleet merge authorization (§6.2.15) — read the hook's `additionalContext` for what it recorded; no grant is written in this step, and none ever by a subagent (law 19). Load [references/run-contract.md](references/run-contract.md). Cache remediator verbs, fingerprint the venv (`UV_PYTHON` = uv-managed **native** CPython; never `uv python find --system`). Then one planner call; subscribe every PR it lists (`ops/scripts/lib/gh_subscribe_pr.sh`, runs in parallel; a classified GraphQL refusal does not waive ownership). Reuse a worktree that already holds a branch (`git worktree list`); `worktree_add_wired.sh` only when none exists. Bind the audit packet and overlay the wave. Do not edit a PR in this step. For every PR about to be edited, ingest with `--audit` when `path` is bound. Same-head `mutation_eligible` units enter remediation first, concurrently when claims do not conflict.

```bash
# TEMPLATE — substitute owner/repo from the verified gh target in this run
GOV_PY="${GOV_PY:-$PWD/.venv/bin/python}"
"$GOV_PY" ops/autonomy/pr_fleet.py plan --repo {owner}/{repo} --board --json
"$GOV_PY" skills/l9-pr-remediation/scripts/require_audit.py \
  --repo {owner}/{repo} --fleet .l9/pr/fleet.json \
  --output .l9/pr/audit-bind.json
"$GOV_PY" ops/autonomy/pr_fleet.py apply-bind --repo {owner}/{repo} --json \
  --audit-bind .l9/pr/audit-bind.json
#   → .l9/pr/fleet.json: prs, waves, hold_merge, merge_now
```

Emit `RUN_CONTRACT` from the receipt including `hold_merge`.

1. **Discover gates (read-only).** Cache verify=`make precommit-repo`, publish=`git push` (in-scope: every touched file is already in the PR diff) and publish_scope_expansion=`PR_STACK=auto PR_REMEDIATE=0 make pr` (a file outside the PR diff). Do not edit CI surfaces.
2. **Launch wave 1 in one message (profile caps).** If `hold_merge` is true, skip `--kind merge`. Launch `--kind remediate` for every PR in `waves.first_wave.remediate` in **one** message. Otherwise, for every PR in `waves.first_wave.merge`: `pr_fleet.py assign --kind merge --pr {n} --record --prompt`, then — after the parent has transcribed the covering instruction for that live head (law 10) — launch the managed `l9-pr-remediation` Task (background) to run `stack_safe_merge.py --head-sha {head} --run`, which merges only under that grant or a human GitHub record and otherwise returns MERGE_PENDING for the lane to report. `--record` must write `.l9/pr/assignments/` before Task launch. For every PR in `first_wave.remediate`: `--kind remediate`. For every PR in `first_wave.recon`: `--kind recon` → `l9-recon`. For every PR in `first_wave.watch`: `--kind watch` → `l9-recon` watcher. Each Task MUST set `subagent_type` to `l9-pr-remediation` (recon/watch: `l9-recon`) and the prompt MUST be that `--prompt` output verbatim, containing `assignment_id: <id>` from the recorded assignment. A prose-only Task with no type and no `assignment_id` is denied by host-native admission — do not weaken that gate. Host `subagentStart` runs `graphiti-prefetch.sh` before write; host `subagentStop` runs `graphiti-session-end.sh`. Then the remediator polls `first_wave.poll` and launches the next merge the moment `hold_merge` is false and `merge_now` grows. [references/fleet-waves.md](references/fleet-waves.md).
3. **Per PR (inside a lane): diagnose.** Run `scripts/ingest_signals.py` for this head (CI + reviews + CRA + scanners; `--audit` when a handoff is bound). Complete census before the first edit: when `sonar-project.properties` exists, Sonar is included without `--sonar`. Read cited files at the current head. Record observed / expected / root cause / Unknown. No edits yet. [references/signal-ingestion.md](references/signal-ingestion.md) + [references/code-review-agents.md](references/code-review-agents.md).
4. **Classify + write that PR's plan.** Path ownership and required-check severity come from `scripts/protocol.py`. Disposition, HUMAN, and FALSE_POSITIVE stay judgment. `scripts/validate_plan.py --findings` must PASS before any edit (required on Converge). Cycle 2 is rejected when finding ids were already in the plan-time ingest. `scripts/gate_receipt.py --gate B`. Companions if touching `pec/*`, `skills/*`, or `rules/*`. [references/finding-classifier.md](references/finding-classifier.md) + [references/remediation-plan.md](references/remediation-plan.md).
5. **Fix the planned batch.** All `disposition: fix` clusters, Sonar issues included, inside the assignment's allowed paths. Skip HUMAN / CI_PIPELINE / ENVIRONMENT after best-effort — open the issue handoff, continue. [references/fix-engine.md](references/fix-engine.md) + [references/issue-handoff.md](references/issue-handoff.md).
6. **Local verify (blocks commit).** `L9_REMEDIATOR=1 PR_STACK= PR_BASE=origin/main make precommit-repo`. If hooks rewrite files, commit the rewrite and re-run once. ≤5 iterations. Never `--no-verify`, `OPEN_PR=0 make pr`, `make precommit`, `--all-files`. Never merge `origin/main` as a CI fix.
7. **One commit, one scope-invariant remediation publish.** Explicit `git add` of planned files only. Never `-u` / `-A`. Never `git reset --hard`. When every touched file is already in the PR diff, commit on the PR branch and publish via `git push` after `make precommit-repo`. When the fix touches a file outside the PR diff, in-place push is forbidden (ADR-0052): commit on the remediation child branch (`{branch}--fix` or stacked chain tip) and publish via `PR_STACK=auto PR_REMEDIATE=0 make pr`. Trailer `Remediation-Cycle: {repo}#{pr}/cycle-1`.
   **Live check (before this publish, and before any test run of 2 minutes or more).** `"$GOV_PY" skills/l9-pr-remediation/scripts/pr_live.py check --repo {owner}/{repo} --pr {n} --head {sha}`. Exit 3 = stop that PR. Exit 4 = re-plan.
   **Stacked PR.** When the fixed PR has PRs stacked on it, propagate a parent fix with `"$GOV_PY" skills/l9-pr-remediation/scripts/stack_propagate.py --repo {owner}/{repo} --from {n} --proves {proves.json}`; never hand-merge layers; test layers concurrently (the tool does). `{proves.json}` maps each stacked PR number to the "Proves the fix" commands you read and accept for it. Then run the printed `git push` commands in order.
8. **Reply + resolve.** Every thread, any author. Inspect cited files first. `python3 -u skills/l9-pr-remediation/scripts/reply_threads.py --repo {owner}/{repo} --input {threads.json}`. [references/review-replies.md](references/review-replies.md).
9. **Return the document; accept it.** A lane ends by writing its `l9.cursor-subagent.result.v1` document. The main agent runs `pr_fleet.py accept --assignment {id} --result {doc.json}`; `ACCEPTED` closes the lane, `ACCEPTED_INCOMPLETE` keeps the PR in the next wave, `REJECTED` re-assigns. Then launch the next wave (`mutation_waves[k]`) the same way, re-plan only if the fingerprint changed. [references/convergence-loop.md](references/convergence-loop.md).
10. **MERGE_TRAIN starts from MERGE_NOW in parallel with remediation.** Walk `merge_now` (not the whole fleet). Immediately before each merge re-run `pr_board.py` for that head, re-query `reviewThreads`, and let `stack_safe_merge.py` probe children. `board=merge` and in `merge_now` → if a recorded instruction or invocation covers it, the parent transcribes it for `{head}`; then `stack_safe_merge.py --json --head-sha {head}`: `AUTHORIZED` → launch `--kind merge`; `MERGE_PENDING` → record it (law 19) and continue. `board=fix` → back to step 3 for that PR. `board=wait` → poll until `board=merge`. `board=leftover` → that PR only, with its declaration and issue handoff; independent trains continue. After any merge that touched generated paths, heal per [references/generated-heal.md](references/generated-heal.md). Re-plan when the fingerprint changes (a merge moves heads).
   **Merge queue.** When the base branch's rules carry `merge_queue`, do not merge PR by PR: take every PR in `merge_now` whose board is `merge` at its live head and that the parent has authorized for that head, and run ONE `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --queue {n}@{head} ...` in `merge_order` (bottom-up). It enqueues each PR, accepts it only when GitHub shows it queued at the granted head (otherwise disarms it: auto-merge is never left armed), then watches the set. The last output line is the run's status: `QUEUED`, `MERGED`, `REFUSED <reason>` or `DEQUEUE_UNSUPPORTED`. `MERGED` carries `merge_commit_sha` and `merged_by` read back from GitHub; `EJECTED` → back to remediation, then re-enqueue under the same instruction once green (the parent re-grants the new head); a head that moves while queued is dequeued and reported MERGE_PENDING. A dequeue is never assumed: when GitHub still shows the PR queued after the dequeue call, the tool reports `DEQUEUE_UNSUPPORTED` (non-zero), and `UNBOUND_QUEUE_ENTRY` (exit 5) means no further enqueue runs for that repository until it leaves the queue. Unknown queue membership is unknown, never "withdrawn". A queue whose method would squash a stack parent refuses that parent with the reason, as the direct path does. While a PR is queued: never push to its branch (a push ejects the entry; `make pr` refuses it), and a `BEHIND` head is `board=wait` — the queue rebuilds the merge group, so do not catch it up by hand. A base without the rule keeps `--run`, byte-identical to today. Before enqueuing, `--queue` probes each PR against the queue tip the way GitHub merges (no custom merge driver: `ops/autonomy/github_merge_probe.py`); a PR that would collide with an entry ahead is held `MERGE_PENDING` with `held: true`, the blocking PR and the paths, instead of being enqueued and ejected. An `EJECTED` record carries `eject_cause` (`conflict`, `check_failed`, `no_visible_cause`, `undetermined`); `--requeue N` re-enqueues `no_visible_cause` up to N times. A conflict that is generated-only is repaired with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/regen_refresh.py" --repo {owner}/{repo} --pr {n}`, never by hand. Where no per-head grant is required (merge authority disabled, or every PR routine), `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --train {n} ...` runs board, refresh, enqueue and eject handling to merged or stopped. [references/merge-advise.md](references/merge-advise.md).

```bash
# NEVER type --squash yourself. The helper emits --merge for a stack parent and
# for a long-lived head (a promotion such as Staging -> Production: default,
# protected or deletion-ruled branch), never deletes such a head, and emits
# --squash only for an unstacked feature leaf. It merges only under human authorization (a grant the parent transcribed, or a GitHub record) for
# {head}; otherwise it prints MERGE_PENDING and exits 3.
# Absolute paths: a merge lane may run in a consumer worktree, where neither
# ops/autonomy/ nor $PWD/.venv belongs to governance.
"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {head} --run
```

Never `--admin`. Never unpack diffs. Never merge-as-you-go. An unpredicted `CONFLICTING` after a merge means the head moved — re-plan (fingerprint) before the next merge.

## Done When (Converge)

Mission is `open_prs=0` — an empty `gh pr list --state open` on the target repo — or every PR still open is reported MERGE_PENDING (awaiting human authorization (a grant the parent transcribed, or a GitHub record)) or `board=leftover`. Anything short of that names the PRs still open and the `pr_board.py` receipt or MERGE_PENDING record that keeps each one open.

- every remediation published via `git push` (in-scope) or stacked PR via `make pr` (scope-expansion); every delegated result accepted (no lane closed on narrative)
- every open PR carries a fresh `pr_board.py` verdict at its final head; only `board=leftover` stays unmerged, each with its declaration **and** an opened issue handed to `l9-issue-remediation`
- no unpredicted merge conflict; no unresolved GraphQL `reviewThreads` (any author; pagination complete)
- SonarCloud: every confirmed issue on each converged head fixed; remote closure claimed only when observed after analysis; residue deferred with an issue, never left silent
- green mergeable PRs merged oldest first, stack-safe, each under human authorization (a grant the parent transcribed, or a GitHub record) for its head — or reported MERGE_PENDING; worktrees clean
- status names remaining blockers, the fleet fingerprint, and the six timing counters

## Generated-artifact heal (same publish path)

Not a second publish path. After any merge that touched generated paths — or whenever `.l9/pr/regen-required.txt` is non-empty — run `"$PWD/.venv/bin/python" ops/scripts/sync_generated_artifacts.py --force`, then `make precommit-repo`, commit, and `git push` (or `PR_STACK=auto make pr` if new files touched). Do not generate or validate a Program Execution manifest. File-by-file audit only for a non-generated unresolved path. [references/generated-heal.md](references/generated-heal.md), `rules/53-pr-overlap-guardrail.mdc`.

## Resource Map

### Diagnose
- `scripts/require_audit.py` — same-head `/l9-pr-audit` bind; absent/stale is not STOP
- `skills/l9-pr-audit` — remediation-handoff contract (`l9.pr-audit.remediation-handoff`)
- [references/diagnose-workflow.md](references/diagnose-workflow.md)
- [references/code-review-agents.md](references/code-review-agents.md)
- [references/review-angles.md](references/review-angles.md)
- [references/merge-advise.md](references/merge-advise.md)
- [references/run-contract.md](references/run-contract.md)

### Converge
- `scripts/require_audit.py` — `hold_merge` from same-head `mutation_eligible` units; then `pr_fleet.py apply-bind`
- `ops/hooks/graphiti-prefetch.sh` / `ops/hooks/graphiti-session-end.sh` — host `subagentStart` / `subagentStop`
- [references/run-contract.md](references/run-contract.md) — preflight, Makefile surface, venv, fleet receipt
- [references/fleet-waves.md](references/fleet-waves.md) — wave launch, assignments, result acceptance, watchers
- `ops/autonomy/pr_fleet.py` — fleet owner (`plan` / `assign` / `accept` / `model`)
- `ops/autonomy/pr_board.py` — board authority (`merge|fix|wait|leftover` + receipt)
- `ops/autonomy/stack_safe_merge.py` — merge executor
- [references/ownership-boundary.md](references/ownership-boundary.md) — edit axis only; path prefixes are `scripts/protocol.py`
- [references/remediation-plan.md](references/remediation-plan.md) + [scripts/validate_plan.py](scripts/validate_plan.py)
- [references/signal-ingestion.md](references/signal-ingestion.md) + [scripts/ingest_signals.py](scripts/ingest_signals.py)
- [references/finding-classifier.md](references/finding-classifier.md) + [scripts/protocol.py](scripts/protocol.py)
- [references/fix-engine.md](references/fix-engine.md)
- [references/code-review-agents.md](references/code-review-agents.md)
- [references/review-replies.md](references/review-replies.md) + [scripts/reply_threads.py](scripts/reply_threads.py)
- [references/convergence-loop.md](references/convergence-loop.md)
- [references/generated-heal.md](references/generated-heal.md)
- [references/validation-gates.md](references/validation-gates.md) + [scripts/gate_receipt.py](scripts/gate_receipt.py)
- [references/sonarcloud-remediation.md](references/sonarcloud-remediation.md) + [scripts/sonar_fetch.py](scripts/sonar_fetch.py)
- [references/codeql-remediation.md](references/codeql-remediation.md) + [scripts/codeql_fetch.py](scripts/codeql_fetch.py)
- [references/semgrep-remediation.md](references/semgrep-remediation.md) + [scripts/semgrep_fetch.py](scripts/semgrep_fetch.py)
- [references/debt-remediation.md](references/debt-remediation.md) + [scripts/debt_audit.py](scripts/debt_audit.py)
- [references/issue-handoff.md](references/issue-handoff.md) + [scripts/issue_handoff.py](scripts/issue_handoff.py) — above-paygrade → issue + `l9-issue-remediation`
- [scripts/pr_live.py](scripts/pr_live.py) — `check`: open at this head (0), merged or closed (3), head moved (4), unread (5)
- [scripts/stack_propagate.py](scripts/stack_propagate.py) — parent fix up the stack: merge, regenerate, File-Scope, concurrent tests, receipt `.l9/pr/stack-propagate.json`; never pushes
- `environment/contracts/autonomy/MANIFEST.yaml` — surface doctrine + merge gate
- `environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml` — roles, result schema, handoff
- [scripts/self_test.py](scripts/self_test.py) · [scripts/activation_cases.json](scripts/activation_cases.json)
- [expertise_model.yaml](expertise_model.yaml) · [skill_intelligence_report.yaml](skill_intelligence_report.yaml) — exemplary intelligence layer

## Defaults

```yaml
max_cycles: 3
one_and_done: true
max_local_verify_iterations: 5
fleet_owner: ops/autonomy/pr_fleet.py
fleet_receipt: .l9/pr/fleet.json
replan_on: fingerprint_change          # a head moved, a PR opened or merged
wave_launch: merge_now_plus_remediate   # one message; execution-profile caps
concurrency_caps_owner: ops/autonomy/pr_fleet.py skill_caps
execution_profile_owner: ops/autonomy/execution_profile.py
skill_caps_pass_through: true
max_mutation_lanes: 128
max_parallel: 480
native_subagent_limit: 480
audit_bind: scripts/require_audit.py
audit_hold_merge: same_head_mutation_eligible
subagent_prefetch: ops/hooks/graphiti-prefetch.sh
subagent_close: ops/hooks/graphiti-session-end.sh
merge_now_owner: ops/autonomy/pr_fleet.py
remediator_must_poll: true
result_acceptance: pr_fleet.py accept   # never narrative
ci_pipeline_policy: note_and_skip       # edit axis only; never a board verdict
board_authority: ops/autonomy/pr_board.py
board_values: [merge, fix, wait, leftover]
board_from_rollup_alone: false
leftover_requires_declaration: true
done_predicate: open_prs=0 or all remaining MERGE_PENDING|leftover
verify: make precommit-repo
publish: git push (in-scope) | PR_STACK=auto make pr (scope-expansion)
improve: make improve                   # optional kernels; not publish
merge_on_converge: false                # Converge alone (an agent's own Skill call) is not merge authority
merge_on_direct_invocation: true        # CANONICAL_LAW §6.2.15 — the operator typing /l9-pr-remediation authorizes the repo's open-PR snapshot, each when ready
merge_authority: human_github_record_or_operator_prompt_instruction  # incl. the direct invocation; repo + PR + exact head SHA, expiring
grant_issuer: parent_remediator          # authorize_merge.py --operator-instruction; merge_gate denies a subagent (agent_id)
successor_lineage: stacked_on_member_by_authorizing_principal  # proven live by authorize_merge.py; unrelated later PRs excluded
operator_instruction_transcription: authorize_merge.py --operator-instruction  # live head + operator repository authority (§6.2.14)
operator_instruction_revocation: latest_operator_instruction_wins  # "do not merge #n" is MERGE_PENDING on gate, writer and executor
operator_instruction_cohort: open_prs_snapshot_at_instruction_time  # recorded from GitHub; a later or reopened PR is outside it
operator_channel_hosts: {claude-code: session_bound, cursor: BLOCKED_HOST_ORIGIN}
merge_pending_status: MERGE_PENDING
self_issue_merge_grant: forbidden       # never the terminal mode, never write the grant or instruction file
own_until_merged: true
subscribe_open_prs: true
watcher_role: recon                     # read-only background lane per waiting PR
forbid_reinvoke_handoff: true
merge_kind: merge                       # assigned stack_safe_merge --head-sha only, under the parent's grant or a GitHub record; watchers never merge
merge_queue_mode: stack_safe_merge --queue PR@SHA...  # base rules carry merge_queue; one enqueue pass in merge_order, one watcher; never armed auto-merge
sonarcloud:
  when: sonar-project.properties exists
  token: SONAR_TOKEN via capability_bind (never printed, never pasted)
  merge_blocking: false
  resolve: all confirmed issues on the head, same commit
semgrep:
  when: Semgrep / L9 Analysis / pr-security check failing or findings present
  fetch: scripts/semgrep_fetch.py
  token: SEMGREP_APP_TOKEN via capability_bind (never printed, never pasted)
  scan: local CE via ops/scripts/run_pr_security.sh (child unsets the token)
  merge_blocking: false
  resolve: all confirmed findings on the head, same commit
local_verify:
  prefer_makefile: true
  makefile_primary: precommit-repo
  cited_paths_required: true
  require_precommit_all_files: false
  require_precommit_all_hooks: false
  forbid_no_verify: true
  forbid_workflow_run_replay: true
merge:
  first_merge_gate: true
  oldest_created_at_default: true
  stack_safe: true
  squash_when_unstacked: true
issue_handoff: true
issue_handoff_skill: l9-issue-remediation
issue_handoff_script: scripts/issue_handoff.py
forbid_ask_human_to_unblock: true
ingest_signals: scripts/ingest_signals.py
plan_validator: scripts/validate_plan.py
gate_receipt: scripts/gate_receipt.py
edit_axis_owner: scripts/protocol.py
```

## Failure Handling

### Diagnose
- PR number missing → list open PRs (`gh api repos/{owner}/{repo}/pulls?state=open`) and diagnose them; ask only which repository if the repo is ambiguous
- Skip review comments → BLOCK verdict; fetch comments first
- CI logs unavailable → note `Unknown` for CI; still report reviews/blockers
- User asks to merge during Diagnose → refuse; point at Converge (stops at MERGE_PENDING until human authorization (a grant the parent transcribed, or a GitHub record) exists)

### Converge
- `pr_fleet.py plan` fails (`FAIL:`) → no wave; fix the telemetry (REST route, repo slug) — never plan by hand
- Native-ext / cryptography import fail → `ENVIRONMENT`; run venv preflight once; do not edit source; do not unpin lock pins; do not use `uv python find --system`
- `git push` to the open PR branch denied because the fix touches a file outside the PR diff (ADR-0052) → move that change to a stacked child and publish via `PR_STACK=auto PR_REMEDIATE=0 make pr`; in-scope fixes still publish via `git push`
- `git add -u` / `reset --hard` denied → stage explicit paths only
- Result document rejected (`pr_fleet.py accept`) → the lane did not complete; re-assign with the reason or take the PR into the main lane
- Head SHA moved under a lane → its document is `blocked`; re-plan the fleet (fingerprint) and re-assign
- `SONAR_TOKEN` unbound after `capability_bind` (env or the Infisical machine profile `l9-machine.json` over HTTP; the CLI keyring and AWS are not bind paths) → fetch runs unauthenticated and says so; record `authenticated: false`, resolve what is visible, note the gap in status — do not paste a token
- `SEMGREP_APP_TOKEN` unbound after `capability_bind` → App fetch is BLOCKED; record `authenticated: false`, continue other clusters, local CE confirm still available — do not paste a token
- CI logs missing → retry annotations/job logs once; if ownership unknown, note and continue other clusters
- Rate limit → honor reset, retry once, continue
- Fix breaks a gate → revert that fix, defer with reason, keep the rest of the batch (still one commit)
- Local `Passed` / remote `Failed` → classify from logs; environment delta or new post-push comments → next cycle; unrun local gate → protocol failure
- Poll worker / watcher `merge_eligible` on a stale SHA → ignore; never merge from it
- `stack_safe_merge.py` exit 3 / `merge_gate` MERGE_PENDING → record the MERGE_PENDING line (law 19) and continue independent PRs; the parent transcribes a recorded operator instruction or invocation if one covers the PR (a worker never does), otherwise never run `authorize_merge.py`, never retry with another transport
- `authorize_merge.py --operator-instruction` exit 4 → the refusal names the prerequisite (moved head: re-run for the live head after readiness; outside the authorized scope: the session's GitHub identity lacks write authority on that repository — report it; no instruction: the operator has not asked for this merge — ask whether they want it, in plain words, never for special wording; `revoked`: the operator cancelled — stop, do not re-run; `BLOCKED_HOST_ORIGIN`: this host's prompt channel is unverifiable, the GitHub record is the only authorization; `not corroborated by the host transcript`: the receipt is not this session's — report it, never rewrite a receipt or a transcript); never forge or paraphrase
- `stack_safe_merge.py` exit 4 (UNVERIFIED) → the merge call returned but GitHub does not show the PR merged; read the PR state before claiming anything
- Squash denied because head is a stack parent → merge children first, retarget, or `--merge`; do not `update-branch`
- Unpredicted `CONFLICTING` after a merge → re-plan; do not continue the train blindly
- Max cycles → report remaining items; do not start cycle 4
- `ingest_signals.py` FAIL → do not classify by hand; fix the fixture/telemetry
- `validate_plan.py` / `gate_receipt.py` FAIL → STOP; do not edit
- HUMAN / unfixable required CI / ENVIRONMENT still broken after best-effort → `scripts/issue_handoff.py --create`, launch `l9-issue-remediation`, continue independent PRs

## Final Status (required)

### Diagnose
Verdict · blockers · warnings · key review concerns · overlap advisory · YNP (Diagnose YNP must not emit a merge command)

### Converge
`RUN_CONTRACT` summary (fleet fingerprint, wave sizes, caps owner) · plan finding counts · commits this PR (must be 1 on success) · `make precommit-repo` result · head SHA · fixed clusters (Sonar included) · accepted / rejected result documents · PRs merged · MERGE_PENDING records (PR, head SHA, CI/review status, stack order, grant command) · `open_prs` remaining with each one's `pr_board.py` verdict (quote the receipt) · remaining CODEBASE / CI_PIPELINE / HUMAN / ENVIRONMENT edit-axis notes · counters:

- `time_to_first_useful_action`
- `blocked_command_attempts`
- `environment_repair_count`
- `ci_run_count`
- `merge_conflict_count`
- `repeated_command_count`

## Intelligence layer (exemplary tier)

Compiled through the `l9-skill-compiler` pipeline `parse_source → extract_expertise → compress_expertise → design_skill → validate`. The compressed judgment lives beside this file and is validated, not asserted:

| Artifact | Role |
|---|---|
| `expertise_model.yaml` | Gate B: experts, doctrine, invariants, authority, activation and reject signals, three conditional adapters, failure modes with prevention rules, scored leverage points |
| `skill_intelligence_report.yaml` | `skill_intelligence_report`: activation model with measured precision, heuristics (condition → judgment → action), adapter map, evidence hierarchy, gate results, tier decision |
| `scripts/activation_cases.json` | 20 labeled prompts (converge / diagnose / reject) scored by the intent-precedence rule above in `scripts/self_test.py` |

Adapters load only when they change a decision: `cursor_constrained_surface` (caps from the execution profile), `graphql_restricted_surface` (REST-only: the board is computed over REST, unresolved review threads included via `ccr/review_threads`; it is `wait` on "telemetry unavailable" only when no transport can read them, never `merge`), `sonar_configured_repository` (authenticated fetch every Converge, never a board input).

### After-use capture (self-improvement hook)

Only when the user reports a bad run or asks for iteration — never invented telemetry — capture `missed_trigger`, `false_trigger`, `recurring_user_correction`, `output_that_required_manual_rework`. Record an activation miss as a new labeled prompt in `scripts/activation_cases.json`; a planning or acceptance miss as a case in `tests/ops/autonomy/test_pr_fleet.py`; the lesson as one atomic Graphiti write (`l9-graphiti-memory`, `--kind lesson`).

## Validation

Gates per `skills/l9-skill-compiler/references/enforcement-gates.md` (structural, contract, execution, evidence, operator, regression). Record only what ran.

```bash
# pack self_test is stdlib-only (structural + wiring + activation precision). Prefer the locked interpreter.
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-pr-remediation/scripts/self_test.py
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-skill-compiler/scripts/validate_skill_pack.py skills/l9-pr-remediation
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-skill-compiler/scripts/validate_exemplary_skill.py skills/l9-pr-remediation
"${GOV_PY:-$PWD/.venv/bin/python}" -m pytest -q tests/ops/autonomy/test_pr_fleet.py
```
