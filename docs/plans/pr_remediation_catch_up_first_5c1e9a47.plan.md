---
name: "l9-pr-remediation: catch-up first, fix without waiting on CI, merge-ready end state"
overview: "Make one /l9-pr-remediation run leave every open PR merge-ready as fast as possible: catch every branch up to its base first (parent before child), fix every visible finding without waiting for pending CI, give the board's BEHIND verdict an owner, align the planner's lane prompts with skill 6.1.0, and add a no-merge Converge mode so an operator never has to hand-word DO NOT MERGE."
todos:
  - id: T1
    content: "Create catch_up.py: read .l9/pr/fleet.json, order PRs topologically by stack_edges (parents first), select every PR whose base compare shows behind_by>0, skip merge-queue bases (board=wait doctrine) and children of a squash-merged parent, call PUT pulls/{n}/update-branch with expected_head_sha, wait for the head to move before updating its children, classify 422 'merge conflict' as conflicted (lane input) and write .l9/pr/catch-up.json {updated, conflicted, skipped(reason), new_heads}. --dry-run prints the order only. REST only, no force, no merge of any PR."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Tests for catch_up.py with a fake gh transport: stack order parent-before-child, expected_head_sha pinned, 422 conflict classified, queue base skipped, squash-orphan child skipped, child waits for parent head move, receipt shape."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "pr_board.py: on non-queue BEHIND keep board=fix but add verdict fields catch_up=true and owner='skills/l9-pr-remediation/scripts/catch_up.py'; rewrite the reason to name the owner. Queue BEHIND stays wait. Extend test_pr_board.py."
    status: pending
    phase: execute
    depends_on: []
  - id: T4
    content: "pr_fleet.py: rewrite the remediate objective to skill 6.1.0 (catch-up already done or conflict listed -> merge origin/<base> and resolve as cycle item; publish_cycle.py; l4_local.py begin if not begun, then authorize-release; make pr; reply_threads.py --converge --push-receipt; do not wait for pending CI before fixing); drop 'Never merge origin/main into this branch'; keep 'never merge the PR, never force-push'. Add waves.catch_up (ordered) and a --no-merge flag that empties waves.merge and records merge_disabled=true. Update test_pr_fleet.py:459-461 and :692-699 to the new contract."
    status: pending
    phase: execute
    depends_on: [T3]
  - id: T5
    content: "regen_refresh.py: add Regenerator 'adr-identity' owning docs/decisions/README.md, command ops/scripts/validate_adr_identity.py --write, validator ops/scripts/validate_adr_identity.py; test that a conflict on that path is now owned instead of refused."
    status: pending
    phase: execute
    depends_on: []
  - id: T6
    content: "Skill doctrine: SKILL.md intent table gains 'Converge (no merge)' (triggers: do not merge / no merge / --no-merge) that runs catch-up and remediation and skips every merge lane; deterministic-owner row for catch_up.py. hot-path.md: new step 0.5 CATCH_UP (after the plan, before wave 1; conflicts become each lane's first cycle item) and a no-CI-wait rule: fix from current evidence, never hold a fix for a pending check; a PR whose only blocker is pending required checks is MERGE_READY_PENDING_CI with a watcher. converge-laws.md: law 8 limits 'never merge main' to fixing a failing check; new law 22 catch-up first, parent before child, merge base into head (never child into parent, never the PR); law 10 no-merge end state. generated-heal.md:17 and run-contract.md wording; fleet-waves.md catch_up lane, subscription-refusal fallback (watcher lanes own observation) and agent-type fallback (general-purpose with the verbatim --prompt); defaults-and-failures.md keys catch_up_first, ci_wait: never, merge_mode. MANIFEST.yaml converge tools list catch_up.py. Bump pack version 6.2.0."
    status: pending
    phase: execute
    depends_on: [T1, T3, T4]
  - id: T7
    content: "activation_cases.json: add no-merge intent cases; self_test.py wiring for catch_up.py if the self test enumerates scripts."
    status: pending
    phase: execute
    depends_on: [T6]
  - id: T9
    content: "protocol.published_head_matches: also accept a live head that descends from the cycle commit through base-merge commits only (each later commit is a merge whose non-first parent is reachable from origin/<base>, and it brings no change to the PR's own files), so a catch-up after the fix (operator update-branch or make pr push recovery) no longer blocks reply_threads.py --converge. Seen on #2198 (head 3fb16aae over cycle commit 0a85d8be). Add tests in test_reply_threads_push_receipt.py."
    status: pending
    phase: execute
    depends_on: []
  - id: T8
    content: "Regenerate companions with ops/scripts/sync_generated_artifacts.py (skill description/version -> skill registries) and commit them in the same change."
    status: pending
    phase: execute
    depends_on: [T6]
  - id: T10
    content: "Replies-only GitHub output: reply_threads.py posts no batch summary by default (_outgoing_texts / _post_summary reached only with an explicit operator --with-summary or --summary-only, both refused under --converge); review-replies.md drops rule 5 and the Batch Summary Comment section and its checklist item; converge-laws law 14 and hot-path step 8 say a lane's only GitHub writes are thread replies and resolutions (plus the code push and make pr's own title/body refresh), no issue or ad-hoc PR comment. Tests in test_reply_threads_converge.py prove a Converge run posts no issue comment."
    status: pending
    phase: execute
    depends_on: [T9]
  - id: T11
    content: "Reply per lane at once: hot-path step 8 and fleet-waves say each lane replies to and resolves its PR's threads immediately after its own make pr push lands, never waiting for other lanes, CI or result acceptance, and the parent never batches replies across lanes; convergence-loop.md states result acceptance comes after the lane replied and never gates it."
    status: pending
    phase: execute
    depends_on: [T10]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: l9-pr-remediation: catch-up first, fix without waiting on CI, merge-ready end state

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state_f66b7d89.plan.md`
> **Law:** executable only when baseline matches, capability probes pass, invariants match, and envelope is respected. Markdown completeness alone is insufficient.

## Execute via Cursor Build

Press **Build**. Plan on the current workspace. Execute on the unique open-PR chain tip.

- If any open PR exists: **never** branch from `origin/main`. Start from the unique chain tip (`PR_STACK=auto`). Use `agent_worktree_start.sh` when this checkout is not already that tip. Sibling open-PR chains fail closed.
- If the board is empty: `origin/main` is allowed.
- Do not run `make campaign`.
- Do not admit a Program Lock or Controller lease.
- Do not write `Lock: origin/main = <sha>`.
- Do not open a new worktree from tip as a **planning** requirement.
- After Build todos complete: scoped-commit (pathspecs), `l4_local.py authorize-release`, then `PR_STACK=auto PR_REMEDIATE=0 make pr`. Do not skip `make pr`.
- The finish reply **must** display the opened PR URL as proof. Without that URL the Build is incomplete.

## Metadata

| Field | Value |
|-------|-------|
| plan_id | `plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| name | l9-pr-remediation: catch-up first, fix without waiting on CI, merge-ready end state |
| overview | Make one /l9-pr-remediation run leave every open PR merge-ready as fast as possible: catch every branch up to its base first (parent before child), fix every visible finding without waiting for pending CI, give the board's BEHIND verdict an owner, align the planner's lane prompts with skill 6.1.0, and add a no-merge Converge mode so an operator never has to hand-word DO NOT MERGE. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U3 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-19T00:19:05+00:00 |
| updated_at | 2026-12-19T00:19:05+00:00 |
| depth | `deep` |
| estimate | 1 PR, about half a day |

## Architect framing

| Field | Value |
|-------|-------|
| planning_ssot | validated PLAN_DOCUMENT JSON (`validate_plan_document.py`) |
| plan_class | `bounded_execution_contract` — PLAN_DOCUMENT mode `plan` |
| redesign_allowed | `false` |
| follow_on_schema_evolution_separate | `true` |
| framing_notes | Execute via Cursor Build; stacked make pr if any open PR exists; no redesign unless plan_class requires it |

## Immutable baseline

| Field | Value |
|-------|-------|
| captured_at | `2026-12-19T00:19:05+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/home/user/Cursor-Governance` |
| branch | `claude-code-mobile/amazing-ramanujan-k8cocg` |
| commit_sha | `60f50062162ec4b5d0ba692bf88f03414c1fbc67` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Make one /l9-pr-remediation run leave every open PR merge-ready as fast as possible: catch every branch up to its base first (parent before child), fix every visible finding without waiting for pending CI, give the board's BEHIND verdict an owner, align the planner's lane prompts with skill 6.1.0, and add a no-merge Converge mode so an operator never has to hand-word DO NOT MERGE.

### Scope in

- new skills/l9-pr-remediation/scripts/catch_up.py and its tests
- ops/autonomy/pr_board.py BEHIND verdict field
- ops/autonomy/pr_fleet.py remediate objective text, catch_up wave, --no-merge
- ops/autonomy/regen_refresh.py ADR index regenerator
- l9-pr-remediation SKILL.md, runtime/MANIFEST.yaml, references (converge-laws, hot-path, run-contract, fleet-waves, generated-heal, defaults-and-failures), scripts/activation_cases.json
- generated skill registries regenerated as companions
- skills/l9-pr-remediation/scripts/protocol.py published_head_matches
- skills/l9-pr-remediation/scripts/reply_threads.py summary default and references review-replies.md, convergence-loop.md (replies-only, per-lane)

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | catch_up.py updates every behind PR on a non-queue base in stack order (parent before child), pinned to the live head, and writes .l9/pr/catch-up.json; proven by V1 | `quality_gate` | V1: `python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py` → PASS | `true` |
| SP-02 | pr_board.py marks a BEHIND verdict with catch_up=true and names catch_up.py as its owner; proven by V2 | `quality_gate` | V2: `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py` → PASS | `true` |
| SP-03 | pr_fleet.py lane prompts name publish_cycle.py then l4_local.py begin/authorize-release then make pr, carry no 'Never merge origin/main into this branch' line, and the fleet receipt carries a catch_up wave and merge_disabled under --no-merge; proven by V3 | `quality_gate` | V3: `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py` → PASS; V9: `python3 ops/autonomy/pr_fleet.py plan --repo Quantum-L9/Cursor-Governance --board --no-merge --json --no-receipt` → output carries merge_disabled: true and a waves.catch_up list; no merge lane | `true` |
| SP-04 | regen_refresh.py owns docs/decisions/README.md through validate_adr_identity.py --write; proven by V4 | `quality_gate` | V4: `python3 -m pytest -q tests/ops/autonomy/test_regen_refresh.py` → PASS | `true` |
| SP-05 | the pack self_test, runtime manifest test and activation cases pass with the new catch-up step, the no-CI-wait law and the no-merge intent; proven by V5 | `quality_gate` | V5: `python3 skills/l9-pr-remediation/scripts/self_test.py && python3 -m pytest -q tests/skills/l9_pr_remediation/test_runtime_manifest.py` → PASS | `true` |
| SP-06 | the make pr gate passes on the changed files; proven by V6 | `quality_gate` | V6: `.pre-commit-config.yaml via the make pr gate` → PASS | `true` |
| SP-07 | reply_threads.py --converge accepts a live head that is the cycle commit plus base-merge commits only; proven by V7 | `quality_gate` | V7: `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py` → PASS | `true` |
| SP-08 | reply_threads.py --converge posts thread replies and resolutions only, no summary or issue comment, and the doctrine says replies are each lane's only GitHub output; proven by V8 | `quality_gate` | V8: `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_converge.py` → PASS | `true` |
| SP-09 | each lane replies the moment its own push lands, and pr_fleet.py plan --no-merge against the live repository reports merge_disabled: true with a catch_up wave; proven by V9 | `quality_gate` | V9: `python3 ops/autonomy/pr_fleet.py plan --repo Quantum-L9/Cursor-Governance --board --no-merge --json --no-receipt` → output carries merge_disabled: true and a waves.catch_up list; no merge lane | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| source_ref | `plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind workspace /home/user/Cursor-Governance on branch claude-code-mobile/amazing-ramanujan-k8cocg fast-forwarded to origin/main aec0a66, clean tree` | HEAD == origin/main, git status clean | `true` |
| P1 | pre-validation (status `passed`) | `read anchors: pr_board.py:1195-1241 (BEHIND -> fix, queue -> wait), pr_fleet.py:1210-1224 (stale remediate objective), pr_fleet.py:280-298 (stack_edges), regen_refresh.py:89-122 (REGENERATORS), tests/ops/autonomy/test_pr_fleet.py:459-461 (asserts stale wording)` | every anchor exists at origin/main | `true` |
| P2 | pre-validation (status `passed`) | `hook catalog .pre-commit-config.yaml and the make pr gate are the verification surface` | named | `true` |
| P3 | pre-validation (status `passed`) | `live-run evidence 2026-12-18: lanes for #2139 and #2170 stopped at board=fix BEHIND with no owner; update-branch by REST caught up 9 PRs; #2160 and #2219 returned 422 merge conflict; #2189 base was retargeted mid-run from a non-PR branch onto #2201's head` | recorded | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `ops/autonomy/pr_fleet.py`, `ops/autonomy/regen_refresh.py`, `tests/ops/autonomy/`, `tests/skills/l9_pr_remediation/`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`
- **write_deny:** `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_regen_refresh.py tests/skills/l9_pr_remediation/test_runtime_manifest.py tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py tests/skills/l9_pr_remediation/test_reply_threads_converge.py`, `python3 skills/l9-pr-remediation/scripts/self_test.py`, `.pre-commit-config.yaml`, `python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py`, `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py`, `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py`, `python3 -m pytest -q tests/ops/autonomy/test_regen_refresh.py`, `python3 skills/l9-pr-remediation/scripts/self_test.py && python3 -m pytest -q tests/skills/l9_pr_remediation/test_runtime_manifest.py`, `.pre-commit-config.yaml via the make pr gate`, `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py`, `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_converge.py`, `python3 ops/autonomy/pr_fleet.py plan --repo Quantum-L9/Cursor-Governance --board --no-merge --json --no-receipt`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `api.github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- one merge executor: stack_safe_merge.py --run
- no force-push, no history rewrite, never merge a PR in no-merge mode
- merge-queue BEHIND is wait
- post-squash child uses rebase --onto, never update-branch
- one commit per cycle via publish_cycle.py, publish via make pr

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/catch_up.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- tests/skills/l9_pr_remediation/test_catch_up.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/pr_board.py tests/ops/autonomy/test_pr_board.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/pr_fleet.py tests/ops/autonomy/test_pr_fleet.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/regen_refresh.py tests/ops/autonomy/test_regen_refresh.py` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/SKILL.md skills/l9-pr-remediation/runtime/MANIFEST.yaml skills/l9-pr-remediation/references/hot-path.md skills/l9-pr-remediation/references/converge-laws.md skills/l9-pr-remediation/references/run-contract.md skills/l9-pr-remediation/references/fleet-waves.md skills/l9-pr-remediation/references/generated-heal.md skills/l9-pr-remediation/references/defaults-and-failures.md` | `false` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/activation_cases.json skills/l9-pr-remediation/scripts/self_test.py` | `false` |
| T9 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/protocol.py skills/l9-pr-remediation/scripts/reply_threads.py tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py` | `false` |
| T8 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/generated/skill-registry.json environment/agents/adapters/claude-code/generated/skill-registry.json` | `false` |
| T10 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/reply_threads.py skills/l9-pr-remediation/references/review-replies.md skills/l9-pr-remediation/references/converge-laws.md skills/l9-pr-remediation/references/hot-path.md tests/skills/l9_pr_remediation/test_reply_threads_converge.py` | `false` |
| T11 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/references/hot-path.md skills/l9-pr-remediation/references/fleet-waves.md skills/l9-pr-remediation/references/convergence-loop.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `skills/l9-pr-remediation/scripts` | `control_plane` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T2 | `tests/skills/l9_pr_remediation` | `assurance` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T3 | `repository root` | `control_plane` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T4 | `repository root` | `control_plane` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T5 | `repository root` | `ops` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T6 | `skills/l9-pr-remediation` | `docs` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T7 | `skills/l9-pr-remediation/scripts` | `assurance` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T9 | `repository root` | `control_plane` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T8 | `repository root` | `ops` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T10 | `repository root` | `control_plane` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T11 | `skills/l9-pr-remediation/references` | `control_plane` | `one merge executor: stack_safe_merge.py --run`, `no force-push, no history rewrite, never merge a PR in no-merge mode`, `merge-queue BEHIND is wait`, `post-squash child uses rebase --onto, never update-branch`, `one commit per cycle via publish_cycle.py, publish via make pr` | `ops/autonomy/merge_gate.py`, `ops/autonomy/stack_safe_merge.py`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| source_execution_ref | `plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (pytest test_catch_up.py and test_pr_board.py PASS) → fix catch_up ordering or verdict fields before touching the planner; C2 fails (pytest test_pr_fleet.py and test_regen_refresh.py PASS; grep finds no 'Never merge origin/main into' in pr_fleet.py) → stop and repair the planner contract; C3 fails (self_test.py, validate_skill_pack.py, test_runtime_manifest.py PASS and make pr gate PASS) → block publication |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the single PR; catch-up commits on PR branches are ordinary merge commits and need no rollback |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_regen_refresh.py tests/skills/l9_pr_remediation/test_runtime_manifest.py tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py tests/skills/l9_pr_remediation/test_reply_threads_converge.py`
- re-run `python3 skills/l9-pr-remediation/scripts/self_test.py`
- re-run `.pre-commit-config.yaml`
- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_regen_refresh.py`
- re-run `python3 skills/l9-pr-remediation/scripts/self_test.py && python3 -m pytest -q tests/skills/l9_pr_remediation/test_runtime_manifest.py`
- re-run `.pre-commit-config.yaml via the make pr gate`
- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py`
- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_converge.py`
- re-run `python3 ops/autonomy/pr_fleet.py plan --repo Quantum-L9/Cursor-Governance --board --no-merge --json --no-receipt`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `medium` — highest todo risk across 11 todo(s) |
| uncertainty | `medium` — 3 unknown(s), 0 blocking |
| blast_radius | `medium` — every open PR's head moves once per run and CI re-runs on all of them; a wrong stack order would merge a stale parent into a child |
| architectural_boundaries_crossed | `skill pack <-> ops/autonomy deterministic owners` |
| external_systems_touched | `GitHub REST pulls/{n}/update-branch` |
| migration_required | `false` |
| unknown_dependency_count | `3` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Not activated — PLAN_DOCUMENT declares no irreversible or external write.

## Regeneration extinguishment *(optional — retirement/deprecation)*

Not activated — PLAN_DOCUMENT declares no retirement or deprecation.

## Execution DAG

`schema_ref:` `canonical.schema.dependency_topology.v1`
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Create catch_up.py: read .l9/pr/fleet.json, order PRs topologically by stack_edges (parents first), select every PR whose base compare shows behind_by>0, skip merge-queue bases (board=wait doctrine) and children of a squash-merged parent, call PUT pulls/{n}/update-branch with expected_head_sha, wait for the head to move before updating its children, classify 422 'merge conflict' as conflicted (lane input) and write .l9/pr/catch-up.json {updated, conflicted, skipped(reason), new_heads}. --dry-run prints the order only. REST only, no force, no merge of any PR. | Cursor Build agent | `medium` | M | `[]` | `skills/l9-pr-remediation/scripts/catch_up.py` |
| T2 | Tests for catch_up.py with a fake gh transport: stack order parent-before-child, expected_head_sha pinned, 422 conflict classified, queue base skipped, squash-orphan child skipped, child waits for parent head move, receipt shape. | Cursor Build agent | `low` | M | `[T1]` | `tests/skills/l9_pr_remediation/test_catch_up.py` |
| T3 | pr_board.py: on non-queue BEHIND keep board=fix but add verdict fields catch_up=true and owner='skills/l9-pr-remediation/scripts/catch_up.py'; rewrite the reason to name the owner. Queue BEHIND stays wait. Extend test_pr_board.py. | Cursor Build agent | `medium` | S | `[]` | `ops/autonomy/pr_board.py`, `tests/ops/autonomy/test_pr_board.py` |
| T4 | pr_fleet.py: rewrite the remediate objective to skill 6.1.0 (catch-up already done or conflict listed -> merge origin/<base> and resolve as cycle item; publish_cycle.py; l4_local.py begin if not begun, then authorize-release; make pr; reply_threads.py --converge --push-receipt; do not wait for pending CI before fixing); drop 'Never merge origin/main into this branch'; keep 'never merge the PR, never force-push'. Add waves.catch_up (ordered) and a --no-merge flag that empties waves.merge and records merge_disabled=true. Update test_pr_fleet.py:459-461 and :692-699 to the new contract. | Cursor Build agent | `medium` | M | `[T3]` | `ops/autonomy/pr_fleet.py`, `tests/ops/autonomy/test_pr_fleet.py` |
| T5 | regen_refresh.py: add Regenerator 'adr-identity' owning docs/decisions/README.md, command ops/scripts/validate_adr_identity.py --write, validator ops/scripts/validate_adr_identity.py; test that a conflict on that path is now owned instead of refused. | Cursor Build agent | `medium` | S | `[]` | `ops/autonomy/regen_refresh.py`, `tests/ops/autonomy/test_regen_refresh.py` |
| T6 | Skill doctrine: SKILL.md intent table gains 'Converge (no merge)' (triggers: do not merge / no merge / --no-merge) that runs catch-up and remediation and skips every merge lane; deterministic-owner row for catch_up.py. hot-path.md: new step 0.5 CATCH_UP (after the plan, before wave 1; conflicts become each lane's first cycle item) and a no-CI-wait rule: fix from current evidence, never hold a fix for a pending check; a PR whose only blocker is pending required checks is MERGE_READY_PENDING_CI with a watcher. converge-laws.md: law 8 limits 'never merge main' to fixing a failing check; new law 22 catch-up first, parent before child, merge base into head (never child into parent, never the PR); law 10 no-merge end state. generated-heal.md:17 and run-contract.md wording; fleet-waves.md catch_up lane, subscription-refusal fallback (watcher lanes own observation) and agent-type fallback (general-purpose with the verbatim --prompt); defaults-and-failures.md keys catch_up_first, ci_wait: never, merge_mode. MANIFEST.yaml converge tools list catch_up.py. Bump pack version 6.2.0. | Cursor Build agent | `medium` | M | `[T1, T3, T4]` | `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/runtime/MANIFEST.yaml`, `skills/l9-pr-remediation/references/hot-path.md`, `skills/l9-pr-remediation/references/converge-laws.md`, `skills/l9-pr-remediation/references/run-contract.md`, `skills/l9-pr-remediation/references/fleet-waves.md`, `skills/l9-pr-remediation/references/generated-heal.md`, `skills/l9-pr-remediation/references/defaults-and-failures.md` |
| T7 | activation_cases.json: add no-merge intent cases; self_test.py wiring for catch_up.py if the self test enumerates scripts. | Cursor Build agent | `low` | S | `[T6]` | `skills/l9-pr-remediation/scripts/activation_cases.json`, `skills/l9-pr-remediation/scripts/self_test.py` |
| T9 | protocol.published_head_matches: also accept a live head that descends from the cycle commit through base-merge commits only (each later commit is a merge whose non-first parent is reachable from origin/<base>, and it brings no change to the PR's own files), so a catch-up after the fix (operator update-branch or make pr push recovery) no longer blocks reply_threads.py --converge. Seen on #2198 (head 3fb16aae over cycle commit 0a85d8be). Add tests in test_reply_threads_push_receipt.py. | Cursor Build agent | `medium` | S | `[]` | `skills/l9-pr-remediation/scripts/protocol.py`, `skills/l9-pr-remediation/scripts/reply_threads.py`, `tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py` |
| T8 | Regenerate companions with ops/scripts/sync_generated_artifacts.py (skill description/version -> skill registries) and commit them in the same change. | Cursor Build agent | `low` | S | `[T6]` | `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json` |
| T10 | Replies-only GitHub output: reply_threads.py posts no batch summary by default (_outgoing_texts / _post_summary reached only with an explicit operator --with-summary or --summary-only, both refused under --converge); review-replies.md drops rule 5 and the Batch Summary Comment section and its checklist item; converge-laws law 14 and hot-path step 8 say a lane's only GitHub writes are thread replies and resolutions (plus the code push and make pr's own title/body refresh), no issue or ad-hoc PR comment. Tests in test_reply_threads_converge.py prove a Converge run posts no issue comment. | Cursor Build agent | `low` | S | `[T9]` | `skills/l9-pr-remediation/scripts/reply_threads.py`, `skills/l9-pr-remediation/references/review-replies.md`, `skills/l9-pr-remediation/references/converge-laws.md`, `skills/l9-pr-remediation/references/hot-path.md`, `tests/skills/l9_pr_remediation/test_reply_threads_converge.py` |
| T11 | Reply per lane at once: hot-path step 8 and fleet-waves say each lane replies to and resolves its PR's threads immediately after its own make pr push lands, never waiting for other lanes, CI or result acceptance, and the parent never batches replies across lanes; convergence-loop.md states result acceptance comes after the lane replied and never gates it. | Cursor Build agent | `low` | S | `[T10]` | `skills/l9-pr-remediation/references/hot-path.md`, `skills/l9-pr-remediation/references/fleet-waves.md`, `skills/l9-pr-remediation/references/convergence-loop.md` |

**Critical path:** T3 → T4 → T1 → T6 → T8

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | catch_up.py and the board owner field exist with tests green | planner wiring |
| M2 | pr_fleet.py prompts and waves match skill 6.2.0; ADR index regenerator owned | doctrine edit |
| M3 | skill doctrine, activation cases and generated companions committed; make pr gate PASS | publication |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | pytest test_catch_up.py and test_pr_board.py PASS | fix catch_up ordering or verdict fields before touching the planner |
| C2 | M2 | pytest test_pr_fleet.py and test_regen_refresh.py PASS; grep finds no 'Never merge origin/main into' in pr_fleet.py | stop and repair the planner contract |
| C3 | M3 | self_test.py, validate_skill_pack.py, test_runtime_manifest.py PASS and make pr gate PASS | block publication |

### Leverage

- **Ranked todos:** `T1`, `T4`, `T9`, `T10`, `T11`, `T3`, `T5`, `T6`, `T7`, `T8`, `T2`
- **Shared causes:** board verdict BEHIND has no executing owner; planner prompt drifted from skill 6.1.0; operator intent 'do not merge' had no modelled mode; lanes produced GitHub output beyond thread replies, and held replies until other lanes finished
- **Deletions / consolidations:** remove 'Never merge origin/main into this branch' from lane prompts; remove make precommit-repo and raw git push from the remediate objective; remove the batch summary comment from the default reply path and from review-replies.md

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| skills/l9-pr-remediation SKILL.md and references | `update` | `T6`, `T10`, `T11` | — |
| AGENTS.md | `n_a` | — | publication path, merge authority and the root operating contract are unchanged; append-only root file not needed |
| CANONICAL_LAW.md | `n_a` | — | branch catch-up is an existing reversible push (§6.2.4 advancing an open PR); merge authority §6.2.16 unchanged |
| rules/48-make-pr-remediation.mdc | `n_a` | — | no change to the make pr finish path |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py` | PASS | `passed` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py` | PASS | `passed` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py` | PASS | `passed` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_regen_refresh.py` | PASS | `passed` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `python3 skills/l9-pr-remediation/scripts/self_test.py && python3 -m pytest -q tests/skills/l9_pr_remediation/test_runtime_manifest.py` | PASS | `passed` |
| E-V6 | SP-06 | `quality_gate_evidence` | command | `.pre-commit-config.yaml via the make pr gate` | PASS | `not_run` |
| E-V7 | SP-07 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py` | PASS | `passed` |
| E-V8 | SP-08 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_converge.py` | PASS | `passed` |
| E-V9 | SP-03, SP-09 | `quality_gate_evidence` | command | `python3 ops/autonomy/pr_fleet.py plan --repo Quantum-L9/Cursor-Governance --board --no-merge --json --no-receipt` | output carries merge_disabled: true and a waves.catch_up list; no merge lane | `passed` |

## Stress and disconfirm

### Disconfirming cases

- Does update-branch on a child whose parent was squash-merged corrupt the child? (excluded by T1; existing rebase --onto rule kept)
- Can catch-up move a head under a running lane and make its publish fail? (catch-up runs before wave 1; a later move is a re-plan, and lanes fast-forward rather than report blocked)
- Does fixing before CI finishes create a second cycle when CI later fails? (max_cycles 3 kept; the fix uses existing failed-run logs, and a new failure is a new signal)
- Would a merge commit from base trip publish_cycle.py's 'unpublished commit' refusal for a conflicted PR? (unknown U1)
- Does catching up dependabot branches fight dependabot's own rebase? (accepted: dependabot rebases only on demand; update-branch adds a merge commit)

### Assumption failure conditions

- branch protection on main rejects update-branch merge commits
- the session gateway refuses PUT pulls/{n}/update-branch (observed allowed 2026-12-18)

### Blast radius notes

- every open PR's head moves once per run and CI re-runs on all of them; a wrong stack order would merge a stale parent into a child

### Rollback constraints

- revert the single PR; catch-up commits on PR branches are ordinary merge commits and need no rollback

### Risks

| risk | mitigation |
|------|------------|
| catch-up of a conflicted branch needs a local merge commit that publish_cycle.py may refuse | U1 probe before T6; if refused, catch-up conflict resolution publishes as its own cycle 0 through make pr |
| the make pr footprint check calls base files brought in by a catch-up merge out-of-scope (seen on #2160) | U2 probe; publish from the governance Makefile (make -C $GOV pr WS=<worktree>) as #2160 did, and record the result |
| base retargeted mid-run (#2189) leaves the fleet receipt stale | catch_up.py reads live base refs and re-plans when the fingerprint changes |

## Out of scope

- merge authority, merge_gate.py, stack_safe_merge.py and ops/config/merge-authority.json (unchanged)
- the post-squash child rule (rebase --onto) and the merge-queue BEHIND=wait rule (unchanged)
- force-push, history rewrite, branch protection or ruleset changes
- a Claude agent-type projection for l9-pr-remediation (recorded as unknown U3, separate follow-up)
- remediating the currently open PRs (the live run continues independently)
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| source_ref | `plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1` |
| current_state | `draft` |
| implementation_ready | `false` |

### Gates

- **executable_when:**
  - baseline locked + reverified
  - blocking capability probes pass
  - DAG acyclic
  - envelope + side-effect matrix complete for mutate todos
  - no blocking unknowns
- **complete_when:**
  - all blocking success-property evidence `passed`
  - rollback contract still valid / unused-or-verified
  - out_of_scope respected (diff hygiene)
- **blocking_conditions:**
  - `preflight_blocked`
  - envelope breach
  - baseline drift
  - failed blocking property

### Evidence

- **required_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6, E-V7, E-V8, E-V9
- **observed_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V7, E-V8, E-V9
- **missing_evidence:** E-V6

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Does publish_cycle.py accept a pre-existing local merge-from-base commit ahead of the fix commit? — whether conflict catch-up rides in the same cycle or as cycle 0. Probe result: probed 2026-12-19 by reading publish_cycle.py run(): it refuses when local HEAD is not the PR's live head, so a local merge-from-base commit ahead of the fix is refused as an unpublished commit; a conflicted catch-up publishes alone as cycle 0, then the fix cycle runs, and replies follow T9 | `probe` |
| `unknown` | U2 | Does the make pr footprint check treat base-merge files as PR footprint? — whether conflicted catch-up can publish with plain make pr. Probe result: probed 2026-12-19 by reading first_publication_gate._scope_expanding_files/_authored_files: current main filters files integrated from origin/main and counts only a merge's --cc conflict-resolution hunks as authored, so a catch-up merge is not scope expansion under the current gate; an old branch's own copy lacked this, so cycle 0 publishes through make -C $HOME/.cursor-governance pr WS=<worktree> | `probe` |
| `unknown` | U3 | Can the Claude Code web surface be given an l9-pr-remediation agent type from environment/agents/adapters/claude-code? — whether the general-purpose fallback stays permanent | `accept_bounded` |
| `open_blocker` | stop_reason | implemented T1-T11 on the branch; U1 and U2 probed and recorded; U3 is a follow-up | planning convergence `partial` |

### Next

| Field | Value |
|-------|-------|
| next_convergence_gate | `executable_when` |
| minimum_safe_next_action | When law holds and status=`executable`, press **Build**, stack if any open PR exists (`PR_STACK=auto`), then `make pr` and display the PR URL — do not free-form execute |
| execute_via | Cursor Build; stacked PR if any open PR exists; display PR URL |
| next_skill | Build then stacked make pr |
| broader_work_requires_separate_contract | `true` |

---

## Machine stub (optional YAML instance seed)

Projected from PLAN_DOCUMENT; keep in sync with the sections above.

```yaml
schema_id: "canonical.schema.plan_document.v1"
schema_version: "1.0.0"
metadata:
  plan_id: "plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1"
  name: "l9-pr-remediation: catch-up first, fix without waiting on CI, merge-ready end state"
  overview: "Make one /l9-pr-remediation run leave every open PR merge-ready as fast as possible: catch every branch up to its base first (parent before child), fix every visible finding without waiting for pending CI, give the board's BEHIND verdict an owner, align the planner's lane prompts with skill 6.1.0, and add a no-merge Converge mode so an operator never has to hand-word DO NOT MERGE."
  status: "draft"
  is_project: false
  owner: "igor_beylin"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/Cursor-Governance"
  commit_sha: "60f50062162ec4b5d0ba692bf88f03414c1fbc67"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Make one /l9-pr-remediation run leave every open PR merge-ready as fast as possible: catch every branch up to its base first (parent before child), fix every visible finding without waiting for pending CI, give the board's BEHIND verdict an owner, align the planner's lane prompts with skill 6.1.0, and add a no-merge Converge mode so an operator never has to hand-word DO NOT MERGE."
  success_properties:
    - id: "SP-01"
      property: "catch_up.py updates every behind PR on a non-queue base in stack order (parent before child), pinned to the live head, and writes .l9/pr/catch-up.json; proven by V1"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "pr_board.py marks a BEHIND verdict with catch_up=true and names catch_up.py as its owner; proven by V2"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "pr_fleet.py lane prompts name publish_cycle.py then l4_local.py begin/authorize-release then make pr, carry no 'Never merge origin/main into this branch' line, and the fleet receipt carries a catch_up wave and merge_disabled under --no-merge; proven by V3"
      evidence_type: "quality_gate"
      proof: ["V3", "V9"]
      blocking: true
    - id: "SP-04"
      property: "regen_refresh.py owns docs/decisions/README.md through validate_adr_identity.py --write; proven by V4"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "the pack self_test, runtime manifest test and activation cases pass with the new catch-up step, the no-CI-wait law and the no-merge intent; proven by V5"
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
    - id: "SP-06"
      property: "the make pr gate passes on the changed files; proven by V6"
      evidence_type: "quality_gate"
      proof: ["V6"]
      blocking: true
    - id: "SP-07"
      property: "reply_threads.py --converge accepts a live head that is the cycle commit plus base-merge commits only; proven by V7"
      evidence_type: "quality_gate"
      proof: ["V7"]
      blocking: true
    - id: "SP-08"
      property: "reply_threads.py --converge posts thread replies and resolutions only, no summary or issue comment, and the doctrine says replies are each lane's only GitHub output; proven by V8"
      evidence_type: "quality_gate"
      proof: ["V8"]
      blocking: true
    - id: "SP-09"
      property: "each lane replies the moment its own push lands, and pr_fleet.py plan --no-merge against the live repository reports merge_disabled: true with a catch_up wave; proven by V9"
      evidence_type: "quality_gate"
      proof: ["V9"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-pr-remediation/", "ops/autonomy/pr_board.py", "ops/autonomy/pr_fleet.py", "ops/autonomy/regen_refresh.py", "tests/ops/autonomy/", "tests/skills/l9_pr_remediation/", "ops/generated/skill-registry.json", "environment/agents/adapters/claude-code/generated/skill-registry.json"]
    write_deny: ["ops/autonomy/merge_gate.py", "ops/autonomy/stack_safe_merge.py", "ops/config/merge-authority.json", "CANONICAL_LAW.md", "AGENTS.md", ".github/workflows/"]
  commands:
    allow: ["python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_regen_refresh.py tests/skills/l9_pr_remediation/test_runtime_manifest.py tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py tests/skills/l9_pr_remediation/test_reply_threads_converge.py", "python3 skills/l9-pr-remediation/scripts/self_test.py", ".pre-commit-config.yaml", "python3 -m pytest -q tests/skills/l9_pr_remediation/test_catch_up.py", "python3 -m pytest -q tests/ops/autonomy/test_pr_board.py", "python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py", "python3 -m pytest -q tests/ops/autonomy/test_regen_refresh.py", "python3 skills/l9-pr-remediation/scripts/self_test.py && python3 -m pytest -q tests/skills/l9_pr_remediation/test_runtime_manifest.py", ".pre-commit-config.yaml via the make pr gate", "python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_push_receipt.py", "python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_converge.py", "python3 ops/autonomy/pr_fleet.py plan --repo Quantum-L9/Cursor-Governance --board --no-merge --json --no-receipt"]
  network:
    mode: "named_services_only"
  secrets:
    access: "none"
    redaction_required: true
  autonomous_merge: false
side_effects_and_idempotency:
  - todo_id: "T1"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T2"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T3"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T4"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T5"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T6"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T7"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T9"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T8"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T10"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T11"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1"
dependency_topology_ref: "dag.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5", "E-V6", "E-V7", "E-V8", "E-V9"]
stress_and_disconfirm:
  disconfirming_cases: ["Does update-branch on a child whose parent was squash-merged corrupt the child? (excluded by T1; existing rebase --onto rule kept)", "Can catch-up move a head under a running lane and make its publish fail? (catch-up runs before wave 1; a later move is a re-plan, and lanes fast-forward rather than report blocked)", "Does fixing before CI finishes create a second cycle when CI later fails? (max_cycles 3 kept; the fix uses existing failed-run logs, and a new failure is a new signal)", "Would a merge commit from base trip publish_cycle.py's 'unpublished commit' refusal for a conflicted PR? (unknown U1)", "Does catching up dependabot branches fight dependabot's own rebase? (accepted: dependabot rebases only on demand; update-branch adds a merge commit)"]
  assumption_failure_conditions: ["branch protection on main rejects update-branch merge commits", "the session gateway refuses PUT pulls/{n}/update-branch (observed allowed 2026-12-18)"]
out_of_scope: ["merge authority, merge_gate.py, stack_safe_merge.py and ops/config/merge-authority.json (unchanged)", "the post-squash child rule (rebase --onto) and the merge-queue BEHIND=wait rule (unchanged)", "force-push, history rewrite, branch protection or ruleset changes", "a Claude agent-type projection for l9-pr-remediation (recorded as unknown U3, separate follow-up)", "remediating the currently open PRs (the live run continues independently)"]
convergence_contract_ref: "conv.plan.simple.l9_pr_remediation_catch_up_first_fix_without_waiting_on_ci_merge_ready_end_state.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "Create catch_up.py: read .l9/pr/fleet.json, order PRs topologically by stack_edges (parents first), select every PR whose base compare shows behind_by>0, skip merge-queue bases (board=wait doctrine) and children of a squash-merged parent, call PUT pulls/{n}/update-branch with expected_head_sha, wait for the head to move before updating its children, classify 422 'merge conflict' as conflicted (lane input) and write .l9/pr/catch-up.json {updated, conflicted, skipped(reason), new_heads}. --dry-run prints the order only. REST only, no force, no merge of any PR."
    status: "pending"
  - id: "T2"
    content: "Tests for catch_up.py with a fake gh transport: stack order parent-before-child, expected_head_sha pinned, 422 conflict classified, queue base skipped, squash-orphan child skipped, child waits for parent head move, receipt shape."
    status: "pending"
  - id: "T3"
    content: "pr_board.py: on non-queue BEHIND keep board=fix but add verdict fields catch_up=true and owner='skills/l9-pr-remediation/scripts/catch_up.py'; rewrite the reason to name the owner. Queue BEHIND stays wait. Extend test_pr_board.py."
    status: "pending"
  - id: "T4"
    content: "pr_fleet.py: rewrite the remediate objective to skill 6.1.0 (catch-up already done or conflict listed -> merge origin/<base> and resolve as cycle item; publish_cycle.py; l4_local.py begin if not begun, then authorize-release; make pr; reply_threads.py --converge --push-receipt; do not wait for pending CI before fixing); drop 'Never merge origin/main into this branch'; keep 'never merge the PR, never force-push'. Add waves.catch_up (ordered) and a --no-merge flag that empties waves.merge and records merge_disabled=true. Update test_pr_fleet.py:459-461 and :692-699 to the new contract."
    status: "pending"
  - id: "T5"
    content: "regen_refresh.py: add Regenerator 'adr-identity' owning docs/decisions/README.md, command ops/scripts/validate_adr_identity.py --write, validator ops/scripts/validate_adr_identity.py; test that a conflict on that path is now owned instead of refused."
    status: "pending"
  - id: "T6"
    content: "Skill doctrine: SKILL.md intent table gains 'Converge (no merge)' (triggers: do not merge / no merge / --no-merge) that runs catch-up and remediation and skips every merge lane; deterministic-owner row for catch_up.py. hot-path.md: new step 0.5 CATCH_UP (after the plan, before wave 1; conflicts become each lane's first cycle item) and a no-CI-wait rule: fix from current evidence, never hold a fix for a pending check; a PR whose only blocker is pending required checks is MERGE_READY_PENDING_CI with a watcher. converge-laws.md: law 8 limits 'never merge main' to fixing a failing check; new law 22 catch-up first, parent before child, merge base into head (never child into parent, never the PR); law 10 no-merge end state. generated-heal.md:17 and run-contract.md wording; fleet-waves.md catch_up lane, subscription-refusal fallback (watcher lanes own observation) and agent-type fallback (general-purpose with the verbatim --prompt); defaults-and-failures.md keys catch_up_first, ci_wait: never, merge_mode. MANIFEST.yaml converge tools list catch_up.py. Bump pack version 6.2.0."
    status: "pending"
  - id: "T7"
    content: "activation_cases.json: add no-merge intent cases; self_test.py wiring for catch_up.py if the self test enumerates scripts."
    status: "pending"
  - id: "T9"
    content: "protocol.published_head_matches: also accept a live head that descends from the cycle commit through base-merge commits only (each later commit is a merge whose non-first parent is reachable from origin/<base>, and it brings no change to the PR's own files), so a catch-up after the fix (operator update-branch or make pr push recovery) no longer blocks reply_threads.py --converge. Seen on #2198 (head 3fb16aae over cycle commit 0a85d8be). Add tests in test_reply_threads_push_receipt.py."
    status: "pending"
  - id: "T8"
    content: "Regenerate companions with ops/scripts/sync_generated_artifacts.py (skill description/version -> skill registries) and commit them in the same change."
    status: "pending"
  - id: "T10"
    content: "Replies-only GitHub output: reply_threads.py posts no batch summary by default (_outgoing_texts / _post_summary reached only with an explicit operator --with-summary or --summary-only, both refused under --converge); review-replies.md drops rule 5 and the Batch Summary Comment section and its checklist item; converge-laws law 14 and hot-path step 8 say a lane's only GitHub writes are thread replies and resolutions (plus the code push and make pr's own title/body refresh), no issue or ad-hoc PR comment. Tests in test_reply_threads_converge.py prove a Converge run posts no issue comment."
    status: "pending"
  - id: "T11"
    content: "Reply per lane at once: hot-path step 8 and fleet-waves say each lane replies to and resolves its PR's threads immediately after its own make pr push lands, never waiting for other lanes, CI or result acceptance, and the parent never batches replies across lanes; convergence-loop.md states result acceptance comes after the lane replied and never gates it."
    status: "pending"
```
