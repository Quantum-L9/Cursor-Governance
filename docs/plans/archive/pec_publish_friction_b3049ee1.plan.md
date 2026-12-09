---
name: "Rebind L4 after generated heal and confine the PEC handoff"
overview: "A PEC publish runs authorize-release and then the governance SSOT make pr. make pr commits generated-prefix dirt after that receipt is bound, and check-remote then refuses the same round with L4 receipt stale. The PEC close then runs session_debt.py handoff, which unions every governance clone, so the brief for that round also carries another clone's open friction. Fix both inside the publish p..."
todos:
  - id: T1
    content: "After the generated-heal commit, call extend-release when every commit since the attested head is generated-prefix-only and no non-generated dirt remains, then run check-remote. Leave check-remote failed when a non-generated path was committed or remains dirty. Update the extend-release docstring and help so generated-heal is a named caller beside push recovery. Do not change the ancestry check or tree_digest."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Make session_debt.py handoff read only the named workspace, or the current git root when unnamed. Do not call widened candidate_roots from handoff. For a non-governance workspace, keep reading the single governance SSOT friction ledger and no other clone. State that confinement in rules/42-no-abandoned-work.mdc. Leave check and status on the widened discovery."
    status: pending
    phase: execute
    depends_on: []
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/Users/ib-mac/Cursor-Governance/.l9/plans/pec-publish-friction/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "88bc95cf4fa8d0aa8d283d91d330819ba40770d63262c2dfc0df6d936c0cbb1c"
campaign_blueprint: "/Users/ib-mac/Cursor-Governance/.l9/plans/pec-publish-friction/blueprint"
kernel_pass:
  bound_path: docs/plans/pec_publish_friction_b3049ee1.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: "2026-11-20T01:58:00Z"
    body_sha256: "7c171ddc51df031e39bcdbea173f9a5dcfd03c3f5a0fcd4699763492f10ce9b8"
    deltas:
      - "Named the generated-heal commit as the receipt drift inside make pr"
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: "2026-11-20T01:59:00Z"
    body_sha256: "7c171ddc51df031e39bcdbea173f9a5dcfd03c3f5a0fcd4699763492f10ce9b8"
    deltas:
      - "Kept tree_digest on generated paths and took widened discovery off handoff"
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: "2026-11-20T02:00:00Z"
    body_sha256: "7c171ddc51df031e39bcdbea173f9a5dcfd03c3f5a0fcd4699763492f10ce9b8"
    deltas:
      - "Refused extend-release when a non-generated path is committed or still dirty"

---
# PLAN: Rebind L4 after generated heal and confine the PEC handoff

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `rebind_l4_after_generated_heal_and_confine_the_pec_handoff_cb1b7223.plan.md`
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
| plan_id | `plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| name | Rebind L4 after generated heal and confine the PEC handoff |
| overview | A PEC publish runs authorize-release and then the governance SSOT make pr. make pr commits generated-prefix dirt after that receipt is bound, and check-remote then refuses the same round with L4 receipt stale. The PEC close then runs session_debt.py handoff, which unions every governance clone, so the brief for that round also carries another clone's open friction. Fix both inside the publish path and the handoff command. Land the campaign from fetched origin/main on campaign/pec-publish-friction. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; unprovable success properties: SP-01, SP-02, SP-03, SP-04, SP-05 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-11-20T01:56:10+00:00 |
| updated_at | 2026-11-20T01:56:10+00:00 |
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
| captured_at | `2026-11-20T01:56:10+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/Cursor-Governance` |
| branch | `feat/codeql-merge-bind` |
| commit_sha | `c89c40301b7809ac6cb15dd59b11aac57d0d1e78` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

A PEC publish runs authorize-release and then the governance SSOT make pr. make pr commits generated-prefix dirt after that receipt is bound, and check-remote then refuses the same round with L4 receipt stale. The PEC close then runs session_debt.py handoff, which unions every governance clone, so the brief for that round also carries another clone's open friction. Fix both inside the publish path and the handoff command. Land the campaign from fetched origin/main on campaign/pec-publish-friction.

### Scope in

- ops/scripts/open_pr_after_gate.sh generated-heal commit then L4 check-remote
- ops/autonomy/l4_local.py extend-release caller wording only
- ops/autonomy/session_debt.py handoff root selection
- tests/ops/scripts/test_open_pr_generated_heal_commit.py
- tests/ops/autonomy/test_session_debt.py
- rules/42-no-abandoned-work.mdc handoff scope sentence

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | After authorize-release, a generated-prefix-only heal commit followed by extend-release leaves l4_local.py check-remote exiting 0 when no non-generated dirt remains. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-02 | A heal commit that contains a non-generated path does not call extend-release, and check-remote stays failed. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-03 | Non-generated dirt left after the heal commit does not call extend-release. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-04 | session_debt.py handoff for one governance workspace omits an open friction id that exists only in a second governance clone, and still emits the named workspace's own open friction. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-05 | check and status still report a foreign gov-worktree when no root is named. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| source_ref | `plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `python -m ops.hooks.plan_memory_prefetch workspace Cursor-Governance task PEC publish friction` | MEMORY_PREFETCH namespace=cursor-governance snapshot_digest=c2708d2653bb5b50f7d71319794a8a4e81752ee1290264388e936af46eb9b5ad checked_record_count=433 conflicts=0 policy_version=memory-phase-lock/v2 | `true` |
| P1 | pre-validation (status `passed`) | `read ops/scripts/open_pr_after_gate.sh heal block and L4 check-remote` | generated heal commits before check-remote; extend-release runs only inside push recovery | `true` |
| P2 | pre-validation (status `passed`) | `read ops/autonomy/receipt_binding.py tree_digest and campaign_publish.py publish_campaign` | a commit of identical bytes does not change the digest; a rewrite of skill-registry bytes does; PEC calls authorize-release then make pr | `true` |
| P3 | pre-validation (status `passed`) | `read ops/autonomy/session_debt.py cmd_handoff and candidate_roots` | handoff passes widened candidate_roots when --root is unset, so a second governance clone's open friction is copied | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `ops/scripts/open_pr_after_gate.sh`, `ops/autonomy/l4_local.py`, `ops/autonomy/session_debt.py`, `tests/ops/scripts/test_open_pr_generated_heal_commit.py`, `tests/ops/autonomy/test_session_debt.py`, `rules/42-no-abandoned-work.mdc`
- **write_deny:** `ops/autonomy/receipt_binding.py`, `environment/program-execution/scripts/campaign_publish.py`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/codeql/`, `.github/workflows/codeql.yml`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `bash -n ops/scripts/open_pr_after_gate.sh`, `.venv/bin/python -m pytest tests/ops/scripts/test_open_pr_generated_heal_commit.py tests/ops/autonomy/test_session_debt.py --tb=short -q --no-cov`, `.pre-commit-config.yaml`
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

- tree_digest still covers generated paths
- extend-release still requires the attested sha to be an ancestor of HEAD
- check and status still widen when no root is named
- PEC still publishes only through make pr
- autonomous_merge stays false

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/scripts/open_pr_after_gate.sh ops/autonomy/l4_local.py tests/ops/scripts/test_open_pr_generated_heal_commit.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/session_debt.py tests/ops/autonomy/test_session_debt.py rules/42-no-abandoned-work.mdc` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `ops` | `tree_digest still covers generated paths`, `extend-release still requires the attested sha to be an ancestor of HEAD`, `check and status still widen when no root is named`, `PEC still publishes only through make pr`, `autonomous_merge stays false` | `ops/autonomy/receipt_binding.py`, `environment/program-execution/scripts/campaign_publish.py`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/codeql/`, `.github/workflows/codeql.yml` |
| T2 | `repository root` | `control_plane` | `tree_digest still covers generated paths`, `extend-release still requires the attested sha to be an ancestor of HEAD`, `check and status still widen when no root is named`, `PEC still publishes only through make pr`, `autonomous_merge stays false` | `ops/autonomy/receipt_binding.py`, `environment/program-execution/scripts/campaign_publish.py`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/codeql/`, `.github/workflows/codeql.yml` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| source_execution_ref | `plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (pytest tests/ops/scripts/test_open_pr_generated_heal_commit.py PASS, including the non-generated refusal) → Stop before T2. Do not widen extend-release to non-generated paths.; C2 fails (pytest tests/ops/autonomy/test_session_debt.py PASS, including the two-clone handoff case and the unscoped check case) → Stop. Do not ship a handoff that still unions ~/.l9/gov-worktrees. |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Revert the campaign commits on campaign/pec-publish-friction. The heal block returns to commit-then-check-remote with no extend-release. handoff returns to widened candidate_roots. Do not reset main. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `bash -n ops/scripts/open_pr_after_gate.sh`
- re-run `.venv/bin/python -m pytest tests/ops/scripts/test_open_pr_generated_heal_commit.py tests/ops/autonomy/test_session_debt.py --tb=short -q --no-cov`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 2 todo(s) |
| uncertainty | `medium` — 2 unknown(s), 0 blocking |
| blast_radius | `high` — A rebind that accepts a non-generated commit would let make pr push a tree the receipt did not attest. A handoff that drops the SSOT friction ledger would hide consumer-session environment friction from the governance intake. |
| architectural_boundaries_crossed | `publication gate to L4 receipt`, `session-debt handoff to governance brief` |
| external_systems_touched | none |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | After the generated-heal commit, call extend-release when every commit since the attested head is generated-prefix-only and no non-generated dirt remains, then run check-remote. Leave check-remote failed when a non-generated path was committed or remains dirty. Update the extend-release docstring and help so generated-heal is a named caller beside push recovery. Do not change the ancestry check or tree_digest. | program-execution controller | `high` | M | `[]` | `ops/scripts/open_pr_after_gate.sh`, `ops/autonomy/l4_local.py`, `tests/ops/scripts/test_open_pr_generated_heal_commit.py` |
| T2 | Make session_debt.py handoff read only the named workspace, or the current git root when unnamed. Do not call widened candidate_roots from handoff. For a non-governance workspace, keep reading the single governance SSOT friction ledger and no other clone. State that confinement in rules/42-no-abandoned-work.mdc. Leave check and status on the widened discovery. | program-execution controller | `medium` | M | `[]` | `ops/autonomy/session_debt.py`, `tests/ops/autonomy/test_session_debt.py`, `rules/42-no-abandoned-work.mdc` |

**Critical path:** T1 → T2

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | Generated-heal commit no longer fails a clean L4 check-remote | PEC make pr finishes the round it already authorized |
| M2 | PEC close handoff contains only this workspace's friction | The governance brief matches the run that just published |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | pytest tests/ops/scripts/test_open_pr_generated_heal_commit.py PASS, including the non-generated refusal | Stop before T2. Do not widen extend-release to non-generated paths. |
| C2 | M2 | pytest tests/ops/autonomy/test_session_debt.py PASS, including the two-clone handoff case and the unscoped check case | Stop. Do not ship a handoff that still unions ~/.l9/gov-worktrees. |

### Leverage

- **Ranked todos:** `T1`, `T2`
- **Shared causes:** The receipt is bound before make pr's own generated-heal commit; Handoff discovery was reused from the debt check, which is allowed to see every worktree
- **Deletions / consolidations:** Remove the widened candidate_roots call from cmd_handoff; Do not add a second authorize-release ceremony outside make pr

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `n_a` | — | FIRST_PUBLICATION_PLANE_V1 still describes push-recovery extend-release. The new caller is the generated-heal block in the same script and does not rewrite that sentence. |
| CANONICAL_LAW.md | `n_a` | — | The receipt still binds the worktree digest. extend-release stays ancestry-checked. tree_digest does not gain a generated-path exemption. |
| rules/42-no-abandoned-work.mdc | `update` | `T2` | — |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | regression gate (no SP) | `quality_gate_evidence` | command | `.venv/bin/python -m pytest tests/ops/scripts/test_open_pr_generated_heal_commit.py tests/ops/autonomy/test_session_debt.py --tb=short -q --no-cov` | PASS | `not_run` |
| E-V2 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | changed-file hooks from .pre-commit-config.yaml pass on the five in-scope paths | `not_run` |

**Unbound properties (no evidence row):** SP-01, SP-02, SP-03, SP-04, SP-05

## Stress and disconfirm

### Disconfirming cases

- If the heal commit writes bytes the gate already rewrote, does check-remote fail on the digest rather than on HEAD? The rebind still has to run, because the receipt digest is the pre-rewrite tree.
- If non-generated dirt remains after the heal, does refusing extend-release leave a publish failed that the operator workaround already clears by a fresh authorize-release?
- If a consumer session recorded friction only on the SSOT ledger, does confining handoff to the consumer workspace drop that friction? The non-governance path must still read that one SSOT ledger.
- If a commit between the attested head and the heal commit is not a generated prefix, does extend-release refuse because the range check fails before the ancestry rebind?

### Assumption failure conditions

- tree_digest ignores generated paths
- handoff --workspace already skips widened candidate_roots
- PreToolUse accepts authorize-release and make pr as one compound command

### Blast radius notes

- A rebind that accepts a non-generated commit would let make pr push a tree the receipt did not attest. A handoff that drops the SSOT friction ledger would hide consumer-session environment friction from the governance intake.

### Rollback constraints

- Revert the campaign commits on campaign/pec-publish-friction. The heal block returns to commit-then-check-remote with no extend-release. handoff returns to widened candidate_roots. Do not reset main.

### Risks

| risk | mitigation |
|------|------------|
| extend-release rebinds the digest to leftover non-generated dirt and check-remote then allows the push | Call extend-release only when the commit range is generated-prefix-only and the post-heal meaningful dirty set has no non-generated path |
| Confining handoff hides friction a consumer session stored on the SSOT clone | A non-governance workspace still passes that single SSOT path as friction_root and does not scan other clones |

## Out of scope

- Publishing feat/l9-violations or clearing host-denied-gov-publish
- GMP-133 baseline replan and the claude-desktop-bootstrap deferred findings
- Changing tree_digest so generated paths are ignored
- Auto-closing an open friction row when a later receipt matches HEAD
- campaign_publish.py authorize-release order
- The feat/codeql-merge-bind branch and its CodeQL files
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
| source_ref | `plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1` |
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
- **missing_evidence:** E-V1, E-V2, SP-01 (unbound), SP-02 (unbound), SP-03 (unbound), SP-04 (unbound), SP-05 (unbound)

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | The PEC friction text says L4 receipt stale and does not quote the tree-digest sentence versus the v1 HEAD sentence. — Both sentences are produced by check-remote after the heal commit. One extend-release call updates head_sha and tree_digest together. | `accept_bounded` |
| `unknown` | U2 | The two skill-registry paths may have been dirty before make pr, or rewritten by the gate inside make pr. — Both end as a generated-prefix commit after the attested head. The range check covers both. | `accept_bounded` |
| `open_blocker` | SP-01 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-02 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-03 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-04 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-05 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | stop_reason | Plan is validated and admitted. Implementation waits for make campaign. | planning convergence `partial` |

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
  plan_id: "plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1"
  name: "Rebind L4 after generated heal and confine the PEC handoff"
  overview: "A PEC publish runs authorize-release and then the governance SSOT make pr. make pr commits generated-prefix dirt after that receipt is bound, and check-remote then refuses the same round with L4 receipt stale. The PEC close then runs session_debt.py handoff, which unions every governance clone, so the brief for that round also carries another clone's open friction. Fix both inside the publish path and the handoff command. Land the campaign from fetched origin/main on campaign/pec-publish-friction."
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
  commit_sha: "c89c40301b7809ac6cb15dd59b11aac57d0d1e78"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "A PEC publish runs authorize-release and then the governance SSOT make pr. make pr commits generated-prefix dirt after that receipt is bound, and check-remote then refuses the same round with L4 receipt stale. The PEC close then runs session_debt.py handoff, which unions every governance clone, so the brief for that round also carries another clone's open friction. Fix both inside the publish path and the handoff command. Land the campaign from fetched origin/main on campaign/pec-publish-friction."
  success_properties:
    - id: "SP-01"
      property: "After authorize-release, a generated-prefix-only heal commit followed by extend-release leaves l4_local.py check-remote exiting 0 when no non-generated dirt remains."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-02"
      property: "A heal commit that contains a non-generated path does not call extend-release, and check-remote stays failed."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-03"
      property: "Non-generated dirt left after the heal commit does not call extend-release."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-04"
      property: "session_debt.py handoff for one governance workspace omits an open friction id that exists only in a second governance clone, and still emits the named workspace's own open friction."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-05"
      property: "check and status still report a foreign gov-worktree when no root is named."
      evidence_type: "unbound"
      proof: []
      blocking: true
capability_preflight_ref: "preflight.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1"
execution_envelope:
  filesystem:
    write_allow: ["ops/scripts/open_pr_after_gate.sh", "ops/autonomy/l4_local.py", "ops/autonomy/session_debt.py", "tests/ops/scripts/test_open_pr_generated_heal_commit.py", "tests/ops/autonomy/test_session_debt.py", "rules/42-no-abandoned-work.mdc"]
    write_deny: ["ops/autonomy/receipt_binding.py", "environment/program-execution/scripts/campaign_publish.py", "CANONICAL_LAW.md", "AGENTS.md", ".github/codeql/", ".github/workflows/codeql.yml"]
  commands:
    allow: ["bash -n ops/scripts/open_pr_after_gate.sh", ".venv/bin/python -m pytest tests/ops/scripts/test_open_pr_generated_heal_commit.py tests/ops/autonomy/test_session_debt.py --tb=short -q --no-cov", ".pre-commit-config.yaml"]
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
rollback_contract_ref: "rollback.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1"
dependency_topology_ref: "dag.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1"
validation_evidence_refs: ["E-V1", "E-V2"]
stress_and_disconfirm:
  disconfirming_cases: ["If the heal commit writes bytes the gate already rewrote, does check-remote fail on the digest rather than on HEAD? The rebind still has to run, because the receipt digest is the pre-rewrite tree.", "If non-generated dirt remains after the heal, does refusing extend-release leave a publish failed that the operator workaround already clears by a fresh authorize-release?", "If a consumer session recorded friction only on the SSOT ledger, does confining handoff to the consumer workspace drop that friction? The non-governance path must still read that one SSOT ledger.", "If a commit between the attested head and the heal commit is not a generated prefix, does extend-release refuse because the range check fails before the ancestry rebind?"]
  assumption_failure_conditions: ["tree_digest ignores generated paths", "handoff --workspace already skips widened candidate_roots", "PreToolUse accepts authorize-release and make pr as one compound command"]
out_of_scope: ["Publishing feat/l9-violations or clearing host-denied-gov-publish", "GMP-133 baseline replan and the claude-desktop-bootstrap deferred findings", "Changing tree_digest so generated paths are ignored", "Auto-closing an open friction row when a later receipt matches HEAD", "campaign_publish.py authorize-release order", "The feat/codeql-merge-bind branch and its CodeQL files"]
convergence_contract_ref: "conv.plan.pe.rebind_l4_after_generated_heal_and_confine_the_pec_handoff.v1"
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
    content: "After the generated-heal commit, call extend-release when every commit since the attested head is generated-prefix-only and no non-generated dirt remains, then run check-remote. Leave check-remote failed when a non-generated path was committed or remains dirty. Update the extend-release docstring and help so generated-heal is a named caller beside push recovery. Do not change the ancestry check or tree_digest."
    status: "pending"
  - id: "T2"
    content: "Make session_debt.py handoff read only the named workspace, or the current git root when unnamed. Do not call widened candidate_roots from handoff. For a non-governance workspace, keep reading the single governance SSOT friction ledger and no other clone. State that confinement in rules/42-no-abandoned-work.mdc. Leave check and status on the widened discovery."
    status: "pending"
```
