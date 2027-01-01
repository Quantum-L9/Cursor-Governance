<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: converge_laws
tags: [pr, converge, laws, authority, kernel-bind, concurrency, publish, file-scope]
owner: igor_beylin
status: active
version: 1.2.0
updated: 2026-12-19
/L9_META -->

# Converge laws

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.converge`: intent is Converge. Moved out of `SKILL.md` at pack 6.0.0; this file is the only home of the text below. When `ops/config/merge-authority.json` says `strict` (a missing or unknown value reads as `strict`), [merge-authority-strict.md](merge-authority-strict.md) adds the authorization parts of laws 10 and 15 and the whole of law 19.

Converge is **PLAN → AUDIT-BIND → CATCH_UP → WAVES (remediate, then MERGE_NOW)**. **Converge (no merge)** is the same run with every merge lane skipped (law 10). Open audit findings land first, concurrently when claims do not conflict. Independent non-overlapping remediations launch together whether or not a PR was audited. A PR merges as soon as `merge_now` lists it; a hold covers only the PRs it names. [run-contract.md](run-contract.md).

## Target

All **open** PRs in the target `{owner}/{repo}` when the invocation names the repository or asks to converge the open set. A single `{owner}/{repo}#{pr}` argument stays on that pull request unless the user widens the scope. The fleet is inventoried once before the first merge. If no PR exists and Converge points at baseline debt/alerts: open a PR, then continue.

## Inputs → Actions

| Signal | Source | Action |
|--------|--------|--------|
| Audit findings | the PR's review comments, then an audit file: `scripts/require_audit.py` + `ingest_signals.py` | An open audit comment, or a merge-blocking finding of a file that no resolved comment answers, is `findings_open`: remediated first, and that PR does not merge. Every comment resolved, or a clean audit of this code, does not hold. No comment and no file: fix the CI failure; if there is none, the PR is `unaudited` and does not hold. Comments that cannot be read hold that PR only (`unknown`). Independent eligible PRs launch together. |
| Fleet | `pr_fleet.py plan --board` | One receipt: inventory, topology, merge order, waves, board per head |
| CI + reviews + CRA | `scripts/ingest_signals.py` | One findings snapshot; then classify. Do not re-type `gh api` loops. |
| CI failures | ingest `source: ci` (+ `gh run view --log-failed` for root cause) | Fix codebase root cause |
| Review + inline | ingest `source: human\|bot\|github-code-quality\|copilot` (`surface` inline/general) | Validate against current code; fix or reply |
| Code-review agents | ingest `reviewer_class: code_review_agent` | Inspect **every** comment; fix if validated; reply to all — [code-review-agents.md](code-review-agents.md) |
| Workflows | `.github/workflows/*.yml` | Read-only gate discovery |
| SonarCloud | `scripts/sonar_fetch.py` via `capability_bind` (`SONAR_TOKEN`) | **Always when `sonar-project.properties` exists.** Resolve every confirmed issue on the PR head in the same commit. Never a merge blocker. [sonarcloud-remediation.md](sonarcloud-remediation.md) |
| CodeQL | `scripts/codeql_fetch.py` | Lazy: only if check failing or alerts open |
| Semgrep | `scripts/semgrep_fetch.py` via `capability_bind` (`SEMGREP_APP_TOKEN`) | Lazy: only if check failing or findings present. Read-only App GET (full page set). Never paste a token. Never an authenticated scan. Never a merge blocker unless `pr_board.py` lists the check. [semgrep-remediation.md](semgrep-remediation.md) |
| Lint/type/test/build debt | `scripts/debt_audit.py` + repo toolchain | Lazy: only if toolchain/baseline red |

## Outputs (per PR that changes code)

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
6. Host Makefile public verbs and the deterministic owners in `SKILL.md`, then this skill + references
7. Unknown — do not invent; note and continue independent work

## Kernel bind (compressed)

Applies `kernels/Diagnose First Kernel.md`, `kernels/Validate & Repair.md`, and `kernels/Recursive Alignment.md` to this pack. Do not load those files mid-run unless a conflict appears.

| Kernel | Binding |
|--------|---------|
| Diagnose First | Inspect the current PR (head SHA, checks, threads, cited files) before any edit. Verify root cause from trusted evidence. Label missing values `Unknown`. Brace tokens (`{owner}/{repo}`) are templates, not executable. Do not combine opaque diagnose+mutate. |
| Validate & Repair | Smallest source-aligned fix. No stubs, suppressions, or fabricated checks. Report only validation that ran: `Passed` / `Failed` / `Skipped` / `Unknown` / `NotApplicable`. The local `make pr` gate is not remote CI. |
| Recursive Alignment | One command surface (Makefile PUBLIC verbs). One venv authority (`UV_PYTHON` native). One merge executor (`stack_safe_merge.py` behind `merge_gate.py`; oldest-first stack-safe). One fleet owner (`pr_fleet.py`). Autonomy doctrine is `environment/contracts/autonomy` (`environment/contracts/autonomy/MANIFEST.yaml` — surface doctrine + merge gate); subagent roles and results are `environment/agents/cursor-subagents` (`environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml` — roles, result schema, handoff). Generated registries are companions, not a second protocol. |

## Mutation concurrency

Profile caps pass through `pr_fleet.py skill_caps`. This skill has **no** local raise-bypass.

| Cap | Value | Bypass for this skill |
|---|---|---|
| `max_mutation_lanes` | **128** | None. Raise `ops/autonomy/claude-execution-profiles.json`. `L9_AUTONOMY_MAX_MUTATION_LANES` below 128 is a defect, not a bypass. |
| `max_parallel` / `native_subagent_limit` | **480** | None. Same profile JSON. A denied Task admission is a host gate defect (`rules/07-max-velocity-research.mdc`), not a reason to serialize independent remediations. |

Safety is `claim_scopes_conflict` plus `waves()`. Serializing independent non-overlapping PRs is a protocol violation. Do not restore a remediator-local lane clamp.

## Makefile capability graph (this host)

Remediation publication is **in place** (CANONICAL_LAW §6.2.24, ADR-0060): a fix lands on the PR that carries the defect. The **File-Scope Invariant** (ADR-0052) now refuses only a file another open PR would conflict on.

1. **In-footprint fixes (files already modified or created by the PR):** `scripts/publish_cycle.py` commits on the PR branch and its receipt names `make pr`, which updates the open PR after its gate and the footprint check.
2. **Out-of-footprint fixes that conflict with no other open PR:** the same. `first_publication_gate.open_pr_update_decision` probes every other open PR touching the file with `git merge-tree`; when each merges cleanly it admits the file (`kind: conflict_free_expansion`), and the fix commits on the PR branch and publishes with `make pr`. Workflows and actions are ordinary files here.
3. **Only a real conflict with another open PR** (or an unreadable probe) routes to a `{branch}--fix` child and `PR_STACK=auto PR_REMEDIATE=0 make pr`. That is the exception, reported with the conflicting PR named; it is never the default route for a fix that touches a new file.

No raw git in either route: the commit is `publish_cycle.py`, the push is `make pr`.

**Remediator PUBLIC** (only these as shipping verbs):

| Verb | Meaning | This skill |
|------|---------|------------|
| `scripts/publish_cycle.py` | The one commit of the cycle, with its generated message and trailer, plus `.l9/pr/cycle-{pr}.json`. | **Commit.** Never by hand. |
| `make pr` | Its gate (changed-file hooks, locked `ruff`) is the local verify; then it updates the open PR. | **Verify + in-footprint publish.** |
| `PR_STACK=auto PR_REMEDIATE=0 make pr` | Opens a stacked PR, only when the gate names another open PR the fix conflicts with. | **Conflict route.** Exception, never the default. |
| `make improve` | L4 `begin`, then `authorize-release` with `IMPROVE_RECORD=1`. Runs no kernel. | Optional wrapper of `l4_local.py`. |

Failure loop: diagnose → fix → `publish_cycle.py` → `authorize-release` → the receipt's `make pr` **once**. Gate red on a real finding → repair → `publish_cycle.py --amend` → `authorize-release` → `make pr`. Never `make precommit-repo` before `make pr`: that runs the same gate twice.

## Laws (Converge)

1. **Diagnose First, then one fleet plan.** One census per unchanged cohort: `pr_fleet.py plan --board` once, then `scripts/require_audit.py --fleet .l9/pr/fleet.json`, then `pr_fleet.py apply-bind --audit-bind .l9/pr/audit-bind.json` on that same receipt. Apply-bind reuses the census boards and does not repeat `plan --board` for unchanged facts. Command surface, venv fingerprint, subscribe each PR. First Converge status line names `merge_order`, `merge_now`, `hold_merge`, and wave sizes. Emit `RUN_CONTRACT` from the receipt and reuse it. Re-plan only when the fingerprint changes (a head moved, a base retargeted, a PR opened or merged) — never by hand. Per PR: ingest + diagnose (observed / expected / root cause / Unknown) **before** any edit of that PR. [run-contract.md](run-contract.md).
2. **Launch the whole safe wave, then keep working.** Launch every `first_wave.remediate` PR (open audit findings first, plus independent non-overlapping remediations, claim-isolated, up to `max_mutation_lanes`) and every `first_wave.merge` PR in **one** message. `merge_now` already leaves out the PRs an audit finding holds. After a held PR's fix is published and its threads are resolved, re-run `require_audit.py` for it; it then merges like any other. A hold is audit work only — not REMEDIATE_ALL and not a serial queue. When there is no same-head eligible audit unit, every PR in `waves.first_wave.merge` gets `--kind merge` and every PR in `waves.first_wave.remediate` gets `--kind remediate`, launched in **one** message (execution-profile caps). PRs blocked by a claim conflict get recon now and remediation in the next wave; `board=wait` and merge-blocked greens get a watcher. The remediator owns the terminal result of every PR in `first_wave.poll` until `open_prs=0`, with one observation owner per wait condition. [fleet-waves.md](fleet-waves.md).
3. **One-and-done per PR, then a safety valve.** Success path is **one** plan, **one** commit, **one** CI run per PR. Max three cycles; never start cycle 4. Extra cycles are only for signals that did not exist at plan time.
4. **Fix it where it lives, workflows included (CANONICAL_LAW §6.2.24).** Repair source, tests, fixtures, package deps, and `.github/workflows/**` / `.github/actions/**` (in a repository like l9-ci-core they are the product). Never patch the secret plane (`ops/secrets/**`, `.env*`, keys) or `CODEOWNERS`, and never change branch protection, rulesets or repository settings. Never add `continue-on-error`, skip conditions or a disabled job to “heal” CI: a workflow fix repairs the defect. `scripts/protocol.py` `may_patch` is the check; remediate assignments are recorded with `pr_fleet.py assign --kind remediate --in-place`, whose `forbidden_paths` is the secret plane only.
5. **Ownership before edit — and ownership is not the board.** Load [ownership-boundary.md](ownership-boundary.md). Ownership answers **one** question: may I patch this file? `CODEBASE` and `CI_PIPELINE` paths are patchable (`protocol.may_patch`); the secret plane is not. `ENVIRONMENT` is not a code defect — run the venv preflight once and continue. Ownership never decides what happens to the PR.
6. **Plan the PR, then patch that PR.** No edits on a PR until its ingested findings have dispositions. A locked `Remediation-Cycle` / plan whose files still match is executed, not rewritten.
7. **One commit, one remediator publish (scope-invariant), enforced in code.** Zero if nothing codebase-safe remains. `scripts/publish_cycle.py` makes the commit and refuses a second one while the first is unpublished, or a cycle whose trailer is already on the PR; `reply_threads.py --push-receipt` refuses to post until the one push landed (Gate E). Never commit-per-finding, never publish to probe CI, never `--no-verify`. Publish is the receipt's command: `make pr` on the PR itself, in footprint or conflict-free out of it (§6.2.24); a stacked PR only when the gate names a conflicting open PR. A commit message never carries a CI skip marker (`publish_cycle.py` defuses them: a quoted `[skip ci]` left l9-ci-core #680's head with no CI).
8. **The `make pr` gate is the local verify and blocks the push.** It runs the changed-file hooks and ruff once, at publish; no `make precommit-repo` first. Remote CI is independent confirmation — never claim remote `Passed` from local `Passed`. Never `git merge origin/main` to "fix" a failing required check: that prohibition is about a **failing check** only. Catching up a branch that is merely behind its base is law 22, and is required.
9. **Results are documents, not sentences.** Every delegated assignment returns one `l9.cursor-subagent.result.v1` document; `pr_fleet.py accept` judges it against the assignment (identity, base SHA, role, writable scope, read-only roles report no changes) and preserves `partial` / `blocked` / `failed`. "Done" in chat is not completion. A rejected result is re-assigned or taken over by the main agent — never trusted.
10. **Own until merged — one status read, then continue independent work.** Subscribe to every in-scope open PR at preflight. After a publish record the head SHA, launch (or keep) a `l9-watch` watcher that runs `pr_watch.py`, and take **one status read** of that PR. Continue independent work. During `board=wait`, the watch helper is the only poller and the only writer of that PR's board receipt. A receipt whose head does not match the live head, or whose age is past TTL, is `Unknown`/`wait` and must be re-probed. Do not occupy the turn with a foreground 15-second poll. The remediator still owns the terminal result until `board=merge` or a red required check. Poll workers and watchers never merge. Assigned `--kind merge` lanes run `stack_safe_merge.py --head-sha {head} --run`; exit 3 is MERGE_PENDING (the tool did not merge and its last line says why) and the lane reports it — it never retries and never tries another transport. Never finish with “re-invoke `/l9-pr-remediation` when CI turns green.” **Converge (no merge)** (`pr_fleet.py plan --no-merge`, `merge_disabled: true`; triggered by "do not merge", "no merge" or `--no-merge`): every merge lane is skipped and no merge command runs, catch-up still runs, and the end state is every open PR merge-ready — green, conflict-free, caught up and thread-clean at its final head. A PR blocked only by required checks still running is `MERGE_READY_PENDING_CI` with a watcher. Mission is `open_prs=0`, or every remaining PR green on its required checks at its final head, free of conflicts, with zero unresolved threads, and held only by merge authorization (MERGE_PENDING), never by remediation left undone.
11. **Validate suggestions against current code.** Comment snippets are not ground truth.
12. **No gate weakening / suppressions.** No `NOSONAR`, blanket noqa/type-ignore/eslint-disable, CodeQL dismissals/exclusions, skipped tests, or lowered thresholds. Narrow documented suppression only for a *proven* false positive where a code fix is less safe.
13. **SonarCloud: resolve fully, block never.** Always when `sonar-project.properties` exists, `ingest_signals.py` includes Sonar (no `--sonar` flag required), fetch the PR's issue set with the environment `SONAR_TOKEN` on every Converge, confirm each issue against the head, fix every confirmed one in the same commit, and re-query after the head is analysed. A red Sonar check is not in the required set unless `pr_board.py` says so; it never holds the train. Unfixable residue is a Deferred reply plus the issue handoff, not a stopped merge.
14. **Every conversation resolved, and replies are the only GitHub output.** A lane's only GitHub writes are its thread replies and resolutions, apart from the code push itself and `make pr`'s own title/body refresh: no summary comment, no issue comment, no ad-hoc PR comment (`reply_threads.py` posts no summary by default; `--converge` refuses `--with-summary` / `--summary-only`). Each lane replies the moment its own push lands, never waiting for other lanes, CI or result acceptance. Reply Fixed / Decided / Acknowledged / Disagreed with `reply_threads.py --converge`, which resolves **every** replied thread — any author — and refuses `deferred`. Paginate threads (`pageInfo.hasNextPage`). GitHub "a conversation must be resolved" **is** a merge blocker. A decision thread (HUMAN) is **decided by the remediator** (CANONICAL_LAW §6.2.24): choose the narrowest option consistent with repository law (withdrawing what nothing runs beats expanding policy), implement it, reply `decided` naming the decision and its reasoning (ledger field `decision`), and resolve. A thread whose fix lives in a stacked parent is fixed on its own PR by propagation, then resolved. Bots re-file on new lines after a push — those are **new** threads. Re-query after every publish and immediately before each merge.
15. **FIRST_MERGE_GATE + MERGE_NOW, not REMEDIATE_ALL.** Never force-push, rewrite history, expose tokens, or `--admin` merge. Never merge a PR `require_audit.py` holds (`findings_open`, `unknown`). Merge every other PR as soon as `pr_fleet.py` lists it in `merge_now` (oldest green prefix that will not conflict a still-open ancestor or older non-generated overlap). Order is `merge_order` from the receipt (oldest `createdAt`, parents before children). Merge **only** via `ops/autonomy/stack_safe_merge.py`: `--head-sha {head} --run` for one PR, and for several one call per base, `--batch {n}@{head} ...` without a merge queue or `--train {n} ...` with one (`merge_commands` in the plan). After a parent squash, never `gh pr update-branch` — rebase `--onto` the new base. When the only blocker is required checks **in progress**, poll until `board=merge` then merge.
16. **No invented evidence.** Do not invent check conclusions, SHAs, thread ids, or `Passed`. `{braces}` in this pack are templates until substituted from `gh` / helper / `file` output observed in this run.
17. **The board is computed, not judged.** `board=merge|fix|wait|leftover` comes from `ops/autonomy/pr_board.py` (required-check identity from branch protection ∪ rulesets ∪ required workflows; conflicted **paths**). Never author it from `mergeStateStatus` alone, from a check conclusion without the required set, or from an issue body. Every check on the head counts, required or not: a red one is a fix (fix-first, operator directive 2026-12-08) and a running one is a wait. `UNSTABLE` with no check named means GitHub has not listed the checks yet: `wait`, never "red". `leftover` is an evidenced **input**: `--human-decision` or `--unfixable-check`. Unknown telemetry degrades to `wait`, never to `merge`.
18. **Decide, don't hand off.** A HUMAN finding is decided under law 14; a `CI_PIPELINE` finding is fixed under law 4. Only an `ENVIRONMENT` fault still broken after the one venv preflight, or a change to the secret plane, branch protection or repository settings, goes to `scripts/issue_handoff.py --create` and `l9-issue-remediation`; its thread is replied `acknowledged` with that evidence and resolved. Do not ask the human to unblock. [issue-handoff.md](issue-handoff.md).
19. **Strict mode only.** Law 19 (MERGE_PENDING is the autonomous end state of a green PR without human authorization) lives in [merge-authority-strict.md](merge-authority-strict.md) and binds only when that file's load condition holds.
20. **Live before long.** Run `scripts/pr_live.py check --repo {owner}/{repo} --pr {n} --head {sha}` before every publish and before any test run of 2 minutes or more. Exit 3 = stop that PR (it merged or closed; the line says who and when). Exit 4 = re-plan (the head moved). Exit 5 = the state was not read; do not treat the PR as open.
21. **Propagate a parent fix with `scripts/stack_propagate.py`; never hand-merge layers; test layers concurrently, each with its own proof and never a suite.** `stack_propagate.py --repo {owner}/{repo} --from {n} --proves {proves.json}` merges the fix into each PR stacked on `{n}`, bottom to top, checks each layer is live and in file scope, regenerates when the merge asks for it, and runs each layer's "Proves the fix" commands at once. A layer without one is reported `left_to_ci`: its push starts its CI. It never pushes, rebases, or resolves a conflict: on exit 0 run each printed `git push` yourself, in the printed order; on any other exit read `.l9/pr/stack-propagate.json` and act on its `stop`.
22. **CI runs once: catch up only where GitHub needs it.** Every update-branch is a new head and so a new CI run, and CI runs are never duplicated (founder rule, 2026-12-24). A PR that is only behind keeps its head and its CI result. `scripts/catch_up.py --repo {owner}/{repo}` (`--pr {n}` for one PR) updates a PR only when its base requires an up-to-date head: a strict ruleset that names at least one check (`ops/autonomy/up_to_date_rule.py`, GitHub's own condition), or GitHub reporting the PR `behind`. It pins the live head (`expected_head_sha`), goes parents before children, a child only after its parent's head moved, and always merges base into head: never a child into its parent, never a PR. It skips a base with a merge queue (the queue rebuilds the merge group, `board=wait`) and a child whose parent was squash-merged (`rebase --onto`, law 15). A conflict is recorded in `.l9/pr/catch-up.json` and becomes that lane's first cycle item: `git merge origin/<base>`, every conflict resolved properly, generated files through `ops/autonomy/regen_refresh.py`, published on its own as cycle 0 before the fix cycle (`publish_cycle.py` refuses a local commit ahead of the live head). A needed catch-up needs no approval: one merge commit on top of the branch, no force-push, no rewritten history. Thread replies still post after it (Gate E accepts base merges above the cycle commit). What this gives up, stated once: a PR merged behind a moved base is first checked as combined code after the merge, by the repository's post-merge checks and Core's nightly full suite.
