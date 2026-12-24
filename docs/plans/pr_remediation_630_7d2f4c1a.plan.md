---
name: "l9-pr-remediation 6.3.0: CI once, audit state from the pull request, batch merges"
overview: "Every open pull request merged correctly with the least CI and operator time: no CI run is duplicated, a merge is held only by a real audit finding, and a base without a merge queue has one merge command."
todos:
  - id: T1
    content: "One up-to-date rule for every reader, a read-only CI receipt reader, catch-up only where GitHub needs it, no local suites"
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Audit state per pull request from its comments first and a file second"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "stack_safe_merge.py --batch for bases without a merge queue; UNSTABLE with no check listed waits"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T4
    content: "Skill text, manifest and changelog for 6.3.0"
    status: pending
    phase: execute
    depends_on: [T1, T2, T3]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: l9-pr-remediation 6.3.0: CI once, audit state from the pull request, batch merges

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges_a5232a9f.plan.md`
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
| plan_id | `plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| name | l9-pr-remediation 6.3.0: CI once, audit state from the pull request, batch merges |
| overview | Every open pull request merged correctly with the least CI and operator time: no CI run is duplicated, a merge is held only by a real audit finding, and a base without a merge queue has one merge command. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial` |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-24T20:57:51+00:00 |
| updated_at | 2026-12-24T20:57:51+00:00 |
| depth | `deep` |
| estimate | 1 pull request, 3 code commits |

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
| captured_at | `2026-12-24T20:57:51+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/root/.l9/gov-worktrees/claude-code__pr-remediation-630` |
| branch | `agent/claude-code/pr-remediation-630` |
| commit_sha | `6b5d8601dc7c04fd2770da3a6e08050d569e79ef` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Every open pull request merged correctly with the least CI and operator time: no CI run is duplicated, a merge is held only by a real audit finding, and a base without a merge queue has one merge command.

### Scope in

- ops/autonomy merge, board, fleet and receipt tools
- skills/l9-pr-remediation
- their tests

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1: test_up_to_date_rule.py and test_catch_up.py show that a pull request that is only behind keeps its head and its CI result | `quality_gate` | V1: `python -m pytest -q tests/ops/autonomy/test_up_to_date_rule.py tests/skills/l9_pr_remediation/test_catch_up.py` → PASS | `true` |
| SP-02 | V2: test_require_audit.py proves every audit state, unaudited does not hold and unread comments do | `quality_gate` | V2: `python -m pytest -q tests/ops/autonomy/test_require_audit.py` → PASS | `true` |
| SP-03 | V3: test_queue_train.py merges a stack in order with no branch update, test run or CI request, and leaves out what cannot merge | `quality_gate` | V3: `python -m pytest -q tests/ops/autonomy/test_queue_train.py` → PASS | `true` |
| SP-04 | V4: self_test.py passes on the 6.3.0 pack | `quality_gate` | V4: `python skills/l9-pr-remediation/scripts/self_test.py` → PASS | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| source_ref | `plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `ops/scripts/agent_worktree_start.sh --agent-id claude-code --task-id pr-remediation-630` | worktree on fetched origin/main | `true` |
| P1 | pre-validation (status `passed`) | `offline reproduction of the three defects against origin/main` | false red, stale-head hold and forced catch-up observed | `true` |
| P2 | pre-validation (status `pending`) | `.pre-commit-config.yaml hook catalog, run by the make pr gate` | PASS at publish | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `ops/autonomy/`, `skills/l9-pr-remediation/`, `tests/ops/autonomy/`, `tests/skills/l9_pr_remediation/`, `CHANGELOG.md`, `docs/plans/`
- **write_deny:** `CANONICAL_LAW.md`, `AGENTS.md`, `.github/`, `ops/config/merge-authority.json`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python skills/l9-pr-remediation/scripts/self_test.py`, `.pre-commit-config.yaml`, `python -m pytest -q tests/ops/autonomy/test_up_to_date_rule.py tests/skills/l9_pr_remediation/test_catch_up.py`, `python -m pytest -q tests/ops/autonomy/test_require_audit.py`, `python -m pytest -q tests/ops/autonomy/test_queue_train.py`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `api.github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- stack_safe_merge.py is the only merge route
- unknown never becomes a pass
- a grant per exact head in strict mode

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/up_to_date_rule.py ops/autonomy/ci_receipts.py ops/autonomy/stack_safe_merge.py ops/autonomy/pr_board.py skills/l9-pr-remediation/scripts/catch_up.py skills/l9-pr-remediation/scripts/stack_propagate.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/scripts/require_audit.py ops/autonomy/pr_fleet.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/queue_train.py ops/autonomy/stack_safe_merge.py ops/autonomy/merge_gate.py ops/autonomy/merge_release_dispatch.py ops/autonomy/pr_board.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/SKILL.md skills/l9-pr-remediation/runtime/MANIFEST.yaml skills/l9-pr-remediation/references/ CHANGELOG.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `assurance` | `stack_safe_merge.py is the only merge route`, `unknown never becomes a pass`, `a grant per exact head in strict mode` | `CANONICAL_LAW.md`, `AGENTS.md`, `.github/`, `ops/config/merge-authority.json` |
| T2 | `repository root` | `assurance` | `stack_safe_merge.py is the only merge route`, `unknown never becomes a pass`, `a grant per exact head in strict mode` | `CANONICAL_LAW.md`, `AGENTS.md`, `.github/`, `ops/config/merge-authority.json` |
| T3 | `ops/autonomy` | `assurance` | `stack_safe_merge.py is the only merge route`, `unknown never becomes a pass`, `a grant per exact head in strict mode` | `CANONICAL_LAW.md`, `AGENTS.md`, `.github/`, `ops/config/merge-authority.json` |
| T4 | `repository root` | `assurance` | `stack_safe_merge.py is the only merge route`, `unknown never becomes a pass`, `a grant per exact head in strict mode` | `CANONICAL_LAW.md`, `AGENTS.md`, `.github/`, `ops/config/merge-authority.json` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| source_execution_ref | `plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (test_up_to_date_rule.py PASS) → stop; the merge gate rule is wrong; C2 fails (test_queue_train.py PASS and a live dry run with the merge step replaced) → do not document --batch |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the pull request; no data, ruleset or setting changes |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python skills/l9-pr-remediation/scripts/self_test.py`
- re-run `.pre-commit-config.yaml`
- re-run `python -m pytest -q tests/ops/autonomy/test_up_to_date_rule.py tests/skills/l9_pr_remediation/test_catch_up.py`
- re-run `python -m pytest -q tests/ops/autonomy/test_require_audit.py`
- re-run `python -m pytest -q tests/ops/autonomy/test_queue_train.py`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 4 todo(s) |
| uncertainty | `low` — 0 unknown(s), 0 blocking |
| blast_radius | `high` — every merge and hold decision made by agents in this organization |
| architectural_boundaries_crossed | none |
| external_systems_touched | `GitHub REST` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | One up-to-date rule for every reader, a read-only CI receipt reader, catch-up only where GitHub needs it, no local suites | Cursor Build agent | `high` | M | `[]` | `ops/autonomy/up_to_date_rule.py`, `ops/autonomy/ci_receipts.py`, `ops/autonomy/stack_safe_merge.py`, `ops/autonomy/pr_board.py`, `skills/l9-pr-remediation/scripts/catch_up.py`, `skills/l9-pr-remediation/scripts/stack_propagate.py` |
| T2 | Audit state per pull request from its comments first and a file second | Cursor Build agent | `high` | M | `[T1]` | `skills/l9-pr-remediation/scripts/require_audit.py`, `ops/autonomy/pr_fleet.py` |
| T3 | stack_safe_merge.py --batch for bases without a merge queue; UNSTABLE with no check listed waits | Cursor Build agent | `high` | M | `[T1]` | `ops/autonomy/queue_train.py`, `ops/autonomy/stack_safe_merge.py`, `ops/autonomy/merge_gate.py`, `ops/autonomy/merge_release_dispatch.py`, `ops/autonomy/pr_board.py` |
| T4 | Skill text, manifest and changelog for 6.3.0 | Cursor Build agent | `low` | M | `[T1, T2, T3]` | `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/runtime/MANIFEST.yaml`, `skills/l9-pr-remediation/references/`, `CHANGELOG.md` |

**Critical path:** T1 → T3 → T4

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | no reader forces an update GitHub does not require | batch mode with exact heads |
| M2 | batch mode merges a stack in tests | skill text 6.3.0 |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | test_up_to_date_rule.py PASS | stop; the merge gate rule is wrong |
| C2 | M2 | test_queue_train.py PASS and a live dry run with the merge step replaced | do not document --batch |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`, `T4`
- **Shared causes:** absence or an unread answer treated as a verdict
- **Deletions / consolidations:** scoped local suite in stack_propagate.py and the fix engine; three readings of the strict flag become one

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `n_a` | — | no operating instruction changes; the skill owns the text |
| CHANGELOG.md | `update` | `T4` | — |
| skills/l9-pr-remediation/SKILL.md | `update` | `T4` | — |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python -m pytest -q tests/ops/autonomy/test_up_to_date_rule.py tests/skills/l9_pr_remediation/test_catch_up.py` | PASS | `passed` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python -m pytest -q tests/ops/autonomy/test_require_audit.py` | PASS | `passed` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python -m pytest -q tests/ops/autonomy/test_queue_train.py` | PASS | `passed` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `python skills/l9-pr-remediation/scripts/self_test.py` | PASS | `passed` |
| E-V5 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | PASS in the make pr gate | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Does GitHub really merge a behind pull request under a strict ruleset that names no check?
- Can an unread comment list look like a pull request without findings?
- Can a batch land a pull request it left out through a child that contains it?

### Assumption failure conditions

- GitHub enforces strict without a required check
- a pull request is audited without leaving a comment or a file

### Blast radius notes

- every merge and hold decision made by agents in this organization

### Rollback constraints

- revert the pull request; no data, ruleset or setting changes

### Risks

| risk | mitigation |
|------|------------|
| Combined code is first checked after the merge when the base has moved | text conflicts are probed before merging; post-merge checks and the nightly full suite cover the rest; the operator accepted this trade |
| An unaudited pull request merges | founder rule 2026-12-24; it is reported as unaudited |
| Batch mode is unproven on a live merge | live dry run with the merge step replaced; every merge still passes --run |

## Out of scope

- Quantum-L9/.github and l9-ci-core
- rulesets and repository settings
- starting a nightly run or a release
- a live batch merge
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
| source_ref | `plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1` |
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
| `open_blocker` | stop_reason | implemented and tested; publication and CI pending | planning convergence `partial` |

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
  plan_id: "plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1"
  name: "l9-pr-remediation 6.3.0: CI once, audit state from the pull request, batch merges"
  overview: "Every open pull request merged correctly with the least CI and operator time: no CI run is duplicated, a merge is held only by a real audit finding, and a base without a merge queue has one merge command."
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
  commit_sha: "6b5d8601dc7c04fd2770da3a6e08050d569e79ef"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Every open pull request merged correctly with the least CI and operator time: no CI run is duplicated, a merge is held only by a real audit finding, and a base without a merge queue has one merge command."
  success_properties:
    - id: "SP-01"
      property: "V1: test_up_to_date_rule.py and test_catch_up.py show that a pull request that is only behind keeps its head and its CI result"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2: test_require_audit.py proves every audit state, unaudited does not hold and unread comments do"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3: test_queue_train.py merges a stack in order with no branch update, test run or CI request, and leaves out what cannot merge"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4: self_test.py passes on the 6.3.0 pack"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1"
execution_envelope:
  filesystem:
    write_allow: ["ops/autonomy/", "skills/l9-pr-remediation/", "tests/ops/autonomy/", "tests/skills/l9_pr_remediation/", "CHANGELOG.md", "docs/plans/"]
    write_deny: ["CANONICAL_LAW.md", "AGENTS.md", ".github/", "ops/config/merge-authority.json"]
  commands:
    allow: ["python skills/l9-pr-remediation/scripts/self_test.py", ".pre-commit-config.yaml", "python -m pytest -q tests/ops/autonomy/test_up_to_date_rule.py tests/skills/l9_pr_remediation/test_catch_up.py", "python -m pytest -q tests/ops/autonomy/test_require_audit.py", "python -m pytest -q tests/ops/autonomy/test_queue_train.py"]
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
  - todo_id: "T4"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1"
dependency_topology_ref: "dag.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5"]
stress_and_disconfirm:
  disconfirming_cases: ["Does GitHub really merge a behind pull request under a strict ruleset that names no check?", "Can an unread comment list look like a pull request without findings?", "Can a batch land a pull request it left out through a child that contains it?"]
  assumption_failure_conditions: ["GitHub enforces strict without a required check", "a pull request is audited without leaving a comment or a file"]
out_of_scope: ["Quantum-L9/.github and l9-ci-core", "rulesets and repository settings", "starting a nightly run or a release", "a live batch merge"]
convergence_contract_ref: "conv.plan.simple.l9_pr_remediation_6_3_0_ci_once_audit_state_from_the_pull_request_batch_merges.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "One up-to-date rule for every reader, a read-only CI receipt reader, catch-up only where GitHub needs it, no local suites"
    status: "pending"
  - id: "T2"
    content: "Audit state per pull request from its comments first and a file second"
    status: "pending"
  - id: "T3"
    content: "stack_safe_merge.py --batch for bases without a merge queue; UNSTABLE with no check listed waits"
    status: "pending"
  - id: "T4"
    content: "Skill text, manifest and changelog for 6.3.0"
    status: "pending"
```
