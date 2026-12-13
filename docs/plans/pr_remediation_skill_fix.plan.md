---
name: "Repair l9-pr-remediation"
overview: "Repair skills/l9-pr-remediation 5.12.0 and the existing owners that still enforce F-001 through F-019, then qualify the repair with native tests and a read-only shadow. Do not mutate live pull requests during qualification."
todos:
  - id: T0
    content: "Re-resolve the execution-base revision, skill version, merge-authority mode, and overlapping open PRs. Disposition F-001 through F-019 against that source. Leave held and documentation PRs unchanged. Record the issue-remediation reverse-handoff incompatibility."
    status: pending
    phase: execute
    depends_on: []
  - id: T1
    content: "Repair signal ingestion and normalization for F-001, F-002, F-003, F-004, F-005, F-006, and F-017. Flatten every paginated check-run page. Treat pending checks as wait evidence. Keep distinct findings that share a file and line. Give each finding a stable native identity. Bind scanner evidence to repository, pull request, and live head. Measure completeness against the final ledger. A missing path stays unknown. Convert P01 through P07 into native tests."
    status: pending
    phase: execute
    depends_on: [T0]
  - id: T2
    content: "Repair audit binding and fleet selection for F-007, F-008, F-009, F-013, and F-014. Accept only l9.pr-audit.remediation-handoff.v2.0 and consume every applicable handoff. Preserve repository, pull request, head, finding, write surfaces, and disposition, and re-check the live head. Hold only the affected pull request and its true dependency closure. Keep a single pull-request argument on that pull request unless the user widens scope. Include base branch and retarget state in fleet identity. Convert P10 into native tests."
    status: pending
    phase: execute
    depends_on: [T0]
  - id: T3
    content: "Correct verification and retry for F-010, F-011, F-012, and F-019. Bind the existing verification result to the candidate and the applicable test surface without a universal new receipt. Accept zero review threads as a valid zero-obligation result. Allow a recurring finding at a new verified head to receive a new diagnosis, and reject a blind duplicate against unchanged evidence. Bind the local verification reference to candidate evidence. Convert P08, P09, and P11 into native tests."
    status: pending
    phase: execute
    depends_on: [T1, T2]
  - id: T4
    content: "Bind review resolution and issue handoff for F-015 and F-016. Before a reply or resolve, re-check repository, pull request, live head, thread identity, and current disposition, then read the result back. Leave a human decision unresolved when the only purpose is to clear a merge gate. Validate the issue-handoff output path before gh issue create. Reconcile a matching open or completed issue before creating another. Reconcile an ambiguous timeout before retry. Parallel retries create at most one issue."
    status: pending
    phase: execute
    depends_on: [T1, T2]
  - id: T5
    content: "Align coordination for F-018 and the active instruction surfaces. Use one census per unchanged cohort and one observation owner for each wait condition. Do not repeat plan --board for unchanged facts. On live 5.12.0, replace duplicate observation with one status read and continued independent work, without dropping ownership of the terminal result. Align SKILL.md, references, activation cases, expertise and intelligence artifacts, and self_test.py with the corrected behavior. Bump the skill version from 5.12.0 to 5.14.0. Regenerate derived registries through make claude-skill-registry. Update commands/pr.md and commands/pr-train.md only when the active instruction contradicts the corrected behavior."
    status: pending
    phase: execute
    depends_on: [T1, T2, T3, T4]
  - id: T6
    content: "Disposition F-001 through F-019 against the repaired source. Convert P01 through P11 into native tests or show equivalent existing coverage. Run the named native suites and .pre-commit-config.yaml catalog validation. Then run a read-only shadow comparison of the current open pull-request cohort. Leave held and documentation pull requests unchanged. Do not queue, merge, comment, close issues, or change settings during that shadow."
    status: pending
    phase: execute
    depends_on: [T3, T4, T5]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: Repair l9-pr-remediation

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `repair_l9_pr_remediation_22cf43d8.plan.md`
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
| plan_id | `plan.simple.repair_l9_pr_remediation.v1` |
| name | Repair l9-pr-remediation |
| overview | Repair skills/l9-pr-remediation 5.12.0 and the existing owners that still enforce F-001 through F-019, then qualify the repair with native tests and a read-only shadow. Do not mutate live pull requests during qualification. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial` |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-13T02:21:29+00:00 |
| updated_at | 2026-12-13T02:21:29+00:00 |
| depth | `deep` |
| estimate | Seven work packages: S/M/L relative effort. One coordinated integration writer. |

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
| captured_at | `2026-12-13T02:21:29+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/Cursor-Governance` |
| branch | `feat/l9-feedback-gateway` |
| commit_sha | `b325364ba1ff0d7029fbb60de59d49d56f1b3de1` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Repair skills/l9-pr-remediation 5.12.0 and the existing owners that still enforce F-001 through F-019, then qualify the repair with native tests and a read-only shadow. Do not mutate live pull requests during qualification.

### Scope in

- skills/l9-pr-remediation and the existing owners named by CORRECTED_DIRECTIVE.md
- ops/autonomy/pr_fleet.py audit bind, hold, and fingerprint behavior
- Native tests for P01 through P11 and the named skill and fleet suites
- Generated skill registries through the existing generator
- Read-only shadow of the current open pull-request cohort

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1: F-001 through F-019 dispositioned against repaired source, proved by T6 disposition and native tests. | `quality_gate` | V1: `Native regression mapping against F-001 through F-019 and P01 through P11` → 19 findings explicitly dispositioned; all 11 represented by native tests or equivalent proof. | `true` |
| SP-02 | V2: signal ledger keeps independent identities, proved by test_ingest_signals_rest.py. | `quality_gate` | V2: `python3 -m pytest -q tests/skills/l9_pr_remediation/test_ingest_signals_rest.py` → Native complete, stable, and revision-bound ingestion. | `true` |
| SP-03 | V3: audit holds and fleet identity respect exact PRs, live heads, and retargets, proved by test_pr_fleet.py. | `quality_gate` | V3: `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py` → Exact-scope, current-head, retargeting, and dependency-scoped audit holds correct. | `true` |
| SP-04 | V4: verification and retry bind to candidate evidence, proved by test_protocol.py. | `quality_gate` | V4: `python3 -m pytest -q tests/skills/l9_pr_remediation/test_protocol.py` → Actual verification receipt consumption, retry guard, zero obligations, and ownership counterexamples pass. | `true` |
| SP-05 | V5: review effects and issue handoff are live-bound and idempotent, proved by the reply-thread tests. | `quality_gate` | V5: `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py` → Current review identity and published-citation checks pass; handoff retry coverage runs in native self-test. | `true` |
| SP-06 | V6: skill, commands, and self-test agree, proved by self_test.py. | `quality_gate` | V6: `python3 skills/l9-pr-remediation/scripts/self_test.py` → Active skill and existing runtime integration contract pass. | `true` |
| SP-07 | V7: required owner checks pass, proved by .pre-commit-config.yaml catalog validation. | `quality_gate` | V7: `.pre-commit-config.yaml catalog validation of the changed surface` → Required changed-surface checks pass; no duplicate full gate on unchanged inputs. | `true` |
| SP-08 | V8: read-only shadow leaves held and documentation PRs unchanged. | `quality_gate` | V8: `Read-only current-cohort shadow comparison of the open pull-request set` → No remote mutations in shadow; held and documentation pull requests unchanged. | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.repair_l9_pr_remediation.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.repair_l9_pr_remediation.v1` |
| source_ref | `plan.simple.repair_l9_pr_remediation.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.repair_l9_pr_remediation.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P1 | pre-validation (status `passed`) | `Bind live skill authority to ~/.cursor-governance main 7234be316 skill 5.12.0` | Live version is 5.12.0 and findings bind to SSOT source | `true` |
| P2 | pre-validation (status `passed`) | `Read CORRECTED_DIRECTIVE.md, Agent Instructions.md, and VALIDATION.md` | Execution contract and 19 finding IDs available | `true` |
| P3 | pre-validation (status `passed`) | `Cite MEMORY_PREFETCH from .l9/memory/plan-prefetch.json` | Receipt exists; SKIP disabled is recorded without invented hits | `true` |
| P4 | pre-validation (status `passed`) | `Inspect ops/config/merge-authority.json` | enforcement remains disabled and the file stays unchanged | `true` |
| P5 | pre-validation (status `passed`) | `Bind current workspace branch and later execution start from origin/main` | Repair does not land on feat/l9-feedback-gateway | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `commands/pr-train.md`, `commands/pr.md`, `ops/autonomy/pr_fleet.py`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`, `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/expertise_model.yaml`, `skills/l9-pr-remediation/references/`, `skills/l9-pr-remediation/scripts/`, `skills/l9-pr-remediation/skill_intelligence_report.yaml`, `tests/ops/autonomy/test_pr_fleet.py`, `tests/ops/autonomy/test_require_audit.py`, `tests/skills/l9_pr_remediation/`, `docs/plans/pr_remediation_skill_fix.plan.json`, `docs/plans/pr_remediation_skill_fix.gar-decision.json`, `docs/plans/pr_remediation_skill_fix.gar-run.json`, `docs/plans/pr_remediation_skill_fix.plan.md`, `docs/plans/pr_remediation_skill_fix.section-receipt.json`
- **write_deny:** `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 skills/l9-pr-remediation/scripts/self_test.py`, `python3 -m pytest -q tests/skills/l9_pr_remediation/test_ingest_signals_rest.py`, `python3 -m pytest -q tests/skills/l9_pr_remediation/test_protocol.py`, `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py`, `python3 -m pytest -q tests/ops/autonomy/test_require_audit.py`, `.pre-commit-config.yaml`, `Native regression mapping against F-001 through F-019 and P01 through P11`, `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py`, `.pre-commit-config.yaml catalog validation of the changed surface`, `Read-only current-cohort shadow comparison of the open pull-request set`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `read_only` |
| allowed_services | `GitHub repository and pull-request evidence`, `Existing memory read path` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- Existing exact-head, required CI, review, and queue or stack safety
- Merge-authority switch remains enforcement disabled
- Required checks, thread resolution, stack safety, and --admin denial stay in force
- No new control plane, scheduler, or universal receipt
- Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T0 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/SKILL.md skills/l9-pr-remediation/scripts/protocol.py skills/l9-pr-remediation/scripts/ingest_signals.py ops/autonomy/pr_fleet.py ops/autonomy/pr_board.py ops/config/merge-authority.json .pre-commit-config.yaml` | `false` |
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/ingest_signals.py skills/l9-pr-remediation/scripts/protocol.py skills/l9-pr-remediation/scripts/sonar_fetch.py skills/l9-pr-remediation/scripts/codeql_fetch.py skills/l9-pr-remediation/scripts/semgrep_fetch.py skills/l9-pr-remediation/scripts/debt_audit.py tests/skills/l9_pr_remediation/test_ingest_signals_rest.py tests/skills/l9_pr_remediation/test_protocol.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/require_audit.py ops/autonomy/pr_fleet.py tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_require_audit.py skills/l9-pr-remediation/SKILL.md` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/protocol.py skills/l9-pr-remediation/scripts/validate_plan.py skills/l9-pr-remediation/scripts/gate_receipt.py skills/l9-pr-remediation/references/convergence-loop.md skills/l9-pr-remediation/references/validation-gates.md tests/skills/l9_pr_remediation/test_protocol.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/reply_threads.py skills/l9-pr-remediation/scripts/issue_handoff.py skills/l9-pr-remediation/references/review-replies.md skills/l9-pr-remediation/references/issue-handoff.md tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py skills/l9-pr-remediation/scripts/self_test.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/SKILL.md skills/l9-pr-remediation/references/convergence-loop.md skills/l9-pr-remediation/references/fleet-waves.md skills/l9-pr-remediation/references/run-contract.md skills/l9-pr-remediation/references/diagnose-workflow.md skills/l9-pr-remediation/scripts/activation_cases.json skills/l9-pr-remediation/scripts/self_test.py skills/l9-pr-remediation/expertise_model.yaml skills/l9-pr-remediation/skill_intelligence_report.yaml commands/pr.md commands/pr-train.md` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/self_test.py tests/skills/l9_pr_remediation/test_ingest_signals_rest.py tests/skills/l9_pr_remediation/test_protocol.py tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_require_audit.py .pre-commit-config.yaml` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T0 | `repository root` | `assurance` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |
| T1 | `repository root` | `runtime` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |
| T2 | `repository root` | `control_plane` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |
| T3 | `repository root` | `assurance` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |
| T4 | `repository root` | `runtime` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |
| T5 | `repository root` | `control_plane` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |
| T6 | `repository root` | `assurance` | `Existing exact-head, required CI, review, and queue or stack safety`, `Merge-authority switch remains enforcement disabled`, `Required checks, thread resolution, stack safety, and --admin denial stay in force`, `No new control plane, scheduler, or universal receipt`, `Publication uses PR_REMEDIATE=0 make pr and does not stack onto an unrelated newest open PR` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`, `skills/l9-issue-remediation/`, `ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise`, `docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.repair_l9_pr_remediation.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.repair_l9_pr_remediation.v1` |
| source_execution_ref | `plan.simple.repair_l9_pr_remediation.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | CP0 fails (Current source census, exact target, authority, and reverse-handoff record) → Continue bounded read-only diagnosis; never invent a stack or scope.; CP1 fails (Stable finding identity, final-ledger completeness, subject-bound audit, dependency-scoped hold) → Repair at the exact owner before dependent mutation decisions.; CP2 fails (Actual receipt validation, retry counterexamples, live mutation guards, and handoff idempotency tests) → Repair at the exact owner; preserve explicit unknowns and current controls.; CP3 fails (Active entrypoint and runtime agreement; no duplicated check, poll, or merge ownership) → Reconcile contradictory instructions before qualification.; CP4 fails (Finding and probe disposition, native tests, and read-only shadow) → No operational-ready claim; keep held and documentation pull requests unchanged. |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Before publication revert only the faulty bounded change. After merge, use an authorized corrective pull request at the same owner. Do not force-push, reset shared history, or disable merge checks. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 skills/l9-pr-remediation/scripts/self_test.py`
- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_ingest_signals_rest.py`
- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_protocol.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_require_audit.py`
- re-run `.pre-commit-config.yaml`
- re-run `Native regression mapping against F-001 through F-019 and P01 through P11`
- re-run `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py`
- re-run `.pre-commit-config.yaml catalog validation of the changed surface`
- re-run `Read-only current-cohort shadow comparison of the open pull-request set`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 7 todo(s) |
| uncertainty | `medium` — 3 unknown(s), 0 blocking |
| blast_radius | `high` — Wrongly accepting CI or review evidence could affect any authorized PR. Keep mutation confined to the listed owners and use native negative tests plus a read-only shadow. |
| architectural_boundaries_crossed | `PR-remediation skill to existing CI evidence producer and PR board`, `Audit handoff to fleet planner and assignment`, `Existing verification and publication receipts`, `Review and issue handoff consumers` |
| external_systems_touched | `GitHub pull-request, check, review, and issue evidence, read-only during planning and shadow` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.repair_l9_pr_remediation.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.repair_l9_pr_remediation.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T0 | Re-resolve the execution-base revision, skill version, merge-authority mode, and overlapping open PRs. Disposition F-001 through F-019 against that source. Leave held and documentation PRs unchanged. Record the issue-remediation reverse-handoff incompatibility. | Cursor Build agent | `medium` | S | `[]` | `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/scripts/protocol.py`, `skills/l9-pr-remediation/scripts/ingest_signals.py`, `ops/autonomy/pr_fleet.py`, `ops/autonomy/pr_board.py`, `ops/config/merge-authority.json`, `.pre-commit-config.yaml` |
| T1 | Repair signal ingestion and normalization for F-001, F-002, F-003, F-004, F-005, F-006, and F-017. Flatten every paginated check-run page. Treat pending checks as wait evidence. Keep distinct findings that share a file and line. Give each finding a stable native identity. Bind scanner evidence to repository, pull request, and live head. Measure completeness against the final ledger. A missing path stays unknown. Convert P01 through P07 into native tests. | Cursor Build agent | `high` | L | `[T0]` | `skills/l9-pr-remediation/scripts/ingest_signals.py`, `skills/l9-pr-remediation/scripts/protocol.py`, `skills/l9-pr-remediation/scripts/sonar_fetch.py`, `skills/l9-pr-remediation/scripts/codeql_fetch.py`, `skills/l9-pr-remediation/scripts/semgrep_fetch.py`, `skills/l9-pr-remediation/scripts/debt_audit.py`, `tests/skills/l9_pr_remediation/test_ingest_signals_rest.py`, `tests/skills/l9_pr_remediation/test_protocol.py` |
| T2 | Repair audit binding and fleet selection for F-007, F-008, F-009, F-013, and F-014. Accept only l9.pr-audit.remediation-handoff.v2.0 and consume every applicable handoff. Preserve repository, pull request, head, finding, write surfaces, and disposition, and re-check the live head. Hold only the affected pull request and its true dependency closure. Keep a single pull-request argument on that pull request unless the user widens scope. Include base branch and retarget state in fleet identity. Convert P10 into native tests. | Cursor Build agent | `high` | L | `[T0]` | `skills/l9-pr-remediation/scripts/require_audit.py`, `ops/autonomy/pr_fleet.py`, `tests/ops/autonomy/test_pr_fleet.py`, `tests/ops/autonomy/test_require_audit.py`, `skills/l9-pr-remediation/SKILL.md` |
| T3 | Correct verification and retry for F-010, F-011, F-012, and F-019. Bind the existing verification result to the candidate and the applicable test surface without a universal new receipt. Accept zero review threads as a valid zero-obligation result. Allow a recurring finding at a new verified head to receive a new diagnosis, and reject a blind duplicate against unchanged evidence. Bind the local verification reference to candidate evidence. Convert P08, P09, and P11 into native tests. | Cursor Build agent | `high` | M | `[T1, T2]` | `skills/l9-pr-remediation/scripts/protocol.py`, `skills/l9-pr-remediation/scripts/validate_plan.py`, `skills/l9-pr-remediation/scripts/gate_receipt.py`, `skills/l9-pr-remediation/references/convergence-loop.md`, `skills/l9-pr-remediation/references/validation-gates.md`, `tests/skills/l9_pr_remediation/test_protocol.py` |
| T4 | Bind review resolution and issue handoff for F-015 and F-016. Before a reply or resolve, re-check repository, pull request, live head, thread identity, and current disposition, then read the result back. Leave a human decision unresolved when the only purpose is to clear a merge gate. Validate the issue-handoff output path before gh issue create. Reconcile a matching open or completed issue before creating another. Reconcile an ambiguous timeout before retry. Parallel retries create at most one issue. | Cursor Build agent | `high` | M | `[T1, T2]` | `skills/l9-pr-remediation/scripts/reply_threads.py`, `skills/l9-pr-remediation/scripts/issue_handoff.py`, `skills/l9-pr-remediation/references/review-replies.md`, `skills/l9-pr-remediation/references/issue-handoff.md`, `tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py`, `tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py`, `tests/skills/l9_pr_remediation/test_reply_threads_transport.py`, `skills/l9-pr-remediation/scripts/self_test.py` |
| T5 | Align coordination for F-018 and the active instruction surfaces. Use one census per unchanged cohort and one observation owner for each wait condition. Do not repeat plan --board for unchanged facts. On live 5.12.0, replace duplicate observation with one status read and continued independent work, without dropping ownership of the terminal result. Align SKILL.md, references, activation cases, expertise and intelligence artifacts, and self_test.py with the corrected behavior. Bump the skill version from 5.12.0 to 5.14.0. Regenerate derived registries through make claude-skill-registry. Update commands/pr.md and commands/pr-train.md only when the active instruction contradicts the corrected behavior. | Cursor Build agent | `medium` | M | `[T1, T2, T3, T4]` | `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/references/convergence-loop.md`, `skills/l9-pr-remediation/references/fleet-waves.md`, `skills/l9-pr-remediation/references/run-contract.md`, `skills/l9-pr-remediation/references/diagnose-workflow.md`, `skills/l9-pr-remediation/scripts/activation_cases.json`, `skills/l9-pr-remediation/scripts/self_test.py`, `skills/l9-pr-remediation/expertise_model.yaml`, `skills/l9-pr-remediation/skill_intelligence_report.yaml`, `commands/pr.md`, `commands/pr-train.md` |
| T6 | Disposition F-001 through F-019 against the repaired source. Convert P01 through P11 into native tests or show equivalent existing coverage. Run the named native suites and .pre-commit-config.yaml catalog validation. Then run a read-only shadow comparison of the current open pull-request cohort. Leave held and documentation pull requests unchanged. Do not queue, merge, comment, close issues, or change settings during that shadow. | Cursor Build agent | `high` | L | `[T3, T4, T5]` | `skills/l9-pr-remediation/scripts/self_test.py`, `tests/skills/l9_pr_remediation/test_ingest_signals_rest.py`, `tests/skills/l9_pr_remediation/test_protocol.py`, `tests/ops/autonomy/test_pr_fleet.py`, `tests/ops/autonomy/test_require_audit.py`, `.pre-commit-config.yaml` |

**Critical path:** T0 → T1 → T3 → T5 → T6

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M0 | Authority, baseline, and scope resolved; all findings mapped | T1 and T2 |
| M1 | Signal ledger and fleet binding corrected | T3 and T4 |
| M2 | Verification, retry, and mutation reconciliation corrected | T5 |
| M3 | Skill and runtime coherently integrated | T6 |
| M4 | Native regressions and read-only shadow proof accepted | Governed publication of the repair |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| CP0 | T0 | Current source census, exact target, authority, and reverse-handoff record | Continue bounded read-only diagnosis; never invent a stack or scope. |
| CP1 | T1,T2 | Stable finding identity, final-ledger completeness, subject-bound audit, dependency-scoped hold | Repair at the exact owner before dependent mutation decisions. |
| CP2 | T3,T4 | Actual receipt validation, retry counterexamples, live mutation guards, and handoff idempotency tests | Repair at the exact owner; preserve explicit unknowns and current controls. |
| CP3 | T5 | Active entrypoint and runtime agreement; no duplicated check, poll, or merge ownership | Reconcile contradictory instructions before qualification. |
| CP4 | T6 | Finding and probe disposition, native tests, and read-only shadow | No operational-ready claim; keep held and documentation pull requests unchanged. |

### Leverage

- **Ranked todos:** `T0`, `T1`, `T2`, `T3`, `T4`, `T5`, `T6`
- **Shared causes:** Weak signal identity and currentness; Global hold and lost subject binding; Declared completion substituted for actual validation evidence; Outdated orchestration redoing existing owner work
- **Deletions / consolidations:** Remove duplicate check-state interpretation, global audit hold, and repeated census where owner proof suffices.; Remove forced repository expansion and false completion assumptions.; Consolidate issue creation retry and review disposition on existing verified identities.

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| skills/l9-pr-remediation/SKILL.md and affected references | `update` | `T4`, `T5` | Make orchestration and consumed runtime contracts consistent. |
| commands/pr.md and commands/pr-train.md | `update` | `T5` | Update only if active instruction contradicts corrected behavior. |
| Root policy, canonical law, .github and merge-authority config | `n_a` | — | No new authority or global policy change in scope. |
| Generated skill artifacts and existing tests | `update` | `T5`, `T6` | Use existing source owner and regeneration route; no hand-edited derived authority. |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `Native regression mapping against F-001 through F-019 and P01 through P11` | 19 findings explicitly dispositioned; all 11 represented by native tests or equivalent proof. | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/skills/l9_pr_remediation/test_ingest_signals_rest.py` | Native complete, stable, and revision-bound ingestion. | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py` | Exact-scope, current-head, retargeting, and dependency-scoped audit holds correct. | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/skills/l9_pr_remediation/test_protocol.py` | Actual verification receipt consumption, retry guard, zero obligations, and ownership counterexamples pass. | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py` | Current review identity and published-citation checks pass; handoff retry coverage runs in native self-test. | `not_run` |
| E-V6 | SP-06 | `quality_gate_evidence` | command | `python3 skills/l9-pr-remediation/scripts/self_test.py` | Active skill and existing runtime integration contract pass. | `not_run` |
| E-V7 | SP-07 | `quality_gate_evidence` | command | `.pre-commit-config.yaml catalog validation of the changed surface` | Required changed-surface checks pass; no duplicate full gate on unchanged inputs. | `not_run` |
| E-V8 | SP-08 | `quality_gate_evidence` | command | `Read-only current-cohort shadow comparison of the open pull-request set` | No remote mutations in shadow; held and documentation pull requests unchanged. | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Can a required check page or reviewer identity be lost after final normalization while completeness says true?
- Can same-head stale audit or changed-base topology induce unauthorized mutation or a broad merge hold?
- Can a false receipt, unresolved human decision, or missing evidence be converted into completion?
- Can a repeated timeout create duplicate issues or resolve a stale thread?
- Can an explicit single-PR scope expand after a new PR appears?

### Assumption failure conditions

- Existing owner cannot produce complete check evidence or binding on a supported surface.
- Current source proves an alleged finding already fixed or invalid.
- An implementation overlaps active claims or requires a canonical meaning change.

### Blast radius notes

- Wrongly accepting CI or review evidence could affect any authorized PR. Keep mutation confined to the listed owners and use native negative tests plus a read-only shadow.

### Rollback constraints

- Before publication revert only the faulty bounded change. After merge, use an authorized corrective pull request at the same owner. Do not force-push, reset shared history, or disable merge checks.

### Risks

| risk | mitigation |
|------|------------|
| Receipt or schema compatibility break | Reuse admitted current contracts; revalidate producer and consumer edges. |
| Audit hold contraction accidentally permits an unresolved affected PR | Native affected-versus-independent tests and exact-head live board precondition. |
| Issue handoff duplicate or unauthorized resolution | Validate before effect, reconcile identity, read back, and keep explicit unknown handling. |
| Publication stacks onto an unrelated newest open PR | Start from origin/main, leave PR_STACK unset, and publish with PR_REMEDIATE=0 make pr. |

## Out of scope

- skills/l9-issue-remediation implementation
- Foundation admission merges
- Program Execution core and admission
- ops/config/merge-authority.json and merge-authority mode
- Live pull-request mutation during qualification
- Rewriting advisory PLAN_DOCUMENT.json as if it had been admitted
- Mixing this work into feat/l9-feedback-gateway or feat/nonblocking-agent-execution
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.repair_l9_pr_remediation.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.repair_l9_pr_remediation.v1` |
| source_ref | `plan.simple.repair_l9_pr_remediation.v1` |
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

- **required_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6, E-V7, E-V8
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6, E-V7, E-V8

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Can scanner and CI sources prove complete exact-head evidence on every supported host? — Unknown evidence blocks only the affected readiness or repair, and never becomes success. | `probe` |
| `unknown` | U2 | Has the complementary issue-remediation handoff correction landed? — Blocks only incompatible reverse-handoff claims, not independent pull-request work. | `accept_bounded` |
| `unknown` | U3 | How much time and rework will be eliminated in actual operation? — No quantified saving or live qualification before a separately authorized canary. | `accept_bounded` |
| `open_blocker` | stop_reason | Planning artifacts admitted; implementation starts from origin/main in a dedicated worktree. | planning convergence `partial` |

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
  plan_id: "plan.simple.repair_l9_pr_remediation.v1"
  name: "Repair l9-pr-remediation"
  overview: "Repair skills/l9-pr-remediation 5.12.0 and the existing owners that still enforce F-001 through F-019, then qualify the repair with native tests and a read-only shadow. Do not mutate live pull requests during qualification."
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
  commit_sha: "b325364ba1ff0d7029fbb60de59d49d56f1b3de1"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Repair skills/l9-pr-remediation 5.12.0 and the existing owners that still enforce F-001 through F-019, then qualify the repair with native tests and a read-only shadow. Do not mutate live pull requests during qualification."
  success_properties:
    - id: "SP-01"
      property: "V1: F-001 through F-019 dispositioned against repaired source, proved by T6 disposition and native tests."
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2: signal ledger keeps independent identities, proved by test_ingest_signals_rest.py."
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3: audit holds and fleet identity respect exact PRs, live heads, and retargets, proved by test_pr_fleet.py."
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4: verification and retry bind to candidate evidence, proved by test_protocol.py."
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5: review effects and issue handoff are live-bound and idempotent, proved by the reply-thread tests."
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
    - id: "SP-06"
      property: "V6: skill, commands, and self-test agree, proved by self_test.py."
      evidence_type: "quality_gate"
      proof: ["V6"]
      blocking: true
    - id: "SP-07"
      property: "V7: required owner checks pass, proved by .pre-commit-config.yaml catalog validation."
      evidence_type: "quality_gate"
      proof: ["V7"]
      blocking: true
    - id: "SP-08"
      property: "V8: read-only shadow leaves held and documentation PRs unchanged."
      evidence_type: "quality_gate"
      proof: ["V8"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.repair_l9_pr_remediation.v1"
execution_envelope:
  filesystem:
    write_allow: ["commands/pr-train.md", "commands/pr.md", "ops/autonomy/pr_fleet.py", "ops/generated/skill-registry.json", "environment/agents/adapters/claude-code/generated/skill-registry.json", "skills/l9-pr-remediation/SKILL.md", "skills/l9-pr-remediation/expertise_model.yaml", "skills/l9-pr-remediation/references/", "skills/l9-pr-remediation/scripts/", "skills/l9-pr-remediation/skill_intelligence_report.yaml", "tests/ops/autonomy/test_pr_fleet.py", "tests/ops/autonomy/test_require_audit.py", "tests/skills/l9_pr_remediation/", "docs/plans/pr_remediation_skill_fix.plan.json", "docs/plans/pr_remediation_skill_fix.gar-decision.json", "docs/plans/pr_remediation_skill_fix.gar-run.json", "docs/plans/pr_remediation_skill_fix.plan.md", "docs/plans/pr_remediation_skill_fix.section-receipt.json"]
    write_deny: ["ops/config/merge-authority.json", "CANONICAL_LAW.md", "AGENTS.md", ".github/workflows/", "skills/l9-issue-remediation/", "ops/autonomy/pr_board.py unless check identity cannot be consumed otherwise", "docs/campaigns/12-12-26/PR Remediation Skill Fix/PLAN_DOCUMENT.json"]
  commands:
    allow: ["python3 skills/l9-pr-remediation/scripts/self_test.py", "python3 -m pytest -q tests/skills/l9_pr_remediation/test_ingest_signals_rest.py", "python3 -m pytest -q tests/skills/l9_pr_remediation/test_protocol.py", "python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py", "python3 -m pytest -q tests/ops/autonomy/test_require_audit.py", ".pre-commit-config.yaml", "Native regression mapping against F-001 through F-019 and P01 through P11", "python3 -m pytest -q tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py tests/skills/l9_pr_remediation/test_reply_threads_transport.py", ".pre-commit-config.yaml catalog validation of the changed surface", "Read-only current-cohort shadow comparison of the open pull-request set"]
  network:
    mode: "read_only"
  secrets:
    access: "none"
    redaction_required: true
  autonomous_merge: false
side_effects_and_idempotency:
  - todo_id: "T0"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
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
rollback_contract_ref: "rollback.plan.simple.repair_l9_pr_remediation.v1"
dependency_topology_ref: "dag.plan.simple.repair_l9_pr_remediation.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5", "E-V6", "E-V7", "E-V8"]
stress_and_disconfirm:
  disconfirming_cases: ["Can a required check page or reviewer identity be lost after final normalization while completeness says true?", "Can same-head stale audit or changed-base topology induce unauthorized mutation or a broad merge hold?", "Can a false receipt, unresolved human decision, or missing evidence be converted into completion?", "Can a repeated timeout create duplicate issues or resolve a stale thread?", "Can an explicit single-PR scope expand after a new PR appears?"]
  assumption_failure_conditions: ["Existing owner cannot produce complete check evidence or binding on a supported surface.", "Current source proves an alleged finding already fixed or invalid.", "An implementation overlaps active claims or requires a canonical meaning change."]
out_of_scope: ["skills/l9-issue-remediation implementation", "Foundation admission merges", "Program Execution core and admission", "ops/config/merge-authority.json and merge-authority mode", "Live pull-request mutation during qualification", "Rewriting advisory PLAN_DOCUMENT.json as if it had been admitted", "Mixing this work into feat/l9-feedback-gateway or feat/nonblocking-agent-execution"]
convergence_contract_ref: "conv.plan.simple.repair_l9_pr_remediation.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T0"
    content: "Re-resolve the execution-base revision, skill version, merge-authority mode, and overlapping open PRs. Disposition F-001 through F-019 against that source. Leave held and documentation PRs unchanged. Record the issue-remediation reverse-handoff incompatibility."
    status: "pending"
  - id: "T1"
    content: "Repair signal ingestion and normalization for F-001, F-002, F-003, F-004, F-005, F-006, and F-017. Flatten every paginated check-run page. Treat pending checks as wait evidence. Keep distinct findings that share a file and line. Give each finding a stable native identity. Bind scanner evidence to repository, pull request, and live head. Measure completeness against the final ledger. A missing path stays unknown. Convert P01 through P07 into native tests."
    status: "pending"
  - id: "T2"
    content: "Repair audit binding and fleet selection for F-007, F-008, F-009, F-013, and F-014. Accept only l9.pr-audit.remediation-handoff.v2.0 and consume every applicable handoff. Preserve repository, pull request, head, finding, write surfaces, and disposition, and re-check the live head. Hold only the affected pull request and its true dependency closure. Keep a single pull-request argument on that pull request unless the user widens scope. Include base branch and retarget state in fleet identity. Convert P10 into native tests."
    status: "pending"
  - id: "T3"
    content: "Correct verification and retry for F-010, F-011, F-012, and F-019. Bind the existing verification result to the candidate and the applicable test surface without a universal new receipt. Accept zero review threads as a valid zero-obligation result. Allow a recurring finding at a new verified head to receive a new diagnosis, and reject a blind duplicate against unchanged evidence. Bind the local verification reference to candidate evidence. Convert P08, P09, and P11 into native tests."
    status: "pending"
  - id: "T4"
    content: "Bind review resolution and issue handoff for F-015 and F-016. Before a reply or resolve, re-check repository, pull request, live head, thread identity, and current disposition, then read the result back. Leave a human decision unresolved when the only purpose is to clear a merge gate. Validate the issue-handoff output path before gh issue create. Reconcile a matching open or completed issue before creating another. Reconcile an ambiguous timeout before retry. Parallel retries create at most one issue."
    status: "pending"
  - id: "T5"
    content: "Align coordination for F-018 and the active instruction surfaces. Use one census per unchanged cohort and one observation owner for each wait condition. Do not repeat plan --board for unchanged facts. On live 5.12.0, replace duplicate observation with one status read and continued independent work, without dropping ownership of the terminal result. Align SKILL.md, references, activation cases, expertise and intelligence artifacts, and self_test.py with the corrected behavior. Bump the skill version from 5.12.0 to 5.14.0. Regenerate derived registries through make claude-skill-registry. Update commands/pr.md and commands/pr-train.md only when the active instruction contradicts the corrected behavior."
    status: "pending"
  - id: "T6"
    content: "Disposition F-001 through F-019 against the repaired source. Convert P01 through P11 into native tests or show equivalent existing coverage. Run the named native suites and .pre-commit-config.yaml catalog validation. Then run a read-only shadow comparison of the current open pull-request cohort. Leave held and documentation pull requests unchanged. Do not queue, merge, comment, close issues, or change settings during that shadow."
    status: "pending"
```
