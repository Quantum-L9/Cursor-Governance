---
name: "Close the CI campaign on the Cognitive.Engine.Graphs canary"
overview: "Make Quantum-L9/Cognitive.Engine.Graphs pull-request Analyze pass on current l9-ci-core main for a clean consumer change, by fixing the expense judge in l9-ci-core. The promotion canary leg Canary Quantum-L9/Cognitive.Engine.Graphs is already success on l9-ci-core head ab489297c32a0ef8e0b10058b781b42a958d5cac. After that judge is on main, merge CEG pull request 528 once its Analyze check is gre..."
todos:
  - id: T1
    content: "Write the CEG Analyze classification: 528 failed on l9-ci-core d50e4fada28df32163ad5844f2d5e3f5b7e42543 with makefile function if $(wildcard and missing script scripts/docs_sync/validate_api_docs.py; 535, 534, and 532 failed make validate or make check on the planted witness; 517 Analyze is already success."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Change the expense judge so GNU make $(if), $(wildcard), and $(shell) in a variable expansion do not abort the walk, and a missing scripts/docs_sync/validate_api_docs.py is not UNKNOWN_SCRIPT unless that path is the test command. Keep the foreign-workflow skip and the ZERO_TESTS failure for a pytest invocation that names no paths."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "After the judge fix is on l9-ci-core main, confirm CEG 528 Analyze is success and that 532, 534, and 535 remain red only on the planted witness. Merge 528. Close 517, 532, 534, and 535 without merging. Write the close record with each pull request number, its state, and the planted witness."
    status: pending
    phase: execute
    depends_on: [T2]
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/Users/ib-mac/Cursor-Governance/.l9/plans/ceg-canary-closeout/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "e126f00cfd5f6b352f8960c27ce117eb84e81869a1d1f83efb9ade9e911f528f"
campaign_blueprint: "/Users/ib-mac/Cursor-Governance/.l9/plans/ceg-canary-closeout/blueprint"
kernel_pass:
  bound_path: docs/plans/close_the_ci_campaign_on_the_cognitive_engine_graphs_canary_269ad28a.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: 2026-11-22T06:29:31Z
    deltas:
      - one judge root cause kept, ZERO_TESTS contract kept
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: 2026-11-22T06:30:31Z
    deltas:
      - writes confined to l9-ci-core, CEG excluded from may_modify
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: 2026-11-22T06:31:31Z
    body_sha256: "25047b48bb37e20cd8b93f434f0bfe22c55f189ca3795746def9e881cbae0e7d"
    deltas:
      - plan document PASS and campaign ADMITTED, pytest still pending

---
# PLAN: Close the CI campaign on the Cognitive.Engine.Graphs canary

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `close_the_ci_campaign_on_the_cognitive_engine_graphs_canary_74f4b23a.plan.md`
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
| plan_id | `plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| name | Close the CI campaign on the Cognitive.Engine.Graphs canary |
| overview | Make Quantum-L9/Cognitive.Engine.Graphs pull-request Analyze pass on current l9-ci-core main for a clean consumer change, by fixing the expense judge in l9-ci-core. The promotion canary leg Canary Quantum-L9/Cognitive.Engine.Graphs is already success on l9-ci-core head ab489297c32a0ef8e0b10058b781b42a958d5cac. After that judge is on main, merge CEG pull request 528 once its Analyze check is green, and close canary pull requests 517, 532, 534, and 535 without merging them. Fixes land only in Quantum-L9/l9-ci-core, and in Quantum-L9/l9-ci-sdk or Quantum-L9/.github only when a surviving log names a defect those repositories own. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1; unprovable success properties: SP-02, SP-03, SP-04, SP-05 |
| is_project | `false` |
| owner | operator |
| created_at | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| updated_at | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| depth | `deep` |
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
| captured_at | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| repository | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| workspace | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| branch | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| commit_sha | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| dirty | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Make Quantum-L9/Cognitive.Engine.Graphs pull-request Analyze pass on current l9-ci-core main for a clean consumer change, by fixing the expense judge in l9-ci-core. The promotion canary leg Canary Quantum-L9/Cognitive.Engine.Graphs is already success on l9-ci-core head ab489297c32a0ef8e0b10058b781b42a958d5cac. After that judge is on main, merge CEG pull request 528 once its Analyze check is green, and close canary pull requests 517, 532, 534, and 535 without merging them. Fixes land only in Quantum-L9/l9-ci-core, and in Quantum-L9/l9-ci-sdk or Quantum-L9/.github only when a surviving log names a defect those repositories own.

### Scope in

- Quantum-L9/l9-ci-core tools/pr_expense_guard.py and tests/workflows/test_pr_expense_guard.py
- A follow-up in Quantum-L9/l9-ci-sdk or Quantum-L9/.github only when a re-run log names a file in that repository
- Closing CEG canary pull requests 517, 532, 534, and 535 after the upstream judge is on main
- Re-running Analyze on CEG pull request 528 after that judge is on main

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | pytest tests/workflows/test_pr_expense_guard.py passes on the l9-ci-core branch that contains the judge fix | `quality_gate` | V1: `pytest tests/workflows/test_pr_expense_guard.py -q --tb=short` → exit 0 | `true` |
| SP-02 | A makefile variable that uses $(if $(wildcard ...)) does not produce UNKNOWN_SCRIPT, and a pull request with no bounded nonempty test selection still fails the expense judge | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-03 | CEG pull request 528 is merged after Analyze (central Core) is success on a run whose Core SHA contains the judge fix | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-04 | CEG pull requests 517, 532, 534, and 535 are closed unmerged, with the planted witness named in the close comment | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-05 | No commit in this campaign touches Cognitive.Engine.Graphs, Enrichment.Inference.Engine, or any other consumer repository | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| source_ref | `plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | unbound — re-render with `--workspace .` from the repo root, or bind at execution start |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `gh pr list --repo Quantum-L9/Cognitive.Engine.Graphs --state open` | five open pull requests: 535, 534, 532, 528, 517 | `true` |
| P1 | pre-validation (status `passed`) | `read Analyze job logs for CEG 535, 534, 532, and 528` | each failing Analyze names a concrete subject | `true` |
| P2 | pre-validation (status `passed`) | `inventory l9-ci-core .pre-commit-config.yaml as the hook catalog for the judge change` | catalog named before the campaign edits tools/pr_expense_guard.py | `true` |
| P3 | pre-validation (status `passed`) | `read Canary Quantum-L9/Cognitive.Engine.Graphs on l9-ci-core run 44992906778` | conclusion success | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `Quantum-L9/l9-ci-core tools/pr_expense_guard.py`, `Quantum-L9/l9-ci-core tests/workflows/test_pr_expense_guard.py`, `Quantum-L9/l9-ci-core docs/ceg-canary-classification.md`, `Quantum-L9/l9-ci-core docs/ceg-canary-close-record.md`
- **write_deny:** `Quantum-L9/Cognitive.Engine.Graphs`, `Quantum-L9/Enrichment.Inference.Engine`, `Quantum-L9/Cursor-Governance`, `consumer .gitleaks.toml files`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `pytest tests/workflows/test_pr_expense_guard.py -q --tb=short`, `.pre-commit-config.yaml`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- Foreign owner/repo workflow pins that are not in the checkout stay silent
- pytest with no paths stays ZERO_TESTS
- A test recipe that names a missing file stays UNKNOWN_SCRIPT
- Canary pull requests are closed unmerged

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/ceg-canary-classification.md` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- tools/pr_expense_guard.py tests/workflows/test_pr_expense_guard.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/ceg-canary-close-record.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `docs` | `assurance` | `Foreign owner/repo workflow pins that are not in the checkout stay silent`, `pytest with no paths stays ZERO_TESTS`, `A test recipe that names a missing file stays UNKNOWN_SCRIPT`, `Canary pull requests are closed unmerged` | `Quantum-L9/Cognitive.Engine.Graphs`, `Quantum-L9/Enrichment.Inference.Engine`, `Quantum-L9/Cursor-Governance`, `consumer .gitleaks.toml files` |
| T2 | `repository root` | `control_plane` | `Foreign owner/repo workflow pins that are not in the checkout stay silent`, `pytest with no paths stays ZERO_TESTS`, `A test recipe that names a missing file stays UNKNOWN_SCRIPT`, `Canary pull requests are closed unmerged` | `Quantum-L9/Cognitive.Engine.Graphs`, `Quantum-L9/Enrichment.Inference.Engine`, `Quantum-L9/Cursor-Governance`, `consumer .gitleaks.toml files` |
| T3 | `docs` | `ops` | `Foreign owner/repo workflow pins that are not in the checkout stay silent`, `pytest with no paths stays ZERO_TESTS`, `A test recipe that names a missing file stays UNKNOWN_SCRIPT`, `Canary pull requests are closed unmerged` | `Quantum-L9/Cognitive.Engine.Graphs`, `Quantum-L9/Enrichment.Inference.Engine`, `Quantum-L9/Cursor-Governance`, `consumer .gitleaks.toml files` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| source_execution_ref | `plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (pytest tests/workflows/test_pr_expense_guard.py exit 0, and the new test names the wildcard makefile and the empty pytest selection) → do not publish the judge; C2 fails (CEG 528 state MERGED, and 517 532 534 535 state CLOSED) → do not close a canary whose Analyze failure is not the planted witness |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Revert the l9-ci-core judge commit. Reopen any canary pull request closed by mistake. No consumer file changes exist to undo. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `pytest tests/workflows/test_pr_expense_guard.py -q --tb=short`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 3 todo(s) |
| uncertainty | `medium` — 1 unknown(s), 0 blocking |
| blast_radius | `high` — A loose judge lets every consumer pull request skip tests. A tight judge keeps 528 and every similar Makefile red. Closing a canary early hides a real Core defect. |
| architectural_boundaries_crossed | `l9-ci-core expense judge`, `org-ci Analyze on consumer pull requests` |
| external_systems_touched | `GitHub Actions` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Write the CEG Analyze classification: 528 failed on l9-ci-core d50e4fada28df32163ad5844f2d5e3f5b7e42543 with makefile function if $(wildcard and missing script scripts/docs_sync/validate_api_docs.py; 535, 534, and 532 failed make validate or make check on the planted witness; 517 Analyze is already success. | program-execution controller | `low` | S | `[]` | `docs/ceg-canary-classification.md` |
| T2 | Change the expense judge so GNU make $(if), $(wildcard), and $(shell) in a variable expansion do not abort the walk, and a missing scripts/docs_sync/validate_api_docs.py is not UNKNOWN_SCRIPT unless that path is the test command. Keep the foreign-workflow skip and the ZERO_TESTS failure for a pytest invocation that names no paths. | program-execution controller | `high` | M | `[T1]` | `tools/pr_expense_guard.py`, `tests/workflows/test_pr_expense_guard.py` |
| T3 | After the judge fix is on l9-ci-core main, confirm CEG 528 Analyze is success and that 532, 534, and 535 remain red only on the planted witness. Merge 528. Close 517, 532, 534, and 535 without merging. Write the close record with each pull request number, its state, and the planted witness. | program-execution controller | `medium` | S | `[T2]` | `docs/ceg-canary-close-record.md` |

**Critical path:** T1 → T2 → T3

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | The expense judge accepts make functions and still rejects an unbounded test selection | publication of the judge to l9-ci-core main |
| M2 | CEG 528 is merged on the new main and the four canary pull requests are closed unmerged | the CI scanner campaign is closed for Cognitive.Engine.Graphs |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | pytest tests/workflows/test_pr_expense_guard.py exit 0, and the new test names the wildcard makefile and the empty pytest selection | do not publish the judge |
| C2 | M2 | CEG 528 state MERGED, and 517 532 534 535 state CLOSED | do not close a canary whose Analyze failure is not the planted witness |

### Leverage

- **Ranked todos:** `T2`, `T1`, `T3`
- **Shared causes:** The expense judge aborts on GNU make functions and on non-test scripts, so Analyze fails before repository verification
- **Deletions / consolidations:** Do not add a CEG allowlist or a per-repository skip. One judge change covers every consumer Makefile that uses $(if) and $(wildcard).

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `n_a` | — | This campaign edits l9-ci-core. Cursor-Governance root doctrine does not change. |
| l9-ci-core AGENTS.md | `n_a` | — | The judge contract is pinned by tests/workflows/test_pr_expense_guard.py. |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `pytest tests/workflows/test_pr_expense_guard.py -q --tb=short` | exit 0 | `not_run` |
| E-V2 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | l9-ci-core changed-file hooks pass on the judge commit | `not_run` |

**Unbound properties (no evidence row):** SP-02, SP-03, SP-04, SP-05

## Stress and disconfirm

### Disconfirming cases

- Does leaving $(if) and $(wildcard) unexpanded hide a repository whose test recipe is only that function and should stay ZERO_TESTS?
- Does ignoring a missing scripts/docs_sync/validate_api_docs.py also ignore a missing test runner that the test recipe invokes?
- Does closing 532, 534, and 535 hide an Analyze failure that is not the planted witness?
- Would a re-run of 528 on main 73af67f8f01ed8e3f31a80769a5393c42a370ac2 already be green, making the judge edit unnecessary?

### Assumption failure conditions

- The planted T201 print, SEC-001 chassis line, and engine/middleware.py witness are defects to patch in Cognitive.Engine.Graphs
- Foreign reusable workflows that are absent from the consumer checkout must still fail Analyze

### Blast radius notes

- A loose judge lets every consumer pull request skip tests. A tight judge keeps 528 and every similar Makefile red. Closing a canary early hides a real Core defect.

### Rollback constraints

- Revert the l9-ci-core judge commit. Reopen any canary pull request closed by mistake. No consumer file changes exist to undo.

### Risks

| risk | mitigation |
|------|------------|
| The judge treats a real missing test script as optional | The new test keeps UNKNOWN_SCRIPT when the test recipe itself names a path that is not a file, and keeps ZERO_TESTS when pytest has no paths |
| 528 Analyze stays red after the judge fix because make validate fails for a CEG defect | Stop at that log. Do not edit Cognitive.Engine.Graphs. Open a follow-up only in l9-ci-core, l9-ci-sdk, or .github when the log names one of those trees |

## Out of scope

- Any edit under Quantum-L9/Cognitive.Engine.Graphs, including .gitleaks.toml, Makefile, and the planted witness files
- Enrichment.Inference.Engine, l9-pr-repair, Cursor-Governance, and l9-meta-injector
- Merging l9-ci-core pull request 341
- SonarCloud findings, GitGuardian uninstall, and Semgrep Cloud uninstall
- Weakening ZERO_TESTS or FULL_PYTEST so an unbounded pytest invocation passes
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
| source_ref | `plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1` |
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
- **missing_evidence:** E-V1, E-V2, SP-02 (unbound), SP-03 (unbound), SP-04 (unbound), SP-05 (unbound)

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | After the judge fix is on main, does CEG 528 repository verification pass, or does make validate fail for a reason the expense judge no longer masks? — A verification failure caused by a CEG file stops the campaign before 528 is merged. A failure whose subject is a file in l9-ci-sdk or .github adds one follow-up commit in that repository. | `accept_bounded` |
| `open_blocker` | SP-02 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-03 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-04 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-05 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | stop_reason | The plan is validated. The judge fix and the canary closes have not run. | planning convergence `partial` |

### Next

| Field | Value |
|-------|-------|
| next_convergence_gate | `executable_when` |
| minimum_safe_next_action | When law holds and status=`executable`, attach [@environment/program-execution](environment/program-execution/) + [@autonomy](commands/autonomy.md); project→Lock→claim→render→autonomy lanes — do not free-form execute |
| execute_via | `@environment/program-execution` → Program Lock/Controller → `@autonomy` (`/autonomy` → `l9-bounded-autonomy`) under Program lease → PE adapter |
| next_skill | l9-bounded-autonomy |
| broader_work_requires_separate_contract | `true` |

---

## Machine stub (optional YAML instance seed)

Projected from PLAN_DOCUMENT; keep in sync with the sections above.

```yaml
schema_id: "canonical.schema.plan_document.v1"
schema_version: "1.0.0"
metadata:
  plan_id: "plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1"
  name: "Close the CI campaign on the Cognitive.Engine.Graphs canary"
  overview: "Make Quantum-L9/Cognitive.Engine.Graphs pull-request Analyze pass on current l9-ci-core main for a clean consumer change, by fixing the expense judge in l9-ci-core. The promotion canary leg Canary Quantum-L9/Cognitive.Engine.Graphs is already success on l9-ci-core head ab489297c32a0ef8e0b10058b781b42a958d5cac. After that judge is on main, merge CEG pull request 528 once its Analyze check is green, and close canary pull requests 517, 532, 534, and 535 without merging them. Fixes land only in Quantum-L9/l9-ci-core, and in Quantum-L9/l9-ci-sdk or Quantum-L9/.github only when a surviving log names a defect those repositories own."
  status: "draft"
  is_project: false
  owner: "operator"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "unbound — re-render with `--workspace .` from the repo root, or bind at execution start"
  commit_sha: "unbound — re-render with `--workspace .` from the repo root, or bind at execution start"
  dirty: "unbound — re-render with `--workspace .` from the repo root, or bind at execution start"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Make Quantum-L9/Cognitive.Engine.Graphs pull-request Analyze pass on current l9-ci-core main for a clean consumer change, by fixing the expense judge in l9-ci-core. The promotion canary leg Canary Quantum-L9/Cognitive.Engine.Graphs is already success on l9-ci-core head ab489297c32a0ef8e0b10058b781b42a958d5cac. After that judge is on main, merge CEG pull request 528 once its Analyze check is green, and close canary pull requests 517, 532, 534, and 535 without merging them. Fixes land only in Quantum-L9/l9-ci-core, and in Quantum-L9/l9-ci-sdk or Quantum-L9/.github only when a surviving log names a defect those repositories own."
  success_properties:
    - id: "SP-01"
      property: "pytest tests/workflows/test_pr_expense_guard.py passes on the l9-ci-core branch that contains the judge fix"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "A makefile variable that uses $(if $(wildcard ...)) does not produce UNKNOWN_SCRIPT, and a pull request with no bounded nonempty test selection still fails the expense judge"
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-03"
      property: "CEG pull request 528 is merged after Analyze (central Core) is success on a run whose Core SHA contains the judge fix"
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-04"
      property: "CEG pull requests 517, 532, 534, and 535 are closed unmerged, with the planted witness named in the close comment"
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-05"
      property: "No commit in this campaign touches Cognitive.Engine.Graphs, Enrichment.Inference.Engine, or any other consumer repository"
      evidence_type: "unbound"
      proof: []
      blocking: true
capability_preflight_ref: "preflight.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1"
execution_envelope:
  filesystem:
    write_allow: ["Quantum-L9/l9-ci-core tools/pr_expense_guard.py", "Quantum-L9/l9-ci-core tests/workflows/test_pr_expense_guard.py", "Quantum-L9/l9-ci-core docs/ceg-canary-classification.md", "Quantum-L9/l9-ci-core docs/ceg-canary-close-record.md"]
    write_deny: ["Quantum-L9/Cognitive.Engine.Graphs", "Quantum-L9/Enrichment.Inference.Engine", "Quantum-L9/Cursor-Governance", "consumer .gitleaks.toml files"]
  commands:
    allow: ["pytest tests/workflows/test_pr_expense_guard.py -q --tb=short", ".pre-commit-config.yaml"]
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
rollback_contract_ref: "rollback.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1"
dependency_topology_ref: "dag.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1"
validation_evidence_refs: ["E-V1", "E-V2"]
stress_and_disconfirm:
  disconfirming_cases: ["Does leaving $(if) and $(wildcard) unexpanded hide a repository whose test recipe is only that function and should stay ZERO_TESTS?", "Does ignoring a missing scripts/docs_sync/validate_api_docs.py also ignore a missing test runner that the test recipe invokes?", "Does closing 532, 534, and 535 hide an Analyze failure that is not the planted witness?", "Would a re-run of 528 on main 73af67f8f01ed8e3f31a80769a5393c42a370ac2 already be green, making the judge edit unnecessary?"]
  assumption_failure_conditions: ["The planted T201 print, SEC-001 chassis line, and engine/middleware.py witness are defects to patch in Cognitive.Engine.Graphs", "Foreign reusable workflows that are absent from the consumer checkout must still fail Analyze"]
out_of_scope: ["Any edit under Quantum-L9/Cognitive.Engine.Graphs, including .gitleaks.toml, Makefile, and the planted witness files", "Enrichment.Inference.Engine, l9-pr-repair, Cursor-Governance, and l9-meta-injector", "Merging l9-ci-core pull request 341", "SonarCloud findings, GitGuardian uninstall, and Semgrep Cloud uninstall", "Weakening ZERO_TESTS or FULL_PYTEST so an unbounded pytest invocation passes"]
convergence_contract_ref: "conv.plan.pe.close_the_ci_campaign_on_the_cognitive_engine_graphs_canary.v1"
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
    content: "Write the CEG Analyze classification: 528 failed on l9-ci-core d50e4fada28df32163ad5844f2d5e3f5b7e42543 with makefile function if $(wildcard and missing script scripts/docs_sync/validate_api_docs.py; 535, 534, and 532 failed make validate or make check on the planted witness; 517 Analyze is already success."
    status: "pending"
  - id: "T2"
    content: "Change the expense judge so GNU make $(if), $(wildcard), and $(shell) in a variable expansion do not abort the walk, and a missing scripts/docs_sync/validate_api_docs.py is not UNKNOWN_SCRIPT unless that path is the test command. Keep the foreign-workflow skip and the ZERO_TESTS failure for a pytest invocation that names no paths."
    status: "pending"
  - id: "T3"
    content: "After the judge fix is on l9-ci-core main, confirm CEG 528 Analyze is success and that 532, 534, and 535 remain red only on the planted witness. Merge 528. Close 517, 532, 534, and 535 without merging. Write the close record with each pull request number, its state, and the planted witness."
    status: "pending"
```
