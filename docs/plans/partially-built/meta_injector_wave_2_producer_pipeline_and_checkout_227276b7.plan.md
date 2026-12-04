---
name: "Meta Injector Wave 2 producer pipeline and checkout"
overview: "Parent origin/pec/w0/task-001 on Quantum-L9/l9-meta-injector. T1 adds the .l9/pipeline.yaml extractor and ADR-098. T2 adds literal workflow.checkout.repository and ADR-099. Edit only listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed."
todos:
  - id: T1
    content: "Parent origin/pec/w0/task-001. Add src/extractors/pipeline.ts and register it from src/extractors/index.ts. Accept ADR-098. Emit pipeline.stage, pipeline.stage.depends_on, pipeline.stage.target_repository, pipeline.stage.requires_packet_type, and pipeline.stage.output_packet_type, each with an exact source line. depends_on names a stage. Unknown YAML is a diagnostic. The fixture yields compile-repository-model, compile-topology, Quantum-L9/l9-meta-injector, Quantum-L9/l9-constellation-topology, l9.repository-model, and the stage dependency. Bump the interpretation profile one patch from that parent. Edit only the listed files. When the last listed file is saved, stop. Do not lint, test, or validate."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Accept ADR-099. In src/extractors/workflows.ts emit workflow.checkout.repository only for an actions/checkout step whose with.repository is a literal. Record the workflow path, job, step, repository, source line, and literal ref. An expression stays unresolved. A checkout is not a service dependency or a packet contract. Keep workflow.job, workflow.job_needs, and workflow.uses_*. topology-conformance.yml yields Quantum-L9/l9-constellation-topology. A compile.yml fixture yields Quantum-L9/l9-meta-injector. Move workflow-structure/v1 from 1.0.0 to 1.1.0. Bump the interpretation profile one more patch. Edit only the listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed."
    status: pending
    phase: execute
    depends_on: [T1]
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/Users/ib-mac/Dropbox/Repo_Dropbox_IB/l9-meta-injector-1/.l9/plans/mi-wave2-producer-consumer/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "47929f5d44bc4318206d2c5e83af423ee20c6a80ca4847c5e3080f20b32a385b"
campaign_blueprint: "/Users/ib-mac/Dropbox/Repo_Dropbox_IB/l9-meta-injector-1/.l9/plans/mi-wave2-producer-consumer/blueprint"
kernel_pass:
  bound_path: meta_injector_wave_2_producer_pipeline_and_checkout_227276b7.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: "2026-11-22T00:41:46Z"
    body_sha256: "a61dc0760968047517603db9d26fd8b5aa3ab5e9898315cac54fcd2a27a98833"
    deltas:
      - "The task stops when the listed files are saved. Validators stay on the Program Execution list."
      - "The finish is PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession."
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: "2026-11-22T00:42:46Z"
    body_sha256: "a61dc0760968047517603db9d26fd8b5aa3ab5e9898315cac54fcd2a27a98833"
    deltas:
      - "PLAN_DOCUMENT, the projection, and campaign-source.v2 name the same two tasks and the same finish."
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: "2026-11-22T00:43:26Z"
    body_sha256: "a61dc0760968047517603db9d26fd8b5aa3ab5e9898315cac54fcd2a27a98833"
    deltas:
      - "validate_plan_document.py PASS. render_campaign_source.py ADMITTED. The prior Wave 2 card is retired."
---
# PLAN: Meta Injector Wave 2 producer pipeline and checkout

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `meta_injector_wave_2_producer_pipeline_and_checkout_227276b7.plan.md`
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
| plan_id | `plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| name | Meta Injector Wave 2 producer pipeline and checkout |
| overview | Parent origin/pec/w0/task-001 on Quantum-L9/l9-meta-injector. T1 adds the .l9/pipeline.yaml extractor and ADR-098. T2 adds literal workflow.checkout.repository and ADR-099. Edit only listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1; unprovable success properties: SP-01, SP-02, SP-03 |
| is_project | `false` |
| owner | program_owner |
| created_at | 2026-11-22T00:43:34+00:00 |
| updated_at | 2026-11-22T00:43:34+00:00 |
| depth | `deep` |
| estimate | Two producer slices |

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
| captured_at | `2026-11-22T00:43:34+00:00` |
| repository | `Quantum-L9/l9-meta-injector` |
| workspace | `/Users/ib-mac/Dropbox/Repo_Dropbox_IB/l9-meta-injector-1` |
| branch | `main` |
| commit_sha | `0baa381fb7ff6b653779d1981aa5afa27d8972e8` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Parent origin/pec/w0/task-001 on Quantum-L9/l9-meta-injector. T1 adds the .l9/pipeline.yaml extractor and ADR-098. T2 adds literal workflow.checkout.repository and ADR-099. Edit only listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed.

### Scope in

- S05 pipeline.yaml extractor
- S06 literal checkout repository assertion
- ADR-098, ADR-099, decision log, decisions index, changelog
- extractor tests, touched dist modules, repository-model and local-source goldens, selfpack baseline

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | A pipeline fixture yields compile-repository-model, compile-topology, Quantum-L9/l9-meta-injector, Quantum-L9/l9-constellation-topology, l9.repository-model, and the stage dependency, each with an exact line. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-02 | A literal actions/checkout with.repository emits workflow.checkout.repository. An expression stays unresolved. Existing workflow.job, workflow.job_needs, and workflow.uses_* assertions stay. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-03 | The branch is published with PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr, and the session ends. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| source_ref | `plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `git rev-parse HEAD` | HEAD is 0baa381fb7ff6b653779d1981aa5afa27d8972e8 on main | `true` |
| P1 | pre-validation (status `passed`) | `gh pr view 165 --repo Quantum-L9/l9-meta-injector` | Pull request 165 is open. Head pec/w0/task-001 is b73177a3a4ac5d96dd5358bec2de3bc7818b6441 and contains ADR-096. | `true` |
| P2 | pre-validation (status `passed`) | `Read src/extractors/workflows.ts and src/extractors/index.ts` | workflow-structure/v1 1.0.0 reads uses and needs and does not read with.repository. No pipeline extractor is registered. This repository has no .l9/pipeline.yaml. | `true` |
| P3 | pre-validation (status `passed`) | `Confirm .pre-commit-config.yaml is absent` | No pre-commit catalog exists. ESLint and npm run validate are the gates. | `true` |
| P4 | pre-validation (status `passed`) | `plan_memory_prefetch.py and route_plan.py --risk high --evidence partial` | MEMORY_PREFETCH namespace l9-meta-injector snapshot_digest b2b1ae003c26e9a26d4ae28ed7eb1edc33b48c7a73325a62215928e73bd3c6d8 checked_record_count 9 conflicts 0 policy_version memory-phase-lock/v2. Depth deep. | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `docs/decisions/098-pipeline-yaml-extractor.md`, `docs/decisions/099-workflow-checkout-repository.md`, `docs/decisions/README.md`, `docs/decision_log.md`, `CHANGELOG.md`, `src/extractors/pipeline.ts`, `src/extractors/index.ts`, `src/extractors/workflows.ts`, `src/interpretation.ts`, `tests/pipeline_extractor.test.ts`, `tests/architectural_observers.test.ts`, `tests/interpretation.test.ts`, `fixtures/repository-model/phase1-semantics/expected-assertions.json`, `fixtures/repository-model/expected-bundle/packet.json`, `fixtures/local-source/expected-bundle/packet.json`, `scripts/selfpack.baseline.json`, `dist/extractors/pipeline.js`, `dist/extractors/pipeline.js.map`, `dist/extractors/pipeline.d.ts`, `dist/extractors/index.js`, `dist/extractors/index.js.map`, `dist/extractors/index.d.ts`, `dist/extractors/workflows.js`, `dist/extractors/workflows.js.map`, `dist/extractors/workflows.d.ts`, `dist/interpretation.js`, `dist/interpretation.js.map`, `dist/interpretation.d.ts`
- **write_deny:** `docs/evidence/11-20-26`, `src/llm.ts`, `dist/llm.js`, `dist/llm.js.map`, `tests/llm.test.ts`, `docs/package-publication-decision.json`, `tools/consolidation`, `Quantum-L9/l9-constellation-topology`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `npm ci`, `npm run build`, `npx --yes @biomejs/biome@2.5.8 ci .`, `npm run lint`, `npm run validate`, `.pre-commit-config.yaml`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `registry.npmjs.org` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- depends_on stays a stage relationship
- A checkout is not a packet dependency
- l9.repository-model packet version stays 1.1.0
- Frozen qualification packet bytes stay
- Publication stays fail-closed
- autonomous_merge stays false

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/decisions/098-pipeline-yaml-extractor.md docs/decisions/README.md docs/decision_log.md CHANGELOG.md src/extractors/pipeline.ts src/extractors/index.ts src/interpretation.ts tests/pipeline_extractor.test.ts tests/interpretation.test.ts fixtures/repository-model/phase1-semantics/expected-assertions.json fixtures/repository-model/expected-bundle/packet.json fixtures/local-source/expected-bundle/packet.json scripts/selfpack.baseline.json dist/extractors/pipeline.js dist/extractors/pipeline.js.map dist/extractors/pipeline.d.ts dist/extractors/index.js dist/extractors/index.js.map dist/extractors/index.d.ts dist/interpretation.js dist/interpretation.js.map dist/interpretation.d.ts` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/decisions/099-workflow-checkout-repository.md docs/decisions/README.md docs/decision_log.md CHANGELOG.md src/extractors/workflows.ts src/interpretation.ts tests/architectural_observers.test.ts tests/interpretation.test.ts fixtures/repository-model/phase1-semantics/expected-assertions.json fixtures/repository-model/expected-bundle/packet.json fixtures/local-source/expected-bundle/packet.json scripts/selfpack.baseline.json dist/extractors/workflows.js dist/extractors/workflows.js.map dist/extractors/workflows.d.ts dist/interpretation.js dist/interpretation.js.map dist/interpretation.d.ts` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `runtime` | `depends_on stays a stage relationship`, `A checkout is not a packet dependency`, `l9.repository-model packet version stays 1.1.0`, `Frozen qualification packet bytes stay`, `Publication stays fail-closed`, `autonomous_merge stays false` | `docs/evidence/11-20-26`, `src/llm.ts`, `dist/llm.js`, `dist/llm.js.map`, `tests/llm.test.ts`, `docs/package-publication-decision.json`, `tools/consolidation`, `Quantum-L9/l9-constellation-topology` |
| T2 | `repository root` | `runtime` | `depends_on stays a stage relationship`, `A checkout is not a packet dependency`, `l9.repository-model packet version stays 1.1.0`, `Frozen qualification packet bytes stay`, `Publication stays fail-closed`, `autonomous_merge stays false` | `docs/evidence/11-20-26`, `src/llm.ts`, `dist/llm.js`, `dist/llm.js.map`, `tests/llm.test.ts`, `docs/package-publication-decision.json`, `tools/consolidation`, `Quantum-L9/l9-constellation-topology` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| source_execution_ref | `plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (The listed T1 files exist and the model stopped) → Stop; C2 fails (The listed T2 files exist, the pull request is open, and the session has ended) → Stop |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Revert the campaign branch commits. The frozen packets stay at packet:72cf0e2b7b2352b073043f116f089c26109aa4ca35c77fa9a104725383299721 and packet:3a4ae5b2f3a339bd1c5c4a849438d8558a8f364b6bbec7c06bd06bf0dca926d1. Do not publish. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `npm ci`
- re-run `npm run build`
- re-run `npx --yes @biomejs/biome@2.5.8 ci .`
- re-run `npm run lint`
- re-run `npm run validate`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 2 todo(s) |
| uncertainty | `medium` — 1 unknown(s), 0 blocking |
| blast_radius | `high` — Every repository-model packet semantic hash changes at the new profile versions. A Topology consumer that rejects an unknown predicate fails ingestion. The qualification record shows unsupported predicates are withheld as claims. Canonical repository edges stay absent until S07. |
| architectural_boundaries_crossed | `interpretation profile identity`, `pipeline assertion vocabulary`, `workflow checkout assertion vocabulary` |
| external_systems_touched | `registry.npmjs.org` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Parent origin/pec/w0/task-001. Add src/extractors/pipeline.ts and register it from src/extractors/index.ts. Accept ADR-098. Emit pipeline.stage, pipeline.stage.depends_on, pipeline.stage.target_repository, pipeline.stage.requires_packet_type, and pipeline.stage.output_packet_type, each with an exact source line. depends_on names a stage. Unknown YAML is a diagnostic. The fixture yields compile-repository-model, compile-topology, Quantum-L9/l9-meta-injector, Quantum-L9/l9-constellation-topology, l9.repository-model, and the stage dependency. Bump the interpretation profile one patch from that parent. Edit only the listed files. When the last listed file is saved, stop. Do not lint, test, or validate. | program-execution controller | `high` | L | `[]` | `docs/decisions/098-pipeline-yaml-extractor.md`, `docs/decisions/README.md`, `docs/decision_log.md`, `CHANGELOG.md`, `src/extractors/pipeline.ts`, `src/extractors/index.ts`, `src/interpretation.ts`, `tests/pipeline_extractor.test.ts`, `tests/interpretation.test.ts`, `fixtures/repository-model/phase1-semantics/expected-assertions.json`, `fixtures/repository-model/expected-bundle/packet.json`, `fixtures/local-source/expected-bundle/packet.json`, `scripts/selfpack.baseline.json`, `dist/extractors/pipeline.js`, `dist/extractors/pipeline.js.map`, `dist/extractors/pipeline.d.ts`, `dist/extractors/index.js`, `dist/extractors/index.js.map`, `dist/extractors/index.d.ts`, `dist/interpretation.js`, `dist/interpretation.js.map`, `dist/interpretation.d.ts` |
| T2 | Accept ADR-099. In src/extractors/workflows.ts emit workflow.checkout.repository only for an actions/checkout step whose with.repository is a literal. Record the workflow path, job, step, repository, source line, and literal ref. An expression stays unresolved. A checkout is not a service dependency or a packet contract. Keep workflow.job, workflow.job_needs, and workflow.uses_*. topology-conformance.yml yields Quantum-L9/l9-constellation-topology. A compile.yml fixture yields Quantum-L9/l9-meta-injector. Move workflow-structure/v1 from 1.0.0 to 1.1.0. Bump the interpretation profile one more patch. Edit only the listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed. | program-execution controller | `high` | L | `[T1]` | `docs/decisions/099-workflow-checkout-repository.md`, `docs/decisions/README.md`, `docs/decision_log.md`, `CHANGELOG.md`, `src/extractors/workflows.ts`, `src/interpretation.ts`, `tests/architectural_observers.test.ts`, `tests/interpretation.test.ts`, `fixtures/repository-model/phase1-semantics/expected-assertions.json`, `fixtures/repository-model/expected-bundle/packet.json`, `fixtures/local-source/expected-bundle/packet.json`, `scripts/selfpack.baseline.json`, `dist/extractors/workflows.js`, `dist/extractors/workflows.js.map`, `dist/extractors/workflows.d.ts`, `dist/interpretation.js`, `dist/interpretation.js.map`, `dist/interpretation.d.ts` |

**Critical path:** T1 → T2

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | pipeline.yaml assertions exist at profile 1.8.0 | checkout repository assertions |
| M2 | workflow.checkout.repository exists at profile 1.9.0 | a later Topology campaign can project the new predicates |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | The listed T1 files exist and the model stopped | Stop |
| C2 | M2 | The listed T2 files exist, the pull request is open, and the session has ended | Stop |

### Leverage

- **Ranked todos:** `T1`, `T2`
- **Shared causes:** Declared producer and checkout coordinates never become assertions
- **Deletions / consolidations:** Do not project a repository dependency in this campaign; Do not replace the workflow extractor

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| docs/decisions/098-pipeline-yaml-extractor.md | `update` | `T1` | — |
| docs/decisions/099-workflow-checkout-repository.md | `update` | `T2` | — |
| docs/decision_log.md | `update` | `T1`, `T2` | — |
| docs/decisions/README.md | `update` | `T1`, `T2` | — |
| CHANGELOG.md | `update` | `T1`, `T2` | — |
| AGENTS.md | `n_a` | — | No export path, engine, or CI topology change |
| docs/public-api-contract.json | `n_a` | — | No public entrypoint or export change. Predicate vocabulary is the ADR record. |
| docs/package-contract.json | `n_a` | — | Package files and publication policy stay as they are |
| INVARIANTS.md | `n_a` | — | INVARIANTS.md does not pin pipeline or checkout predicates |
| .pre-commit-config.yaml | `n_a` | — | The file is absent. AGENTS.md records that local hooks are not the gate. |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | regression gate (no SP) | `quality_gate_evidence` | command | `npm run lint` | ESLint exits 0 on src and tests | `not_run` |
| E-V2 | regression gate (no SP) | `quality_gate_evidence` | command | `npm run validate` | Typecheck, Vitest, public API, authority, manifest, dist parity, selfpack, and packed consumer pass | `not_run` |
| E-V3 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | Not applicable. The catalog is absent and AGENTS.md says local hooks are not the gate. | `not_run` (not_applicable) |

**Unbound properties (no evidence row):** SP-01, SP-02, SP-03

## Stress and disconfirm

### Disconfirming cases

- Does depends_on become a repository dependency inside the producer?
- Does an expression-valued with.repository become a resolved repository name?
- Does a checkout assertion claim a packet contract?
- Do the frozen packets under docs/evidence/11-20-26 change bytes?

### Assumption failure conditions

- The branch parents origin/main or pull request 162
- The parent interpretation profile is not the Wave 1 profile this plan names
- The frozen qualification packets are regenerated

### Blast radius notes

- Every repository-model packet semantic hash changes at the new profile versions. A Topology consumer that rejects an unknown predicate fails ingestion. The qualification record shows unsupported predicates are withheld as claims. Canonical repository edges stay absent until S07.

### Rollback constraints

- Revert the campaign branch commits. The frozen packets stay at packet:72cf0e2b7b2352b073043f116f089c26109aa4ca35c77fa9a104725383299721 and packet:3a4ae5b2f3a339bd1c5c4a849438d8558a8f364b6bbec7c06bd06bf0dca926d1. Do not publish.

### Risks

| risk | mitigation |
|------|------------|
| The model keeps validating after the listed files are saved | The task ends at the saved files. Validators stay on the Program Execution command list. The model does not run them. |
| The pull request parents main or pull request 162 | PR_BASE is origin/pec/w0/task-001. |

## Out of scope

- Constellation Topology
- Any path that is not listed on the active task
- docs/evidence/11-20-26
- src/llm.ts, tests/llm.test.ts, dist/llm.js, and dist/llm.js.map
- A second push, a remediation loop, and a merge
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
| source_ref | `plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1` |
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

- **required_evidence_refs:** E-V1, E-V2, E-V3
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3, SP-01 (unbound), SP-02 (unbound), SP-03 (unbound)

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | What interpretation profile does origin/pec/w0/task-001 carry? — T1 adds one patch to that profile. T2 adds one more patch. | `accept_bounded` |
| `open_blocker` | SP-01 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-02 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-03 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | stop_reason | Listed files, then PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr, then endSession. | planning convergence `partial` |

### Next

| Field | Value |
|-------|-------|
| next_convergence_gate | `executable_when` |
| minimum_safe_next_action | When law holds and status=`executable`, attach [@environment/program-execution](environment/program-execution/) + [@autonomy](commands/autonomy.md); project→Lock→claim→render→autonomy lanes — do not free-form execute |
| execute_via | `@environment/program-execution` → Program Lock/Controller → `@autonomy` (`/autonomy` → `l9-bounded-autonomy`) under Program lease → PE adapter |
| next_skill | environment/program-execution |
| broader_work_requires_separate_contract | `true` |

---

## Machine stub (optional YAML instance seed)

Projected from PLAN_DOCUMENT; keep in sync with the sections above.

```yaml
schema_id: "canonical.schema.plan_document.v1"
schema_version: "1.0.0"
metadata:
  plan_id: "plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1"
  name: "Meta Injector Wave 2 producer pipeline and checkout"
  overview: "Parent origin/pec/w0/task-001 on Quantum-L9/l9-meta-injector. T1 adds the .l9/pipeline.yaml extractor and ADR-098. T2 adds literal workflow.checkout.repository and ADR-099. Edit only listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed."
  status: "draft"
  is_project: false
  owner: "program_owner"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/l9-meta-injector"
  commit_sha: "0baa381fb7ff6b653779d1981aa5afa27d8972e8"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Parent origin/pec/w0/task-001 on Quantum-L9/l9-meta-injector. T1 adds the .l9/pipeline.yaml extractor and ADR-098. T2 adds literal workflow.checkout.repository and ADR-099. Edit only listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed."
  success_properties:
    - id: "SP-01"
      property: "A pipeline fixture yields compile-repository-model, compile-topology, Quantum-L9/l9-meta-injector, Quantum-L9/l9-constellation-topology, l9.repository-model, and the stage dependency, each with an exact line."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-02"
      property: "A literal actions/checkout with.repository emits workflow.checkout.repository. An expression stays unresolved. Existing workflow.job, workflow.job_needs, and workflow.uses_* assertions stay."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-03"
      property: "The branch is published with PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr, and the session ends."
      evidence_type: "unbound"
      proof: []
      blocking: true
capability_preflight_ref: "preflight.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1"
execution_envelope:
  filesystem:
    write_allow: ["docs/decisions/098-pipeline-yaml-extractor.md", "docs/decisions/099-workflow-checkout-repository.md", "docs/decisions/README.md", "docs/decision_log.md", "CHANGELOG.md", "src/extractors/pipeline.ts", "src/extractors/index.ts", "src/extractors/workflows.ts", "src/interpretation.ts", "tests/pipeline_extractor.test.ts", "tests/architectural_observers.test.ts", "tests/interpretation.test.ts", "fixtures/repository-model/phase1-semantics/expected-assertions.json", "fixtures/repository-model/expected-bundle/packet.json", "fixtures/local-source/expected-bundle/packet.json", "scripts/selfpack.baseline.json", "dist/extractors/pipeline.js", "dist/extractors/pipeline.js.map", "dist/extractors/pipeline.d.ts", "dist/extractors/index.js", "dist/extractors/index.js.map", "dist/extractors/index.d.ts", "dist/extractors/workflows.js", "dist/extractors/workflows.js.map", "dist/extractors/workflows.d.ts", "dist/interpretation.js", "dist/interpretation.js.map", "dist/interpretation.d.ts"]
    write_deny: ["docs/evidence/11-20-26", "src/llm.ts", "dist/llm.js", "dist/llm.js.map", "tests/llm.test.ts", "docs/package-publication-decision.json", "tools/consolidation", "Quantum-L9/l9-constellation-topology"]
  commands:
    allow: ["npm ci", "npm run build", "npx --yes @biomejs/biome@2.5.8 ci .", "npm run lint", "npm run validate", ".pre-commit-config.yaml"]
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
rollback_contract_ref: "rollback.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1"
dependency_topology_ref: "dag.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3"]
stress_and_disconfirm:
  disconfirming_cases: ["Does depends_on become a repository dependency inside the producer?", "Does an expression-valued with.repository become a resolved repository name?", "Does a checkout assertion claim a packet contract?", "Do the frozen packets under docs/evidence/11-20-26 change bytes?"]
  assumption_failure_conditions: ["The branch parents origin/main or pull request 162", "The parent interpretation profile is not the Wave 1 profile this plan names", "The frozen qualification packets are regenerated"]
out_of_scope: ["Constellation Topology", "Any path that is not listed on the active task", "docs/evidence/11-20-26", "src/llm.ts, tests/llm.test.ts, dist/llm.js, and dist/llm.js.map", "A second push, a remediation loop, and a merge"]
convergence_contract_ref: "conv.plan.pe.meta_injector_wave_2_producer_pipeline_and_checkout.v1"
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
    content: "Parent origin/pec/w0/task-001. Add src/extractors/pipeline.ts and register it from src/extractors/index.ts. Accept ADR-098. Emit pipeline.stage, pipeline.stage.depends_on, pipeline.stage.target_repository, pipeline.stage.requires_packet_type, and pipeline.stage.output_packet_type, each with an exact source line. depends_on names a stage. Unknown YAML is a diagnostic. The fixture yields compile-repository-model, compile-topology, Quantum-L9/l9-meta-injector, Quantum-L9/l9-constellation-topology, l9.repository-model, and the stage dependency. Bump the interpretation profile one patch from that parent. Edit only the listed files. When the last listed file is saved, stop. Do not lint, test, or validate."
    status: "pending"
  - id: "T2"
    content: "Accept ADR-099. In src/extractors/workflows.ts emit workflow.checkout.repository only for an actions/checkout step whose with.repository is a literal. Record the workflow path, job, step, repository, source line, and literal ref. An expression stays unresolved. A checkout is not a service dependency or a packet contract. Keep workflow.job, workflow.job_needs, and workflow.uses_*. topology-conformance.yml yields Quantum-L9/l9-constellation-topology. A compile.yml fixture yields Quantum-L9/l9-meta-injector. Move workflow-structure/v1 from 1.0.0 to 1.1.0. Bump the interpretation profile one more patch. Edit only the listed files. When the last listed file is saved, run PR_BASE=origin/pec/w0/task-001 PR_REMEDIATE=0 make pr once, then endSession. Do not lint, test, or validate. Do not edit any path that is not listed."
    status: "pending"
```
