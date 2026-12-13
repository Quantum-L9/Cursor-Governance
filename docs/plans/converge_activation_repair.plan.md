---
name: "Make issue remediation Converge actually converge"
overview: "Repair skills/l9-issue-remediation so Converge classifies after verification, closes verified already-fixed issues, fetches linked issues, and takes the fix-or-close action instead of stopping at a report."
todos:
  - id: T1
    content: "Classify ownership after verification, write the result onto the issue row, and keep standing surfaces non-automatable"
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Close verified already-fixed issues when named merged-PR or default-branch evidence and current-code confirmation bound to the default-branch tip show the defect is gone"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Require close or patch after verification, ask recommended-A questions for human leftovers, and mark report-only automatable runs incomplete"
    status: pending
    phase: execute
    depends_on: [T1, T2]
  - id: T4
    content: "Fetch linked Quantum-L9 issues before clustering, keep closed links as context, and keep fetch errors partial"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T5
    content: "Update skill docs, commands, manifest, registries, Claude projection, and the additive AGENTS.md fragment, and bump the skill version to 1.5.0"
    status: pending
    phase: execute
    depends_on: [T3, T4]
  - id: T6
    content: "Add behavioral tests for classification, already-fixed close, linked fetch, and incomplete report-only Converge, then run tests and lint"
    status: pending
    phase: execute
    depends_on: [T5]
  - id: T7
    content: "Qualify the saved l9-repo-template cases against the new rules without mutating GitHub issues"
    status: pending
    phase: execute
    depends_on: [T6]
  - id: T8
    content: "Scoped-commit authored paths, authorize L4 release, publish with PR_BASE set to the PR 2082 branch, and show the opened PR URL"
    status: pending
    phase: execute
    depends_on: [T7]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: Make issue remediation Converge actually converge

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `make_issue_remediation_converge_actually_converge_4ace5471.plan.md`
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
| plan_id | `plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| name | Make issue remediation Converge actually converge |
| overview | Repair skills/l9-issue-remediation so Converge classifies after verification, closes verified already-fixed issues, fetches linked issues, and takes the fix-or-close action instead of stopping at a report. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-13T04:51:11+00:00 |
| updated_at | 2026-12-13T04:51:11+00:00 |
| depth | `deep` |
| estimate | 1 Build |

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
| captured_at | `2026-12-13T04:51:11+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-converge` |
| branch | `agent/cursor/issue-remediation-converge` |
| commit_sha | `21864747e6b929d8b79df8d53ef07ca1c6620e2b` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Repair skills/l9-issue-remediation so Converge classifies after verification, closes verified already-fixed issues, fetches linked issues, and takes the fix-or-close action instead of stopping at a report.

### Scope in

- skills/l9-issue-remediation pack, commands/issues.md, archived issue command, AUTONOMY_MANIFEST reason text, PR-remediation issue handoff text, AGENTS.md append-only fragment, generated skill registries, Claude projection, and tests/skills/l9_issue_remediation

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1 self_test.py passes against the repaired modules | `quality_gate` | V1: `python3 skills/l9-issue-remediation/scripts/self_test.py` → PASS: l9-issue-remediation self_test | `true` |
| SP-02 | V2 pytest tests/skills/l9_issue_remediation passes including classification, already-fixed close, linked fetch, and incomplete report-only Converge | `quality_gate` | V2: `python3 -m pytest tests/skills/l9_issue_remediation -q` → pytest exits 0 including the activation cases | `true` |
| SP-03 | V3 read-only qualification of saved l9-repo-template evidence classifies #82 and #83 as CODEBASE, keeps #84 #85 and #108 non-automatable, and does not mutate GitHub issues | `quality_gate` | V3: `python3 skills/l9-issue-remediation/scripts/ownership.py` → saved l9-repo-template evidence classifies #82 and #83 as CODEBASE and keeps standing surfaces non-automatable | `true` |
| SP-04 | V4 .pre-commit-config.yaml remains the hook catalog for this code change | `quality_gate` | V4: `.pre-commit-config.yaml` → changed-file hooks and locked ruff pass on the repair changeset | `true` |
| SP-05 | V5 later publication uses PR_BASE=agent/cursor/issue-remediation-skill-fix PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL | `quality_gate` | V5: `PR_REMEDIATE=0 make pr` → publication succeeds and the finish report shows the opened PR URL | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.make_issue_remediation_converge_actually_converge.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| source_ref | `plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind execution worktree agent/cursor/issue-remediation-converge at PR 2082 head 21864747e6b929d8b79df8d53ef07ca1c6620e2b` | skill version 1.4.1 and the over-strict ownership and close gates still reproduce | `true` |
| P1 | pre-validation (status `passed`) | `inventory ownership, close, ingest, cluster, command, and handoff surfaces` | files listed and current behavior bound | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-issue-remediation/`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `skills/l9-pr-remediation/references/issue-handoff.md`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`, `environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json`, `tests/skills/l9_issue_remediation/`, `docs/plans/converge_activation_repair.plan.md`, `docs/plans/converge_activation_repair.plan.json`, `docs/plans/converge_activation_repair.gar-decision.json`, `docs/plans/converge_activation_repair.gar-run.json`, `docs/plans/converge_activation_repair.section-receipt.json`
- **write_deny:** `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 skills/l9-issue-remediation/scripts/self_test.py`, `python3 -m pytest tests/skills/l9_issue_remediation -q`, `.pre-commit-config.yaml`, `python3 skills/l9-issue-remediation/scripts/ownership.py`, `PR_REMEDIATE=0 make pr`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `github.com`, `api.github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `runtime_injected_only` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- architecture approval
- recommended-A human questions
- three-cycle cap
- verify-before-trust
- ban on editing .github/workflows
- issue skill never merges
- landing identity keeps Fixes #n

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/cluster_rank.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/close_resolved_issue.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_action.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/issue_ingest.py skills/l9-issue-remediation/scripts/cluster_rank.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md skills/l9-issue-remediation/references/ skills/l9-issue-remediation/agents/meta.yaml commands/issues.md commands/_archived/l9-issue-remediation.md skills/AUTONOMY_MANIFEST.yaml skills/l9-pr-remediation/references/issue-handoff.md AGENTS.md ops/generated/skill-registry.json environment/agents/adapters/claude-code/generated/skill-registry.json` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/self_test.py tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py` | `false` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/close_resolved_issue.py skills/l9-issue-remediation/scripts/converge_action.py` | `false` |
| T8 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T2 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T3 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T4 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T5 | `repository root` | `docs` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T6 | `repository root` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T7 | `skills/l9-issue-remediation/scripts` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |
| T8 | `skills/l9-issue-remediation` | `ops` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `landing identity keeps Fixes #n` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.make_issue_remediation_converge_actually_converge.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| source_execution_ref | `plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (unlabeled source bugs become automatable after verification and standing surfaces stay non-automatable) → stop and repair the module that still encodes the over-strict gate; C2 fails (self_test.py and pytest pass, and qualification stays read-only) → block publication and keep issues unmutated |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the converge branch to PR 2082 head 21864747e; leave GitHub issues unchanged |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 skills/l9-issue-remediation/scripts/self_test.py`
- re-run `python3 -m pytest tests/skills/l9_issue_remediation -q`
- re-run `.pre-commit-config.yaml`
- re-run `python3 skills/l9-issue-remediation/scripts/ownership.py`
- re-run `PR_REMEDIATE=0 make pr`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 8 todo(s) |
| uncertainty | `medium` — 2 unknown(s), 0 blocking |
| blast_radius | `high` — a partial repair leaves Converge reporting instead of closing already-fixed issues or patching codebase defects |
| architectural_boundaries_crossed | `issue remediation skill pack`, `PR remediation handoff text`, `AGENTS.md additive fragment`, `generated skill registries` |
| external_systems_touched | `GitHub Issues API`, `GitHub Pull Requests API` |
| migration_required | `false` |
| unknown_dependency_count | `2` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Not activated — PLAN_DOCUMENT declares no irreversible or external write.

## Regeneration extinguishment *(optional — retirement/deprecation)*

Not activated — PLAN_DOCUMENT declares no retirement or deprecation.

## Execution DAG

`schema_ref:` `canonical.schema.dependency_topology.v1`
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.make_issue_remediation_converge_actually_converge.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Classify ownership after verification, write the result onto the issue row, and keep standing surfaces non-automatable | Cursor Build agent | `high` | L | `[]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/cluster_rank.py` |
| T2 | Close verified already-fixed issues when named merged-PR or default-branch evidence and current-code confirmation bound to the default-branch tip show the defect is gone | Cursor Build agent | `high` | L | `[T1]` | `skills/l9-issue-remediation/scripts/close_resolved_issue.py` |
| T3 | Require close or patch after verification, ask recommended-A questions for human leftovers, and mark report-only automatable runs incomplete | Cursor Build agent | `high` | M | `[T1, T2]` | `skills/l9-issue-remediation/scripts/converge_action.py` |
| T4 | Fetch linked Quantum-L9 issues before clustering, keep closed links as context, and keep fetch errors partial | Cursor Build agent | `medium` | M | `[T1]` | `skills/l9-issue-remediation/scripts/issue_ingest.py`, `skills/l9-issue-remediation/scripts/cluster_rank.py` |
| T5 | Update skill docs, commands, manifest, registries, Claude projection, and the additive AGENTS.md fragment, and bump the skill version to 1.5.0 | Cursor Build agent | `medium` | L | `[T3, T4]` | `skills/l9-issue-remediation/SKILL.md`, `skills/l9-issue-remediation/references/`, `skills/l9-issue-remediation/agents/meta.yaml`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `skills/l9-pr-remediation/references/issue-handoff.md`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json` |
| T6 | Add behavioral tests for classification, already-fixed close, linked fetch, and incomplete report-only Converge, then run tests and lint | Cursor Build agent | `medium` | L | `[T5]` | `skills/l9-issue-remediation/scripts/self_test.py`, `tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py` |
| T7 | Qualify the saved l9-repo-template cases against the new rules without mutating GitHub issues | Cursor Build agent | `medium` | M | `[T6]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/close_resolved_issue.py`, `skills/l9-issue-remediation/scripts/converge_action.py` |
| T8 | Scoped-commit authored paths, authorize L4 release, publish with PR_BASE set to the PR 2082 branch, and show the opened PR URL | Cursor Build agent | `medium` | S | `[T7]` | `skills/l9-issue-remediation/SKILL.md` |

**Critical path:** T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | classification, already-fixed closure, linked fetch, and next-action modules enforce the activation contract | surface alignment and behavioral tests |
| M2 | behavioral suites pass and read-only qualification records the required evidence | publication of the Converge activation repair |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | unlabeled source bugs become automatable after verification and standing surfaces stay non-automatable | stop and repair the module that still encodes the over-strict gate |
| C2 | M2 | self_test.py and pytest pass, and qualification stays read-only | block publication and keep issues unmutated |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`, `T4`, `T6`, `T5`, `T7`, `T8`
- **Shared causes:** keyword-only ownership; closing-keyword requirement for already-fixed evidence; linked issues fetched only when already ingested; Converge allowed to finish as a report
- **Deletions / consolidations:** stop treating a workflow path mention as CI_PIPELINE when the repair does not edit workflows; stop requiring Fixes, Closes, or Resolves for already-fixed closure

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `update` | `T5` | append a named fragment that supersedes keyword-only ownership and the closing-keyword requirement for already-fixed evidence |
| CANONICAL_LAW.md | `n_a` | — | this repair does not change constitutional law |
| TODO.md | `n_a` | — | this repair does not own the task-queue file |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/self_test.py` | PASS: l9-issue-remediation self_test | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest tests/skills/l9_issue_remediation -q` | pytest exits 0 including the activation cases | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/ownership.py` | saved l9-repo-template evidence classifies #82 and #83 as CODEBASE and keeps standing surfaces non-automatable | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | changed-file hooks and locked ruff pass on the repair changeset | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `PR_REMEDIATE=0 make pr` | publication succeeds and the finish report shows the opened PR URL | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Can an unlabeled source bug still stay UNKNOWN after verification?
- Can a workflow path mention still exclude a source defect from CODEBASE?
- Can a merged PR that names the issue still fail to close when current-code confirmation shows the defect is gone?
- Can a Converge pass with an exists codebase issue still finish as report-only?
- Can a standing registry or nightly tracker become automatable because its body names a script path?

### Assumption failure conditions

- qualification mutates GitHub issues or pull requests
- the repair is mixed into feat/l9-feedback-gateway
- landing identity for a new fix PR drops the closing-keyword requirement

### Blast radius notes

- a partial repair leaves Converge reporting instead of closing already-fixed issues or patching codebase defects

### Rollback constraints

- revert the converge branch to PR 2082 head 21864747e; leave GitHub issues unchanged

### Risks

| risk | mitigation |
|------|------------|
| relaxing already-fixed closure could accept weak proof | keep nonempty-string, open-PR, number-boundary, and current-code confirmation refusals |
| linked-issue fetch multiplies GitHub API calls | fetch one hop, skip non-Quantum-L9 owners, and mark fetch errors partial |
| AGENTS.md is additive-only | append a named fragment beside the existing issue fragments and leave historical paragraphs unchanged |

## Out of scope

- Live issue drain or close of l9-repo-template issues
- Workflow edits, branch protection, and org secrets policy
- Merges from the issue skill
- Closing standing registries or nightly trackers
- Closing because a fix is only on an open PR
- Mass-closing HUMAN issues
- Mixing the change into feat/l9-feedback-gateway
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.make_issue_remediation_converge_actually_converge.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.make_issue_remediation_converge_actually_converge.v1` |
| source_ref | `plan.simple.make_issue_remediation_converge_actually_converge.v1` |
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

- **required_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3, E-V4, E-V5

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Does the projected Claude skill destination resolve under the execution worktree or the user skill directory? — wiring reads the projected SKILL.md and fails if version is not 1.5.0 | `probe` |
| `unknown` | U2 | Will linked-issue fetch of engine #103 return a pull-request row? — qualification records a linked pull request and does not cluster it as an open issue | `accept_bounded` |
| `open_blocker` | stop_reason | plan admitted for Build; implementation and qualification have not run | planning convergence `partial` |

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
  plan_id: "plan.simple.make_issue_remediation_converge_actually_converge.v1"
  name: "Make issue remediation Converge actually converge"
  overview: "Repair skills/l9-issue-remediation so Converge classifies after verification, closes verified already-fixed issues, fetches linked issues, and takes the fix-or-close action instead of stopping at a report."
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
  commit_sha: "21864747e6b929d8b79df8d53ef07ca1c6620e2b"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Repair skills/l9-issue-remediation so Converge classifies after verification, closes verified already-fixed issues, fetches linked issues, and takes the fix-or-close action instead of stopping at a report."
  success_properties:
    - id: "SP-01"
      property: "V1 self_test.py passes against the repaired modules"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2 pytest tests/skills/l9_issue_remediation passes including classification, already-fixed close, linked fetch, and incomplete report-only Converge"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3 read-only qualification of saved l9-repo-template evidence classifies #82 and #83 as CODEBASE, keeps #84 #85 and #108 non-automatable, and does not mutate GitHub issues"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4 .pre-commit-config.yaml remains the hook catalog for this code change"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5 later publication uses PR_BASE=agent/cursor/issue-remediation-skill-fix PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL"
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.make_issue_remediation_converge_actually_converge.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-issue-remediation/", "commands/issues.md", "commands/_archived/l9-issue-remediation.md", "skills/AUTONOMY_MANIFEST.yaml", "skills/l9-pr-remediation/references/issue-handoff.md", "AGENTS.md", "ops/generated/skill-registry.json", "environment/agents/adapters/claude-code/generated/skill-registry.json", "environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json", "tests/skills/l9_issue_remediation/", "docs/plans/converge_activation_repair.plan.md", "docs/plans/converge_activation_repair.plan.json", "docs/plans/converge_activation_repair.gar-decision.json", "docs/plans/converge_activation_repair.gar-run.json", "docs/plans/converge_activation_repair.section-receipt.json"]
    write_deny: [".github/workflows/", "environment/program-execution/", "CANONICAL_LAW.md"]
  commands:
    allow: ["python3 skills/l9-issue-remediation/scripts/self_test.py", "python3 -m pytest tests/skills/l9_issue_remediation -q", ".pre-commit-config.yaml", "python3 skills/l9-issue-remediation/scripts/ownership.py", "PR_REMEDIATE=0 make pr"]
  network:
    mode: "named_services_only"
  secrets:
    access: "runtime_injected_only"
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
  - todo_id: "T8"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.make_issue_remediation_converge_actually_converge.v1"
dependency_topology_ref: "dag.plan.simple.make_issue_remediation_converge_actually_converge.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5"]
stress_and_disconfirm:
  disconfirming_cases: ["Can an unlabeled source bug still stay UNKNOWN after verification?", "Can a workflow path mention still exclude a source defect from CODEBASE?", "Can a merged PR that names the issue still fail to close when current-code confirmation shows the defect is gone?", "Can a Converge pass with an exists codebase issue still finish as report-only?", "Can a standing registry or nightly tracker become automatable because its body names a script path?"]
  assumption_failure_conditions: ["qualification mutates GitHub issues or pull requests", "the repair is mixed into feat/l9-feedback-gateway", "landing identity for a new fix PR drops the closing-keyword requirement"]
out_of_scope: ["Live issue drain or close of l9-repo-template issues", "Workflow edits, branch protection, and org secrets policy", "Merges from the issue skill", "Closing standing registries or nightly trackers", "Closing because a fix is only on an open PR", "Mass-closing HUMAN issues", "Mixing the change into feat/l9-feedback-gateway"]
convergence_contract_ref: "conv.plan.simple.make_issue_remediation_converge_actually_converge.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "Classify ownership after verification, write the result onto the issue row, and keep standing surfaces non-automatable"
    status: "pending"
  - id: "T2"
    content: "Close verified already-fixed issues when named merged-PR or default-branch evidence and current-code confirmation bound to the default-branch tip show the defect is gone"
    status: "pending"
  - id: "T3"
    content: "Require close or patch after verification, ask recommended-A questions for human leftovers, and mark report-only automatable runs incomplete"
    status: "pending"
  - id: "T4"
    content: "Fetch linked Quantum-L9 issues before clustering, keep closed links as context, and keep fetch errors partial"
    status: "pending"
  - id: "T5"
    content: "Update skill docs, commands, manifest, registries, Claude projection, and the additive AGENTS.md fragment, and bump the skill version to 1.5.0"
    status: "pending"
  - id: "T6"
    content: "Add behavioral tests for classification, already-fixed close, linked fetch, and incomplete report-only Converge, then run tests and lint"
    status: "pending"
  - id: "T7"
    content: "Qualify the saved l9-repo-template cases against the new rules without mutating GitHub issues"
    status: "pending"
  - id: "T8"
    content: "Scoped-commit authored paths, authorize L4 release, publish with PR_BASE set to the PR 2082 branch, and show the opened PR URL"
    status: "pending"
```
