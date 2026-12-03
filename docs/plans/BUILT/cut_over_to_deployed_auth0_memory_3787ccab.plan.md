---
name: Cut over to deployed Auth0 memory
overview: Bind governed agents to the Memory service already published at https://memory.quantumaipartners.com/mcp
  through the Auth0 onboarding contract, and stop them from opening the local SQLite
  ledger. MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643
  checked_record_count=436 conflicts=0 policy_version=memory-phase-lock/v2. Th...
todos:
- id: T1
  content: Record the Auth0 issuer discovered from the resource protected-resource
    metadata and the existing public client ids in ops/config/memory-auth0-onboarding.yaml.
    Leave public client_secret forbidden. Record l9-memory-hooks.client_id from the
    Infisical name L9_MEMORY_HOOK_CLIENT_ID and do not copy the client secret into
    the file.
  status: completed
- id: T2
  content: Install the Memory MCP entry only when the bound package entry is native_http
    at https://memory.quantumaipartners.com/mcp. The 3.0.1 entry is stdio_only, so
    stop and rebind ops/config/memory-binding.json only after Quantum-L9/l9-graphiti-memory
    ships that native entry. Do not author a fallback URL.
  status: completed
- id: T3
  content: After one remote memory.read receipt and one memory.write receipt, stop
    governed sessions from opening or recreating the local sqlite ledger and move
    the existing memory.sqlite3 aside.
  status: cancelled
isProject: false
built: true
status: built
---

# PLAN: Cut over to deployed Auth0 memory

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `cut_over_to_deployed_auth0_memory_3787ccab.plan.md`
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
| plan_id | `plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| name | Cut over to deployed Auth0 memory |
| overview | Bind governed agents to the Memory service already published at https://memory.quantumaipartners.com/mcp through the Auth0 onboarding contract, and stop them from opening the local SQLite ledger. MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count=436 conflicts=0 policy_version=memory-phase-lock/v2. That prefetch came from the local ledger this plan retires. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2; blocking unknowns: U2 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-11-22T00:13:06+00:00 |
| updated_at | 2026-11-22T00:13:06+00:00 |
| depth | `deep` |
| estimate | one cross-repo gate plus the governance binding |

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
| captured_at | `2026-11-22T00:13:06+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.cursor-governance` |
| branch | `main` |
| commit_sha | `b0318aed850b14bc97ad3d54f71f65ad059d6c28` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Bind governed agents to the Memory service already published at https://memory.quantumaipartners.com/mcp through the Auth0 onboarding contract, and stop them from opening the local SQLite ledger. MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count=436 conflicts=0 policy_version=memory-phase-lock/v2. That prefetch came from the local ledger this plan retires.

### Scope in

- Cursor-Governance Auth0 onboarding binding from discovered tenant facts
- package-entry install gate in the bound memory wheel
- memory-binding.json rebind only after a native_http release
- retirement of the local sqlite ledger after remote proof

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | validate_onboarding of ops/config/memory-auth0-onboarding.yaml returns status bound | `quality_gate` | V1: `python3 -c "from ops.memory.auth0_native_oauth import load_onboarding, validate_onboarding; print(validate_onboarding(load_onboarding())['status'])"` → prints bound for ops/config/memory-auth0-onboarding.yaml | `true` |
| SP-02 | inspect_package_managed_entry classifies the bound entry as native_http with url https://memory.quantumaipartners.com/mcp and authorize_cursor_package_entry returns install true | `quality_gate` | V2: `python3 -c "from ops.memory.mcp_instantiation import inspect_package_managed_entry, authorize_cursor_package_entry; print('inspect_package_managed_entry')"` → inspect_package_managed_entry is native_http at https://memory.quantumaipartners.com/mcp and authorize_cursor_package_entry returns install true | `true` |
| SP-03 | one memory.read receipt and one memory.write receipt succeed against https://memory.quantumaipartners.com/mcp | `quality_gate` | V3: `python3 ops/memory/diagnostics.py` → one memory.read receipt and one memory.write receipt succeed against https://memory.quantumaipartners.com/mcp | `true` |
| SP-04 | l9-memory health does not report store.name=sqlite and a second launch does not create memory.sqlite3 | `quality_gate` | V4: `l9-memory health` → output does not report store.name=sqlite and memory.sqlite3 is not recreated | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.cut_over_to_deployed_auth0_memory.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| source_ref | `plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `python3 ops/hooks/plan_memory_prefetch.py --workspace $HOME/.cursor-governance --task auth0-memory-cutover` | MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count=436 conflicts=0 policy_version=memory-phase-lock/v2 | `true` |
| P1 | pre-validation (status `passed`) | `python3 scripts/route_plan.py --risk irreversible --evidence conflicting --json` | depth deep and omit_gates empty | `true` |
| P2 | pre-validation (status `passed`) | `inspect_package_managed_entry on the bound 3.0.1 interpreter` | classification is stdio_only and the command is a local python interpreter | `true` |
| P3 | pre-validation (status `passed`) | `validate_onboarding of ops/config/memory-auth0-onboarding.yaml` | status unbound with gaps issuer.domain, clients.cursor-native.client_id, clients.claude-account-connector.client_id | `true` |
| P4 | pre-validation (status `passed`) | `l9-memory health on this workstation` | store.name=sqlite and the path is under the home l9-memory directory | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `ops/config/memory-auth0-onboarding.yaml`, `ops/config/memory-binding.json`, `ops/memory/control_plane_client.py`, `ops/memory/store_compat.py`, `ops/memory/README.md`
- **write_deny:** `site-packages/l9_graphite_memory`, `the Hetzner host named by rules/93-c1-server-protection.mdc`, `l9-meta-injector`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 -c "from ops.memory.auth0_native_oauth import load_onboarding, validate_onboarding; print(validate_onboarding(load_onboarding())['status'])"`, `pre-commit run --config .pre-commit-config.yaml`, `python3 -c "from ops.memory.mcp_instantiation import inspect_package_managed_entry, authorize_cursor_package_entry; print('inspect_package_managed_entry')"`, `python3 ops/memory/diagnostics.py`, `l9-memory health`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `https://memory.quantumaipartners.com/mcp`, `Auth0 issuer discovered from that resource metadata` |

### Secrets

| Field | Value |
|-------|-------|
| access | `read_only_named` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- sqlite_fallback and stdio are forbidden by the Auth0 onboarding
- binding_gaps must not be invented
- mcp_instantiation does not install a hand-made URL
- C1 Docker and .env stay untouched

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/config/memory-auth0-onboarding.yaml` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/config/memory-binding.json` | `false` |
| T3 | `filesystem_mutation` | `non_idempotent` | `manual_only` | `git restore -- ops/memory/control_plane_client.py ops/memory/store_compat.py` | `true` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `ops/config` | `policy` | `sqlite_fallback and stdio are forbidden by the Auth0 onboarding`, `binding_gaps must not be invented`, `mcp_instantiation does not install a hand-made URL`, `C1 Docker and .env stay untouched` | `site-packages/l9_graphite_memory`, `the Hetzner host named by rules/93-c1-server-protection.mdc`, `l9-meta-injector` |
| T2 | `ops/config` | `memory` | `sqlite_fallback and stdio are forbidden by the Auth0 onboarding`, `binding_gaps must not be invented`, `mcp_instantiation does not install a hand-made URL`, `C1 Docker and .env stay untouched` | `site-packages/l9_graphite_memory`, `the Hetzner host named by rules/93-c1-server-protection.mdc`, `l9-meta-injector` |
| T3 | `ops/memory` | `memory` | `sqlite_fallback and stdio are forbidden by the Auth0 onboarding`, `binding_gaps must not be invented`, `mcp_instantiation does not install a hand-made URL`, `C1 Docker and .env stay untouched` | `site-packages/l9_graphite_memory`, `the Hetzner host named by rules/93-c1-server-protection.mdc`, `l9-meta-injector` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.cut_over_to_deployed_auth0_memory.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| source_execution_ref | `plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `true` |
| trigger_conditions | C1 fails (validate_onboarding status bound and no client secret in the yaml) → stop and leave issuer.domain and client ids null; C2 fails (install true for native_http, or upstream_blocked with no MCP config written) → do not hand-write a Cursor or Claude MCP URL and do not start T3; C3 fails (remote memory.read and memory.write receipts exist before the sqlite file is moved) → leave the 713-record ledger in place |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | restore ops/config/memory-auth0-onboarding.yaml and ops/config/memory-binding.json from the prior commit; move memory.sqlite3 back to ~/.local/share/l9-memory/memory.sqlite3; do not change the Hetzner host |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- T3: After one remote memory.read receipt and one memory.write receipt, stop governed sessions from opening or recreating the local sqlite ledger and move the existing memory.sqlite3 aside.

### Rollback verification

- re-run `python3 -c "from ops.memory.auth0_native_oauth import load_onboarding, validate_onboarding; print(validate_onboarding(load_onboarding())['status'])"`
- re-run `pre-commit run --config .pre-commit-config.yaml`
- re-run `python3 -c "from ops.memory.mcp_instantiation import inspect_package_managed_entry, authorize_cursor_package_entry; print('inspect_package_managed_entry')"`
- re-run `python3 ops/memory/diagnostics.py`
- re-run `l9-memory health`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `critical` — highest todo risk across 3 todo(s) |
| uncertainty | `high` — 2 unknown(s), 1 blocking |
| blast_radius | `critical` — a wrong issuer or a recreated sqlite file sends every governed agent at the retired ledger or at an unauthorized authorization server |
| architectural_boundaries_crossed | `local sqlite ledger to Auth0-protected Memory resource` |
| external_systems_touched | `https://memory.quantumaipartners.com/mcp`, `Auth0 tenant that protects that resource`, `Quantum-L9/l9-graphiti-memory release that publishes native_http` |
| migration_required | `true` |
| unknown_dependency_count | `2` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Activated — irreversible todo(s): T3.

- **gates (ordered):**
  1. human approval recorded for T3 before any of them runs
  2. every blocking capability probe and earlier checkpoint has passed
  3. the exact write is previewed (dry run or diff) and reviewed
  4. the write executes once
  5. a receipt of the write is recorded before the next todo starts
- **dedupe_before_non_idempotent_write:** `true`
- **bounded_write_count:** `1` — one attempt per irreversible todo; retry is `manual_only`
- **receipt_required:** `true`

## Regeneration extinguishment *(optional — retirement/deprecation)*

Not activated — PLAN_DOCUMENT declares no retirement or deprecation.

## Execution DAG

`schema_ref:` `canonical.schema.dependency_topology.v1`
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.cut_over_to_deployed_auth0_memory.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Record the Auth0 issuer discovered from the resource protected-resource metadata and the existing public client ids in ops/config/memory-auth0-onboarding.yaml. Leave public client_secret forbidden. Record l9-memory-hooks.client_id from the Infisical name L9_MEMORY_HOOK_CLIENT_ID and do not copy the client secret into the file. | program-execution controller | `high` | M | `[]` | `ops/config/memory-auth0-onboarding.yaml` |
| T2 | Install the Memory MCP entry only when the bound package entry is native_http at https://memory.quantumaipartners.com/mcp. The 3.0.1 entry is stdio_only, so stop and rebind ops/config/memory-binding.json only after Quantum-L9/l9-graphiti-memory ships that native entry. Do not author a fallback URL. | program-execution controller | `high` | L | `[T1]` | `ops/config/memory-binding.json` |
| T3 | After one remote memory.read receipt and one memory.write receipt, stop governed sessions from opening or recreating the local sqlite ledger and move the existing memory.sqlite3 aside. | program-execution controller | `irreversible` | M | `[T2]` | `ops/memory/control_plane_client.py`, `ops/memory/store_compat.py` |

**Critical path:** T1 → T2 → T3

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | Auth0 onboarding status is bound from discovered tenant facts | package install authorization |
| M2 | native_http entry is installed or the stdio wheel is refused with nothing written | remote read and write proof |
| M3 | local sqlite ledger is no longer the store a governed session opens | agents use the deployed Memory resource |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | validate_onboarding status bound and no client secret in the yaml | stop and leave issuer.domain and client ids null |
| C2 | M2 | install true for native_http, or upstream_blocked with no MCP config written | do not hand-write a Cursor or Claude MCP URL and do not start T3 |
| C3 | M3 | remote memory.read and memory.write receipts exist before the sqlite file is moved | leave the 713-record ledger in place |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`
- **Shared causes:** sqlite is the unset default and the package entry is still local stdio
- **Deletions / consolidations:** stop governed sessions from preparing a sqlite ledger once the remote resource is the selected store

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| ops/memory/README.md | `update` | `T2`, `T3` | — |
| AGENTS.md | `n_a` | — | no agent-law change; the Auth0 resource and the sqlite_fallback prohibition are already declared |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 -c "from ops.memory.auth0_native_oauth import load_onboarding, validate_onboarding; print(validate_onboarding(load_onboarding())['status'])"` | prints bound for ops/config/memory-auth0-onboarding.yaml | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -c "from ops.memory.mcp_instantiation import inspect_package_managed_entry, authorize_cursor_package_entry; print('inspect_package_managed_entry')"` | inspect_package_managed_entry is native_http at https://memory.quantumaipartners.com/mcp and authorize_cursor_package_entry returns install true | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 ops/memory/diagnostics.py` | one memory.read receipt and one memory.write receipt succeed against https://memory.quantumaipartners.com/mcp | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `l9-memory health` | output does not report store.name=sqlite and memory.sqlite3 is not recreated | `not_run` |
| E-V5 | regression gate (no SP) | `quality_gate_evidence` | command | `pre-commit run --config .pre-commit-config.yaml` | hooks pass on the Cursor-Governance diff | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Does a native_http classification still point at a local command rather than https://memory.quantumaipartners.com/mcp?
- Can prepare_v2_sqlite_store recreate memory.sqlite3 after the file is moved while the default backend stays sqlite?
- Does a guessed issuer.domain make validate_onboarding return bound while the token endpoint is a different host?

### Assumption failure conditions

- the 3.0.1 stdio entry can be patched in site-packages and treated as the remote client
- a local Postgres DSN is an acceptable substitute for the Auth0 resource

### Blast radius notes

- a wrong issuer or a recreated sqlite file sends every governed agent at the retired ledger or at an unauthorized authorization server

### Rollback constraints

- restore ops/config/memory-auth0-onboarding.yaml and ops/config/memory-binding.json from the prior commit; move memory.sqlite3 back to ~/.local/share/l9-memory/memory.sqlite3; do not change the Hetzner host

### Risks

| risk | mitigation |
|------|------------|
| stdio_only wheel is installed as a fake remote client | mcp_instantiation already returns upstream_blocked; T2 writes no MCP file in that state |
| moving the sqlite file while the default backend remains sqlite creates a new empty ledger | T3 runs only after remote receipts and changes the client so a missing sqlite file is not recreated |
| retiring the only local copy of 713 records before the remote path is proven | C3 forbids the move until memory.read and memory.write receipts exist; rollback restores the file |

## Out of scope

- Hetzner C1 Docker, Compose, and .env edits
- hand-authored Cursor or Claude MCP URLs
- writing L9_MEMORY_POSTGRES_DSN or L9_MEMORY_AGENT_AUTHORITY_JSON into project cursor-governance as a substitute for the OAuth resource
- changes in l9-meta-injector
- deleting the 713-record sqlite file before a remote read and write receipt
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.cut_over_to_deployed_auth0_memory.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.cut_over_to_deployed_auth0_memory.v1` |
| source_ref | `plan.pe.cut_over_to_deployed_auth0_memory.v1` |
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
| `unknown` | U1 | What Auth0 domain and public client ids does the deployed resource metadata and the existing apps report? — T1 cannot set issuer.domain or client_id until those values are read; invented values fail closed | `probe` |
| `unknown` | U2 | Which l9-graphiti-memory release first publishes managed_server_entry as native_http for this resource? — T2 cannot rebind memory-binding.json while inspect_package_managed_entry returns stdio_only | `block` |
| `open_blocker` | stop_reason | onboarding is unbound and the bound package entry is stdio_only; remote proof has not run | planning convergence `partial` |

### Next

| Field | Value |
|-------|-------|
| next_convergence_gate | `executable_when` |
| minimum_safe_next_action | When law holds and status=`executable`, attach [@environment/program-execution](environment/program-execution/) + [@autonomy](commands/autonomy.md); project→Lock→claim→render→autonomy lanes — do not free-form execute |
| execute_via | `@environment/program-execution` → Program Lock/Controller → `@autonomy` (`/autonomy` → `l9-bounded-autonomy`) under Program lease → PE adapter |
| next_skill | l9-gmp-protocol |
| broader_work_requires_separate_contract | `true` |

---

## Machine stub (optional YAML instance seed)

Projected from PLAN_DOCUMENT; keep in sync with the sections above.

```yaml
schema_id: "canonical.schema.plan_document.v1"
schema_version: "1.0.0"
metadata:
  plan_id: "plan.pe.cut_over_to_deployed_auth0_memory.v1"
  name: "Cut over to deployed Auth0 memory"
  overview: "Bind governed agents to the Memory service already published at https://memory.quantumaipartners.com/mcp through the Auth0 onboarding contract, and stop them from opening the local SQLite ledger. MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count=436 conflicts=0 policy_version=memory-phase-lock/v2. That prefetch came from the local ledger this plan retires."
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
  commit_sha: "b0318aed850b14bc97ad3d54f71f65ad059d6c28"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Bind governed agents to the Memory service already published at https://memory.quantumaipartners.com/mcp through the Auth0 onboarding contract, and stop them from opening the local SQLite ledger. MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=2ec96cffff07f4f3067efb3a5f1f21c7e5e5b222055ea46cad95a545a9448643 checked_record_count=436 conflicts=0 policy_version=memory-phase-lock/v2. That prefetch came from the local ledger this plan retires."
  success_properties:
    - id: "SP-01"
      property: "validate_onboarding of ops/config/memory-auth0-onboarding.yaml returns status bound"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "inspect_package_managed_entry classifies the bound entry as native_http with url https://memory.quantumaipartners.com/mcp and authorize_cursor_package_entry returns install true"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "one memory.read receipt and one memory.write receipt succeed against https://memory.quantumaipartners.com/mcp"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "l9-memory health does not report store.name=sqlite and a second launch does not create memory.sqlite3"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
capability_preflight_ref: "preflight.plan.pe.cut_over_to_deployed_auth0_memory.v1"
execution_envelope:
  filesystem:
    write_allow: ["ops/config/memory-auth0-onboarding.yaml", "ops/config/memory-binding.json", "ops/memory/control_plane_client.py", "ops/memory/store_compat.py", "ops/memory/README.md"]
    write_deny: ["site-packages/l9_graphite_memory", "the Hetzner host named by rules/93-c1-server-protection.mdc", "l9-meta-injector"]
  commands:
    allow: ["python3 -c \"from ops.memory.auth0_native_oauth import load_onboarding, validate_onboarding; print(validate_onboarding(load_onboarding())['status'])\"", "pre-commit run --config .pre-commit-config.yaml", "python3 -c \"from ops.memory.mcp_instantiation import inspect_package_managed_entry, authorize_cursor_package_entry; print('inspect_package_managed_entry')\"", "python3 ops/memory/diagnostics.py", "l9-memory health"]
  network:
    mode: "named_services_only"
  secrets:
    access: "read_only_named"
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
    idempotency: "non_idempotent"
    retry: "manual_only"
rollback_contract_ref: "rollback.plan.pe.cut_over_to_deployed_auth0_memory.v1"
dependency_topology_ref: "dag.plan.pe.cut_over_to_deployed_auth0_memory.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5"]
stress_and_disconfirm:
  disconfirming_cases: ["Does a native_http classification still point at a local command rather than https://memory.quantumaipartners.com/mcp?", "Can prepare_v2_sqlite_store recreate memory.sqlite3 after the file is moved while the default backend stays sqlite?", "Does a guessed issuer.domain make validate_onboarding return bound while the token endpoint is a different host?"]
  assumption_failure_conditions: ["the 3.0.1 stdio entry can be patched in site-packages and treated as the remote client", "a local Postgres DSN is an acceptable substitute for the Auth0 resource"]
out_of_scope: ["Hetzner C1 Docker, Compose, and .env edits", "hand-authored Cursor or Claude MCP URLs", "writing L9_MEMORY_POSTGRES_DSN or L9_MEMORY_AGENT_AUTHORITY_JSON into project cursor-governance as a substitute for the OAuth resource", "changes in l9-meta-injector", "deleting the 713-record sqlite file before a remote read and write receipt"]
convergence_contract_ref: "conv.plan.pe.cut_over_to_deployed_auth0_memory.v1"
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
    content: "Record the Auth0 issuer discovered from the resource protected-resource metadata and the existing public client ids in ops/config/memory-auth0-onboarding.yaml. Leave public client_secret forbidden. Record l9-memory-hooks.client_id from the Infisical name L9_MEMORY_HOOK_CLIENT_ID and do not copy the client secret into the file."
    status: "pending"
  - id: "T2"
    content: "Install the Memory MCP entry only when the bound package entry is native_http at https://memory.quantumaipartners.com/mcp. The 3.0.1 entry is stdio_only, so stop and rebind ops/config/memory-binding.json only after Quantum-L9/l9-graphiti-memory ships that native entry. Do not author a fallback URL."
    status: "pending"
  - id: "T3"
    content: "After one remote memory.read receipt and one memory.write receipt, stop governed sessions from opening or recreating the local sqlite ledger and move the existing memory.sqlite3 aside."
    status: "pending"
```

## Build evidence (auto)

- detected_at: `2026-11-22T00:26:05Z`
- conversation_id: `81fb97bb-05d8-4620-bf22-a5203e6a311a`
- generation_id: `5dfc5892-228b-4e20-824f-11ef515abe0f`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-Cursor-Governance/agent-transcripts/81fb97bb-05d8-4620-bf22-a5203e6a311a/81fb97bb-05d8-4620-bf22-a5203e6a311a.jsonl`
- todos at build time:
- `T1`: completed
- `T2`: completed
- `T3`: cancelled

