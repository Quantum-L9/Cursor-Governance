---
name: "Meta Injector Wave 1 producer semantic safety"
overview: "Repair the Meta Injector producer half of L9-REPO-TOPOLOGY-RECOVERY-001 Wave 1 on Quantum-L9/l9-meta-injector. Frozen packets at revision 324ca9d59b50f456251e0abada0c9a68eec87a79 already file fixture README claims on artifact subjects under ADR-062, and those claims still use repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. package.json ..."
todos:
  - id: T1
    content: "Accept ADR-096 and implement S01 in the interpreter, not in repositoryStatusExtractor. Classify each source path by the first matching rule: an archive member is classified on the carrier path and the member path; a segment fixtures, fixture, __fixtures__, or examples is fixture; else a segment tests, test, or __tests__ is test; else a repository-root path with no slash and no archive marker is production; else unknown. Keep ADR-062 subject binding. For production, keep predicates repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. For fixture, test, and unknown, rewrite only those four predicates to artifact.declared_status, artifact.declared_replaced_by, artifact.declared_disclaimed_role, and artifact.declared_self_described_role. Keep the object, the evidence span, and the artifact subject. Drop no assertion. Add no assertion field. Move INTERPRETATION_PROFILE_VERSION from 1.5.0 to 1.6.0 and record the rule in the profile comment. Update tests/interpretation.test.ts and tests/repository_fact_scope.test.ts. Regenerate fixtures/repository-model/phase1-semantics/expected-assertions.json, fixtures/repository-model/expected-bundle/packet.json, fixtures/local-source/expected-bundle/packet.json, and scripts/selfpack.baseline.json from the new profile. Rebuild dist with npm run build. Format changed TypeScript with Biome 2.5.8. Add an Unreleased changelog entry. Index ADR-096 from docs/decision_log.md and docs/decisions/README.md. Leave docs/evidence/11-20-26 and the llm files untouched."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Accept ADR-097 and implement S03 in manifest/v1. When a dependency specifier is file:, link:, workspace:, a relative path, or a TOML path source, emit predicate package.local_path whose object is the specifier text unchanged, and do not emit package.dependency for that entry. Cite a source range that covers the distribution name and the specifier when both occur in the file. A requirements line that is already skipped as a path becomes package.local_path instead of only a count diagnostic. Leave URL and VCS requirement lines on the current diagnostic path. Do not create a repository id from a sibling directory, and do not retarget the assertion subject when pathExists is true. Move the manifest extractor from 1.2.0 to 1.3.0 and INTERPRETATION_PROFILE_VERSION from 1.6.0 to 1.7.0. Update tests/manifest_extractor.test.ts and tests/interpretation.test.ts. Regenerate the same goldens and the selfpack baseline. Rebuild dist. Format with Biome 2.5.8. Extend the Unreleased changelog entry. Index ADR-097. Leave docs/evidence/11-20-26 and the llm files untouched."
    status: pending
    phase: execute
    depends_on: [T1]
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/Users/ib-mac/Dropbox/Repo_Dropbox_IB/l9-meta-injector-1/.l9/plans/mi-wave1-semantic-safety/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "caaed8707bdcdfbe12a21d76e43b97cc9bce69433d3dd0531992b1830a5e6a87"
campaign_blueprint: "/Users/ib-mac/Dropbox/Repo_Dropbox_IB/l9-meta-injector-1/.l9/plans/mi-wave1-semantic-safety/blueprint"
kernel_pass:
  bound_path: meta_injector_wave_1_producer_semantic_safety_c17448cc.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: "2026-11-21T23:38:00Z"
    body_sha256: "985559ca641bebb933626b87b0aeda2cf3ec257f75cc9432adef36d8ffab75b5"
    deltas:
      - "S01 stays a predicate rewrite in the interpreter. Frozen packets already use artifact subjects, so no assertion field is added."
      - "T2 stays behind T1. Validation commands are single shell operations and the llm paths stay denied."
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: "2026-11-21T23:39:50Z"
    body_sha256: "985559ca641bebb933626b87b0aeda2cf3ec257f75cc9432adef36d8ffab75b5"
    deltas:
      - "PLAN_DOCUMENT, the projection, and campaign-source.v2 name the same two tasks and the target Quantum-L9/l9-meta-injector."
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: "2026-11-21T23:40:20Z"
    body_sha256: "985559ca641bebb933626b87b0aeda2cf3ec257f75cc9432adef36d8ffab75b5"
    deltas:
      - "validate_plan_document.py PASS. render_campaign_source.py ADMITTED. No product source edited."
---
# PLAN: Meta Injector Wave 1 producer semantic safety

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `meta_injector_wave_1_producer_semantic_safety_c17448cc.plan.md`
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
| plan_id | `plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| name | Meta Injector Wave 1 producer semantic safety |
| overview | Repair the Meta Injector producer half of L9-REPO-TOPOLOGY-RECOVERY-001 Wave 1 on Quantum-L9/l9-meta-injector. Frozen packets at revision 324ca9d59b50f456251e0abada0c9a68eec87a79 already file fixture README claims on artifact subjects under ADR-062, and those claims still use repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. package.json file: specifiers are discarded and emitted as package.dependency of the package name. This campaign rewrites non-production repository lifecycle predicates to artifact.declared_* predicates and emits package.local_path for local specifiers. It adds no assertion field. It does not mutate Constellation Topology. It does not rewrite the frozen evidence packets. Architect mode is ACTIVE against Quantum-L9/.github authority main c5dbecb804eee65e5e6ec756f7b44a333fb97022. Architecture composition sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28, source class architecture_rules. Evidence-provenance composition sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0, contract l9.contract/evidence-and-receipt@1. Contracts-conformance composition sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1. The producer owns assertion evidence; the consumer owns projection. One Program Execution campaign has one repository identity, so S02 and S04 stay outside this target. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2, U3; unprovable success properties: SP-01, SP-02, SP-03, SP-04, SP-05 |
| is_project | `false` |
| owner | program_owner |
| created_at | 2026-11-21T23:39:25+00:00 |
| updated_at | 2026-11-21T23:39:25+00:00 |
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
| captured_at | `2026-11-21T23:39:25+00:00` |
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

Repair the Meta Injector producer half of L9-REPO-TOPOLOGY-RECOVERY-001 Wave 1 on Quantum-L9/l9-meta-injector. Frozen packets at revision 324ca9d59b50f456251e0abada0c9a68eec87a79 already file fixture README claims on artifact subjects under ADR-062, and those claims still use repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. package.json file: specifiers are discarded and emitted as package.dependency of the package name. This campaign rewrites non-production repository lifecycle predicates to artifact.declared_* predicates and emits package.local_path for local specifiers. It adds no assertion field. It does not mutate Constellation Topology. It does not rewrite the frozen evidence packets. Architect mode is ACTIVE against Quantum-L9/.github authority main c5dbecb804eee65e5e6ec756f7b44a333fb97022. Architecture composition sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28, source class architecture_rules. Evidence-provenance composition sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0, contract l9.contract/evidence-and-receipt@1. Contracts-conformance composition sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1. The producer owns assertion evidence; the consumer owns projection. One Program Execution campaign has one repository identity, so S02 and S04 stay outside this target.

### Scope in

- S01 producer predicate scope for repository lifecycle claims
- S03 producer local-path dependency classification
- ADR-096, ADR-097, decision log, decisions index, changelog
- interpretation and manifest tests, touched dist modules, repository-model and local-source goldens, selfpack baseline

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | Interpreter output for fixtures/local-source/sample-source/README.md uses predicate artifact.declared_status, object experimental, and an artifact subject, and no repository.status assertion from that run has a non-production source path. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-02 | A repository-root README status admonition still yields predicate repository.status on the repository subject. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-03 | The dependency "@adv/producer": "file:../adv-producer" yields predicate package.local_path with object file:../adv-producer and yields no package.dependency whose object is @adv/producer. A version-ranged external dependency still yields package.dependency. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-04 | docs/evidence/11-20-26 bytes stay unchanged. npm run lint passes. npm run validate passes. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |
| SP-05 | ADR-096 and ADR-097 are Accepted and indexed. Interpretation profile moves from 1.5.0 to 1.6.0 in the first slice and to 1.7.0 in the second. Manifest extractor moves from 1.2.0 to 1.3.0 in the second slice. | unbound | unbound — no `final_validation` entry names this property; add one before status `executable` | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| source_ref | `plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `git rev-parse HEAD and git merge-base --is-ancestor 324ca9d59b50f456251e0abada0c9a68eec87a79 HEAD` | HEAD is 0baa381fb7ff6b653779d1981aa5afa27d8972e8 on main and the frozen baseline is an ancestor | `true` |
| P1 | pre-validation (status `passed`) | `Read repository.* assertions in the frozen Meta Injector and Topology repository-model packets` | All five fixture lifecycle assertions have artifact subjects. The Meta Injector experimental claim source is fixtures/local-source/sample-source/README.md. The Topology claims source is tests/fixtures/semantic_assertion_repository/README.md. | `true` |
| P2 | pre-validation (status `passed`) | `Read src/extractors/structured.ts dependencyDrafts and packageJsonAssertions` | package.json dependency claims use the key as package.dependency and drop the specifier value | `true` |
| P3 | pre-validation (status `passed`) | `Confirm .pre-commit-config.yaml is absent and AGENTS.md records that absence` | No pre-commit catalog exists. ESLint and npm run validate are the gates. | `true` |
| P4 | pre-validation (status `passed`) | `architect_mode.py on and plan_memory_prefetch.py` | Architect mode ACTIVE. MEMORY_PREFETCH namespace l9-meta-injector snapshot_digest b2b1ae003c26e9a26d4ae28ed7eb1edc33b48c7a73325a62215928e73bd3c6d8 checked_record_count 9 conflicts 0 policy_version memory-phase-lock/v2 | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `docs/decisions/096-interpretation-scope-on-assertions.md`, `docs/decisions/097-local-path-dependency-references.md`, `docs/decisions/README.md`, `docs/decision_log.md`, `CHANGELOG.md`, `src/interpretation.ts`, `src/extractors/structured.ts`, `tests/interpretation.test.ts`, `tests/repository_fact_scope.test.ts`, `tests/manifest_extractor.test.ts`, `fixtures/repository-model/phase1-semantics/expected-assertions.json`, `fixtures/repository-model/expected-bundle/packet.json`, `fixtures/local-source/expected-bundle/packet.json`, `scripts/selfpack.baseline.json`, `dist/interpretation.js`, `dist/interpretation.js.map`, `dist/interpretation.d.ts`, `dist/extractors/structured.js`, `dist/extractors/structured.js.map`, `dist/extractors/structured.d.ts`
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

- ADR-062 repository-root subject binding stays
- l9.repository-model packet version stays 1.1.0
- No new assertion field
- Frozen qualification packet bytes stay
- Publication stays fail-closed
- autonomous_merge stays false

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/decisions/096-interpretation-scope-on-assertions.md docs/decisions/README.md docs/decision_log.md CHANGELOG.md src/interpretation.ts tests/interpretation.test.ts tests/repository_fact_scope.test.ts fixtures/repository-model/phase1-semantics/expected-assertions.json fixtures/repository-model/expected-bundle/packet.json fixtures/local-source/expected-bundle/packet.json scripts/selfpack.baseline.json dist/interpretation.js dist/interpretation.js.map dist/interpretation.d.ts` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/decisions/097-local-path-dependency-references.md docs/decisions/README.md docs/decision_log.md CHANGELOG.md src/extractors/structured.ts src/interpretation.ts tests/manifest_extractor.test.ts tests/interpretation.test.ts fixtures/repository-model/phase1-semantics/expected-assertions.json fixtures/repository-model/expected-bundle/packet.json fixtures/local-source/expected-bundle/packet.json scripts/selfpack.baseline.json dist/extractors/structured.js dist/extractors/structured.js.map dist/extractors/structured.d.ts dist/interpretation.js dist/interpretation.js.map dist/interpretation.d.ts` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `runtime` | `ADR-062 repository-root subject binding stays`, `l9.repository-model packet version stays 1.1.0`, `No new assertion field`, `Frozen qualification packet bytes stay`, `Publication stays fail-closed`, `autonomous_merge stays false` | `docs/evidence/11-20-26`, `src/llm.ts`, `dist/llm.js`, `dist/llm.js.map`, `tests/llm.test.ts`, `docs/package-publication-decision.json`, `tools/consolidation`, `Quantum-L9/l9-constellation-topology` |
| T2 | `repository root` | `runtime` | `ADR-062 repository-root subject binding stays`, `l9.repository-model packet version stays 1.1.0`, `No new assertion field`, `Frozen qualification packet bytes stay`, `Publication stays fail-closed`, `autonomous_merge stays false` | `docs/evidence/11-20-26`, `src/llm.ts`, `dist/llm.js`, `dist/llm.js.map`, `tests/llm.test.ts`, `docs/package-publication-decision.json`, `tools/consolidation`, `Quantum-L9/l9-constellation-topology` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| source_execution_ref | `plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (repository_fact_scope and interpretation tests show artifact.declared_status for the fixture README and repository.status for a root README, and npm run validate passed) → Stop before T2 and revert the T1 commit; C2 fails (manifest tests show package.local_path for file:../adv-producer with no package.dependency for that name, and npm run validate passed) → Revert the T2 commit and keep the accepted T1 profile |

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
| uncertainty | `medium` — 3 unknown(s), 0 blocking |
| blast_radius | `high` — Every repository-model packet semantic hash changes at profile 1.6.0 and again at 1.7.0. A Topology consumer that rejects an unknown predicate fails ingestion. The qualification record shows unsupported predicates are withheld as claims, which is the compatibility path this campaign relies on. Fixture repository.status edges in the current topology packet remain until a Topology campaign reads the new predicates. |
| architectural_boundaries_crossed | `interpretation profile identity`, `repository lifecycle predicate vocabulary`, `manifest dependency predicate vocabulary` |
| external_systems_touched | `registry.npmjs.org` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Accept ADR-096 and implement S01 in the interpreter, not in repositoryStatusExtractor. Classify each source path by the first matching rule: an archive member is classified on the carrier path and the member path; a segment fixtures, fixture, __fixtures__, or examples is fixture; else a segment tests, test, or __tests__ is test; else a repository-root path with no slash and no archive marker is production; else unknown. Keep ADR-062 subject binding. For production, keep predicates repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. For fixture, test, and unknown, rewrite only those four predicates to artifact.declared_status, artifact.declared_replaced_by, artifact.declared_disclaimed_role, and artifact.declared_self_described_role. Keep the object, the evidence span, and the artifact subject. Drop no assertion. Add no assertion field. Move INTERPRETATION_PROFILE_VERSION from 1.5.0 to 1.6.0 and record the rule in the profile comment. Update tests/interpretation.test.ts and tests/repository_fact_scope.test.ts. Regenerate fixtures/repository-model/phase1-semantics/expected-assertions.json, fixtures/repository-model/expected-bundle/packet.json, fixtures/local-source/expected-bundle/packet.json, and scripts/selfpack.baseline.json from the new profile. Rebuild dist with npm run build. Format changed TypeScript with Biome 2.5.8. Add an Unreleased changelog entry. Index ADR-096 from docs/decision_log.md and docs/decisions/README.md. Leave docs/evidence/11-20-26 and the llm files untouched. | program-execution controller | `high` | L | `[]` | `docs/decisions/096-interpretation-scope-on-assertions.md`, `docs/decisions/README.md`, `docs/decision_log.md`, `CHANGELOG.md`, `src/interpretation.ts`, `tests/interpretation.test.ts`, `tests/repository_fact_scope.test.ts`, `fixtures/repository-model/phase1-semantics/expected-assertions.json`, `fixtures/repository-model/expected-bundle/packet.json`, `fixtures/local-source/expected-bundle/packet.json`, `scripts/selfpack.baseline.json`, `dist/interpretation.js`, `dist/interpretation.js.map`, `dist/interpretation.d.ts` |
| T2 | Accept ADR-097 and implement S03 in manifest/v1. When a dependency specifier is file:, link:, workspace:, a relative path, or a TOML path source, emit predicate package.local_path whose object is the specifier text unchanged, and do not emit package.dependency for that entry. Cite a source range that covers the distribution name and the specifier when both occur in the file. A requirements line that is already skipped as a path becomes package.local_path instead of only a count diagnostic. Leave URL and VCS requirement lines on the current diagnostic path. Do not create a repository id from a sibling directory, and do not retarget the assertion subject when pathExists is true. Move the manifest extractor from 1.2.0 to 1.3.0 and INTERPRETATION_PROFILE_VERSION from 1.6.0 to 1.7.0. Update tests/manifest_extractor.test.ts and tests/interpretation.test.ts. Regenerate the same goldens and the selfpack baseline. Rebuild dist. Format with Biome 2.5.8. Extend the Unreleased changelog entry. Index ADR-097. Leave docs/evidence/11-20-26 and the llm files untouched. | program-execution controller | `high` | L | `[T1]` | `docs/decisions/097-local-path-dependency-references.md`, `docs/decisions/README.md`, `docs/decision_log.md`, `CHANGELOG.md`, `src/extractors/structured.ts`, `src/interpretation.ts`, `tests/manifest_extractor.test.ts`, `tests/interpretation.test.ts`, `fixtures/repository-model/phase1-semantics/expected-assertions.json`, `fixtures/repository-model/expected-bundle/packet.json`, `fixtures/local-source/expected-bundle/packet.json`, `scripts/selfpack.baseline.json`, `dist/extractors/structured.js`, `dist/extractors/structured.js.map`, `dist/extractors/structured.d.ts`, `dist/interpretation.js`, `dist/interpretation.js.map`, `dist/interpretation.d.ts` |

**Critical path:** T1 → T2

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | Non-production repository lifecycle predicates are rewritten and profile 1.6.0 is validated | S03 local-path classification on a stable profile |
| M2 | Local specifiers are package.local_path and profile 1.7.0 is validated | A later Topology campaign can consume the producer predicates |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | repository_fact_scope and interpretation tests show artifact.declared_status for the fixture README and repository.status for a root README, and npm run validate passed | Stop before T2 and revert the T1 commit |
| C2 | M2 | manifest tests show package.local_path for file:../adv-producer with no package.dependency for that name, and npm run validate passed | Revert the T2 commit and keep the accepted T1 profile |

### Leverage

- **Ranked todos:** `T1`, `T2`
- **Shared causes:** Lifecycle and dependency assertions use predicates the consumer treats as repository facts and external packages
- **Deletions / consolidations:** Do not add an assertion field while the Topology schema is outside this checkout; Do not delete fixture files and do not remove ADR-062 subject binding

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| docs/decisions/096-interpretation-scope-on-assertions.md | `update` | `T1` | — |
| docs/decisions/097-local-path-dependency-references.md | `update` | `T2` | — |
| docs/decision_log.md | `update` | `T1`, `T2` | — |
| docs/decisions/README.md | `update` | `T1`, `T2` | — |
| CHANGELOG.md | `update` | `T1`, `T2` | — |
| AGENTS.md | `n_a` | — | No export path, engine, or CI topology change |
| docs/public-api-contract.json | `n_a` | — | No public entrypoint or export change. Packet predicate vocabulary is the ADR record. |
| docs/package-contract.json | `n_a` | — | Package files and publication policy stay as they are |
| INVARIANTS.md | `n_a` | — | INVARIANTS.md does not pin repository.status or the interpretation profile version |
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

**Unbound properties (no evidence row):** SP-01, SP-02, SP-03, SP-04, SP-05

## Stress and disconfirm

### Disconfirming cases

- Does a fixture README under fixtures/ still receive a repository subject id after T1?
- Does file:../adv-producer still emit package.dependency after T2?
- Does a repository-root README lose repository.status?
- Do the frozen packets under docs/evidence/11-20-26 change bytes?

### Assumption failure conditions

- ADR-062 subject rebinding is removed
- A sibling path outside the observed root receives a repository id
- The frozen qualification packets are regenerated to hide the baseline

### Blast radius notes

- Every repository-model packet semantic hash changes at profile 1.6.0 and again at 1.7.0. A Topology consumer that rejects an unknown predicate fails ingestion. The qualification record shows unsupported predicates are withheld as claims, which is the compatibility path this campaign relies on. Fixture repository.status edges in the current topology packet remain until a Topology campaign reads the new predicates.

### Rollback constraints

- Revert the campaign branch commits. The frozen packets stay at packet:72cf0e2b7b2352b073043f116f089c26109aa4ca35c77fa9a104725383299721 and packet:3a4ae5b2f3a339bd1c5c4a849438d8558a8f364b6bbec7c06bd06bf0dca926d1. Do not publish.

### Risks

| risk | mitigation |
|------|------------|
| A new predicate is rejected by the Topology packet schema instead of withheld | Add no assertion field. The qualification already withholds unsupported predicates as claims. Stop T2 if a same-repo packet validator rejects package.local_path or artifact.declared_status. |
| Two profile bumps churn every golden twice | T2 depends on T1. Each slice regenerates the named goldens and passes npm run validate before the next slice starts. |
| The planning checkout has unrelated llm edits | Execution source is origin/main. Validation refuses a diff in src/llm.ts, tests/llm.test.ts, dist/llm.js, and dist/llm.js.map. |

## Out of scope

- Constellation Topology slices S02 and S04
- Recovery slices S05 through S20 and a separate S00 campaign ledger
- Replacement-edge direction, pipeline extraction, workflow checkout, and Foundation admission
- Publication, merge, deploy, Graphiti writes, and Neo4j writes
- Unrelated dirty files src/llm.ts, dist/llm.js, dist/llm.js.map, and tests/llm.test.ts
- Rewriting frozen packets under docs/evidence/11-20-26
- Adding a new field on the assertion record
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
| source_ref | `plan.pe.meta_injector_wave_1_producer_semantic_safety.v1` |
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
- **missing_evidence:** E-V1, E-V2, E-V3, SP-01 (unbound), SP-02 (unbound), SP-03 (unbound), SP-04 (unbound), SP-05 (unbound)

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Will the current Topology build withhold artifact.declared_* and package.local_path the way it withholds other unsupported predicates? — A rejection of the packet, rather than a withheld claim, stops the slice. This campaign does not edit Topology. | `accept_bounded` |
| `unknown` | U2 | The planning worktree is dirty in llm files. Does origin/main match HEAD 0baa381fb7ff6b653779d1981aa5afa27d8972e8 aside from those files? — The campaign source of truth is origin/main. Overlap with the llm paths stops the run. | `accept_bounded` |
| `unknown` | U3 | No S00 ledger file is present in this repository. — The frozen packets and the qualification register are the baseline. This campaign does not write a second ledger and does not rewrite those packets. | `accept_bounded` |
| `open_blocker` | SP-01 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-02 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-03 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-04 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | SP-05 | success property has no runnable proving validation | name a `final_validation` entry that can run |
| `open_blocker` | stop_reason | The producer half of Wave 1 is specified for make campaign. Implementation has not run. The Wave 1 graph gate stays open until Topology consumes the new predicates. | planning convergence `partial` |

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
  plan_id: "plan.pe.meta_injector_wave_1_producer_semantic_safety.v1"
  name: "Meta Injector Wave 1 producer semantic safety"
  overview: "Repair the Meta Injector producer half of L9-REPO-TOPOLOGY-RECOVERY-001 Wave 1 on Quantum-L9/l9-meta-injector. Frozen packets at revision 324ca9d59b50f456251e0abada0c9a68eec87a79 already file fixture README claims on artifact subjects under ADR-062, and those claims still use repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. package.json file: specifiers are discarded and emitted as package.dependency of the package name. This campaign rewrites non-production repository lifecycle predicates to artifact.declared_* predicates and emits package.local_path for local specifiers. It adds no assertion field. It does not mutate Constellation Topology. It does not rewrite the frozen evidence packets. Architect mode is ACTIVE against Quantum-L9/.github authority main c5dbecb804eee65e5e6ec756f7b44a333fb97022. Architecture composition sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28, source class architecture_rules. Evidence-provenance composition sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0, contract l9.contract/evidence-and-receipt@1. Contracts-conformance composition sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1. The producer owns assertion evidence; the consumer owns projection. One Program Execution campaign has one repository identity, so S02 and S04 stay outside this target."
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
  mission: "Repair the Meta Injector producer half of L9-REPO-TOPOLOGY-RECOVERY-001 Wave 1 on Quantum-L9/l9-meta-injector. Frozen packets at revision 324ca9d59b50f456251e0abada0c9a68eec87a79 already file fixture README claims on artifact subjects under ADR-062, and those claims still use repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. package.json file: specifiers are discarded and emitted as package.dependency of the package name. This campaign rewrites non-production repository lifecycle predicates to artifact.declared_* predicates and emits package.local_path for local specifiers. It adds no assertion field. It does not mutate Constellation Topology. It does not rewrite the frozen evidence packets. Architect mode is ACTIVE against Quantum-L9/.github authority main c5dbecb804eee65e5e6ec756f7b44a333fb97022. Architecture composition sha256:ac3b440f654543fc8c3d547b1910041835e86277da636ac9b0d8d36739d4df28, source class architecture_rules. Evidence-provenance composition sha256:3eec77f93453af484e53504a7119938aa34d854f61822e77ed6f09730c2ca1d0, contract l9.contract/evidence-and-receipt@1. Contracts-conformance composition sha256:e499a076e3f406506a6bbe38208805aa9fea9f92dc22995331f34cc0a49a9ab1. The producer owns assertion evidence; the consumer owns projection. One Program Execution campaign has one repository identity, so S02 and S04 stay outside this target."
  success_properties:
    - id: "SP-01"
      property: "Interpreter output for fixtures/local-source/sample-source/README.md uses predicate artifact.declared_status, object experimental, and an artifact subject, and no repository.status assertion from that run has a non-production source path."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-02"
      property: "A repository-root README status admonition still yields predicate repository.status on the repository subject."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-03"
      property: "The dependency \"@adv/producer\": \"file:../adv-producer\" yields predicate package.local_path with object file:../adv-producer and yields no package.dependency whose object is @adv/producer. A version-ranged external dependency still yields package.dependency."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-04"
      property: "docs/evidence/11-20-26 bytes stay unchanged. npm run lint passes. npm run validate passes."
      evidence_type: "unbound"
      proof: []
      blocking: true
    - id: "SP-05"
      property: "ADR-096 and ADR-097 are Accepted and indexed. Interpretation profile moves from 1.5.0 to 1.6.0 in the first slice and to 1.7.0 in the second. Manifest extractor moves from 1.2.0 to 1.3.0 in the second slice."
      evidence_type: "unbound"
      proof: []
      blocking: true
capability_preflight_ref: "preflight.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1"
execution_envelope:
  filesystem:
    write_allow: ["docs/decisions/096-interpretation-scope-on-assertions.md", "docs/decisions/097-local-path-dependency-references.md", "docs/decisions/README.md", "docs/decision_log.md", "CHANGELOG.md", "src/interpretation.ts", "src/extractors/structured.ts", "tests/interpretation.test.ts", "tests/repository_fact_scope.test.ts", "tests/manifest_extractor.test.ts", "fixtures/repository-model/phase1-semantics/expected-assertions.json", "fixtures/repository-model/expected-bundle/packet.json", "fixtures/local-source/expected-bundle/packet.json", "scripts/selfpack.baseline.json", "dist/interpretation.js", "dist/interpretation.js.map", "dist/interpretation.d.ts", "dist/extractors/structured.js", "dist/extractors/structured.js.map", "dist/extractors/structured.d.ts"]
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
rollback_contract_ref: "rollback.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1"
dependency_topology_ref: "dag.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3"]
stress_and_disconfirm:
  disconfirming_cases: ["Does a fixture README under fixtures/ still receive a repository subject id after T1?", "Does file:../adv-producer still emit package.dependency after T2?", "Does a repository-root README lose repository.status?", "Do the frozen packets under docs/evidence/11-20-26 change bytes?"]
  assumption_failure_conditions: ["ADR-062 subject rebinding is removed", "A sibling path outside the observed root receives a repository id", "The frozen qualification packets are regenerated to hide the baseline"]
out_of_scope: ["Constellation Topology slices S02 and S04", "Recovery slices S05 through S20 and a separate S00 campaign ledger", "Replacement-edge direction, pipeline extraction, workflow checkout, and Foundation admission", "Publication, merge, deploy, Graphiti writes, and Neo4j writes", "Unrelated dirty files src/llm.ts, dist/llm.js, dist/llm.js.map, and tests/llm.test.ts", "Rewriting frozen packets under docs/evidence/11-20-26", "Adding a new field on the assertion record"]
convergence_contract_ref: "conv.plan.pe.meta_injector_wave_1_producer_semantic_safety.v1"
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
    content: "Accept ADR-096 and implement S01 in the interpreter, not in repositoryStatusExtractor. Classify each source path by the first matching rule: an archive member is classified on the carrier path and the member path; a segment fixtures, fixture, __fixtures__, or examples is fixture; else a segment tests, test, or __tests__ is test; else a repository-root path with no slash and no archive marker is production; else unknown. Keep ADR-062 subject binding. For production, keep predicates repository.status, repository.replaced_by, repository.disclaimed_role, and repository.self_described_role. For fixture, test, and unknown, rewrite only those four predicates to artifact.declared_status, artifact.declared_replaced_by, artifact.declared_disclaimed_role, and artifact.declared_self_described_role. Keep the object, the evidence span, and the artifact subject. Drop no assertion. Add no assertion field. Move INTERPRETATION_PROFILE_VERSION from 1.5.0 to 1.6.0 and record the rule in the profile comment. Update tests/interpretation.test.ts and tests/repository_fact_scope.test.ts. Regenerate fixtures/repository-model/phase1-semantics/expected-assertions.json, fixtures/repository-model/expected-bundle/packet.json, fixtures/local-source/expected-bundle/packet.json, and scripts/selfpack.baseline.json from the new profile. Rebuild dist with npm run build. Format changed TypeScript with Biome 2.5.8. Add an Unreleased changelog entry. Index ADR-096 from docs/decision_log.md and docs/decisions/README.md. Leave docs/evidence/11-20-26 and the llm files untouched."
    status: "pending"
  - id: "T2"
    content: "Accept ADR-097 and implement S03 in manifest/v1. When a dependency specifier is file:, link:, workspace:, a relative path, or a TOML path source, emit predicate package.local_path whose object is the specifier text unchanged, and do not emit package.dependency for that entry. Cite a source range that covers the distribution name and the specifier when both occur in the file. A requirements line that is already skipped as a path becomes package.local_path instead of only a count diagnostic. Leave URL and VCS requirement lines on the current diagnostic path. Do not create a repository id from a sibling directory, and do not retarget the assertion subject when pathExists is true. Move the manifest extractor from 1.2.0 to 1.3.0 and INTERPRETATION_PROFILE_VERSION from 1.6.0 to 1.7.0. Update tests/manifest_extractor.test.ts and tests/interpretation.test.ts. Regenerate the same goldens and the selfpack baseline. Rebuild dist. Format with Biome 2.5.8. Extend the Unreleased changelog entry. Index ADR-097. Leave docs/evidence/11-20-26 and the llm files untouched."
    status: "pending"
```
