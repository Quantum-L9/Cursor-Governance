---
name: "Improve issue remediation from the Converge lessons"
overview: "Repair skills/l9-issue-remediation so the next Converge run executes the l9-repo-template lessons: one runner, shared-defect clustering, bound confirmation evidence, and closeout that stays tied to each issue."
todos:
  - id: T1
    content: "Bump the skill to 1.6.0 and update commands, manifest, metadata, and the load-path contract"
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Add converge_run.py to classify, cluster, choose next actions, and report completeness without mutating GitHub by default"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Cluster linked issues only when they share one defect, and keep each member owning repository"
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T4
    content: "Record linked pull requests on every naming seed, and keep unresolved shorthand references unfetched"
    status: pending
    phase: execute
    depends_on: [T3]
  - id: T5
    content: "Require satisfied done criteria, observed facts, and existing inspected paths before an already-fixed close, and put those facts in the close comment"
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T6
    content: "Detect the session reference file in each touched owning repository, update it only in a checkout this run owns, and report a deferred update otherwise"
    status: pending
    phase: execute
    depends_on: [T5]
  - id: T7
    content: "Keep nightly trackers standing and record counted source findings as candidate defects"
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T8
    content: "Mark an unclosed already-fixed issue incomplete, and gate leftovers from classified ownership"
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T9
    content: "Preserve git revisions during redaction, raise severity from verified blocking impact, and record the memory breadcrumb namespace"
    status: pending
    phase: execute
    depends_on: [T7]
  - id: T10
    content: "Update skill references, registries, Claude projection, and the additive AGENTS.md fragment"
    status: pending
    phase: execute
    depends_on: [T4, T6, T8, T9]
  - id: T11
    content: "Add behavioral tests for the lesson repairs, then run tests and lint"
    status: pending
    phase: execute
    depends_on: [T10]
  - id: T12
    content: "Qualify the saved l9-repo-template evidence through the runner without mutating GitHub"
    status: pending
    phase: execute
    depends_on: [T11]
  - id: T13
    content: "Scoped-commit authored paths, authorize L4 release, publish against the PR 2086 branch, and show the opened PR URL"
    status: pending
    phase: execute
    depends_on: [T12]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: Improve issue remediation from the Converge lessons

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `improve_issue_remediation_from_the_converge_lessons_ae54bb36.plan.md`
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
| plan_id | `plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| name | Improve issue remediation from the Converge lessons |
| overview | Repair skills/l9-issue-remediation so the next Converge run executes the l9-repo-template lessons: one runner, shared-defect clustering, bound confirmation evidence, and closeout that stays tied to each issue. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-13T05:31:53+00:00 |
| updated_at | 2026-12-13T05:31:53+00:00 |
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
| captured_at | `2026-12-13T05:31:53+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-lessons` |
| branch | `agent/cursor/issue-remediation-lessons` |
| commit_sha | `9805ce242600cd88e188b37b3acb0215b070efd7` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Repair skills/l9-issue-remediation so the next Converge run executes the l9-repo-template lessons: one runner, shared-defect clustering, bound confirmation evidence, and closeout that stays tied to each issue.

### Scope in

- skills/l9-issue-remediation pack, commands/issues.md, archived issue command, AUTONOMY_MANIFEST reason text, AGENTS.md append-only fragment, generated skill registries, Claude projection, and tests/skills/l9_issue_remediation

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1 self_test.py passes against the repaired modules and asserts version 1.6.0 | `quality_gate` | V1: `python3 skills/l9-issue-remediation/scripts/self_test.py` → PASS: l9-issue-remediation self_test | `true` |
| SP-02 | V2 pytest tests/skills/l9_issue_remediation passes including shared-defect clustering, confirmation evidence, session reference, nightly candidates, completeness, leftover gating, redaction, and severity | `quality_gate` | V2: `python3 -m pytest tests/skills/l9_issue_remediation -q` → pytest exits 0 including the lesson cases | `true` |
| SP-03 | V3 read-only qualification of saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters, keeps standing surfaces non-automatable, and does not mutate GitHub issues | `quality_gate` | V3: `python3 skills/l9-issue-remediation/scripts/converge_run.py` → saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters and keeps standing surfaces non-automatable | `true` |
| SP-04 | V4 .pre-commit-config.yaml remains the hook catalog for this code change | `quality_gate` | V4: `.pre-commit-config.yaml` → changed-file hooks and locked ruff pass on the repair changeset | `true` |
| SP-05 | V5 later publication uses PR_BASE=origin/agent/cursor/issue-remediation-skill-fix-stack-stack PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL | `quality_gate` | V5: `PR_REMEDIATE=0 make pr` → publication succeeds and the finish report shows the opened PR URL | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| source_ref | `plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind execution worktree agent/cursor/issue-remediation-lessons at PR 2086 head 9805ce242600cd88e188b37b3acb0215b070efd7` | skill version 1.5.0 and the lesson gaps still reproduce | `true` |
| P1 | pre-validation (status `passed`) | `inventory clustering, confirmation, session reference, gate, redaction, and severity surfaces` | files listed and current behavior bound | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-issue-remediation/`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`, `environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json`, `tests/skills/l9_issue_remediation/`, `docs/plans/issue_converge_lessons.plan.md`, `docs/plans/issue_converge_lessons.plan.json`, `docs/plans/issue_converge_lessons.gar-decision.json`, `docs/plans/issue_converge_lessons.gar-run.json`, `docs/plans/issue_converge_lessons.section-receipt.json`
- **write_deny:** `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 skills/l9-issue-remediation/scripts/self_test.py`, `python3 -m pytest tests/skills/l9_issue_remediation -q`, `.pre-commit-config.yaml`, `python3 skills/l9-issue-remediation/scripts/converge_run.py`, `PR_REMEDIATE=0 make pr`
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
- standing surfaces stay non-automatable
- open PR is not closure

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md commands/issues.md commands/_archived/l9-issue-remediation.md skills/AUTONOMY_MANIFEST.yaml skills/l9-issue-remediation/agents/meta.yaml` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_run.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/cluster_rank.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/issue_ingest.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/close_resolved_issue.py skills/l9-issue-remediation/scripts/post_issue_comment.py` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/session_ref.py` | `false` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py` | `false` |
| T8 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_action.py skills/l9-issue-remediation/scripts/open_issues_gate.py` | `false` |
| T9 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/secret_redact.py skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/converge_run.py` | `false` |
| T10 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/references/ AGENTS.md ops/generated/skill-registry.json environment/agents/adapters/claude-code/generated/skill-registry.json` | `false` |
| T11 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/self_test.py tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py` | `false` |
| T12 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_run.py` | `false` |
| T13 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `docs` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T2 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T3 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T4 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T5 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T6 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T7 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T8 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T9 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T10 | `repository root` | `docs` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T11 | `repository root` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T12 | `skills/l9-issue-remediation/scripts` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T13 | `skills/l9-issue-remediation` | `ops` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| source_execution_ref | `plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (linked issues with different defects stay separate and already-fixed confirmation carries observed facts) → stop and repair the module that still encodes the lesson gap; C2 fails (self_test.py and pytest pass, and qualification stays read-only) → block publication and keep issues unmutated |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the lessons branch to PR 2086 head 9805ce242; leave GitHub issues unchanged |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 skills/l9-issue-remediation/scripts/self_test.py`
- re-run `python3 -m pytest tests/skills/l9_issue_remediation -q`
- re-run `.pre-commit-config.yaml`
- re-run `python3 skills/l9-issue-remediation/scripts/converge_run.py`
- re-run `PR_REMEDIATE=0 make pr`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 13 todo(s) |
| uncertainty | `medium` — 2 unknown(s), 0 blocking |
| blast_radius | `high` — a partial repair leaves the next Converge run clustering related issues together and closing without re-checkable evidence |
| architectural_boundaries_crossed | `issue remediation skill pack`, `AGENTS.md additive fragment`, `generated skill registries` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Bump the skill to 1.6.0 and update commands, manifest, metadata, and the load-path contract | Cursor Build agent | `medium` | M | `[]` | `skills/l9-issue-remediation/SKILL.md`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `skills/l9-issue-remediation/agents/meta.yaml` |
| T2 | Add converge_run.py to classify, cluster, choose next actions, and report completeness without mutating GitHub by default | Cursor Build agent | `high` | L | `[T1]` | `skills/l9-issue-remediation/scripts/converge_run.py` |
| T3 | Cluster linked issues only when they share one defect, and keep each member owning repository | Cursor Build agent | `high` | M | `[T2]` | `skills/l9-issue-remediation/scripts/cluster_rank.py` |
| T4 | Record linked pull requests on every naming seed, and keep unresolved shorthand references unfetched | Cursor Build agent | `medium` | M | `[T3]` | `skills/l9-issue-remediation/scripts/issue_ingest.py` |
| T5 | Require satisfied done criteria, observed facts, and existing inspected paths before an already-fixed close, and put those facts in the close comment | Cursor Build agent | `high` | L | `[T2]` | `skills/l9-issue-remediation/scripts/close_resolved_issue.py`, `skills/l9-issue-remediation/scripts/post_issue_comment.py` |
| T6 | Detect the session reference file in each touched owning repository, update it only in a checkout this run owns, and report a deferred update otherwise | Cursor Build agent | `medium` | M | `[T5]` | `skills/l9-issue-remediation/scripts/session_ref.py` |
| T7 | Keep nightly trackers standing and record counted source findings as candidate defects | Cursor Build agent | `medium` | M | `[T2]` | `skills/l9-issue-remediation/scripts/ownership.py` |
| T8 | Mark an unclosed already-fixed issue incomplete, and gate leftovers from classified ownership | Cursor Build agent | `medium` | M | `[T2]` | `skills/l9-issue-remediation/scripts/converge_action.py`, `skills/l9-issue-remediation/scripts/open_issues_gate.py` |
| T9 | Preserve git revisions during redaction, raise severity from verified blocking impact, and record the memory breadcrumb namespace | Cursor Build agent | `medium` | M | `[T7]` | `skills/l9-issue-remediation/scripts/secret_redact.py`, `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/converge_run.py` |
| T10 | Update skill references, registries, Claude projection, and the additive AGENTS.md fragment | Cursor Build agent | `medium` | L | `[T4, T6, T8, T9]` | `skills/l9-issue-remediation/references/`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json` |
| T11 | Add behavioral tests for the lesson repairs, then run tests and lint | Cursor Build agent | `medium` | L | `[T10]` | `skills/l9-issue-remediation/scripts/self_test.py`, `tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py` |
| T12 | Qualify the saved l9-repo-template evidence through the runner without mutating GitHub | Cursor Build agent | `medium` | M | `[T11]` | `skills/l9-issue-remediation/scripts/converge_run.py` |
| T13 | Scoped-commit authored paths, authorize L4 release, publish against the PR 2086 branch, and show the opened PR URL | Cursor Build agent | `medium` | S | `[T12]` | `skills/l9-issue-remediation/SKILL.md` |

**Critical path:** T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8 → T9 → T10 → T11 → T12 → T13

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | runner, clustering, confirmation, session reference, completeness, gate, redaction, and severity enforce the lesson contract | surface alignment and behavioral tests |
| M2 | behavioral suites pass and read-only qualification records the required evidence | publication of the Converge lessons repair |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | linked issues with different defects stay separate and already-fixed confirmation carries observed facts | stop and repair the module that still encodes the lesson gap |
| C2 | M2 | self_test.py and pytest pass, and qualification stays read-only | block publication and keep issues unmutated |

### Leverage

- **Ranked todos:** `T2`, `T3`, `T5`, `T8`, `T9`, `T4`, `T6`, `T7`, `T1`, `T10`, `T11`, `T12`, `T13`
- **Shared causes:** hand-assembled Converge steps; link-only clustering; agent-authored confirmation without observed facts; first-pass ownership used for leftover gating
- **Deletions / consolidations:** stop unioning linked issues that do not share one defect; stop treating unclassified UNKNOWN as leftover-only

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `update` | `T10` | append a named fragment for the Converge lesson repairs |
| CANONICAL_LAW.md | `n_a` | — | this repair does not change constitutional law |
| TODO.md | `n_a` | — | this repair does not own the Cursor-Governance task-queue file |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/self_test.py` | PASS: l9-issue-remediation self_test | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest tests/skills/l9_issue_remediation -q` | pytest exits 0 including the lesson cases | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/converge_run.py` | saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters and keeps standing surfaces non-automatable | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | changed-file hooks and locked ruff pass on the repair changeset | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `PR_REMEDIATE=0 make pr` | publication succeeds and the finish report shows the opened PR URL | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Can a link alone still union issues that name different defects?
- Can an already-fixed close succeed without observed facts or satisfied done criteria?
- Can an unclosed already-fixed issue still finish as complete?
- Can phone redaction still rewrite a git revision?
- Can a standing nightly tracker become automatable because it names source findings?

### Assumption failure conditions

- qualification mutates GitHub issues or pull requests
- the repair is mixed into feat/l9-feedback-gateway
- a TODO-only pull request is opened on another repository

### Blast radius notes

- a partial repair leaves the next Converge run clustering related issues together and closing without re-checkable evidence

### Rollback constraints

- revert the lessons branch to PR 2086 head 9805ce242; leave GitHub issues unchanged

### Risks

| risk | mitigation |
|------|------------|
| shared-defect clustering could split issues that truly share one fix | union only when owning repository matches and inspected paths overlap or a shared defect key is named |
| stricter confirmation could refuse a valid already-fixed close | require observed facts and existing paths while keeping named merged evidence and tip binding |
| AGENTS.md is additive-only | append a named fragment beside the existing issue fragments and leave historical paragraphs unchanged |

## Out of scope

- Live issue close, comment, or reopen during this repair
- Workflow edits, branch protection, and org secrets policy
- Merges from the issue skill
- Closing standing registries or nightly trackers
- Changing ops/graphiti/hydration/redaction.py
- Creating TODO.md or opening a TODO-only pull request
- Mixing the change into feat/l9-feedback-gateway
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
| source_ref | `plan.simple.improve_issue_remediation_from_the_converge_lessons.v1` |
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
| `unknown` | U1 | Does the projected Claude skill destination resolve under the execution worktree or the user skill directory? — wiring reads the projected SKILL.md and fails if version is not 1.6.0 | `probe` |
| `unknown` | U2 | Will publication against the PR 2086 branch require an authorized non-main base? — set L9_TASK_BASE_AUTHORIZED only if the gate requires it | `probe` |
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
  plan_id: "plan.simple.improve_issue_remediation_from_the_converge_lessons.v1"
  name: "Improve issue remediation from the Converge lessons"
  overview: "Repair skills/l9-issue-remediation so the next Converge run executes the l9-repo-template lessons: one runner, shared-defect clustering, bound confirmation evidence, and closeout that stays tied to each issue."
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
  commit_sha: "9805ce242600cd88e188b37b3acb0215b070efd7"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Repair skills/l9-issue-remediation so the next Converge run executes the l9-repo-template lessons: one runner, shared-defect clustering, bound confirmation evidence, and closeout that stays tied to each issue."
  success_properties:
    - id: "SP-01"
      property: "V1 self_test.py passes against the repaired modules and asserts version 1.6.0"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2 pytest tests/skills/l9_issue_remediation passes including shared-defect clustering, confirmation evidence, session reference, nightly candidates, completeness, leftover gating, redaction, and severity"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3 read-only qualification of saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters, keeps standing surfaces non-automatable, and does not mutate GitHub issues"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4 .pre-commit-config.yaml remains the hook catalog for this code change"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5 later publication uses PR_BASE=origin/agent/cursor/issue-remediation-skill-fix-stack-stack PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL"
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-issue-remediation/", "commands/issues.md", "commands/_archived/l9-issue-remediation.md", "skills/AUTONOMY_MANIFEST.yaml", "AGENTS.md", "ops/generated/skill-registry.json", "environment/agents/adapters/claude-code/generated/skill-registry.json", "environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json", "tests/skills/l9_issue_remediation/", "docs/plans/issue_converge_lessons.plan.md", "docs/plans/issue_converge_lessons.plan.json", "docs/plans/issue_converge_lessons.gar-decision.json", "docs/plans/issue_converge_lessons.gar-run.json", "docs/plans/issue_converge_lessons.section-receipt.json"]
    write_deny: [".github/workflows/", "environment/program-execution/", "CANONICAL_LAW.md", "ops/graphiti/hydration/redaction.py"]
  commands:
    allow: ["python3 skills/l9-issue-remediation/scripts/self_test.py", "python3 -m pytest tests/skills/l9_issue_remediation -q", ".pre-commit-config.yaml", "python3 skills/l9-issue-remediation/scripts/converge_run.py", "PR_REMEDIATE=0 make pr"]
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
  - todo_id: "T9"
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
  - todo_id: "T12"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T13"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1"
dependency_topology_ref: "dag.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5"]
stress_and_disconfirm:
  disconfirming_cases: ["Can a link alone still union issues that name different defects?", "Can an already-fixed close succeed without observed facts or satisfied done criteria?", "Can an unclosed already-fixed issue still finish as complete?", "Can phone redaction still rewrite a git revision?", "Can a standing nightly tracker become automatable because it names source findings?"]
  assumption_failure_conditions: ["qualification mutates GitHub issues or pull requests", "the repair is mixed into feat/l9-feedback-gateway", "a TODO-only pull request is opened on another repository"]
out_of_scope: ["Live issue close, comment, or reopen during this repair", "Workflow edits, branch protection, and org secrets policy", "Merges from the issue skill", "Closing standing registries or nightly trackers", "Changing ops/graphiti/hydration/redaction.py", "Creating TODO.md or opening a TODO-only pull request", "Mixing the change into feat/l9-feedback-gateway"]
convergence_contract_ref: "conv.plan.simple.improve_issue_remediation_from_the_converge_lessons.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "Bump the skill to 1.6.0 and update commands, manifest, metadata, and the load-path contract"
    status: "pending"
  - id: "T2"
    content: "Add converge_run.py to classify, cluster, choose next actions, and report completeness without mutating GitHub by default"
    status: "pending"
  - id: "T3"
    content: "Cluster linked issues only when they share one defect, and keep each member owning repository"
    status: "pending"
  - id: "T4"
    content: "Record linked pull requests on every naming seed, and keep unresolved shorthand references unfetched"
    status: "pending"
  - id: "T5"
    content: "Require satisfied done criteria, observed facts, and existing inspected paths before an already-fixed close, and put those facts in the close comment"
    status: "pending"
  - id: "T6"
    content: "Detect the session reference file in each touched owning repository, update it only in a checkout this run owns, and report a deferred update otherwise"
    status: "pending"
  - id: "T7"
    content: "Keep nightly trackers standing and record counted source findings as candidate defects"
    status: "pending"
  - id: "T8"
    content: "Mark an unclosed already-fixed issue incomplete, and gate leftovers from classified ownership"
    status: "pending"
  - id: "T9"
    content: "Preserve git revisions during redaction, raise severity from verified blocking impact, and record the memory breadcrumb namespace"
    status: "pending"
  - id: "T10"
    content: "Update skill references, registries, Claude projection, and the additive AGENTS.md fragment"
    status: "pending"
  - id: "T11"
    content: "Add behavioral tests for the lesson repairs, then run tests and lint"
    status: "pending"
  - id: "T12"
    content: "Qualify the saved l9-repo-template evidence through the runner without mutating GitHub"
    status: "pending"
  - id: "T13"
    content: "Scoped-commit authored paths, authorize L4 release, publish against the PR 2086 branch, and show the opened PR URL"
    status: "pending"
```
