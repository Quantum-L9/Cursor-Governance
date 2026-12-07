---
name: "L9 plan Claude worker leash"
overview: "Change /l9-plan so every PE plan it renders keeps a Claude Code CLI worker on a short leash. Before planning, the skill and the slash command bind /architect and stop unless architect mode is ACTIVE and each composed view was read. The pe-campaign renderer emits a Worker leash section: each Claude Code session bootstraps with a stale L4 receipt; renew that stale L4 receipt by starting and execu..."
todos:
  - id: T1
    content: "Activate /coding-agent before the first edit and read the admitted views. If mode is not ACTIVE, stop. Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree of origin/main 6106fece3ce5469a1c983d27faefdff0dd226482, so the make pr gates will be open. The checkout at /Users/ib-mac/Cursor-Governance on feat/codeql-merge-bind is not that work tree. Do not start there. Edit only skills/l9-plan/SKILL.md, skills/l9-plan/references/plan-workflow-pe-autonomy.md, skills/l9-plan/scripts/render_plan_pe_autonomy.py, skills/l9-plan/scripts/self_test.py, commands/l9-plan.md, and commands/COMMANDS_MANIFEST.yaml. In SKILL.md insert a hard step before Memory prefetch: run architect_mode.py on for the workspace, read each load composed view, and stop unless mode is ACTIVE. In plan-workflow-pe-autonomy.md require that same architect step and require the pe-campaign projection to contain a Worker leash section. In render_plan_pe_autonomy.py emit that section only for pe-campaign, immediately after the title. The section states that each Claude Code session bootstraps with a stale L4 receipt, that the worker renews it by starting and executing from a clean work tree of the plan baseline so the make pr gates will be open, that the definition of done is the write_allow diff plus the plan success properties, that publication is one PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr with WS set to that clean work tree, that when that command returns, including nonzero, the worker runs bash $HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py once and stands down, and that a hard stop forbids opening, searching, or editing any path outside write_allow, and forbids pytest, ruff, make lint, make validate, gh pr create, a second make pr, remediation, looking around, and fixes outside the whitelist. cursor-build and embedded renders omit the section. In self_test.py assert the pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0, and assert the cursor-build render omits Worker leash (binding). Create commands/l9-plan.md as the live slash command with the architect-before-planning hard step and a pointer to skills/l9-plan/SKILL.md. Then run python3 ops/scripts/generate_commands_manifest.py once so COMMANDS_MANIFEST.yaml lists /l9-plan. Do not hand-edit the manifest list. Do not open, search, or edit any other path. When those files are committed, run PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr WS=<that clean work tree> once. When it returns, including nonzero, run the SessionEnd hook once, then stand down. Do not remediate. END."
    status: pending
    phase: execute
    depends_on: []
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/private/tmp/cg-origin-main/docs/plans/l9-plan-claude-leash/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "10c96c159cefb4df02042f452a5eab74fc969a6cb6d41c8baa1f3573c5d1edfb"
campaign_blueprint: "/private/tmp/cg-origin-main/docs/plans/l9-plan-claude-leash/blueprint"
kernel_pass:
  bound_path: docs/plans/l9_plan_claude_worker_leash.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: "2026-11-22T01:25:00Z"
    body_sha256: "d0f9a21e56dc4555096299768baed371d981b4da1f64a88dd36d3a553f24bf30"
    deltas:
      - "Bound every success criterion to V1 so the projection does not send the worker to invent a validation."
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: "2026-11-22T01:26:00Z"
    body_sha256: "d0f9a21e56dc4555096299768baed371d981b4da1f64a88dd36d3a553f24bf30"
    deltas:
      - "One task, one repository Quantum-L9/Cursor-Governance, six write paths."
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: "2026-11-22T01:27:00Z"
    body_sha256: "d0f9a21e56dc4555096299768baed371d981b4da1f64a88dd36d3a553f24bf30"
    deltas:
      - "validate_plan_document.py PASS. render_campaign_source.py ADMITTED. No product source edited."
---
# PLAN: L9 plan Claude worker leash

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `l9_plan_claude_worker_leash_25cf3bba.plan.md`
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
| plan_id | `plan.pe.l9_plan_claude_worker_leash.v1` |
| name | L9 plan Claude worker leash |
| overview | Change /l9-plan so every PE plan it renders keeps a Claude Code CLI worker on a short leash. Before planning, the skill and the slash command bind /architect and stop unless architect mode is ACTIVE and each composed view was read. The pe-campaign renderer emits a Worker leash section: each Claude Code session bootstraps with a stale L4 receipt; renew that stale L4 receipt by starting and executing the work from a clean work tree of the plan baseline so the make pr gates will be open; a definition of done; one PR_REMEDIATE=0 make pr; then the SessionEnd hook session_end_close.py; then stand down; a hard stop outside write_allow. cursor-build and embedded renders do not get that section. MEMORY_PREFETCH namespace cursor-governance snapshot_digest 2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count 436 conflicts 0 policy_version memory-phase-lock/v2. Architect mode ACTIVE. Composition digests: architecture sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28; governance sha256:c5d80dbdb7d99eccebdaac663c5f1db8a24252db89b8135205e841d5468d1794; evidence sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0; contracts sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1; capabilities sha256:a42f2987ac439d21b151db242b4bd782c3e591c2786f3a83a35f287e06b7f830; strategic sha256:cc362f794d51799fa223b3924f50be8aa116ffd8281beae2d697615cd231277b; signals sha256:a6b4d4480a5964b19b02059e2813ad624999b28166e765a3be53740df2b611f2. Binding law from those views: L9-HARD-001 makes architect-before-plan non-compensable; L9-MONOTONIC-001 allows the leash only as a narrowing; L9-AUTH-001 grants no merge or deploy; L9-PROJECTION-001 keeps the leash a declared selection from the plan envelope plus this skill law. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1 |
| is_project | `false` |
| owner | program_owner |
| created_at | 2026-11-22T01:08:03+00:00 |
| updated_at | 2026-11-22T01:08:03+00:00 |
| depth | `deep` |
| estimate | One skill slice |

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
| captured_at | `2026-11-22T01:08:03+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/private/tmp/cg-origin-main` |
| branch | `HEAD` |
| commit_sha | `6106fece3ce5469a1c983d27faefdff0dd226482` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Change /l9-plan so every PE plan it renders keeps a Claude Code CLI worker on a short leash. Before planning, the skill and the slash command bind /architect and stop unless architect mode is ACTIVE and each composed view was read. The pe-campaign renderer emits a Worker leash section: each Claude Code session bootstraps with a stale L4 receipt; renew that stale L4 receipt by starting and executing the work from a clean work tree of the plan baseline so the make pr gates will be open; a definition of done; one PR_REMEDIATE=0 make pr; then the SessionEnd hook session_end_close.py; then stand down; a hard stop outside write_allow. cursor-build and embedded renders do not get that section. MEMORY_PREFETCH namespace cursor-governance snapshot_digest 2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count 436 conflicts 0 policy_version memory-phase-lock/v2. Architect mode ACTIVE. Composition digests: architecture sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28; governance sha256:c5d80dbdb7d99eccebdaac663c5f1db8a24252db89b8135205e841d5468d1794; evidence sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0; contracts sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1; capabilities sha256:a42f2987ac439d21b151db242b4bd782c3e591c2786f3a83a35f287e06b7f830; strategic sha256:cc362f794d51799fa223b3924f50be8aa116ffd8281beae2d697615cd231277b; signals sha256:a6b4d4480a5964b19b02059e2813ad624999b28166e765a3be53740df2b611f2. Binding law from those views: L9-HARD-001 makes architect-before-plan non-compensable; L9-MONOTONIC-001 allows the leash only as a narrowing; L9-AUTH-001 grants no merge or deploy; L9-PROJECTION-001 keeps the leash a declared selection from the plan envelope plus this skill law.

### Scope in

- skills/l9-plan/SKILL.md
- skills/l9-plan/references/plan-workflow-pe-autonomy.md
- skills/l9-plan/scripts/render_plan_pe_autonomy.py
- skills/l9-plan/scripts/self_test.py
- commands/l9-plan.md
- commands/COMMANDS_MANIFEST.yaml

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | A pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0 | `quality_gate` | V1: `python3 skills/l9-plan/scripts/self_test.py` → exit 0; pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0; cursor-build render of fixtures/plan_pass.json omits Worker leash (binding); skills/l9-plan/SKILL.md names architect_mode.py; commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan | `true` |
| SP-02 | A cursor-build render of fixtures/plan_pass.json does not contain Worker leash (binding) | `quality_gate` | V1: `python3 skills/l9-plan/scripts/self_test.py` → exit 0; pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0; cursor-build render of fixtures/plan_pass.json omits Worker leash (binding); skills/l9-plan/SKILL.md names architect_mode.py; commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan | `true` |
| SP-03 | skills/l9-plan/SKILL.md runs architect_mode.py and stops unless mode is ACTIVE before Memory prefetch | `quality_gate` | V1: `python3 skills/l9-plan/scripts/self_test.py` → exit 0; pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0; cursor-build render of fixtures/plan_pass.json omits Worker leash (binding); skills/l9-plan/SKILL.md names architect_mode.py; commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan | `true` |
| SP-04 | commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan | `quality_gate` | V1: `python3 skills/l9-plan/scripts/self_test.py` → exit 0; pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0; cursor-build render of fixtures/plan_pass.json omits Worker leash (binding); skills/l9-plan/SKILL.md names architect_mode.py; commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.l9_plan_claude_worker_leash.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.l9_plan_claude_worker_leash.v1` |
| source_ref | `plan.pe.l9_plan_claude_worker_leash.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.l9_plan_claude_worker_leash.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `git rev-parse origin/main in /Users/ib-mac/Cursor-Governance` | origin/main is 6106fece3ce5469a1c983d27faefdff0dd226482 | `true` |
| P1 | pre-validation (status `passed`) | `git cat-file -e origin/main:commands/l9-plan.md` | commands/l9-plan.md is absent on origin/main; the archived copy is commands/_archived/l9-plan.md | `true` |
| P2 | pre-validation (status `passed`) | `search render_plan_pe_autonomy.py for Worker leash and stale L4` | the renderer emits neither marker | `true` |
| P3 | pre-validation (status `passed`) | `git cat-file -e origin/main:.pre-commit-config.yaml` | .pre-commit-config.yaml is the hook catalog on origin/main | `true` |
| P4 | pre-validation (status `passed`) | `architect_mode.py on and plan_memory_prefetch.py and route_plan.py --risk high --evidence partial` | architect mode ACTIVE; MEMORY_PREFETCH namespace cursor-governance snapshot_digest 2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count 436 conflicts 0 policy_version memory-phase-lock/v2; depth deep | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-plan/SKILL.md`, `skills/l9-plan/references/plan-workflow-pe-autonomy.md`, `skills/l9-plan/scripts/render_plan_pe_autonomy.py`, `skills/l9-plan/scripts/self_test.py`, `commands/l9-plan.md`, `commands/COMMANDS_MANIFEST.yaml`
- **write_deny:** `skills/l9-plan-simple/`, `commands/_archived/l9-plan.md`, `.pre-commit-config.yaml`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 skills/l9-plan/scripts/self_test.py`, `.pre-commit-config.yaml`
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

- planning stays planning-only
- autonomous_merge stays false
- cursor-build renders do not gain the PE worker leash
- the manifest list is generated, not hand-edited

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-plan/SKILL.md skills/l9-plan/references/plan-workflow-pe-autonomy.md skills/l9-plan/scripts/render_plan_pe_autonomy.py skills/l9-plan/scripts/self_test.py commands/l9-plan.md commands/COMMANDS_MANIFEST.yaml` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `control_plane` | `planning stays planning-only`, `autonomous_merge stays false`, `cursor-build renders do not gain the PE worker leash`, `the manifest list is generated, not hand-edited` | `skills/l9-plan-simple/`, `commands/_archived/l9-plan.md`, `.pre-commit-config.yaml` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.l9_plan_claude_worker_leash.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.l9_plan_claude_worker_leash.v1` |
| source_execution_ref | `plan.pe.l9_plan_claude_worker_leash.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (python3 skills/l9-plan/scripts/self_test.py exits 0) → Stop. Run the SessionEnd hook and stand down. Do not remediate. |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Revert the T1 commit on the campaign branch. Do not merge. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 skills/l9-plan/scripts/self_test.py`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 1 todo(s) |
| uncertainty | `medium` — 1 unknown(s), 0 blocking |
| blast_radius | `high` — Every future pe-campaign plan gains an explicit worker leash. cursor-build plans stay without that section. One slash command returns to the live commands directory. |
| architectural_boundaries_crossed | `plan projection`, `slash command registration` |
| external_systems_touched | none |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.l9_plan_claude_worker_leash.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.l9_plan_claude_worker_leash.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Activate /coding-agent before the first edit and read the admitted views. If mode is not ACTIVE, stop. Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree of origin/main 6106fece3ce5469a1c983d27faefdff0dd226482, so the make pr gates will be open. The checkout at /Users/ib-mac/Cursor-Governance on feat/codeql-merge-bind is not that work tree. Do not start there. Edit only skills/l9-plan/SKILL.md, skills/l9-plan/references/plan-workflow-pe-autonomy.md, skills/l9-plan/scripts/render_plan_pe_autonomy.py, skills/l9-plan/scripts/self_test.py, commands/l9-plan.md, and commands/COMMANDS_MANIFEST.yaml. In SKILL.md insert a hard step before Memory prefetch: run architect_mode.py on for the workspace, read each load composed view, and stop unless mode is ACTIVE. In plan-workflow-pe-autonomy.md require that same architect step and require the pe-campaign projection to contain a Worker leash section. In render_plan_pe_autonomy.py emit that section only for pe-campaign, immediately after the title. The section states that each Claude Code session bootstraps with a stale L4 receipt, that the worker renews it by starting and executing from a clean work tree of the plan baseline so the make pr gates will be open, that the definition of done is the write_allow diff plus the plan success properties, that publication is one PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr with WS set to that clean work tree, that when that command returns, including nonzero, the worker runs bash $HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py once and stands down, and that a hard stop forbids opening, searching, or editing any path outside write_allow, and forbids pytest, ruff, make lint, make validate, gh pr create, a second make pr, remediation, looking around, and fixes outside the whitelist. cursor-build and embedded renders omit the section. In self_test.py assert the pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0, and assert the cursor-build render omits Worker leash (binding). Create commands/l9-plan.md as the live slash command with the architect-before-planning hard step and a pointer to skills/l9-plan/SKILL.md. Then run python3 ops/scripts/generate_commands_manifest.py once so COMMANDS_MANIFEST.yaml lists /l9-plan. Do not hand-edit the manifest list. Do not open, search, or edit any other path. When those files are committed, run PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr WS=<that clean work tree> once. When it returns, including nonzero, run the SessionEnd hook once, then stand down. Do not remediate. END. | program-execution controller | `high` | M | `[]` | `skills/l9-plan/SKILL.md`, `skills/l9-plan/references/plan-workflow-pe-autonomy.md`, `skills/l9-plan/scripts/render_plan_pe_autonomy.py`, `skills/l9-plan/scripts/self_test.py`, `commands/l9-plan.md`, `commands/COMMANDS_MANIFEST.yaml` |

**Critical path:** T1

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | PE plans rendered by /l9-plan carry the worker leash and the planner binds /architect first | Claude Code CLI campaigns stay inside write_allow and end at one make pr |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | python3 skills/l9-plan/scripts/self_test.py exits 0 | Stop. Run the SessionEnd hook and stand down. Do not remediate. |

### Leverage

- **Ranked todos:** `T1`
- **Shared causes:** The renderer does not emit a worker leash and the slash command is archived
- **Deletions / consolidations:** Do not add a second plan renderer

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `n_a` | — | No routing authority, packet schema, or CI topology change |
| skills/l9-plan/SKILL.md | `update` | `T1` | — |
| commands/l9-plan.md | `update` | `T1` | — |
| .pre-commit-config.yaml | `n_a` | — | The hook catalog on origin/main stays the catalog. This slice does not edit it. |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01, SP-02, SP-03, SP-04 | `quality_gate_evidence` | command | `python3 skills/l9-plan/scripts/self_test.py` | exit 0; pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0; cursor-build render of fixtures/plan_pass.json omits Worker leash (binding); skills/l9-plan/SKILL.md names architect_mode.py; commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan | `not_run` |
| E-V2 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | The catalog is present on origin/main. The worker does not run it. | `not_run` (not_applicable) |

## Stress and disconfirm

### Disconfirming cases

- Does a cursor-build render gain the PE worker leash?
- Does the worker edit a file outside the six-path whitelist?
- Does the worker run a second make pr after a failing gate?
- Does planning start while architect mode is not ACTIVE?

### Assumption failure conditions

- The executor starts from the dirty feat/codeql-merge-bind checkout
- The executor hand-edits COMMANDS_MANIFEST.yaml
- The executor treats a stale L4 receipt as sufficient for make pr

### Blast radius notes

- Every future pe-campaign plan gains an explicit worker leash. cursor-build plans stay without that section. One slash command returns to the live commands directory.

### Rollback constraints

- Revert the T1 commit on the campaign branch. Do not merge.

### Risks

| risk | mitigation |
|------|------------|
| The local Cursor-Governance checkout is feat/codeql-merge-bind and dirty, so a worker that starts there publishes the wrong tree and leaves the L4 receipt stale | Stop unless the work tree is a clean checkout of origin/main 6106fece3ce5469a1c983d27faefdff0dd226482 |
| generate_commands_manifest.py rewrites more than the /l9-plan row | Run it once and commit only commands/COMMANDS_MANIFEST.yaml if the diff is the manifest regeneration. Stand down if it edits any other path. |

## Out of scope

- l9-plan-simple cursor-build behavior beyond asserting the leash section is absent
- product repositories other than Quantum-L9/Cursor-Governance
- merge, deploy, Graphiti writes, and Neo4j writes
- hand-editing commands/COMMANDS_MANIFEST.yaml
- any path outside the six files above
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.l9_plan_claude_worker_leash.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.l9_plan_claude_worker_leash.v1` |
| source_ref | `plan.pe.l9_plan_claude_worker_leash.v1` |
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

- **required_evidence_refs:** E-V1, E-V2
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Which clean work tree will the operator use, given /Users/ib-mac/Cursor-Governance is not origin/main? — Execution stops until that work tree is a clean origin/main 6106fece3ce5469a1c983d27faefdff0dd226482 | `accept_bounded` |
| `open_blocker` | stop_reason | The skill change is specified for make campaign on Quantum-L9/Cursor-Governance. Implementation has not run. The local checkout is not a clean execution tree. | planning convergence `partial` |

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
  plan_id: "plan.pe.l9_plan_claude_worker_leash.v1"
  name: "L9 plan Claude worker leash"
  overview: "Change /l9-plan so every PE plan it renders keeps a Claude Code CLI worker on a short leash. Before planning, the skill and the slash command bind /architect and stop unless architect mode is ACTIVE and each composed view was read. The pe-campaign renderer emits a Worker leash section: each Claude Code session bootstraps with a stale L4 receipt; renew that stale L4 receipt by starting and executing the work from a clean work tree of the plan baseline so the make pr gates will be open; a definition of done; one PR_REMEDIATE=0 make pr; then the SessionEnd hook session_end_close.py; then stand down; a hard stop outside write_allow. cursor-build and embedded renders do not get that section. MEMORY_PREFETCH namespace cursor-governance snapshot_digest 2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count 436 conflicts 0 policy_version memory-phase-lock/v2. Architect mode ACTIVE. Composition digests: architecture sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28; governance sha256:c5d80dbdb7d99eccebdaac663c5f1db8a24252db89b8135205e841d5468d1794; evidence sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0; contracts sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1; capabilities sha256:a42f2987ac439d21b151db242b4bd782c3e591c2786f3a83a35f287e06b7f830; strategic sha256:cc362f794d51799fa223b3924f50be8aa116ffd8281beae2d697615cd231277b; signals sha256:a6b4d4480a5964b19b02059e2813ad624999b28166e765a3be53740df2b611f2. Binding law from those views: L9-HARD-001 makes architect-before-plan non-compensable; L9-MONOTONIC-001 allows the leash only as a narrowing; L9-AUTH-001 grants no merge or deploy; L9-PROJECTION-001 keeps the leash a declared selection from the plan envelope plus this skill law."
  status: "draft"
  is_project: false
  owner: "program_owner"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/Cursor-Governance"
  commit_sha: "6106fece3ce5469a1c983d27faefdff0dd226482"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Change /l9-plan so every PE plan it renders keeps a Claude Code CLI worker on a short leash. Before planning, the skill and the slash command bind /architect and stop unless architect mode is ACTIVE and each composed view was read. The pe-campaign renderer emits a Worker leash section: each Claude Code session bootstraps with a stale L4 receipt; renew that stale L4 receipt by starting and executing the work from a clean work tree of the plan baseline so the make pr gates will be open; a definition of done; one PR_REMEDIATE=0 make pr; then the SessionEnd hook session_end_close.py; then stand down; a hard stop outside write_allow. cursor-build and embedded renders do not get that section. MEMORY_PREFETCH namespace cursor-governance snapshot_digest 2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count 436 conflicts 0 policy_version memory-phase-lock/v2. Architect mode ACTIVE. Composition digests: architecture sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28; governance sha256:c5d80dbdb7d99eccebdaac663c5f1db8a24252db89b8135205e841d5468d1794; evidence sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0; contracts sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1; capabilities sha256:a42f2987ac439d21b151db242b4bd782c3e591c2786f3a83a35f287e06b7f830; strategic sha256:cc362f794d51799fa223b3924f50be8aa116ffd8281beae2d697615cd231277b; signals sha256:a6b4d4480a5964b19b02059e2813ad624999b28166e765a3be53740df2b611f2. Binding law from those views: L9-HARD-001 makes architect-before-plan non-compensable; L9-MONOTONIC-001 allows the leash only as a narrowing; L9-AUTH-001 grants no merge or deploy; L9-PROJECTION-001 keeps the leash a declared selection from the plan envelope plus this skill law."
  success_properties:
    - id: "SP-01"
      property: "A pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "A cursor-build render of fixtures/plan_pass.json does not contain Worker leash (binding)"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-03"
      property: "skills/l9-plan/SKILL.md runs architect_mode.py and stops unless mode is ACTIVE before Memory prefetch"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-04"
      property: "commands/l9-plan.md exists and commands/COMMANDS_MANIFEST.yaml lists slash /l9-plan"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
capability_preflight_ref: "preflight.plan.pe.l9_plan_claude_worker_leash.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-plan/SKILL.md", "skills/l9-plan/references/plan-workflow-pe-autonomy.md", "skills/l9-plan/scripts/render_plan_pe_autonomy.py", "skills/l9-plan/scripts/self_test.py", "commands/l9-plan.md", "commands/COMMANDS_MANIFEST.yaml"]
    write_deny: ["skills/l9-plan-simple/", "commands/_archived/l9-plan.md", ".pre-commit-config.yaml"]
  commands:
    allow: ["python3 skills/l9-plan/scripts/self_test.py", ".pre-commit-config.yaml"]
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
rollback_contract_ref: "rollback.plan.pe.l9_plan_claude_worker_leash.v1"
dependency_topology_ref: "dag.plan.pe.l9_plan_claude_worker_leash.v1"
validation_evidence_refs: ["E-V1", "E-V2"]
stress_and_disconfirm:
  disconfirming_cases: ["Does a cursor-build render gain the PE worker leash?", "Does the worker edit a file outside the six-path whitelist?", "Does the worker run a second make pr after a failing gate?", "Does planning start while architect mode is not ACTIVE?"]
  assumption_failure_conditions: ["The executor starts from the dirty feat/codeql-merge-bind checkout", "The executor hand-edits COMMANDS_MANIFEST.yaml", "The executor treats a stale L4 receipt as sufficient for make pr"]
out_of_scope: ["l9-plan-simple cursor-build behavior beyond asserting the leash section is absent", "product repositories other than Quantum-L9/Cursor-Governance", "merge, deploy, Graphiti writes, and Neo4j writes", "hand-editing commands/COMMANDS_MANIFEST.yaml", "any path outside the six files above"]
convergence_contract_ref: "conv.plan.pe.l9_plan_claude_worker_leash.v1"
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
    content: "Activate /coding-agent before the first edit and read the admitted views. If mode is not ACTIVE, stop. Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree of origin/main 6106fece3ce5469a1c983d27faefdff0dd226482, so the make pr gates will be open. The checkout at /Users/ib-mac/Cursor-Governance on feat/codeql-merge-bind is not that work tree. Do not start there. Edit only skills/l9-plan/SKILL.md, skills/l9-plan/references/plan-workflow-pe-autonomy.md, skills/l9-plan/scripts/render_plan_pe_autonomy.py, skills/l9-plan/scripts/self_test.py, commands/l9-plan.md, and commands/COMMANDS_MANIFEST.yaml. In SKILL.md insert a hard step before Memory prefetch: run architect_mode.py on for the workspace, read each load composed view, and stop unless mode is ACTIVE. In plan-workflow-pe-autonomy.md require that same architect step and require the pe-campaign projection to contain a Worker leash section. In render_plan_pe_autonomy.py emit that section only for pe-campaign, immediately after the title. The section states that each Claude Code session bootstraps with a stale L4 receipt, that the worker renews it by starting and executing from a clean work tree of the plan baseline so the make pr gates will be open, that the definition of done is the write_allow diff plus the plan success properties, that publication is one PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr with WS set to that clean work tree, that when that command returns, including nonzero, the worker runs bash $HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py once and stands down, and that a hard stop forbids opening, searching, or editing any path outside write_allow, and forbids pytest, ruff, make lint, make validate, gh pr create, a second make pr, remediation, looking around, and fixes outside the whitelist. cursor-build and embedded renders omit the section. In self_test.py assert the pe-campaign render of fixtures/plan_pass.json contains Worker leash (binding), stale L4 receipt, session_end_close.py, and PR_REMEDIATE=0, and assert the cursor-build render omits Worker leash (binding). Create commands/l9-plan.md as the live slash command with the architect-before-planning hard step and a pointer to skills/l9-plan/SKILL.md. Then run python3 ops/scripts/generate_commands_manifest.py once so COMMANDS_MANIFEST.yaml lists /l9-plan. Do not hand-edit the manifest list. Do not open, search, or edit any other path. When those files are committed, run PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr WS=<that clean work tree> once. When it returns, including nonzero, run the SessionEnd hook once, then stand down. Do not remediate. END."
    status: "pending"
```
