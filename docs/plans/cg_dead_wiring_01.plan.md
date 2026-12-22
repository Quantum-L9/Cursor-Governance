---
name: "CG-DEAD-WIRING-01: retire proven-dead configuration and wiring"
overview: "Remove environment variables, flags, hook files, scripts, a Make target and functions that a repository-wide search proves have no consumer, preserving every live capability and fail-closed gate and touching no path claimed by another campaign"
todos:
  - id: T1
    content: "Remove L9_AUTONOMY_REMEDIATION_SKILL from the settings template, hosted overlay keys, web env example and doctrine map; list it in RETIRED_ACCOUNT_FIELDS"
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Remove the unread switches L9_CI_PARITY_WAIT, L9_GATE_STRICT_LEGACY, GOVERNANCE_HARDENING_ENABLED and L9_ENABLE_WORKFLOWS_*"
    status: pending
    phase: execute
    depends_on: []
  - id: T3
    content: "Delete the retired sessionEnd hygiene hook, the retired plan-kernel execute gate with its --execute-gate entry, and the hyphen-named code-graph stub; keep execute_verdict and the prune entries"
    status: pending
    phase: execute
    depends_on: []
  - id: T4
    content: "Delete settings.node.json, three unreferenced scripts, the broken tool_pattern_extractor.py and the hygiene-fix target"
    status: pending
    phase: execute
    depends_on: []
  - id: T5
    content: "Remove six functions with no caller"
    status: pending
    phase: execute
    depends_on: []
  - id: T6
    content: "Regenerate Claude settings, account-field docs, rule projections and rule manifests through their generators"
    status: pending
    phase: execute
    depends_on: [T1, T2]
  - id: T7
    content: "Repair the overlay shell test fixture, which failed on main because it did not copy two sourced libraries"
    status: pending
    phase: execute
    depends_on: [T5]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: CG-DEAD-WIRING-01: retire proven-dead configuration and wiring

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring_313c38b9.plan.md`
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
| plan_id | `plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| name | CG-DEAD-WIRING-01: retire proven-dead configuration and wiring |
| overview | Remove environment variables, flags, hook files, scripts, a Make target and functions that a repository-wide search proves have no consumer, preserving every live capability and fail-closed gate and touching no path claimed by another campaign |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial` |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-22T13:46:30+00:00 |
| updated_at | 2026-12-22T13:46:30+00:00 |
| depth | `deep` |
| estimate | 1 PR |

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
| captured_at | `2026-12-22T13:46:30+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/root/.l9/gov-worktrees/claude-code__cg-dead-wiring-01` |
| branch | `agent/claude-code/cg-dead-wiring-01` |
| commit_sha | `6f5b0ad67ef0966af19ead304a6b89c272563898` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Remove environment variables, flags, hook files, scripts, a Make target and functions that a repository-wide search proves have no consumer, preserving every live capability and fail-closed gate and touching no path claimed by another campaign

### Scope in

- unread environment variables and documented switches
- unregistered hook files and their entry points
- unreferenced scripts and settings files
- an echo-only Make target
- functions with no caller

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | Every retired name has zero readers and zero declarations outside the append-only law row, the claimed Manus example and the frozen test baseline (V1) | `quality_gate` | V1: `git grep -n for each retired name` → hits only in CANONICAL_LAW.md, the Manus example, the frozen baseline and historical plans | `true` |
| SP-02 | Claude Code and Cursor wiring checks pass after the removals (V2) | `quality_gate` | V2: `bash ops/scripts/check_governance_wiring.sh && make claude-env` → RESULT: PASS and STRUCTURAL_PASS | `true` |
| SP-03 | Targeted tests for every touched module pass (V3) | `quality_gate` | V3: `pytest on the test modules that own the touched files` → all pass | `true` |
| SP-04 | A retired hook registration is still pruned (V4) | `quality_gate` | V4: `bash ops/scripts/tests/test_hooks_registry_prune.sh` → retired registrations still pruned | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| source_ref | `plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind the worktree agent/claude-code/cg-dead-wiring-01 at origin/main 4173df8` | agent_worktree_start.sh RESULT: PASS | `true` |
| P1 | pre-validation (status `passed`) | `python3 ops/autonomy/cto_claims.py check --repo Quantum-L9/Cursor-Governance --paths <retire paths>` | no live claim on a path this plan edits | `true` |
| P2 | pre-validation (status `pending`) | `.pre-commit-config.yaml is the hook catalog; publication runs make pr` | gate passes | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `the files named in T1 to T7`
- **write_deny:** `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/`
- **delete_allow:** `ops/hooks/session_end_repo_hygiene.sh`, `ops/hooks/plan-kernel-execute-gate.sh`, `ops/hooks/pre-tool-use-code-graph-gate.sh`, `ops/hooks/plan_kernel_gate.py`, `ops/hooks/README.md`, `ops/scripts/REPO_HYGIENE.md`, `tests/ops/scripts/test_session_end_dirt_close.py`, `environment/ide/settings.node.json`, `environment/ide/README.md`, `ops/scripts/lib/wave_prefix.py`, `ops/scripts/workspace_wire.py`, `ops/scripts/tenx_status.sh`, `ops/scripts/tool_pattern_extractor.py`, `ops/make/quality.mk`, `ops/scripts/compose_pr_body.py`, `ops/scripts/scan_launchagents.py`, `ops/scripts/session_end_preserve.py`, `ops/scripts/session_start_runtime_report.py`, `ops/scripts/lib/path_contracts.sh`, `tools/l9_agent_ui_control/websocket_client.py`

### Commands

- **allow:** `bash ops/scripts/check_governance_wiring.sh`, `make claude-env`, `.pre-commit-config.yaml`, `git grep -n for each retired name`, `bash ops/scripts/check_governance_wiring.sh && make claude-env`, `pytest on the test modules that own the touched files`, `bash ops/scripts/tests/test_hooks_registry_prune.sh`, `.pre-commit-config.yaml via make pr`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `none` |
| allowed_services | none |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- fail-closed execution and merge gates
- registry prune of retired hooks
- append-only root files

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- environment/agents/adapters/claude-code/settings.template.json environment/agents/adapters/claude-code/overlay_hosted_settings_env.py environment/agents/adapters/claude-code/web/environment.env.example environment/agents/adapters/claude-code/verify_account_env.py skills/l9-bounded-autonomy/references/doctrine-map.md` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- environment/agents/adapters/claude-code/web/environment.env.example rules/48-make-pr-remediation.mdc .env.example workflows/README.md` | `false` |
| T3 | `destructive_filesystem_mutation` | `unsafe_blind_repeat` | `manual_only` | `git restore -- ops/hooks/session_end_repo_hygiene.sh ops/hooks/plan-kernel-execute-gate.sh ops/hooks/pre-tool-use-code-graph-gate.sh ops/hooks/plan_kernel_gate.py ops/hooks/README.md ops/scripts/REPO_HYGIENE.md tests/ops/scripts/test_session_end_dirt_close.py` | `false` |
| T4 | `destructive_filesystem_mutation` | `unsafe_blind_repeat` | `manual_only` | `git restore -- environment/ide/settings.node.json environment/ide/README.md ops/scripts/lib/wave_prefix.py ops/scripts/workspace_wire.py ops/scripts/tenx_status.sh ops/scripts/tool_pattern_extractor.py ops/make/quality.mk` | `false` |
| T5 | `destructive_filesystem_mutation` | `unsafe_blind_repeat` | `manual_only` | `git restore -- ops/scripts/compose_pr_body.py ops/scripts/scan_launchagents.py ops/scripts/session_end_preserve.py ops/scripts/session_start_runtime_report.py ops/scripts/lib/path_contracts.sh tools/l9_agent_ui_control/websocket_client.py` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- .claude/settings.json docs/ACCOUNT_FIELDS.md docs/account-fields/ENVIRONMENT_VARIABLES.md environment/generated/llm-rules/48-make-pr-remediation.md environment/generated/llm-rules/MANIFEST.json rules/RULES-MANIFEST.json rules/RULES-MANIFEST.md rules/RULES-MANIFEST.yaml` | `false` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/scripts/tests/test_workspace_rules_overlay.sh` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `ops` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |
| T2 | `repository root` | `ops` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |
| T3 | `repository root` | `ops` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |
| T4 | `repository root` | `ops` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |
| T5 | `repository root` | `ops` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |
| T6 | `repository root` | `ops` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |
| T7 | `ops/scripts/tests` | `assurance` | `fail-closed execution and merge gates`, `registry prune of retired hooks`, `append-only root files` | `ops/memory/`, `ops/autonomy/`, `ops/graphiti/`, `ops/secrets/`, `ops/command_center/`, `environment/program-execution/`, `environment/agents/adapters/manus/`, `CANONICAL_LAW.md`, `AGENTS.md`, `Makefile`, `Repo.mk`, `.github/workflows/` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| source_execution_ref | `plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `true` |
| trigger_conditions | C1 fails (git grep of each retired name returns only excluded paths) → restore the item and record it as Retain; C2 fails (V2, V3 and V4 pass) → stop publication and repair |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the pull request; every change is a deletion or a regenerated artifact with no data migration |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `bash ops/scripts/check_governance_wiring.sh`
- re-run `make claude-env`
- re-run `.pre-commit-config.yaml`
- re-run `git grep -n for each retired name`
- re-run `bash ops/scripts/check_governance_wiring.sh && make claude-env`
- re-run `pytest on the test modules that own the touched files`
- re-run `bash ops/scripts/tests/test_hooks_registry_prune.sh`
- re-run `.pre-commit-config.yaml via make pr`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `medium` — highest todo risk across 7 todo(s) |
| uncertainty | `low` — 0 unknown(s), 0 blocking |
| blast_radius | `medium` — Claude settings template and hosted overlay, Cursor hook directory, one Make file; a wrong deletion surfaces as a missing-file error at session start or in the publication gate |
| architectural_boundaries_crossed | none |
| external_systems_touched | none |
| migration_required | `false` |
| unknown_dependency_count | `0` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Not activated — PLAN_DOCUMENT declares no irreversible or external write.

## Regeneration extinguishment *(optional — retirement/deprecation)*

Not activated — PLAN_DOCUMENT declares no retirement or deprecation.

## Execution DAG

`schema_ref:` `canonical.schema.dependency_topology.v1`
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Remove L9_AUTONOMY_REMEDIATION_SKILL from the settings template, hosted overlay keys, web env example and doctrine map; list it in RETIRED_ACCOUNT_FIELDS | Cursor Build agent | `low` | S | `[]` | `environment/agents/adapters/claude-code/settings.template.json`, `environment/agents/adapters/claude-code/overlay_hosted_settings_env.py`, `environment/agents/adapters/claude-code/web/environment.env.example`, `environment/agents/adapters/claude-code/verify_account_env.py`, `skills/l9-bounded-autonomy/references/doctrine-map.md` |
| T2 | Remove the unread switches L9_CI_PARITY_WAIT, L9_GATE_STRICT_LEGACY, GOVERNANCE_HARDENING_ENABLED and L9_ENABLE_WORKFLOWS_* | Cursor Build agent | `low` | S | `[]` | `environment/agents/adapters/claude-code/web/environment.env.example`, `rules/48-make-pr-remediation.mdc`, `.env.example`, `workflows/README.md` |
| T3 | Delete the retired sessionEnd hygiene hook, the retired plan-kernel execute gate with its --execute-gate entry, and the hyphen-named code-graph stub; keep execute_verdict and the prune entries | Cursor Build agent | `medium` | S | `[]` | `ops/hooks/session_end_repo_hygiene.sh`, `ops/hooks/plan-kernel-execute-gate.sh`, `ops/hooks/pre-tool-use-code-graph-gate.sh`, `ops/hooks/plan_kernel_gate.py`, `ops/hooks/README.md`, `ops/scripts/REPO_HYGIENE.md`, `tests/ops/scripts/test_session_end_dirt_close.py` |
| T4 | Delete settings.node.json, three unreferenced scripts, the broken tool_pattern_extractor.py and the hygiene-fix target | Cursor Build agent | `low` | S | `[]` | `environment/ide/settings.node.json`, `environment/ide/README.md`, `ops/scripts/lib/wave_prefix.py`, `ops/scripts/workspace_wire.py`, `ops/scripts/tenx_status.sh`, `ops/scripts/tool_pattern_extractor.py`, `ops/make/quality.mk` |
| T5 | Remove six functions with no caller | Cursor Build agent | `low` | S | `[]` | `ops/scripts/compose_pr_body.py`, `ops/scripts/scan_launchagents.py`, `ops/scripts/session_end_preserve.py`, `ops/scripts/session_start_runtime_report.py`, `ops/scripts/lib/path_contracts.sh`, `tools/l9_agent_ui_control/websocket_client.py` |
| T6 | Regenerate Claude settings, account-field docs, rule projections and rule manifests through their generators | Cursor Build agent | `low` | S | `[T1, T2]` | `.claude/settings.json`, `docs/ACCOUNT_FIELDS.md`, `docs/account-fields/ENVIRONMENT_VARIABLES.md`, `environment/generated/llm-rules/48-make-pr-remediation.md`, `environment/generated/llm-rules/MANIFEST.json`, `rules/RULES-MANIFEST.json`, `rules/RULES-MANIFEST.md`, `rules/RULES-MANIFEST.yaml` |
| T7 | Repair the overlay shell test fixture, which failed on main because it did not copy two sourced libraries | Cursor Build agent | `low` | S | `[T5]` | `ops/scripts/tests/test_workspace_rules_overlay.sh` |

**Critical path:** T1 → T2 → T6

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | dead declarations and files removed | regeneration |
| M2 | derived artifacts regenerated and qualification green | publication |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | git grep of each retired name returns only excluded paths | restore the item and record it as Retain |
| C2 | M2 | V2, V3 and V4 pass | stop publication and repair |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`, `T4`, `T5`, `T6`, `T7`
- **Shared causes:** retired behaviour left its configuration and entry points behind
- **Deletions / consolidations:** eight files deleted; twelve environment variable names retired; one Make target removed; six functions and one CLI entry removed

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `n_a` | — | append-only and no retired item changes an operating instruction |
| CANONICAL_LAW.md | `n_a` | — | under a live claim in registry issue 1198; the GOVERNANCE_HARDENING_ENABLED row is deferred to its owner |
| ops/hooks/README.md | `update` | `T3` | — |
| environment/ide/README.md | `update` | `T4` | — |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `git grep -n for each retired name` | hits only in CANONICAL_LAW.md, the Manus example, the frozen baseline and historical plans | `passed` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `bash ops/scripts/check_governance_wiring.sh && make claude-env` | RESULT: PASS and STRUCTURAL_PASS | `passed` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `pytest on the test modules that own the touched files` | all pass | `passed` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `bash ops/scripts/tests/test_hooks_registry_prune.sh` | retired registrations still pruned | `passed` |
| E-V5 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml via make pr` | gate PASS | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Does anything outside this repository read a retired name or call a deleted script?
- Does a stale hooks.json that still names a deleted hook break a session?
- Does removing a key from the account example force a re-paste or fail the account verifier?

### Assumption failure conditions

- an operator shell or another repository sets or calls a retired item, which a static search of this repository cannot see

### Blast radius notes

- Claude settings template and hosted overlay, Cursor hook directory, one Make file; a wrong deletion surfaces as a missing-file error at session start or in the publication gate

### Rollback constraints

- revert the pull request; every change is a deletion or a regenerated artifact with no data migration

### Risks

| risk | mitigation |
|------|------------|
| a consumer outside the repository | only items with no in-repo consumer and no documented external contract are retired; the chat-export chain with known cross-repo callers is deferred |
| weakening a fail-closed gate | execute_verdict and the combined shell gate are untouched and their tests pass |

## Out of scope

- Command Center, Graphiti provider, capability broker, archived skills and commands, founder docs migration
- ops/memory, ops/autonomy, autonomy, environment/program-execution, ops/ci_parity, ops/secrets, .github/workflows
- paths under a live claim in registry issue 1198: environment/agents/adapters/manus and CANONICAL_LAW.md
- the chat-export chain named in CANONICAL_LAW.md
- test selection and new features
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
| source_ref | `plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1` |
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
- **observed_evidence_refs:** E-V1, E-V2, E-V3, E-V4
- **missing_evidence:** E-V5

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `open_blocker` | stop_reason | executed locally; publication gate pending | planning convergence `partial` |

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
  plan_id: "plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1"
  name: "CG-DEAD-WIRING-01: retire proven-dead configuration and wiring"
  overview: "Remove environment variables, flags, hook files, scripts, a Make target and functions that a repository-wide search proves have no consumer, preserving every live capability and fail-closed gate and touching no path claimed by another campaign"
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
  commit_sha: "6f5b0ad67ef0966af19ead304a6b89c272563898"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Remove environment variables, flags, hook files, scripts, a Make target and functions that a repository-wide search proves have no consumer, preserving every live capability and fail-closed gate and touching no path claimed by another campaign"
  success_properties:
    - id: "SP-01"
      property: "Every retired name has zero readers and zero declarations outside the append-only law row, the claimed Manus example and the frozen test baseline (V1)"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "Claude Code and Cursor wiring checks pass after the removals (V2)"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "Targeted tests for every touched module pass (V3)"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "A retired hook registration is still pruned (V4)"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1"
execution_envelope:
  filesystem:
    write_allow: ["the files named in T1 to T7"]
    write_deny: ["ops/memory/", "ops/autonomy/", "ops/graphiti/", "ops/secrets/", "ops/command_center/", "environment/program-execution/", "environment/agents/adapters/manus/", "CANONICAL_LAW.md", "AGENTS.md", "Makefile", "Repo.mk", ".github/workflows/"]
  commands:
    allow: ["bash ops/scripts/check_governance_wiring.sh", "make claude-env", ".pre-commit-config.yaml", "git grep -n for each retired name", "bash ops/scripts/check_governance_wiring.sh && make claude-env", "pytest on the test modules that own the touched files", "bash ops/scripts/tests/test_hooks_registry_prune.sh", ".pre-commit-config.yaml via make pr"]
  network:
    mode: "none"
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
    side_effects: "destructive_filesystem_mutation"
    idempotency: "unsafe_blind_repeat"
    retry: "manual_only"
  - todo_id: "T4"
    side_effects: "destructive_filesystem_mutation"
    idempotency: "unsafe_blind_repeat"
    retry: "manual_only"
  - todo_id: "T5"
    side_effects: "destructive_filesystem_mutation"
    idempotency: "unsafe_blind_repeat"
    retry: "manual_only"
  - todo_id: "T6"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T7"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1"
dependency_topology_ref: "dag.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5"]
stress_and_disconfirm:
  disconfirming_cases: ["Does anything outside this repository read a retired name or call a deleted script?", "Does a stale hooks.json that still names a deleted hook break a session?", "Does removing a key from the account example force a re-paste or fail the account verifier?"]
  assumption_failure_conditions: ["an operator shell or another repository sets or calls a retired item, which a static search of this repository cannot see"]
out_of_scope: ["Command Center, Graphiti provider, capability broker, archived skills and commands, founder docs migration", "ops/memory, ops/autonomy, autonomy, environment/program-execution, ops/ci_parity, ops/secrets, .github/workflows", "paths under a live claim in registry issue 1198: environment/agents/adapters/manus and CANONICAL_LAW.md", "the chat-export chain named in CANONICAL_LAW.md", "test selection and new features"]
convergence_contract_ref: "conv.plan.simple.cg_dead_wiring_01_retire_proven_dead_configuration_and_wiring.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "Remove L9_AUTONOMY_REMEDIATION_SKILL from the settings template, hosted overlay keys, web env example and doctrine map; list it in RETIRED_ACCOUNT_FIELDS"
    status: "pending"
  - id: "T2"
    content: "Remove the unread switches L9_CI_PARITY_WAIT, L9_GATE_STRICT_LEGACY, GOVERNANCE_HARDENING_ENABLED and L9_ENABLE_WORKFLOWS_*"
    status: "pending"
  - id: "T3"
    content: "Delete the retired sessionEnd hygiene hook, the retired plan-kernel execute gate with its --execute-gate entry, and the hyphen-named code-graph stub; keep execute_verdict and the prune entries"
    status: "pending"
  - id: "T4"
    content: "Delete settings.node.json, three unreferenced scripts, the broken tool_pattern_extractor.py and the hygiene-fix target"
    status: "pending"
  - id: "T5"
    content: "Remove six functions with no caller"
    status: "pending"
  - id: "T6"
    content: "Regenerate Claude settings, account-field docs, rule projections and rule manifests through their generators"
    status: "pending"
  - id: "T7"
    content: "Repair the overlay shell test fixture, which failed on main because it did not copy two sourced libraries"
    status: "pending"
```
