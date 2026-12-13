---
name: "Repair l9-issue-remediation"
overview: "Repair skills/l9-issue-remediation and every active surface that still enforces its current behavior, then qualify the repair with read-only checks. Do not drain the backlog."
todos:
  - id: T1
    content: "Page inventory to completeness, fetch and redact comments, accept string and object labels, and rank unlabeled credential exposure as critical"
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Resolve ownership before automation, keep non-codebase members out of the mutation queue, assign stable cluster ids, and rank critical or credential exposure first"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Require issue-bound revision evidence for closure, keep unreproducible failures open, write evidence into comments, and make comment retry idempotent"
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T4
    content: "Match PRs by exact same-repo issue identity, stop unrelated newest-PR stacking, and let handoff start for PRs this run created while leftovers stay open"
    status: pending
    phase: execute
    depends_on: [T2, T3]
  - id: T5
    content: "Update SKILL.md, references, commands, archived command text, manifest reason text, PR-remediation handoff text, meta description, AGENTS.md fragment, and generated registries, and bump the skill version to 1.4.0"
    status: pending
    phase: execute
    depends_on: [T4]
  - id: T6
    content: "Replace old-policy string locks with behavioral tests, invert the 14 counterexamples, and add mixed ownership, partial inventory, comment ingestion, issue-number boundaries, idempotent comment retry, and Diagnose weak-close refusal"
    status: pending
    phase: execute
    depends_on: [T5]
  - id: T7
    content: "Run a read-only Cursor-Governance inventory and show completeness, #2075 severity, friction comments, non-automatable unknown and CI_PIPELINE clusters, and landing decisions that do not stack unrelated PRs"
    status: pending
    phase: execute
    depends_on: [T6]
  - id: T8
    content: "Scoped-commit authored paths, authorize L4 release, publish with PR_REMEDIATE=0 make pr, and show the opened PR URL without draining the backlog"
    status: pending
    phase: execute
    depends_on: [T7]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: Repair l9-issue-remediation

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `repair_l9_issue_remediation_3cf1cbda.plan.md`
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
| plan_id | `plan.simple.repair_l9_issue_remediation.v1` |
| name | Repair l9-issue-remediation |
| overview | Repair skills/l9-issue-remediation and every active surface that still enforces its current behavior, then qualify the repair with read-only checks. Do not drain the backlog. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-13T02:21:26+00:00 |
| updated_at | 2026-12-13T02:21:26+00:00 |
| depth | `deep` |
| estimate | 1 Build |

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
| captured_at | `2026-12-13T02:21:26+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-skill-fix` |
| branch | `agent/cursor/issue-remediation-skill-fix` |
| commit_sha | `7234be3168b9a90fb1c2ad332b20ca6fd43f21c6` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Repair skills/l9-issue-remediation and every active surface that still enforces its current behavior, then qualify the repair with read-only checks. Do not drain the backlog.

### Scope in

- skills/l9-issue-remediation pack, commands/issues.md, archived issue command, AUTONOMY_MANIFEST reason text, PR-remediation issue handoff text, AGENTS.md append-only fragment, generated skill registries, and tests/skills/l9_issue_remediation

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1 self_test.py passes against the repaired modules | `quality_gate` | V1: `python3 skills/l9-issue-remediation/scripts/self_test.py` → PASS: l9-issue-remediation self_test | `true` |
| SP-02 | V2 pytest tests/skills/l9_issue_remediation passes including inverted counterexamples | `quality_gate` | V2: `python3 -m pytest tests/skills/l9_issue_remediation -q` → pytest exits 0 including inverted counterexamples | `true` |
| SP-03 | V3 read-only qualification shows complete or explicitly partial inventory, #2075 not ranked low, friction comments present, unknown and CI_PIPELINE clusters not automatable, and landing decisions that do not stack unrelated PRs | `quality_gate` | V3: `python3 skills/l9-issue-remediation/scripts/issue_ingest.py --repo Quantum-L9/Cursor-Governance --output issues.json` → inventory complete or explicitly partial; #2075 not ranked low; friction comments present; unknown and CI_PIPELINE clusters not automatable | `true` |
| SP-04 | V4 .pre-commit-config.yaml remains the hook catalog for this code change | `quality_gate` | V4: `.pre-commit-config.yaml` → changed-file hooks and locked ruff pass on the repair changeset | `true` |
| SP-05 | V5 later publication uses PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL | `quality_gate` | V5: `PR_REMEDIATE=0 make pr` → publication succeeds and the finish report shows the opened PR URL | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.repair_l9_issue_remediation.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.repair_l9_issue_remediation.v1` |
| source_ref | `plan.simple.repair_l9_issue_remediation.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.repair_l9_issue_remediation.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind origin/main worktree agent/cursor/issue-remediation-skill-fix at 7234be316` | skill version 1.3.0 and bound defects still reproduce | `true` |
| P1 | pre-validation (status `passed`) | `inventory l9-issue-remediation scripts, references, commands, and handoff surfaces` | files listed and current behavior bound | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-issue-remediation/`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `skills/l9-pr-remediation/references/issue-handoff.md`, `skills/l9-pr-remediation/scripts/protocol.py`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`, `tests/skills/l9_issue_remediation/`, `docs/plans/issue_remediation_skill_fix.plan.md`, `docs/plans/issue_remediation_skill_fix.plan.json`, `docs/plans/issue_remediation_skill_fix.gar-decision.json`, `docs/plans/issue_remediation_skill_fix.gar-run.json`, `docs/plans/issue_remediation_skill_fix.section-receipt.json`, `ops/graphiti/hydration/redaction.py`
- **write_deny:** `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 skills/l9-issue-remediation/scripts/self_test.py`, `python3 -m pytest tests/skills/l9_issue_remediation -q`, `.pre-commit-config.yaml`, `python3 skills/l9-issue-remediation/scripts/issue_ingest.py --repo Quantum-L9/Cursor-Governance --output issues.json`, `PR_REMEDIATE=0 make pr`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `github.com`, `api.github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `runtime_injected_only` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- architecture approval
- recommended-A human questions
- three-cycle cap
- verify-before-trust
- ban on editing .github/workflows
- issue skill never merges

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/issue_ingest.py skills/l9-issue-remediation/scripts/fleet_discover.py skills/l9-issue-remediation/scripts/post_issue_comment.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/cluster_rank.py skills/l9-issue-remediation/scripts/issue_ingest.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/close_resolved_issue.py skills/l9-issue-remediation/scripts/post_issue_comment.py skills/l9-issue-remediation/references/issue-verify.md` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/pr_landing.py skills/l9-issue-remediation/scripts/open_issues_gate.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md skills/l9-issue-remediation/references/ skills/l9-issue-remediation/agents/meta.yaml commands/issues.md commands/_archived/l9-issue-remediation.md skills/AUTONOMY_MANIFEST.yaml skills/l9-pr-remediation/references/issue-handoff.md skills/l9-pr-remediation/scripts/protocol.py AGENTS.md ops/generated/skill-registry.json environment/agents/adapters/claude-code/generated/skill-registry.json` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/self_test.py tests/skills/l9_issue_remediation/` | `false` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/issue_ingest.py skills/l9-issue-remediation/scripts/cluster_rank.py skills/l9-issue-remediation/scripts/pr_landing.py` | `false` |
| T8 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T2 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T3 | `skills/l9-issue-remediation` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T4 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T5 | `repository root` | `docs` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T6 | `repository root` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T7 | `skills/l9-issue-remediation/scripts` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |
| T8 | `skills/l9-issue-remediation` | `ops` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges` | `.github/workflows/`, `environment/program-execution/`, `docs/campaigns/12-12-26/Issue Remediation Skill Fix/`, `CANONICAL_LAW.md` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.repair_l9_issue_remediation.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.repair_l9_issue_remediation.v1` |
| source_execution_ref | `plan.simple.repair_l9_issue_remediation.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (inverted counterexamples fail closed on the old behavior) → stop and repair the module that still encodes the old policy; C2 fails (self_test.py and pytest pass, and qualification stays read-only) → block publication and keep issues unmutated |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the repair branch to origin/main 7234be316; leave GitHub issues unchanged |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 skills/l9-issue-remediation/scripts/self_test.py`
- re-run `python3 -m pytest tests/skills/l9_issue_remediation -q`
- re-run `.pre-commit-config.yaml`
- re-run `python3 skills/l9-issue-remediation/scripts/issue_ingest.py --repo Quantum-L9/Cursor-Governance --output issues.json`
- re-run `PR_REMEDIATE=0 make pr`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 8 todo(s) |
| uncertainty | `medium` — 2 unknown(s), 0 blocking |
| blast_radius | `high` — a partial repair leaves the issue remediator able to omit issues, mis-own clusters, close on weak evidence, or stack unrelated pull requests |
| architectural_boundaries_crossed | `issue remediation skill pack`, `PR remediation handoff text`, `AGENTS.md additive fragment`, `generated skill registries` |
| external_systems_touched | `GitHub Issues API`, `GitHub Pull Requests API` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.repair_l9_issue_remediation.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.repair_l9_issue_remediation.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Page inventory to completeness, fetch and redact comments, accept string and object labels, and rank unlabeled credential exposure as critical | Cursor Build agent | `high` | L | `[]` | `skills/l9-issue-remediation/scripts/issue_ingest.py`, `skills/l9-issue-remediation/scripts/fleet_discover.py`, `skills/l9-issue-remediation/scripts/post_issue_comment.py` |
| T2 | Resolve ownership before automation, keep non-codebase members out of the mutation queue, assign stable cluster ids, and rank critical or credential exposure first | Cursor Build agent | `high` | L | `[T1]` | `skills/l9-issue-remediation/scripts/cluster_rank.py`, `skills/l9-issue-remediation/scripts/issue_ingest.py` |
| T3 | Require issue-bound revision evidence for closure, keep unreproducible failures open, write evidence into comments, and make comment retry idempotent | Cursor Build agent | `high` | L | `[T1]` | `skills/l9-issue-remediation/scripts/close_resolved_issue.py`, `skills/l9-issue-remediation/scripts/post_issue_comment.py`, `skills/l9-issue-remediation/references/issue-verify.md` |
| T4 | Match PRs by exact same-repo issue identity, stop unrelated newest-PR stacking, and let handoff start for PRs this run created while leftovers stay open | Cursor Build agent | `high` | M | `[T2, T3]` | `skills/l9-issue-remediation/scripts/pr_landing.py`, `skills/l9-issue-remediation/scripts/open_issues_gate.py` |
| T5 | Update SKILL.md, references, commands, archived command text, manifest reason text, PR-remediation handoff text, meta description, AGENTS.md fragment, and generated registries, and bump the skill version to 1.4.0 | Cursor Build agent | `medium` | L | `[T4]` | `skills/l9-issue-remediation/SKILL.md`, `skills/l9-issue-remediation/references/`, `skills/l9-issue-remediation/agents/meta.yaml`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `skills/l9-pr-remediation/references/issue-handoff.md`, `skills/l9-pr-remediation/scripts/protocol.py`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json` |
| T6 | Replace old-policy string locks with behavioral tests, invert the 14 counterexamples, and add mixed ownership, partial inventory, comment ingestion, issue-number boundaries, idempotent comment retry, and Diagnose weak-close refusal | Cursor Build agent | `medium` | L | `[T5]` | `skills/l9-issue-remediation/scripts/self_test.py`, `tests/skills/l9_issue_remediation/` |
| T7 | Run a read-only Cursor-Governance inventory and show completeness, #2075 severity, friction comments, non-automatable unknown and CI_PIPELINE clusters, and landing decisions that do not stack unrelated PRs | Cursor Build agent | `medium` | M | `[T6]` | `skills/l9-issue-remediation/scripts/issue_ingest.py`, `skills/l9-issue-remediation/scripts/cluster_rank.py`, `skills/l9-issue-remediation/scripts/pr_landing.py` |
| T8 | Scoped-commit authored paths, authorize L4 release, publish with PR_REMEDIATE=0 make pr, and show the opened PR URL without draining the backlog | Cursor Build agent | `medium` | S | `[T7]` | `skills/l9-issue-remediation/SKILL.md` |

**Critical path:** T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | inventory, ownership, closure, landing, and handoff modules enforce the corrected contract | surface alignment and behavioral tests |
| M2 | behavioral suites pass and read-only qualification records the required evidence | publication of the skill repair |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | inverted counterexamples fail closed on the old behavior | stop and repair the module that still encodes the old policy |
| C2 | M2 | self_test.py and pytest pass, and qualification stays read-only | block publication and keep issues unmutated |

### Leverage

- **Ranked todos:** `T1`, `T2`, `T3`, `T4`, `T6`, `T5`, `T7`, `T8`
- **Shared causes:** incomplete inventory treated as complete; missing ownership defaulting to CODEBASE; presence-only closure evidence; substring PR matching and newest-PR stacking; open_issues=0 handoff deadlock
- **Deletions / consolidations:** remove string-lock assertions that enforce the old policy; remove newest-unrelated-PR stacking as the default landing path

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `update` | `T5` | append a named fragment that supersedes the zero-issue handoff and close-on-open-PR timing |
| CANONICAL_LAW.md | `n_a` | — | origin/main CANONICAL_LAW.md does not state the open_issues=0 gate |
| TODO.md | `n_a` | — | this repair does not own the task-queue file |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/self_test.py` | PASS: l9-issue-remediation self_test | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest tests/skills/l9_issue_remediation -q` | pytest exits 0 including inverted counterexamples | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/issue_ingest.py --repo Quantum-L9/Cursor-Governance --output issues.json` | inventory complete or explicitly partial; #2075 not ranked low; friction comments present; unknown and CI_PIPELINE clusters not automatable | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | changed-file hooks and locked ruff pass on the repair changeset | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `PR_REMEDIATE=0 make pr` | publication succeeds and the finish report shows the opened PR URL | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Does a full inventory page still look complete without a following short or empty page?
- Can unknown or CI_PIPELINE ownership still become automatable CODEBASE?
- Can an open PR URL or a nonempty proof string still close an issue?
- Can #5 still match #50 or can file overlap alone select a PR?
- Can a partial or errored inventory still look empty or become handoff-eligible?

### Assumption failure conditions

- string-lock tests remain the acceptance gate
- qualification mutates GitHub issues or pull requests
- the repair is mixed into feat/l9-feedback-gateway

### Blast radius notes

- a partial repair leaves the issue remediator able to omit issues, mis-own clusters, close on weak evidence, or stack unrelated pull requests

### Rollback constraints

- revert the repair branch to origin/main 7234be316; leave GitHub issues unchanged

### Risks

| risk | mitigation |
|------|------------|
| comment fetch multiplies GitHub API calls across the fleet | paginate comments per issue, record fetch errors, and mark the inventory partial on failure |
| ownership inference from labels and text can over-classify ordinary bugs | keep credential keyword matching narrow and leave labeled ordinary bugs at their labeled severity |
| AGENTS.md is additive-only | append a named fragment and leave historical paragraphs unchanged |

## Out of scope

- Backlog drain
- Foundation admission merges
- Program Execution core and admission
- Unrelated skills except the named PR-remediation handoff text
- Original audit artifact rewrites
- .github/workflows, branch protection, and org secrets policy
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.repair_l9_issue_remediation.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.repair_l9_issue_remediation.v1` |
| source_ref | `plan.simple.repair_l9_issue_remediation.v1` |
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
| `unknown` | U1 | Which label vocabulary marks CI_PIPELINE ownership on live issues? — classifier derives CI_PIPELINE from labels, title, body, comments, and workflow paths | `accept_bounded` |
| `unknown` | U2 | Will live GitHub comment pagination complete for every friction issue? — qualification reports complete or explicitly partial inventory | `probe` |
| `open_blocker` | stop_reason | plan admitted for Build; implementation and qualification have not run | planning convergence `partial` |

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
  plan_id: "plan.simple.repair_l9_issue_remediation.v1"
  name: "Repair l9-issue-remediation"
  overview: "Repair skills/l9-issue-remediation and every active surface that still enforces its current behavior, then qualify the repair with read-only checks. Do not drain the backlog."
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
  commit_sha: "7234be3168b9a90fb1c2ad332b20ca6fd43f21c6"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Repair skills/l9-issue-remediation and every active surface that still enforces its current behavior, then qualify the repair with read-only checks. Do not drain the backlog."
  success_properties:
    - id: "SP-01"
      property: "V1 self_test.py passes against the repaired modules"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2 pytest tests/skills/l9_issue_remediation passes including inverted counterexamples"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3 read-only qualification shows complete or explicitly partial inventory, #2075 not ranked low, friction comments present, unknown and CI_PIPELINE clusters not automatable, and landing decisions that do not stack unrelated PRs"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4 .pre-commit-config.yaml remains the hook catalog for this code change"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5 later publication uses PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL"
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.repair_l9_issue_remediation.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-issue-remediation/", "commands/issues.md", "commands/_archived/l9-issue-remediation.md", "skills/AUTONOMY_MANIFEST.yaml", "skills/l9-pr-remediation/references/issue-handoff.md", "skills/l9-pr-remediation/scripts/protocol.py", "AGENTS.md", "ops/generated/skill-registry.json", "environment/agents/adapters/claude-code/generated/skill-registry.json", "tests/skills/l9_issue_remediation/", "docs/plans/issue_remediation_skill_fix.plan.md", "docs/plans/issue_remediation_skill_fix.plan.json", "docs/plans/issue_remediation_skill_fix.gar-decision.json", "docs/plans/issue_remediation_skill_fix.gar-run.json", "docs/plans/issue_remediation_skill_fix.section-receipt.json", "ops/graphiti/hydration/redaction.py"]
    write_deny: [".github/workflows/", "environment/program-execution/", "docs/campaigns/12-12-26/Issue Remediation Skill Fix/", "CANONICAL_LAW.md"]
  commands:
    allow: ["python3 skills/l9-issue-remediation/scripts/self_test.py", "python3 -m pytest tests/skills/l9_issue_remediation -q", ".pre-commit-config.yaml", "python3 skills/l9-issue-remediation/scripts/issue_ingest.py --repo Quantum-L9/Cursor-Governance --output issues.json", "PR_REMEDIATE=0 make pr"]
  network:
    mode: "named_services_only"
  secrets:
    access: "runtime_injected_only"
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
  - todo_id: "T7"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T8"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.repair_l9_issue_remediation.v1"
dependency_topology_ref: "dag.plan.simple.repair_l9_issue_remediation.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5"]
stress_and_disconfirm:
  disconfirming_cases: ["Does a full inventory page still look complete without a following short or empty page?", "Can unknown or CI_PIPELINE ownership still become automatable CODEBASE?", "Can an open PR URL or a nonempty proof string still close an issue?", "Can #5 still match #50 or can file overlap alone select a PR?", "Can a partial or errored inventory still look empty or become handoff-eligible?"]
  assumption_failure_conditions: ["string-lock tests remain the acceptance gate", "qualification mutates GitHub issues or pull requests", "the repair is mixed into feat/l9-feedback-gateway"]
out_of_scope: ["Backlog drain", "Foundation admission merges", "Program Execution core and admission", "Unrelated skills except the named PR-remediation handoff text", "Original audit artifact rewrites", ".github/workflows, branch protection, and org secrets policy"]
convergence_contract_ref: "conv.plan.simple.repair_l9_issue_remediation.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "Page inventory to completeness, fetch and redact comments, accept string and object labels, and rank unlabeled credential exposure as critical"
    status: "pending"
  - id: "T2"
    content: "Resolve ownership before automation, keep non-codebase members out of the mutation queue, assign stable cluster ids, and rank critical or credential exposure first"
    status: "pending"
  - id: "T3"
    content: "Require issue-bound revision evidence for closure, keep unreproducible failures open, write evidence into comments, and make comment retry idempotent"
    status: "pending"
  - id: "T4"
    content: "Match PRs by exact same-repo issue identity, stop unrelated newest-PR stacking, and let handoff start for PRs this run created while leftovers stay open"
    status: "pending"
  - id: "T5"
    content: "Update SKILL.md, references, commands, archived command text, manifest reason text, PR-remediation handoff text, meta description, AGENTS.md fragment, and generated registries, and bump the skill version to 1.4.0"
    status: "pending"
  - id: "T6"
    content: "Replace old-policy string locks with behavioral tests, invert the 14 counterexamples, and add mixed ownership, partial inventory, comment ingestion, issue-number boundaries, idempotent comment retry, and Diagnose weak-close refusal"
    status: "pending"
  - id: "T7"
    content: "Run a read-only Cursor-Governance inventory and show completeness, #2075 severity, friction comments, non-automatable unknown and CI_PIPELINE clusters, and landing decisions that do not stack unrelated PRs"
    status: "pending"
  - id: "T8"
    content: "Scoped-commit authored paths, authorize L4 release, publish with PR_REMEDIATE=0 make pr, and show the opened PR URL without draining the backlog"
    status: "pending"
```
