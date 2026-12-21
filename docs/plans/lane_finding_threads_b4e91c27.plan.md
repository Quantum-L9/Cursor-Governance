---
name: "Post l9-pr-audit finding threads when each lane finishes"
overview: "Make each l9-pr-audit semantic lane post its P-rated finding threads after that lane's file passes finalize --check --lane, instead of waiting until every lane, judgment.json, and close."
todos:
  - id: T0
    content: "Create an isolated worktree from origin/main. Leave the dirty primary checkout and its unrelated files untouched. Carry the plan artifacts onto the worktree branch. Open PRs 2214, 2245, 2246, and 2248 are unrelated chains, so this independent skill change starts from origin/main."
    status: pending
    phase: execute
    depends_on: []
  - id: T1
    content: "Add finding_threads.plan_lane that maps one lane-findings document plus frozen snapshots into the existing thread plan shape. Reuse p_rating, render, anchor_for, and post. Do not require audit.json or judgment.json."
    status: pending
    phase: execute
    depends_on: [T0]
  - id: T2
    content: "Add run_audit.py post-lane. Require lanes/<LANE>.json, run the existing lane check and blocker reproduction, then plan and post that lane's threads. Honor --no-post and L9_PR_AUDIT_NO_POST. Write runs/threads/<lane>.plan.json and <lane>.posted.json. Keep close/finalize posting idempotent through ALREADY_OPEN."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Update the skill contract: SKILL.md, finding-threads.md, semantic-lane.md, and finding-threads.schema.json. A lane remains otherwise read-only. After CHECK PASS it posts through post-lane before finishing. P0 at lane time means merge-blocking after script reproduction. Close still assembles the audit ZIP."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T4
    content: "Extend test_finding_threads.py for lane-document planning, P ratings from lane merge_blocking and severity, --no-post, and close-time ALREADY_OPEN. Keep existing audit.json plan tests. Keep test_audit_pipeline.py fixture runs on L9_PR_AUDIT_NO_POST."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T5
    content: "Run the named pytest file, skill self_test.py, and the governed pre-commit catalog on the worktree. Record pass or fail. Do not post to live audited PRs from this change."
    status: pending
    phase: execute
    depends_on: [T3, T4]
isProject: false
kind: simple
execute_via: cursor-build
kernel_pass:
  bound_path: lane_finding_threads_b4e91c27.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: 2026-12-20T22:48:00Z
    body_sha256: "97b323d2d274c9c4292593efa056cac7b3e1a7730f04462f819778ce1fd89590"
    deltas:
      - "T0 now records that open PRs 2214, 2245, 2246, and 2248 are unrelated chains, so this independent skill change starts from origin/main."
      - "T3 now names finding-threads.schema.json with the skill contract files."
      - "T4 now names test_audit_pipeline.py so fixture runs stay on L9_PR_AUDIT_NO_POST."
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: 2026-12-20T22:48:20Z
    body_sha256: "97b323d2d274c9c4292593efa056cac7b3e1a7730f04462f819778ce1fd89590"
    deltas:
      - "finding_threads.py remains the only GitHub writer; plan_lane reuses p_rating, render, and post."
      - "Lane-time posting happens only after finalize --check --lane PASS and blocker reproduction."
      - "Close stays idempotent through ALREADY_OPEN and still assembles the audit ZIP."
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: 2026-12-20T22:48:40Z
    body_sha256: "97b323d2d274c9c4292593efa056cac7b3e1a7730f04462f819778ce1fd89590"
    deltas:
      - "V1 now runs both test_finding_threads.py and test_audit_pipeline.py."
      - "Section receipt and PLAN_DOCUMENT validator both PASS after the Improve lock expansion."
      - "U1 remains accept_bounded: close posts any finding that still lacks an open thread."
status: current
---

# PLAN: Post l9-pr-audit finding threads when each lane finishes

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `post_l9_pr_audit_finding_threads_when_each_lane_finishes_b1536651.plan.md`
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
| plan_id | `plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| name | Post l9-pr-audit finding threads when each lane finishes |
| overview | Make each l9-pr-audit semantic lane post its P-rated finding threads after that lane's file passes finalize --check --lane, instead of waiting until every lane, judgment.json, and close. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-20T22:47:08+00:00 |
| updated_at | 2026-12-20T22:47:08+00:00 |
| depth | `deep` |
| estimate | 1 GMP |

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
| captured_at | `2026-12-20T22:47:08+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.cursor-governance` |
| branch | `main` |
| commit_sha | `5b238ad1dc8cc66d34c017cdb094af04d11f08d5` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Make each l9-pr-audit semantic lane post its P-rated finding threads after that lane's file passes finalize --check --lane, instead of waiting until every lane, judgment.json, and close.

### Scope in

- skills/l9-pr-audit finding-thread posting, lane brief, and run_audit.py post-lane
- tests/skills/l9_pr_audit/test_finding_threads.py
- docs/plans/lane_finding_threads_b4e91c27 plan artifacts

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1: tests/skills/l9_pr_audit/test_finding_threads.py and test_audit_pipeline.py prove a checked lane document plans and posts one P-rated thread per finding without audit.json | `quality_gate` | V1: `python3 -m pytest tests/skills/l9_pr_audit/test_finding_threads.py tests/skills/l9_pr_audit/test_audit_pipeline.py -q` → PASS | `true` |
| SP-02 | V2: skills/l9-pr-audit/scripts/self_test.py PASS after the lane-time post path is wired | `quality_gate` | V2: `PYTHONDONTWRITEBYTECODE=1 python3 skills/l9-pr-audit/scripts/self_test.py` → PASS | `true` |
| SP-03 | V3: .pre-commit-config.yaml hooks PASS on the changed Cursor-Governance files | `quality_gate` | V3: `.pre-commit-config.yaml` → PASS | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| source_ref | `plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind Quantum-L9/Cursor-Governance at origin/main 5b238ad1dc8cc66d34c017cdb094af04d11f08d5` | target skill pack is skills/l9-pr-audit | `true` |
| P1 | pre-validation (status `passed`) | `read finding_threads.py plan() and run_audit.py publish_findings()` | posting currently requires assembled audit.json and judgment.json merge_order | `true` |
| P2 | pre-validation (status `passed`) | `python3 ops/hooks/plan_memory_prefetch.py --workspace . --task lane finding threads` | MEMORY_PREFETCH namespace=quantum-l9 conflicts=0 | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-pr-audit/scripts/finding_threads.py`, `skills/l9-pr-audit/scripts/run_audit.py`, `skills/l9-pr-audit/SKILL.md`, `skills/l9-pr-audit/references/finding-threads.md`, `skills/l9-pr-audit/references/semantic-lane.md`, `skills/l9-pr-audit/schemas/finding-threads.schema.json`, `tests/skills/l9_pr_audit/test_finding_threads.py`, `tests/skills/l9_pr_audit/test_audit_pipeline.py`, `docs/plans/lane_finding_threads_b4e91c27.plan.md`, `docs/plans/lane_finding_threads_b4e91c27.plan.json`, `docs/plans/lane_finding_threads_b4e91c27.gar-decision.json`, `docs/plans/lane_finding_threads_b4e91c27.gar-run.json`, `docs/plans/lane_finding_threads_b4e91c27.section-receipt.json`
- **write_deny:** `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 -m pytest tests/skills/l9_pr_audit/test_finding_threads.py tests/skills/l9_pr_audit/test_audit_pipeline.py -q`, `PYTHONDONTWRITEBYTECODE=1 python3 skills/l9-pr-audit/scripts/self_test.py`, `.pre-commit-config.yaml`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `bounded_external_write` |
| allowed_services | `api.github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- finding_threads.py remains the only GitHub writer
- P-rating table stays in p_rating
- REST-only posting and head-moved refusal stay
- autoremediate=0; no remediation invocation

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T0 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/plans/lane_finding_threads_b4e91c27.plan.md docs/plans/lane_finding_threads_b4e91c27.plan.json docs/plans/lane_finding_threads_b4e91c27.gar-decision.json docs/plans/lane_finding_threads_b4e91c27.gar-run.json docs/plans/lane_finding_threads_b4e91c27.section-receipt.json` | `false` |
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-audit/scripts/finding_threads.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-audit/scripts/run_audit.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-audit/SKILL.md skills/l9-pr-audit/references/finding-threads.md skills/l9-pr-audit/references/semantic-lane.md skills/l9-pr-audit/schemas/finding-threads.schema.json` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- tests/skills/l9_pr_audit/test_finding_threads.py tests/skills/l9_pr_audit/test_audit_pipeline.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-audit/scripts/self_test.py tests/skills/l9_pr_audit/test_finding_threads.py .pre-commit-config.yaml` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T0 | `docs/plans` | `control_plane` | `finding_threads.py remains the only GitHub writer`, `P-rating table stays in p_rating`, `REST-only posting and head-moved refusal stay`, `autoremediate=0; no remediation invocation` | `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/` |
| T1 | `skills/l9-pr-audit/scripts` | `assurance` | `finding_threads.py remains the only GitHub writer`, `P-rating table stays in p_rating`, `REST-only posting and head-moved refusal stay`, `autoremediate=0; no remediation invocation` | `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/` |
| T2 | `skills/l9-pr-audit/scripts` | `assurance` | `finding_threads.py remains the only GitHub writer`, `P-rating table stays in p_rating`, `REST-only posting and head-moved refusal stay`, `autoremediate=0; no remediation invocation` | `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/` |
| T3 | `skills/l9-pr-audit` | `control_plane` | `finding_threads.py remains the only GitHub writer`, `P-rating table stays in p_rating`, `REST-only posting and head-moved refusal stay`, `autoremediate=0; no remediation invocation` | `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/` |
| T4 | `tests/skills/l9_pr_audit` | `assurance` | `finding_threads.py remains the only GitHub writer`, `P-rating table stays in p_rating`, `REST-only posting and head-moved refusal stay`, `autoremediate=0; no remediation invocation` | `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/` |
| T5 | `repository root` | `assurance` | `finding_threads.py remains the only GitHub writer`, `P-rating table stays in p_rating`, `REST-only posting and head-moved refusal stay`, `autoremediate=0; no remediation invocation` | `skills/l9-pr-remediation/`, `ops/autonomy/pr_board.py`, `environment/program-execution/` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| source_execution_ref | `plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (worktree is clean origin/main plus plan artifacts) → stop; do not edit the dirty primary checkout; C2 fails (plan_lane emits the same body marker and P table as plan()) → stop and repair the adapter; C3 fails (V1 V2 V3 pass) → block publication |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the skill pack commit; already posted threads stay until remediation resolves them |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 -m pytest tests/skills/l9_pr_audit/test_finding_threads.py tests/skills/l9_pr_audit/test_audit_pipeline.py -q`
- re-run `PYTHONDONTWRITEBYTECODE=1 python3 skills/l9-pr-audit/scripts/self_test.py`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 6 todo(s) |
| uncertainty | `medium` — 1 unknown(s), 0 blocking |
| blast_radius | `high` — duplicate or premature GitHub review threads on every audited PR, and a broken remediation ingest if the body marker changes |
| architectural_boundaries_crossed | `l9-pr-audit lane contract`, `GitHub review threads` |
| external_systems_touched | `GitHub REST pulls comments` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T0 | Create an isolated worktree from origin/main. Leave the dirty primary checkout and its unrelated files untouched. Carry the plan artifacts onto the worktree branch. Open PRs 2214, 2245, 2246, and 2248 are unrelated chains, so this independent skill change starts from origin/main. | Cursor Build agent | `medium` | S | `[]` | `docs/plans/lane_finding_threads_b4e91c27.plan.md`, `docs/plans/lane_finding_threads_b4e91c27.plan.json`, `docs/plans/lane_finding_threads_b4e91c27.gar-decision.json`, `docs/plans/lane_finding_threads_b4e91c27.gar-run.json`, `docs/plans/lane_finding_threads_b4e91c27.section-receipt.json` |
| T1 | Add finding_threads.plan_lane that maps one lane-findings document plus frozen snapshots into the existing thread plan shape. Reuse p_rating, render, anchor_for, and post. Do not require audit.json or judgment.json. | Cursor Build agent | `high` | M | `[T0]` | `skills/l9-pr-audit/scripts/finding_threads.py` |
| T2 | Add run_audit.py post-lane. Require lanes/<LANE>.json, run the existing lane check and blocker reproduction, then plan and post that lane's threads. Honor --no-post and L9_PR_AUDIT_NO_POST. Write runs/threads/<lane>.plan.json and <lane>.posted.json. Keep close/finalize posting idempotent through ALREADY_OPEN. | Cursor Build agent | `high` | M | `[T1]` | `skills/l9-pr-audit/scripts/run_audit.py` |
| T3 | Update the skill contract: SKILL.md, finding-threads.md, semantic-lane.md, and finding-threads.schema.json. A lane remains otherwise read-only. After CHECK PASS it posts through post-lane before finishing. P0 at lane time means merge-blocking after script reproduction. Close still assembles the audit ZIP. | Cursor Build agent | `medium` | M | `[T2]` | `skills/l9-pr-audit/SKILL.md`, `skills/l9-pr-audit/references/finding-threads.md`, `skills/l9-pr-audit/references/semantic-lane.md`, `skills/l9-pr-audit/schemas/finding-threads.schema.json` |
| T4 | Extend test_finding_threads.py for lane-document planning, P ratings from lane merge_blocking and severity, --no-post, and close-time ALREADY_OPEN. Keep existing audit.json plan tests. Keep test_audit_pipeline.py fixture runs on L9_PR_AUDIT_NO_POST. | Cursor Build agent | `medium` | M | `[T2]` | `tests/skills/l9_pr_audit/test_finding_threads.py`, `tests/skills/l9_pr_audit/test_audit_pipeline.py` |
| T5 | Run the named pytest file, skill self_test.py, and the governed pre-commit catalog on the worktree. Record pass or fail. Do not post to live audited PRs from this change. | Cursor Build agent | `medium` | S | `[T3, T4]` | `skills/l9-pr-audit/scripts/self_test.py`, `tests/skills/l9_pr_audit/test_finding_threads.py`, `.pre-commit-config.yaml` |

**Critical path:** T0 → T1 → T2 → T3 → T4 → T5

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | isolated worktree holds the plan artifacts | lane planner implementation |
| M2 | post-lane posts from a checked lane file | skill contract and tests |
| M3 | named tests and self-test pass | make pr publication |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | worktree is clean origin/main plus plan artifacts | stop; do not edit the dirty primary checkout |
| C2 | M2 | plan_lane emits the same body marker and P table as plan() | stop and repair the adapter |
| C3 | M3 | V1 V2 V3 pass | block publication |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`, `T4`, `T0`, `T5`
- **Shared causes:** thread planning currently waits for assembled audit.json; lanes are forbidden from the audit's only GitHub write
- **Deletions / consolidations:** remove the rule that finding threads post only at close; keep one renderer and one REST poster

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| skills/l9-pr-audit/SKILL.md | `update` | `T3` | — |
| skills/l9-pr-audit/references/finding-threads.md | `update` | `T3` | — |
| skills/l9-pr-audit/references/semantic-lane.md | `update` | `T3` | — |
| skills/l9-pr-audit/schemas/finding-threads.schema.json | `update` | `T3` | — |
| AGENTS.md | `n_a` | — | repository publication and PR-audit ownership stay unchanged |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 -m pytest tests/skills/l9_pr_audit/test_finding_threads.py tests/skills/l9_pr_audit/test_audit_pipeline.py -q` | PASS | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `PYTHONDONTWRITEBYTECODE=1 python3 skills/l9-pr-audit/scripts/self_test.py` | PASS | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | PASS | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Can a lane post before finalize --check --lane PASS and blocker reproduction?
- Does close post a second thread for a finding the lane already posted?
- Does plan_lane invent audit.json fields the renderer does not already consume?
- Can a moved PR head still receive a lane-time thread?

### Assumption failure conditions

- lanes post through gh directly instead of finding_threads.py
- close remains the only posting moment

### Blast radius notes

- duplicate or premature GitHub review threads on every audited PR, and a broken remediation ingest if the body marker changes

### Rollback constraints

- revert the skill pack commit; already posted threads stay until remediation resolves them

### Risks

| risk | mitigation |
|------|------------|
| parent reconciliation later drops a finding that a lane already posted | leave the open thread; close does not unresolve; remediation still owns the thread |
| lane finding field names differ from assembled audit finding names | plan_lane maps id/expected/observed/closure_condition onto the renderer fields |
| live GitHub post during tests | tests use a fake ThreadClient; --no-post and L9_PR_AUDIT_NO_POST remain |

## Out of scope

- Remediating audited PRs or invoking l9-pr-remediation
- Posting comments on the in-flight IB-Odoo_19 audit from this skill change
- Changing P-rating policy, merge policy, or PR bodies
- campaign execution, Program Lock, merge, or deploy
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
| source_ref | `plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1` |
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
- **missing_evidence:** E-V1, E-V2, E-V3

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Do parent-only findings added in judgment.json still need a close-time post? — Close keeps idempotent posting for any finding without an open thread. | `accept_bounded` |
| `open_blocker` | stop_reason | plan validated structurally; implementation not yet run | planning convergence `partial` |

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
  plan_id: "plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1"
  name: "Post l9-pr-audit finding threads when each lane finishes"
  overview: "Make each l9-pr-audit semantic lane post its P-rated finding threads after that lane's file passes finalize --check --lane, instead of waiting until every lane, judgment.json, and close."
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
  commit_sha: "5b238ad1dc8cc66d34c017cdb094af04d11f08d5"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Make each l9-pr-audit semantic lane post its P-rated finding threads after that lane's file passes finalize --check --lane, instead of waiting until every lane, judgment.json, and close."
  success_properties:
    - id: "SP-01"
      property: "V1: tests/skills/l9_pr_audit/test_finding_threads.py and test_audit_pipeline.py prove a checked lane document plans and posts one P-rated thread per finding without audit.json"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2: skills/l9-pr-audit/scripts/self_test.py PASS after the lane-time post path is wired"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3: .pre-commit-config.yaml hooks PASS on the changed Cursor-Governance files"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-pr-audit/scripts/finding_threads.py", "skills/l9-pr-audit/scripts/run_audit.py", "skills/l9-pr-audit/SKILL.md", "skills/l9-pr-audit/references/finding-threads.md", "skills/l9-pr-audit/references/semantic-lane.md", "skills/l9-pr-audit/schemas/finding-threads.schema.json", "tests/skills/l9_pr_audit/test_finding_threads.py", "tests/skills/l9_pr_audit/test_audit_pipeline.py", "docs/plans/lane_finding_threads_b4e91c27.plan.md", "docs/plans/lane_finding_threads_b4e91c27.plan.json", "docs/plans/lane_finding_threads_b4e91c27.gar-decision.json", "docs/plans/lane_finding_threads_b4e91c27.gar-run.json", "docs/plans/lane_finding_threads_b4e91c27.section-receipt.json"]
    write_deny: ["skills/l9-pr-remediation/", "ops/autonomy/pr_board.py", "environment/program-execution/"]
  commands:
    allow: ["python3 -m pytest tests/skills/l9_pr_audit/test_finding_threads.py tests/skills/l9_pr_audit/test_audit_pipeline.py -q", "PYTHONDONTWRITEBYTECODE=1 python3 skills/l9-pr-audit/scripts/self_test.py", ".pre-commit-config.yaml"]
  network:
    mode: "bounded_external_write"
  secrets:
    access: "none"
    redaction_required: true
  autonomous_merge: false
side_effects_and_idempotency:
  - todo_id: "T0"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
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
rollback_contract_ref: "rollback.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1"
dependency_topology_ref: "dag.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3"]
stress_and_disconfirm:
  disconfirming_cases: ["Can a lane post before finalize --check --lane PASS and blocker reproduction?", "Does close post a second thread for a finding the lane already posted?", "Does plan_lane invent audit.json fields the renderer does not already consume?", "Can a moved PR head still receive a lane-time thread?"]
  assumption_failure_conditions: ["lanes post through gh directly instead of finding_threads.py", "close remains the only posting moment"]
out_of_scope: ["Remediating audited PRs or invoking l9-pr-remediation", "Posting comments on the in-flight IB-Odoo_19 audit from this skill change", "Changing P-rating policy, merge policy, or PR bodies", "campaign execution, Program Lock, merge, or deploy"]
convergence_contract_ref: "conv.plan.simple.post_l9_pr_audit_finding_threads_when_each_lane_finishes.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T0"
    content: "Create an isolated worktree from origin/main. Leave the dirty primary checkout and its unrelated files untouched. Carry the plan artifacts onto the worktree branch. Open PRs 2214, 2245, 2246, and 2248 are unrelated chains, so this independent skill change starts from origin/main."
    status: "pending"
  - id: "T1"
    content: "Add finding_threads.plan_lane that maps one lane-findings document plus frozen snapshots into the existing thread plan shape. Reuse p_rating, render, anchor_for, and post. Do not require audit.json or judgment.json."
    status: "pending"
  - id: "T2"
    content: "Add run_audit.py post-lane. Require lanes/<LANE>.json, run the existing lane check and blocker reproduction, then plan and post that lane's threads. Honor --no-post and L9_PR_AUDIT_NO_POST. Write runs/threads/<lane>.plan.json and <lane>.posted.json. Keep close/finalize posting idempotent through ALREADY_OPEN."
    status: "pending"
  - id: "T3"
    content: "Update the skill contract: SKILL.md, finding-threads.md, semantic-lane.md, and finding-threads.schema.json. A lane remains otherwise read-only. After CHECK PASS it posts through post-lane before finishing. P0 at lane time means merge-blocking after script reproduction. Close still assembles the audit ZIP."
    status: "pending"
  - id: "T4"
    content: "Extend test_finding_threads.py for lane-document planning, P ratings from lane merge_blocking and severity, --no-post, and close-time ALREADY_OPEN. Keep existing audit.json plan tests. Keep test_audit_pipeline.py fixture runs on L9_PR_AUDIT_NO_POST."
    status: "pending"
  - id: "T5"
    content: "Run the named pytest file, skill self_test.py, and the governed pre-commit catalog on the worktree. Record pass or fail. Do not post to live audited PRs from this change."
    status: "pending"
```
