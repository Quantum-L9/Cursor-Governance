---
kernel_pass:
  bound_path: docs/plans/codeql_merge_bind_afdb14a8.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: '2026-11-20T01:25:00Z'
    body_sha256: "2d4e9d6a1ef5a5e7d461a5da61c2b6d69c8947005a4a5891875e590054b74d5b"
    deltas:
      - tightened TASK-002 wording to forbid inventing the bundle digest
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: '2026-11-20T01:26:00Z'
    body_sha256: "2d4e9d6a1ef5a5e7d461a5da61c2b6d69c8947005a4a5891875e590054b74d5b"
    deltas:
      - no material delta
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: '2026-11-20T01:27:00Z'
    body_sha256: "2d4e9d6a1ef5a5e7d461a5da61c2b6d69c8947005a4a5891875e590054b74d5b"
    deltas:
      - validated against the renderer stamp-or-refuse and kernel receipt contracts

name: "CodeQL merge bind"
overview: "Take the six-minute CodeQL quality analyze off the pull-request critical path: pull requests and pushes to main run the default query suite with no queries key and no query-filters, so Python overlay analysis reuses the cached main database; security-extended runs nightly on main only and is not a required check."
todos:
  - id: T1
    content: "Delete the queries block and the query-filters block from .github/codeql/codeql-config.yml so pull-request and main-push analysis uses the default suite; keep the docs paths-ignore and the tests exclusions; update the CodeQL bullet in ARCHITECTURE.md. Do not add a guard job and do not remove paths-ignore."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Pin .github/workflows/codeql.yml, .github/workflows/codeql-reusable.yml, docs/handoffs/codeql-caller-template.yml and ops/ci_parity/tools.yaml to the suite commit. Read the overlay-capable codeql-action release and copy its linux64 bundle version, url and sha256 into ops/ci_parity/tools.yaml; never invent that digest (UNK-001). Do not leave CLI 2.27.0 recorded against a newer action."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Add .github/workflows/codeql-nightly.yml running on a nightly schedule and workflow_dispatch against main, selecting security-extended, with no pull_request trigger; it is not a required check. A per-rule-id exclusion ledger may live only on this job."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T4
    content: "After a hosted Claude commit whose diff touches logging, subprocess, path, pathlib, requests, urllib or httpx, ci_parity_posttool.py tells the agent to read python3 ops/ci_parity/run.py --status and the codeql receipt before publish. A missing receipt or a codeql database-create failure is not a pass. Do not start a second scan and do not edit ops/scripts/run_pr_gate.sh."
    status: pending
    phase: execute
    depends_on: []
  - id: T5
    content: "Append the repeat rule to the CodeQL remediation reference: the first fire of a rule id is a code fix; a second fire of the same rule id may add a pack only on the nightly job. This campaign writes no pack; a pack on the pull-request config would disable overlay."
    status: pending
    phase: execute
    depends_on: []
  - id: T6
    content: "Inspect the first pull-request CodeQL log after the pin lands and record whether it says overlay mode or NonDefaultQueries, with the wall clock beside the previous six minutes, in docs/program-execution/codeql-merge-bind-observation.md. NonDefaultQueries fails the gate and the campaign is not converged. Do not add a required check."
    status: pending
    phase: execute
    depends_on: [T2, T3]
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/Users/ib-mac/Cursor-Governance/.l9/plans/codeql-merge-bind/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "1939c81eabf718b937ac1e8104e23a68103a86039698b6aacccefee8ba49378b"
campaign_blueprint: "/Users/ib-mac/Cursor-Governance/.l9/plans/codeql-merge-bind/blueprint"
---
# PLAN: CodeQL merge bind

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `codeql_merge_bind_53f46c44.plan.md`
> **Law:** executable only when baseline matches, capability probes pass, invariants match, and envelope is respected. Markdown completeness alone is insufficient.

## Execute via @environment/program-execution + autonomy (required)

**Authority order (fail-closed — see `environment/agents/PEER_EXECUTION.md`):**

```text
this .plan.md  (intent / envelope / DAG / success properties)
        │ project
        ▼
@environment/program-execution   HOW work executes (authoritative)
  Blueprint → Program Lock → Controller admit/claim/render/verify/handoff
        │ lease (narrow-never-widen)
        ▼
root autonomy/  +  @autonomy (/autonomy → l9-bounded-autonomy)
  MAY the leased agent act?  (packet, lanes, PR poll) — owns_program_state: false
        │
        ▼
Peer Execution Core -> thin provider
  provider_ref: <provider_ref>
```

Program leases are authoritative. Autonomy leases are subordinate and **must not outlive** the Program lease (`COMPATIBILITY.yaml` / autonomy-control-plane bridge). Never invent a second scheduler; never widen Blueprint ceilings via the campaign packet.

### Pipeline steps

Live execution is one command. Do not hand-run pec, L4, or inner compile
scripts from this template.

```bash
make -C "<governance_root>" campaign INTENT=<intent_ref>
```

`run_campaign.py` projects the plan into Blueprint artifacts under
`<program_runtime_root>`, admits the lock, executes every task, stacks
PRs, and closes into `<completed_campaign_root>`. Never mutate sealed
`environment/program-execution/core/` templates in place.

| Plan section | Runner-owned Blueprint / Controller artifact |
|--------------|-------------------------------------|
| metadata / objective | `PROGRAM.yaml` / program identity |
| immutable_baseline | `CURRENT_STATE_DELTA` + reconcile exact SHA |
| execution_envelope + architecture_impact | Task Card `authorization_ceiling` + Source/Rendered Contract paths |
| execution_DAG / todos | `DEPENDENCY_GRAPH.yaml` + `TASK_CARDS.yaml` + `EXECUTION_WAVES.yaml` |
| capability_preflight | Controller reconcile + gate probes before claim |
| property_evidence_matrix | Task Card `validation` / evidence catalog refs |
| rollback | Task Card `rollback` + recovery receipts |
| convergence | `CONVERGENCE_GATES.yaml` + Handoff Receipt (owner accepts verdict) |

If the runner exits nonzero, stop and report. Do not continue with
`pec.py bootstrap`, `claim`, `record-attempt`, or a second scheduler.

### Adapter routing (from `<routing_policy_ref>`)

| Work class | provider_ref |
|------------|----------------|
| interactive local repair | `<provider_ref>` |
| repository implementation | `<provider_ref>` |
| verification | `<provider_ref>` |
| remote PR/merge actions | `<provider_ref>` |

### Campaign authorization packet (fill at execute — subordinate to Program Lock)

```yaml
packet_id: <packet_id>
authority: <authority>
profile: <profile>
authority_profile: <authority_profile>
autonomous_merge: false
plan_ref: <plan_path>
plan_id: plan.<domain>.<slug>.v1
schema_ref: canonical.schema.plan_document.v1
program_execution:
  root: environment/program-execution
  program_id: <program_id>
  program_lock_digest: <program_lock_digest>
  blueprint_ref: <blueprint_ref>
  runtime_ref: <runtime_ref>
  provider_ref: <provider_ref>
  execution_profile_ref: <execution_profile_ref>
  autonomy_provider_id: <autonomy_provider_id>
declared_prs: [<pull_request>]
declared_branches: [<branch>]
allowed_inside_packet:
  - execute_rendered_contract_only
  - execute_plan_todos_inside_envelope
  - remediate_until_green
  - commit_scoped_on_declared_branch
  - push_non_force_declared_branch
  - inspect_ci_and_comments
forbidden_inside_packet:
  - widen_blueprint_or_task_card_ceiling
  - mutate_without_program_lease
  - outlive_program_lease
  - merge_outside_l4_plan_build_stack
  - force_push
  - admin_merge
  - expand_scope
  - commit_secrets
  - weaken_tests_for_green
  - direct_graphiti_task_claim
created_by: "<created_by>"
```

### Phase-0 action table ↔ PE Task Cards

Derive one row per frontmatter todo and one optional `poll` row when a remote poll is in scope. Columns are the projection; values are parameters.

| id | pe_task_id | wave | depends_on | mutation | lock_keys | isolation_key | autonomy_action_id | kind | adapter_hint |
|----|------------|------|------------|----------|-----------|---------------|--------------------|------|--------------|
| `<todo_id>` | `<pe_task_id>` | `<wave>` | `[<depends_on_todo_id>]` | `<mutation>` | `<lock_keys>` | `<isolation_key>` | `<autonomy_action_id>` | `<kind>` | `<provider_ref>` |
| `<poll_id>` | — | `<wave>` | `[<depends_on_todo_id>]` | `<mutation>` | `<lock_keys>` | `<isolation_key>` | `<autonomy_action_id>` | `poll` | `<provider_ref>` |

`kind` ∈ `work` | `poll`. Omit the poll row when no poll is in scope.

**Spawn rules:** PE `claim`/`render` first for mutation rows; then @autonomy Protocol A (ready `work` Tasks in one message) / B (`poll` + `run_in_background: true`) / C (join) / D (PICKUP). Autonomy must not bypass wave order or Program Lock drift checks (`program_lock_stale_or_invalid` → stop).

**Stop / do not execute when:** plan status ≠ `executable`; PE Blueprint not accepted / Controller not bootstrapped; Program Lock drift; capability preflight blocked; DAG cyclic; envelope or Task Card ceiling incomplete; blocking unknowns remain; autonomy revoke / lease expired.

## Metadata

| Field | Value |
|-------|-------|
| plan_id | `plan.pe.codeql_merge_bind.v1` |
| name | CodeQL merge bind |
| overview | Take the six-minute CodeQL quality analyze off the pull-request critical path: pull requests and pushes to main run the default query suite with no queries key and no query-filters, so Python overlay analysis reuses the cached main database; security-extended runs nightly on main only and is not a required check. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial` |
| is_project | `false` |
| owner | operator |
| created_at | 2026-11-20T01:21:58+00:00 |
| updated_at | 2026-11-20T01:21:58+00:00 |
| depth | `standard` |
| estimate | 1 campaign |

## Architect framing

| Field | Value |
|-------|-------|
| planning_ssot | validated PLAN_DOCUMENT JSON (`validate_plan_document.py`) |
| plan_class | `bounded_execution_contract` — PLAN_DOCUMENT mode `plan` |
| redesign_allowed | `false` |
| follow_on_schema_evolution_separate | `true` |
| framing_notes | Execute via @environment/program-execution + subordinate @autonomy; no redesign unless plan_class requires it |

## Immutable baseline

| Field | Value |
|-------|-------|
| captured_at | `2026-11-20T01:21:58+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/Cursor-Governance` |
| branch | `feat/codeql-merge-bind` |
| commit_sha | `067431bc52c309dac6e9988af28cea68fae3d5b1` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Take the six-minute CodeQL quality analyze off the pull-request critical path: pull requests and pushes to main run the default query suite with no queries key and no query-filters, so Python overlay analysis reuses the cached main database; security-extended runs nightly on main only and is not a required check.

### Scope in

- .github/codeql/codeql-config.yml
- .github/workflows/codeql.yml
- .github/workflows/codeql-reusable.yml
- .github/workflows/codeql-nightly.yml
- docs/handoffs/codeql-caller-template.yml
- ops/ci_parity/tools.yaml
- ARCHITECTURE.md
- environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py
- environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py
- skills/l9-pr-remediation/references/codeql-remediation.md
- docs/program-execution/codeql-merge-bind-observation.md

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | The shared pull-request config has no queries key and no query-filters key while the docs paths-ignore remains (VAL-001). | `quality_gate` | VAL-001: `test -s .github/codeql/codeql-config.yml` → config exists and carries no queries key | `true` |
| SP-02 | The caller, reusable default, org template and tools.yaml name one revision and validate_manifest.py passes offline (VAL-002). | `quality_gate` | VAL-002: `python3 ops/ci_parity/validate_manifest.py` → manifest validates offline | `true` |
| SP-03 | The nightly workflow exists, schedules on main, and lists no pull_request trigger (VAL-003). | `quality_gate` | VAL-003: `test -s .github/workflows/codeql-nightly.yml` → nightly workflow exists | `true` |
| SP-04 | The Claude ci-parity reminder tests pass and run_pr_gate.sh keeps no CodeQL lane (VAL-004). | `quality_gate` | VAL-004: `python3 -m pytest environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py` → hook tests pass | `true` |
| SP-05 | The remediation reference records the second-fire rule with the pack allowed only on the nightly job (VAL-005). | `quality_gate` | VAL-005: `test -s skills/l9-pr-remediation/references/codeql-remediation.md` → reference records the second-fire rule | `true` |
| SP-06 | The first pull-request CodeQL log shows overlay mode and the wall clock is recorded beside the previous six minutes (VAL-006). | `quality_gate` | VAL-006: `test -s docs/program-execution/codeql-merge-bind-observation.md` → observation record exists | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.codeql_merge_bind.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.codeql_merge_bind.v1` |
| source_ref | `plan.pe.codeql_merge_bind.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.codeql_merge_bind.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `pending`) | `bind the Cursor-Governance checkout` | target Quantum-L9/Cursor-Governance resolved | `true` |
| P1 | pre-validation (status `pending`) | `inventory the CodeQL workflows and the ci-parity manifest` | files listed | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `.github/codeql/codeql-config.yml`, `.github/workflows/codeql.yml`, `.github/workflows/codeql-reusable.yml`, `.github/workflows/codeql-nightly.yml`, `docs/handoffs/codeql-caller-template.yml`, `ops/ci_parity/tools.yaml`, `ARCHITECTURE.md`, `environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py`, `environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py`, `skills/l9-pr-remediation/references/codeql-remediation.md`, `docs/program-execution/codeql-merge-bind-observation.md`
- **write_deny:** `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `test -s .github/codeql/codeql-config.yml`, `python3 ops/ci_parity/validate_manifest.py`, `test -s .github/workflows/codeql-nightly.yml`, `python3 -m pytest environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py`, `test -s skills/l9-pr-remediation/references/codeql-remediation.md`, `test -s docs/program-execution/codeql-merge-bind-observation.md`, `.pre-commit-config.yaml`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `read_only` |
| allowed_services | `github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- make pr does not run CodeQL
- remote mutation stays false on every task

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- .github/codeql/codeql-config.yml ARCHITECTURE.md` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- .github/workflows/codeql.yml .github/workflows/codeql-reusable.yml docs/handoffs/codeql-caller-template.yml ops/ci_parity/tools.yaml` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- .github/workflows/codeql-nightly.yml` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/references/codeql-remediation.md` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/program-execution/codeql-merge-bind-observation.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `ops` | `make pr does not run CodeQL`, `remote mutation stays false on every task` | `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**` |
| T2 | `repository root` | `ops` | `make pr does not run CodeQL`, `remote mutation stays false on every task` | `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**` |
| T3 | `.github/workflows` | `ops` | `make pr does not run CodeQL`, `remote mutation stays false on every task` | `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**` |
| T4 | `environment/agents/adapters/claude-code` | `assurance` | `make pr does not run CodeQL`, `remote mutation stays false on every task` | `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**` |
| T5 | `skills/l9-pr-remediation/references` | `docs` | `make pr does not run CodeQL`, `remote mutation stays false on every task` | `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**` |
| T6 | `docs/program-execution` | `assurance` | `make pr does not run CodeQL`, `remote mutation stays false on every task` | `ops/scripts/run_pr_gate.sh`, `AGENTS.md`, `.github/codeql/packs/**` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.codeql_merge_bind.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.codeql_merge_bind.v1` |
| source_execution_ref | `plan.pe.codeql_merge_bind.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (codeql-config.yml has no queries key and no query-filters key) → stop and restore the suite keys; C2 fails (validate_manifest.py exits 0 and the nightly workflow lists no pull_request trigger) → stop and re-plan the pin |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the campaign commits in the campaign branch; the observation record is the only new artifact |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `test -s .github/codeql/codeql-config.yml`
- re-run `python3 ops/ci_parity/validate_manifest.py`
- re-run `test -s .github/workflows/codeql-nightly.yml`
- re-run `python3 -m pytest environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py`
- re-run `test -s skills/l9-pr-remediation/references/codeql-remediation.md`
- re-run `test -s docs/program-execution/codeql-merge-bind-observation.md`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `medium` — highest todo risk across 6 todo(s) |
| uncertainty | `medium` — 1 unknown(s), 0 blocking |
| blast_radius | `medium` — CodeQL workflow pins, the nightly job, the Claude posttool reminder, one remediation reference and one observation record |
| architectural_boundaries_crossed | none |
| external_systems_touched | `github.com codeql-action release` |
| migration_required | `false` |
| unknown_dependency_count | `1` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Not activated — PLAN_DOCUMENT declares no irreversible or external write.

## Regeneration extinguishment *(optional — retirement/deprecation)*

Not activated — PLAN_DOCUMENT declares no retirement or deprecation.

## Execution DAG

`schema_ref:` `canonical.schema.dependency_topology.v1`
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.codeql_merge_bind.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.codeql_merge_bind.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Delete the queries block and the query-filters block from .github/codeql/codeql-config.yml so pull-request and main-push analysis uses the default suite; keep the docs paths-ignore and the tests exclusions; update the CodeQL bullet in ARCHITECTURE.md. Do not add a guard job and do not remove paths-ignore. | program-execution controller | `medium` | S | `[]` | `.github/codeql/codeql-config.yml`, `ARCHITECTURE.md` |
| T2 | Pin .github/workflows/codeql.yml, .github/workflows/codeql-reusable.yml, docs/handoffs/codeql-caller-template.yml and ops/ci_parity/tools.yaml to the suite commit. Read the overlay-capable codeql-action release and copy its linux64 bundle version, url and sha256 into ops/ci_parity/tools.yaml; never invent that digest (UNK-001). Do not leave CLI 2.27.0 recorded against a newer action. | program-execution controller | `medium` | M | `[T1]` | `.github/workflows/codeql.yml`, `.github/workflows/codeql-reusable.yml`, `docs/handoffs/codeql-caller-template.yml`, `ops/ci_parity/tools.yaml` |
| T3 | Add .github/workflows/codeql-nightly.yml running on a nightly schedule and workflow_dispatch against main, selecting security-extended, with no pull_request trigger; it is not a required check. A per-rule-id exclusion ledger may live only on this job. | program-execution controller | `medium` | M | `[T1]` | `.github/workflows/codeql-nightly.yml` |
| T4 | After a hosted Claude commit whose diff touches logging, subprocess, path, pathlib, requests, urllib or httpx, ci_parity_posttool.py tells the agent to read python3 ops/ci_parity/run.py --status and the codeql receipt before publish. A missing receipt or a codeql database-create failure is not a pass. Do not start a second scan and do not edit ops/scripts/run_pr_gate.sh. | program-execution controller | `low` | M | `[]` | `environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py`, `environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py` |
| T5 | Append the repeat rule to the CodeQL remediation reference: the first fire of a rule id is a code fix; a second fire of the same rule id may add a pack only on the nightly job. This campaign writes no pack; a pack on the pull-request config would disable overlay. | program-execution controller | `low` | S | `[]` | `skills/l9-pr-remediation/references/codeql-remediation.md` |
| T6 | Inspect the first pull-request CodeQL log after the pin lands and record whether it says overlay mode or NonDefaultQueries, with the wall clock beside the previous six minutes, in docs/program-execution/codeql-merge-bind-observation.md. NonDefaultQueries fails the gate and the campaign is not converged. Do not add a required check. | program-execution controller | `low` | S | `[T2, T3]` | `docs/program-execution/codeql-merge-bind-observation.md` |

**Critical path:** T1 → T2 → T6

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | the pull-request config runs the default suite | the pin and nightly tasks |
| M2 | one revision is pinned and the nightly job exists | the overlay observation |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | codeql-config.yml has no queries key and no query-filters key | stop and restore the suite keys |
| C2 | M2 | validate_manifest.py exits 0 and the nightly workflow lists no pull_request trigger | stop and re-plan the pin |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`, `T4`, `T5`, `T6`
- **Shared causes:** the pull-request config keys queries and query-filters disable overlay analysis
- **Deletions / consolidations:** none declared

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `n_a` | — | the operating contract for this change lives in the workflow and the Claude hook |
| ARCHITECTURE.md | `update` | `T1` | — |
| skills/l9-pr-remediation/references/codeql-remediation.md | `update` | `T5` | — |
| ops/scripts/run_pr_gate.sh | `n_a` | — | make pr must not gain a CodeQL lane |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-VAL-001 | SP-01 | `quality_gate_evidence` | command | `test -s .github/codeql/codeql-config.yml` | config exists and carries no queries key | `not_run` |
| E-VAL-002 | SP-02 | `quality_gate_evidence` | command | `python3 ops/ci_parity/validate_manifest.py` | manifest validates offline | `not_run` |
| E-VAL-003 | SP-03 | `quality_gate_evidence` | command | `test -s .github/workflows/codeql-nightly.yml` | nightly workflow exists | `not_run` |
| E-VAL-004 | SP-04 | `quality_gate_evidence` | command | `python3 -m pytest environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py` | hook tests pass | `not_run` |
| E-VAL-005 | SP-05 | `quality_gate_evidence` | command | `test -s skills/l9-pr-remediation/references/codeql-remediation.md` | reference records the second-fire rule | `not_run` |
| E-VAL-006 | SP-06 | `quality_gate_evidence` | command | `test -s docs/program-execution/codeql-merge-bind-observation.md` | observation record exists | `not_run` |
| E-VAL-007 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | PASS on the campaign branch | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Would a leftover queries or query-filters key keep NonDefaultQueries and the six-minute scan?
- Would a nightly workflow with a pull_request trigger put the extended suite back on the critical path?
- Would an invented bundle digest pass validate_manifest.py?

### Assumption failure conditions

- an agent records the release digest without reading it

### Blast radius notes

- CodeQL workflow pins, the nightly job, the Claude posttool reminder, one remediation reference and one observation record

### Rollback constraints

- revert the campaign commits in the campaign branch; the observation record is the only new artifact

### Risks

| risk | mitigation |
|------|------------|
| Leaving a queries or query-filters key in the pull-request config keeps NonDefaultQueries and the six-minute full scan. | T6 fails the campaign when the log says NonDefaultQueries. |
| A nightly workflow that also triggers on pull_request puts the extended suite back on the critical path and disables overlay. | The nightly todo forbids a pull_request trigger. |

## Out of scope

- requiring any CodeQL check in a ruleset
- editing ops/scripts/run_pr_gate.sh
- editing AGENTS.md
- writing a CodeQL query pack
- adding a pull_request trigger to the nightly job
- remote push, pull request, merge, or deploy
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.codeql_merge_bind.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.codeql_merge_bind.v1` |
| source_ref | `plan.pe.codeql_merge_bind.v1` |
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

- **required_evidence_refs:** E-VAL-001, E-VAL-002, E-VAL-003, E-VAL-004, E-VAL-005, E-VAL-006, E-VAL-007
- **observed_evidence_refs:** none
- **missing_evidence:** E-VAL-001, E-VAL-002, E-VAL-003, E-VAL-004, E-VAL-005, E-VAL-006, E-VAL-007

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | UNK-001 | Which linux64 CodeQL bundle version, url and sha256 does the overlay-capable codeql-action release publish? — The pin commit must copy the released digest; an invented digest fails validate_manifest.py. | `probe` |
| `open_blocker` | stop_reason | plan rendered and admitted; execution is the operator's make campaign invocation | planning convergence `partial` |

### Next

| Field | Value |
|-------|-------|
| next_convergence_gate | `executable_when` |
| minimum_safe_next_action | When law holds and status=`executable`, attach [@environment/program-execution](environment/program-execution/) + [@autonomy](commands/autonomy.md); project→Lock→claim→render→autonomy lanes — do not free-form execute |
| execute_via | `@environment/program-execution` → Program Lock/Controller → `@autonomy` (`/autonomy` → `l9-bounded-autonomy`) under Program lease → PE adapter |
| next_skill | operator handoff: make campaign on the stamped plan |
| broader_work_requires_separate_contract | `true` |

---

## Machine stub (optional YAML instance seed)

Projected from PLAN_DOCUMENT; keep in sync with the sections above.

```yaml
schema_id: "canonical.schema.plan_document.v1"
schema_version: "1.0.0"
metadata:
  plan_id: "plan.pe.codeql_merge_bind.v1"
  name: "CodeQL merge bind"
  overview: "Take the six-minute CodeQL quality analyze off the pull-request critical path: pull requests and pushes to main run the default query suite with no queries key and no query-filters, so Python overlay analysis reuses the cached main database; security-extended runs nightly on main only and is not a required check."
  status: "draft"
  is_project: false
  owner: "operator"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/Cursor-Governance"
  commit_sha: "067431bc52c309dac6e9988af28cea68fae3d5b1"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Take the six-minute CodeQL quality analyze off the pull-request critical path: pull requests and pushes to main run the default query suite with no queries key and no query-filters, so Python overlay analysis reuses the cached main database; security-extended runs nightly on main only and is not a required check."
  success_properties:
    - id: "SP-01"
      property: "The shared pull-request config has no queries key and no query-filters key while the docs paths-ignore remains (VAL-001)."
      evidence_type: "quality_gate"
      proof: ["VAL-001"]
      blocking: true
    - id: "SP-02"
      property: "The caller, reusable default, org template and tools.yaml name one revision and validate_manifest.py passes offline (VAL-002)."
      evidence_type: "quality_gate"
      proof: ["VAL-002"]
      blocking: true
    - id: "SP-03"
      property: "The nightly workflow exists, schedules on main, and lists no pull_request trigger (VAL-003)."
      evidence_type: "quality_gate"
      proof: ["VAL-003"]
      blocking: true
    - id: "SP-04"
      property: "The Claude ci-parity reminder tests pass and run_pr_gate.sh keeps no CodeQL lane (VAL-004)."
      evidence_type: "quality_gate"
      proof: ["VAL-004"]
      blocking: true
    - id: "SP-05"
      property: "The remediation reference records the second-fire rule with the pack allowed only on the nightly job (VAL-005)."
      evidence_type: "quality_gate"
      proof: ["VAL-005"]
      blocking: true
    - id: "SP-06"
      property: "The first pull-request CodeQL log shows overlay mode and the wall clock is recorded beside the previous six minutes (VAL-006)."
      evidence_type: "quality_gate"
      proof: ["VAL-006"]
      blocking: true
capability_preflight_ref: "preflight.plan.pe.codeql_merge_bind.v1"
execution_envelope:
  filesystem:
    write_allow: [".github/codeql/codeql-config.yml", ".github/workflows/codeql.yml", ".github/workflows/codeql-reusable.yml", ".github/workflows/codeql-nightly.yml", "docs/handoffs/codeql-caller-template.yml", "ops/ci_parity/tools.yaml", "ARCHITECTURE.md", "environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py", "environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py", "skills/l9-pr-remediation/references/codeql-remediation.md", "docs/program-execution/codeql-merge-bind-observation.md"]
    write_deny: ["ops/scripts/run_pr_gate.sh", "AGENTS.md", ".github/codeql/packs/**"]
  commands:
    allow: ["test -s .github/codeql/codeql-config.yml", "python3 ops/ci_parity/validate_manifest.py", "test -s .github/workflows/codeql-nightly.yml", "python3 -m pytest environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py", "test -s skills/l9-pr-remediation/references/codeql-remediation.md", "test -s docs/program-execution/codeql-merge-bind-observation.md", ".pre-commit-config.yaml"]
  network:
    mode: "read_only"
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
rollback_contract_ref: "rollback.plan.pe.codeql_merge_bind.v1"
dependency_topology_ref: "dag.plan.pe.codeql_merge_bind.v1"
validation_evidence_refs: ["E-VAL-001", "E-VAL-002", "E-VAL-003", "E-VAL-004", "E-VAL-005", "E-VAL-006", "E-VAL-007"]
stress_and_disconfirm:
  disconfirming_cases: ["Would a leftover queries or query-filters key keep NonDefaultQueries and the six-minute scan?", "Would a nightly workflow with a pull_request trigger put the extended suite back on the critical path?", "Would an invented bundle digest pass validate_manifest.py?"]
  assumption_failure_conditions: ["an agent records the release digest without reading it"]
out_of_scope: ["requiring any CodeQL check in a ruleset", "editing ops/scripts/run_pr_gate.sh", "editing AGENTS.md", "writing a CodeQL query pack", "adding a pull_request trigger to the nightly job", "remote push, pull request, merge, or deploy"]
convergence_contract_ref: "conv.plan.pe.codeql_merge_bind.v1"
execute_via:
  pipeline: environment/program-execution
  mention_program: "@environment/program-execution"
  controller: environment/program-execution/core/program-execution-controller-template
  blueprint: environment/program-execution/core/program-execution-blueprint-template
  autonomy_provider: <autonomy_provider_id>
  autonomy_integration: environment/program-execution/integrations/autonomy-control-plane
  adapter_default: <provider_ref>
  command_ref: commands/autonomy.md
  slash: /autonomy
  skill: l9-bounded-autonomy
  mention_autonomy: "@autonomy"
  authority_order:
    - plan_document
    - program_lock_and_controller
    - autonomy_packet_subordinate
    - pe_adapter_worker
todos:
  - id: "T1"
    content: "Delete the queries block and the query-filters block from .github/codeql/codeql-config.yml so pull-request and main-push analysis uses the default suite; keep the docs paths-ignore and the tests exclusions; update the CodeQL bullet in ARCHITECTURE.md. Do not add a guard job and do not remove paths-ignore."
    status: "pending"
  - id: "T2"
    content: "Pin .github/workflows/codeql.yml, .github/workflows/codeql-reusable.yml, docs/handoffs/codeql-caller-template.yml and ops/ci_parity/tools.yaml to the suite commit. Read the overlay-capable codeql-action release and copy its linux64 bundle version, url and sha256 into ops/ci_parity/tools.yaml; never invent that digest (UNK-001). Do not leave CLI 2.27.0 recorded against a newer action."
    status: "pending"
  - id: "T3"
    content: "Add .github/workflows/codeql-nightly.yml running on a nightly schedule and workflow_dispatch against main, selecting security-extended, with no pull_request trigger; it is not a required check. A per-rule-id exclusion ledger may live only on this job."
    status: "pending"
  - id: "T4"
    content: "After a hosted Claude commit whose diff touches logging, subprocess, path, pathlib, requests, urllib or httpx, ci_parity_posttool.py tells the agent to read python3 ops/ci_parity/run.py --status and the codeql receipt before publish. A missing receipt or a codeql database-create failure is not a pass. Do not start a second scan and do not edit ops/scripts/run_pr_gate.sh."
    status: "pending"
  - id: "T5"
    content: "Append the repeat rule to the CodeQL remediation reference: the first fire of a rule id is a code fix; a second fire of the same rule id may add a pack only on the nightly job. This campaign writes no pack; a pack on the pull-request config would disable overlay."
    status: "pending"
  - id: "T6"
    content: "Inspect the first pull-request CodeQL log after the pin lands and record whether it says overlay mode or NonDefaultQueries, with the wall clock beside the previous six minutes, in docs/program-execution/codeql-merge-bind-observation.md. NonDefaultQueries fails the gate and the campaign is not converged. Do not add a required check."
    status: "pending"
```
