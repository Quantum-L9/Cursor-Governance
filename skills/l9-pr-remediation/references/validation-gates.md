<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: validation_gates
tags: [pr, validation, enforcement, checkpoints, artifacts, makefile]
owner: igor_beylin
status: active
version: 4.1.0
updated: 2026-12-18
/L9_META -->

# Validation Gates (Enforcement Layer)

## Purpose

Prevent protocol violations with lightweight **inline** proofs at each step (logged in the cycle, not packaged as deliverables). No tarballs, run-report schemas, or issue-file bundles.

## Gate Architecture

```text
P_cmd ──→ [GATE A] ──→ ingest/classify ──→ [GATE B] ──→ fix ──→ publish_cycle.py [GATE C]
  ──→ authorize-release ──→ make pr (gate = local verify) [GATE D] ──→ [GATE E]
  ──→ reply_threads.py --push-receipt [GATE F] ──→ next PR + MERGE_NOW (remediator polls)
```

Each gate requires a specific artifact. If the artifact is missing or invalid, the agent MUST NOT proceed.

**Deterministic latch** is `scripts/gate_receipt.py --gate {A-F} --receipt {file}`. Checklists do not block. The script FAILs closed. Produce the JSON artifact, then run the latch.

## Gate A: Command surface discovered

**After `P_cmd`**

Required artifact:
```yaml
gate_registry:
  makefile: true
  public:
    verify: "make pr"          # the gate make pr runs before it pushes
    publish: "make pr"
    publish_scope_expansion: "PR_STACK=auto PR_REMEDIATE=0 make pr"   # only on a conflict with another open PR (§6.2.24)
    improve: "make improve"   # optional L4 wrapper
  leftover_workflow_run: []   # only when no Makefile exists
```

Validation:
- [ ] `verify` and `publish` are `make pr`; `publish_scope_expansion` is `PR_STACK=auto PR_REMEDIATE=0 make pr`
- [ ] No raw `git push`: `make pr` admits an open-PR update only through the publication gate's footprint and conflict check (CANONICAL_LAW §6.2.24)
- [ ] INTERNAL targets (`pr-preflight`, `precommit`, `pr-full`) are not the cached shipping verbs
- [ ] Workflow `run:` leftover is empty when a Makefile exists

**STOP if:** the agent cached `make precommit-repo` (a second run of the gate `make pr` already runs) or `OPEN_PR=0 make pr` as this skill's verbs.

Repos with no Makefile and no workflows: read the head commit's check runs (`gh api repos/{owner}/{repo}/commits/{sha}/check-runs`); if none establish CI, record `Unknown`.

## Gate B: Ingestion and Classification Complete

**After ingest + classify**

Required artifact:
```yaml
classified_findings:
  blocking: [{count}]
  actionable: [{count}]
  discussion: [{count}]
  deferred: [{count}]
  total: {integer}

execution_plan:
  cycle_scope: ["{finding-id}", ...]
  estimated_files: ["{file_path}", ...]
  local_verify_commands: ["make pr"]   # its gate, run once at publish
  makefile_targets: ["pr"]
  cited_paths: ["{file_path}", ...]
```

Validation:
- [ ] This PR's ingest covers failed CI + humans + bots + code-review agents (lazy scanners)
- [ ] Every finding has `id`, `source`, `ownership`, `disposition`, `evidence`, `root_cause` ([remediation-plan.md](remediation-plan.md))
- [ ] Every `disposition: fix` has confidence `high` or `medium` (not `Unknown`)
- [ ] If `total == 0` and CI is green: conversation-only path — skip to replies / MERGE_TRAIN, **do not** treat as “already merged”
- [ ] `cycle_scope` is non-empty **or** all dispositions are reply/defer/note
- [ ] `cited_paths` lists every finding path (verified even if the default toolchain excludes it)
- [ ] `makefile_targets` is `pr` when a Makefile exists
- [ ] No file edits have been made yet (`worktree_dirty: false` on the Gate B receipt; `gate_receipt.py` FAILs without it)

**STOP if:** Plan is incomplete — do not patch.

## Gate C: All Fixes Applied, One Commit Made

**`scripts/publish_cycle.py` is the gate.** It refuses, changing nothing, when a planned `fix` path has no change in the working tree, when a tracked path outside the plan's fix paths is dirty, when an unpublished commit already exists, or when this cycle's trailer is already on the PR. Otherwise it makes the one commit and writes `.l9/pr/cycle-{pr}.json`.

- [ ] If `cycle_scope` is reply-only: no commit — skip to Gate F (replies claim no commit)
- [ ] The commit holds exactly the plan's fix paths, with the generated message and `Remediation-Cycle:` trailer

**STOP if:** `publish_cycle.py` refused. Do the missing fix or defer it in the plan; never commit by hand.

## Gate D: The `make pr` Gate Passed (CRITICAL GATE)

**After `authorize-release` and the receipt's `publish` command, run as two tool calls**

Required artifact: the gate's own PASS receipt, never a log the agent writes.
```yaml
candidate_sha: "{published head}"
gate_receipt: {contents of .l9/pr/gate-receipt.json}   # schema l9.pr_gate_receipt.v2, head_sha
```

Validation (`gate_receipt.py --gate D`):
- [ ] `gate_receipt.schema` is `l9.pr_gate_receipt.v2` and its `head_sha` is the published head
- [ ] No `make precommit-repo` before `make pr`, no `--no-verify`, no `pre-commit --all-files`
- [ ] Remote CI is not recorded here (independent later)

**STOP if:** the gate failed on a real finding → repair it in the working tree, `publish_cycle.py --amend` (the repair joins the same unpublished commit), then `authorize-release` and `make pr` again. Hook rewrites need nothing: the gate commits them itself. After 5 gate runs, defer the problematic findings.

## Gate E: Single Commit, Single Publish

**After the push landed.** `reply_threads.py --push-receipt` runs this gate itself before posting.

Required artifact:
```yaml
cycle_receipt: {contents of .l9/pr/cycle-{pr}.json}   # from publish_cycle.py
live_head: "{the PR's head as GitHub serves it}"
pr_commits: [...]                                   # GET repos/{o}/{r}/pulls/{n}/commits
```

Validation (`gate_receipt.py --gate E`; observational, reads only):
- [ ] Exactly one commit on the PR carries `Remediation-Cycle: {repo}#{pr}/cycle-{n}`, and it is the receipt's `commit_sha`
- [ ] The live head is that commit, or the one `make pr` writer-rewrite commit directly on it
- [ ] Merge and regen commits elsewhere on the branch do not count against the cycle

**STOP if:** the head moved past the receipt (a second commit, or not pushed yet) → do not reply; re-plan that PR. Unfixable publish → issue handoff (SKILL.md law 18); continue independent PRs.

## Gate F: Review Replies Complete

**After reply + resolve**

Required artifact:
```yaml
reply_record:
  threads_total: {integer}          # required; 0 is a valid zero-obligation result; a missing total is not zero
  threads_replied: {integer}
  threads_resolved: {integer}
  human_deferred_issues: {integer}  # HUMAN Deferred only
  batch_summary_posted: true
  reply_breakdown:
    fixed: {count}
    deferred: {count}
    acknowledged: {count}
    disagreed: {count}
```

Validation:
- [ ] `threads_replied == threads_total` (every thread got a reply)
- [ ] Pagination complete (`hasNextPage` false)
- [ ] Every `github-code-quality[bot]` / Copilot thread is in that reply set
- [ ] `threads_resolved == threads_total` (every thread resolved, any author; HUMAN still resolved)
- [ ] HUMAN Deferred items have a linked issue; other defers do not require an issue
- [ ] `batch_summary_posted: true`
- [ ] Every reply follows canonical format (Format A/B/C/D)

**STOP if:** GitHub API rate limit hit → wait 60s, retry. If still failing, log partial and continue to convergence.

## Protocol Violation Detection

If at ANY point the agent:
- Commits or pushes by hand instead of `publish_cycle.py` + `make pr` → **VIOLATION: hand-publish**
- Makes more than 1 publish per cycle → **VIOLATION: multi-push**
- Commits per-finding or publishes to probe CI → **VIOLATION: not-one-and-done**
- Edits before the plan gate → **VIOLATION: patch-before-plan**
- Uses `--no-verify`, or replies `fixed` without `--push-receipt` → **VIOLATION: skipped-verify**
- Runs `make precommit-repo` before `make pr`, or `OPEN_PR=0 make pr` / `make precommit` / `--all-files` as the remediator gate → **VIOLATION: wrong-makefile-verb**
- Merges from Diagnose or emits `gh pr merge` in Diagnose YNP → **VIOLATION: diagnose-merge**
- Squash-merges a stack parent or `update-branch` after parent squash → **VIOLATION: stack-unsafe**
- Leaves threads unresolved after Step 7.5 → **VIOLATION: silent-fix**

Violations MUST be:
1. Logged in the convergence report under `protocol_violations`
2. Reported to the user
3. Used to improve the skill (feedback loop)

## Enforcement Mechanism

The agent MUST produce each gate artifact **in the response/working notes** before proceeding. The artifacts serve as:
1. **Proof of compliance** — auditable trail that the protocol was followed
2. **Self-check** — producing the artifact forces the agent to actually do the work
3. **Rollback anchor** — if something goes wrong, the artifacts show exactly where

If an artifact cannot be produced, the agent is stuck at that gate and MUST either:
- Fix the issue preventing artifact production
- Emit a `blocked` convergence status
