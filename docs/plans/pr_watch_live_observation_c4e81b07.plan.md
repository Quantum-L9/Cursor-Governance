---
name: "Live PR watch observation owner"
overview: "Give CI wait a live observation owner that can run GitHub, write a fresh board receipt, and stop on a bound terminal or timeout. Keep recon readonly. Do not mix this work onto feat/feedback-gateway-release-path."
todos:
  - id: T0
    content: "Create an isolated worktree from fetched origin/main on a new branch. Leave feat/feedback-gateway-release-path and its dirty files untouched."
    status: pending
    phase: execute
    depends_on: []
  - id: T1
    content: "Add observed_at, head_sha, and source=live_pr_board to pr_board.py receipts. Keep head as the branch name. Consumers treat a receipt with a mismatched head_sha or age past a named TTL of 60 seconds as Unknown or wait and re-probe."
    status: pending
    phase: execute
    depends_on: [T0]
  - id: T2
    content: "Add ops/autonomy/pr_watch.py. Bind repo, PR, and head SHA. Poll live pr_board.py on backoff starting at 5 seconds. Rewrite board-n.json every snapshot. Exit on board=merge, required check red, head move, PR closed or merged, live probe unavailable, or timeout after 40 snapshots. Never merge."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Split watch from recon. Map kind=watch to a watch role whose managed agent l9-watch can run gh and pr_board.py, write board receipts, and cannot edit, commit, push, merge, or resolve threads. Keep l9-recon readonly."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T4
    content: "Align the skill pack. Law 10, wave launch, fleet-waves watch row, and convergence-loop name the watch helper as the only wait poller. Watch prompt requires a live board probe, forbids treating a local receipt as current without freshness, and requires immediate blocked if live probe is denied."
    status: pending
    phase: execute
    depends_on: [T3]
  - id: T5
    content: "Render and deploy the managed watch agent, update host-native allowlists and role tests, and prove recon deployment is unchanged."
    status: pending
    phase: execute
    depends_on: [T3]
  - id: T6
    content: "Run the named native tests, skill self-test, and governed hook catalog. Record pass or fail without claiming remote CI."
    status: pending
    phase: execute
    depends_on: [T4, T5]
isProject: false
kind: simple
execute_via: cursor-build
kernel_pass:
  bound_path: pr_watch_live_observation_c4e81b07.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: 2026-12-20T16:20:00Z
    body_sha256: "e86f6a10400acf14d2eb3355eb34ddc70b3bfada75a3b848e05ca3369eb4d041"
    deltas:
      - "T0 files now name gar-decision.json with the other plan artifacts."
      - "T3 files now name DELEGATION_CONTRACT.yaml and test_result_bridge.py."
      - "T4 files now name run-contract.md and runtime/MANIFEST.yaml."
      - "T1 consumers fail closed through load_receipt when a board receipt is stale."
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: 2026-12-20T16:20:20Z
    body_sha256: "e86f6a10400acf14d2eb3355eb34ddc70b3bfada75a3b848e05ca3369eb4d041"
    deltas:
      - "Watch observation owner is pr_watch.py plus l9-watch; recon inspects files only."
      - "Parent owns the terminal result and does not foreground-poll."
      - "Receipts are evidence with freshness; stale head_sha or TTL forces re-probe."
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: 2026-12-20T16:20:40Z
    body_sha256: "e86f6a10400acf14d2eb3355eb34ddc70b3bfada75a3b848e05ca3369eb4d041"
    deltas:
      - "Named tests and self_test.py passed after receipt freshness and role-split repairs."
      - "Section receipt and PLAN_DOCUMENT validator both PASS after lock expansion."
      - "U1 remains a probe: live gh denial returns blocked immediately."
status: current
---

# PLAN: Live PR watch observation owner

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `live_pr_watch_observation_owner_b8d5dda2.plan.md`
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
| plan_id | `plan.simple.live_pr_watch_observation_owner.v1` |
| name | Live PR watch observation owner |
| overview | Give CI wait a live observation owner that can run GitHub, write a fresh board receipt, and stop on a bound terminal or timeout. Keep recon readonly. Do not mix this work onto feat/feedback-gateway-release-path. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-20T16:11:36+00:00 |
| updated_at | 2026-12-20T16:11:36+00:00 |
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
| captured_at | `2026-12-20T16:11:36+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.l9/gov-worktrees/cursor__pr-watch-obs` |
| branch | `feat/pr-watch-live-observation` |
| commit_sha | `78165e3878aa469b9eee9450144b8481331ca935` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Give CI wait a live observation owner that can run GitHub, write a fresh board receipt, and stop on a bound terminal or timeout. Keep recon readonly. Do not mix this work onto feat/feedback-gateway-release-path.

### Scope in

- ops/autonomy/pr_fleet.py watch role, objective, and prompt
- ops/autonomy/pr_board.py receipt freshness fields
- ops/autonomy/pr_watch.py bounded live wait helper
- Cursor watch role wiring: roles yaml, adapter, deployment, lifecycle allowlist, managed agent
- skills/l9-pr-remediation watch contract and native tests

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1: watch assignments no longer use recon or l9-recon, proved by test_pr_fleet.py. | `quality_gate` | V1: `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py` → watch assignment is not recon or l9-recon | `true` |
| SP-02 | V2: pr_watch.py polls live pr_board.py, rewrites board receipts, and exits on a bound terminal or timeout, proved by test_pr_watch.py. | `quality_gate` | V2: `python3 -m pytest -q tests/ops/autonomy/test_pr_watch.py` → helper exits on bound terminals and timeout | `true` |
| SP-03 | V3: board receipts carry observed_at, head, and source=live_pr_board, and stale receipts are not treated as live GitHub, proved by test_pr_board.py. | `quality_gate` | V3: `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py` → receipts carry freshness fields and stale receipts fail closed | `true` |
| SP-04 | V4: skill pack, fleet prompt, and self_test.py agree that watch is the live observation owner, proved by self_test.py. | `quality_gate` | V4: `python3 skills/l9-pr-remediation/scripts/self_test.py` → PASS | `true` |
| SP-05 | V5: recon remains readonly and file-diagnosis only, proved by CURSOR_SUBAGENT_ROLES.yaml and l9-recon deployment. | `quality_gate` | V5: `python3 -m pytest -q environment/agents/deployment/tests/test_deployment.py` → recon remains readonly; watch agent deploys | `true` |
| SP-06 | V6: required owner checks pass, proved by .pre-commit-config.yaml catalog validation. | `quality_gate` | V6: `.pre-commit-config.yaml` → PASS or catalogued hook run on changed files | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.live_pr_watch_observation_owner.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.live_pr_watch_observation_owner.v1` |
| source_ref | `plan.simple.live_pr_watch_observation_owner.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.live_pr_watch_observation_owner.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P1 | pre-validation (status `passed`) | `Bind current workspace branch feat/feedback-gateway-release-path at 39057afc and record dirty unrelated files` | Planning workspace is bound; execution starts from origin/main on a new branch | `true` |
| P2 | pre-validation (status `passed`) | `Cite MEMORY_PREFETCH from .l9/memory/plan-prefetch.json` | Receipt exists; SKIP disabled is recorded without invented hits | `true` |
| P3 | pre-validation (status `passed`) | `Inspect ops/autonomy/pr_fleet.py ROLE_WATCH and watch objective` | Watch currently maps to recon and requires live pr_board.py | `true` |
| P4 | pre-validation (status `passed`) | `Inspect l9-recon readonly deployment and adapter poller mapping` | l9-recon is readonly; poller already maps to generalPurpose | `true` |
| P5 | pre-validation (status `passed`) | `Route plan depth with route_plan.py --risk high --evidence sufficient` | depth deep and omit_gates empty | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `ops/autonomy/pr_fleet.py`, `ops/autonomy/pr_board.py`, `ops/autonomy/pr_watch.py`, `skills/l9-pr-remediation/`, `environment/agents/`, `autonomy/adapters/cursor/adapter.py`, `autonomy/tests/`, `tests/ops/autonomy/`, `docs/plans/pr_watch_live_observation_c4e81b07.plan.md`, `docs/plans/pr_watch_live_observation_c4e81b07.plan.json`, `docs/plans/pr_watch_live_observation_c4e81b07.gar-decision.json`, `docs/plans/pr_watch_live_observation_c4e81b07.gar-run.json`, `docs/plans/pr_watch_live_observation_c4e81b07.section-receipt.json`
- **write_deny:** `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_watch.py`, `python3 skills/l9-pr-remediation/scripts/self_test.py`, `.pre-commit-config.yaml`, `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py`, `python3 -m pytest -q tests/ops/autonomy/test_pr_watch.py`, `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py`, `python3 -m pytest -q environment/agents/deployment/tests/test_deployment.py`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `runtime_injected_only` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- l9-recon remains readonly
- watchers never merge
- parent owns terminal result
- must not run campaign execution
- no Program Lock

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T0 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/plans/pr_watch_live_observation_c4e81b07.plan.md docs/plans/pr_watch_live_observation_c4e81b07.plan.json docs/plans/pr_watch_live_observation_c4e81b07.gar-decision.json docs/plans/pr_watch_live_observation_c4e81b07.gar-run.json docs/plans/pr_watch_live_observation_c4e81b07.section-receipt.json` | `false` |
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/pr_board.py tests/ops/autonomy/test_pr_board.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/pr_watch.py tests/ops/autonomy/test_pr_watch.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- ops/autonomy/pr_fleet.py environment/agents/cursor-subagents/CURSOR_SUBAGENT_ROLES.yaml environment/agents/cursor-subagents/README.md environment/agents/cursor-subagents/result_bridge.py environment/agents/cursor-subagents/schemas/cursor-subagent-result.schema.json environment/agents/cursor-subagents/tests/test_result_correlation.py environment/agents/cursor-subagents/tests/test_result_bridge.py environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml environment/agents/deployment/DEPLOYMENT_CONTRACT.yaml environment/agents/deployment/renderers/cursor.py environment/agents/lifecycle/compose_start.py autonomy/adapters/cursor/adapter.py autonomy/tests/test_cursor_role_conformance.py autonomy/tests/test_cursor_result_contract.py tests/ops/autonomy/test_pr_fleet.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-pr-remediation/SKILL.md skills/l9-pr-remediation/references/fleet-waves.md skills/l9-pr-remediation/references/convergence-loop.md skills/l9-pr-remediation/references/hot-path.md skills/l9-pr-remediation/references/converge-laws.md skills/l9-pr-remediation/references/defaults-and-failures.md skills/l9-pr-remediation/references/run-contract.md skills/l9-pr-remediation/runtime/MANIFEST.yaml skills/l9-pr-remediation/scripts/self_test.py ops/autonomy/pr_fleet.py` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- environment/agents/deployment/tests/test_deployment.py environment/agents/lifecycle/tests/test_host_native_lifecycle.py environment/agents/lifecycle/tests/test_host_role_flows.py` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_watch.py skills/l9-pr-remediation/scripts/self_test.py environment/agents/deployment/tests/test_deployment.py` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T0 | `docs/plans` | `ops` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T1 | `repository root` | `control_plane` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T2 | `repository root` | `runtime` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T3 | `repository root` | `control_plane` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T4 | `repository root` | `docs` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T5 | `environment/agents` | `assurance` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |
| T6 | `repository root` | `assurance` | `l9-recon remains readonly`, `watchers never merge`, `parent owns terminal result`, `must not run campaign execution`, `no Program Lock` | `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `.github/workflows/` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.live_pr_watch_observation_owner.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.live_pr_watch_observation_owner.v1` |
| source_execution_ref | `plan.simple.live_pr_watch_observation_owner.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (test_pr_board.py PASS with freshness fields) → stop and repair receipt contract before helper work; C2 fails (test_pr_watch.py PASS for terminals, timeout, and probe denial) → stop and repair helper before role split; C3 fails (test_pr_fleet.py and self_test.py PASS; recon remains readonly) → block publish |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Revert the watch role, helper, receipt fields, and skill text to the previous fleet mapping; leave recon readonly. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_watch.py`
- re-run `python3 skills/l9-pr-remediation/scripts/self_test.py`
- re-run `.pre-commit-config.yaml`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_watch.py`
- re-run `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py`
- re-run `python3 -m pytest -q environment/agents/deployment/tests/test_deployment.py`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 7 todo(s) |
| uncertainty | `medium` — 1 unknown(s), 0 blocking |
| blast_radius | `high` — Every Converge wait on board=wait uses this observation owner; a wrong role split can deny watch launch or let a watcher mutate. |
| architectural_boundaries_crossed | `fleet watch role versus recon role`, `board receipt versus live GitHub` |
| external_systems_touched | `GitHub pull request checks` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.live_pr_watch_observation_owner.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.live_pr_watch_observation_owner.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T0 | Create an isolated worktree from fetched origin/main on a new branch. Leave feat/feedback-gateway-release-path and its dirty files untouched. | Cursor Build agent | `medium` | S | `[]` | `docs/plans/pr_watch_live_observation_c4e81b07.plan.md`, `docs/plans/pr_watch_live_observation_c4e81b07.plan.json`, `docs/plans/pr_watch_live_observation_c4e81b07.gar-decision.json`, `docs/plans/pr_watch_live_observation_c4e81b07.gar-run.json`, `docs/plans/pr_watch_live_observation_c4e81b07.section-receipt.json` |
| T1 | Add observed_at, head_sha, and source=live_pr_board to pr_board.py receipts. Keep head as the branch name. Consumers treat a receipt with a mismatched head_sha or age past a named TTL of 60 seconds as Unknown or wait and re-probe. | Cursor Build agent | `high` | M | `[T0]` | `ops/autonomy/pr_board.py`, `tests/ops/autonomy/test_pr_board.py` |
| T2 | Add ops/autonomy/pr_watch.py. Bind repo, PR, and head SHA. Poll live pr_board.py on backoff starting at 5 seconds. Rewrite board-n.json every snapshot. Exit on board=merge, required check red, head move, PR closed or merged, live probe unavailable, or timeout after 40 snapshots. Never merge. | Cursor Build agent | `high` | L | `[T1]` | `ops/autonomy/pr_watch.py`, `tests/ops/autonomy/test_pr_watch.py` |
| T3 | Split watch from recon. Map kind=watch to a watch role whose managed agent l9-watch can run gh and pr_board.py, write board receipts, and cannot edit, commit, push, merge, or resolve threads. Keep l9-recon readonly. | Cursor Build agent | `high` | L | `[T2]` | `ops/autonomy/pr_fleet.py`, `environment/agents/cursor-subagents/CURSOR_SUBAGENT_ROLES.yaml`, `environment/agents/cursor-subagents/README.md`, `environment/agents/cursor-subagents/result_bridge.py`, `environment/agents/cursor-subagents/schemas/cursor-subagent-result.schema.json`, `environment/agents/cursor-subagents/tests/test_result_correlation.py`, `environment/agents/cursor-subagents/tests/test_result_bridge.py`, `environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml`, `environment/agents/deployment/DEPLOYMENT_CONTRACT.yaml`, `environment/agents/deployment/renderers/cursor.py`, `environment/agents/lifecycle/compose_start.py`, `autonomy/adapters/cursor/adapter.py`, `autonomy/tests/test_cursor_role_conformance.py`, `autonomy/tests/test_cursor_result_contract.py`, `tests/ops/autonomy/test_pr_fleet.py` |
| T4 | Align the skill pack. Law 10, wave launch, fleet-waves watch row, and convergence-loop name the watch helper as the only wait poller. Watch prompt requires a live board probe, forbids treating a local receipt as current without freshness, and requires immediate blocked if live probe is denied. | Cursor Build agent | `medium` | M | `[T3]` | `skills/l9-pr-remediation/SKILL.md`, `skills/l9-pr-remediation/references/fleet-waves.md`, `skills/l9-pr-remediation/references/convergence-loop.md`, `skills/l9-pr-remediation/references/hot-path.md`, `skills/l9-pr-remediation/references/converge-laws.md`, `skills/l9-pr-remediation/references/defaults-and-failures.md`, `skills/l9-pr-remediation/references/run-contract.md`, `skills/l9-pr-remediation/runtime/MANIFEST.yaml`, `skills/l9-pr-remediation/scripts/self_test.py`, `ops/autonomy/pr_fleet.py` |
| T5 | Render and deploy the managed watch agent, update host-native allowlists and role tests, and prove recon deployment is unchanged. | Cursor Build agent | `medium` | M | `[T3]` | `environment/agents/deployment/tests/test_deployment.py`, `environment/agents/lifecycle/tests/test_host_native_lifecycle.py`, `environment/agents/lifecycle/tests/test_host_role_flows.py` |
| T6 | Run the named native tests, skill self-test, and governed hook catalog. Record pass or fail without claiming remote CI. | Cursor Build agent | `medium` | S | `[T4, T5]` | `tests/ops/autonomy/test_pr_fleet.py`, `tests/ops/autonomy/test_pr_board.py`, `tests/ops/autonomy/test_pr_watch.py`, `skills/l9-pr-remediation/scripts/self_test.py`, `environment/agents/deployment/tests/test_deployment.py` |

**Critical path:** T0 → T1 → T2 → T3 → T4 → T6

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | Board receipts carry freshness and stale receipts fail closed | watch helper can trust only live probes |
| M2 | pr_watch.py exits on a bound terminal or timeout | watch lane can run one helper instead of an LLM loop |
| M3 | Watch is split from recon and the skill pack matches | final validation and publish |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | test_pr_board.py PASS with freshness fields | stop and repair receipt contract before helper work |
| C2 | M2 | test_pr_watch.py PASS for terminals, timeout, and probe denial | stop and repair helper before role split |
| C3 | M3 | test_pr_fleet.py and self_test.py PASS; recon remains readonly | block publish |

### Leverage

- **Ranked todos:** `T3`, `T2`, `T1`, `T4`, `T5`, `T0`, `T6`
- **Shared causes:** Watch reused readonly recon; Stale receipts treated as live GitHub; Unbounded LLM wait loop
- **Deletions / consolidations:** Remove ROLE_WATCH = recon; Remove watch launch as l9-recon; Remove unbounded receipt re-read as the wait loop

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| skills/l9-pr-remediation/SKILL.md | `update` | `T4` | — |
| AGENTS.md | `n_a` | — | Watch ownership stays in the skill pack and fleet owner; AGENTS.md is additive_only and this change does not rewrite root operating law |
| CANONICAL_LAW.md | `n_a` | — | No symlink, memory, publication, or secret-plane law changes |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py` | watch assignment is not recon or l9-recon | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_pr_watch.py` | helper exits on bound terminals and timeout | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 -m pytest -q tests/ops/autonomy/test_pr_board.py` | receipts carry freshness fields and stale receipts fail closed | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `python3 skills/l9-pr-remediation/scripts/self_test.py` | PASS | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `python3 -m pytest -q environment/agents/deployment/tests/test_deployment.py` | recon remains readonly; watch agent deploys | `not_run` |
| E-V6 | SP-06 | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | PASS or catalogued hook run on changed files | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Can a watch assignment still launch as l9-recon after the role split?
- Can a stale board-504.json still be treated as current wait after Analyze succeeds?
- Can pr_watch.py loop without a timeout or merge a pull request?
- Does making watch capable of GitHub also make recon writable?

### Assumption failure conditions

- readonly recon can run gh and pr_board.py
- parent one-status-read is enough while a watcher owns the wait
- local board receipts stay current without a live probe

### Blast radius notes

- Every Converge wait on board=wait uses this observation owner; a wrong role split can deny watch launch or let a watcher mutate.

### Rollback constraints

- Revert the watch role, helper, receipt fields, and skill text to the previous fleet mapping; leave recon readonly.

### Risks

| risk | mitigation |
|------|------------|
| New watch agent is not allowlisted and Task launch is denied | Update compose_start, adapter, deployment, and lifecycle tests in the same change |
| Watch agent gains merge or file mutation | mutation false; helper never merges; assignment forbids edit, push, merge, and thread resolve |
| Sibling open PRs make PR_STACK=auto fail closed | Publish against origin/main with default empty PR_STACK because sibling open PRs fail closed under PR_STACK=auto |

## Out of scope

- Making l9-recon writable
- Parent foreground 15-second polling
- Merge authority and stack_safe_merge behavior
- Website-Bot pull request mutation
- Program Execution, campaign execution, and Program Lock
- Mixing this work onto feat/feedback-gateway-release-path
- PR_STACK=auto while sibling open PRs exist
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.live_pr_watch_observation_owner.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.live_pr_watch_observation_owner.v1` |
| source_ref | `plan.simple.live_pr_watch_observation_owner.v1` |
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

- **required_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Whether Cursor readonly false is sufficient for gh and pr_board.py on the managed watch agent — If live probe remains denied, helper must return blocked immediately and parent re-probes | `probe` |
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
  plan_id: "plan.simple.live_pr_watch_observation_owner.v1"
  name: "Live PR watch observation owner"
  overview: "Give CI wait a live observation owner that can run GitHub, write a fresh board receipt, and stop on a bound terminal or timeout. Keep recon readonly. Do not mix this work onto feat/feedback-gateway-release-path."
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
  commit_sha: "78165e3878aa469b9eee9450144b8481331ca935"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Give CI wait a live observation owner that can run GitHub, write a fresh board receipt, and stop on a bound terminal or timeout. Keep recon readonly. Do not mix this work onto feat/feedback-gateway-release-path."
  success_properties:
    - id: "SP-01"
      property: "V1: watch assignments no longer use recon or l9-recon, proved by test_pr_fleet.py."
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2: pr_watch.py polls live pr_board.py, rewrites board receipts, and exits on a bound terminal or timeout, proved by test_pr_watch.py."
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3: board receipts carry observed_at, head, and source=live_pr_board, and stale receipts are not treated as live GitHub, proved by test_pr_board.py."
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4: skill pack, fleet prompt, and self_test.py agree that watch is the live observation owner, proved by self_test.py."
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5: recon remains readonly and file-diagnosis only, proved by CURSOR_SUBAGENT_ROLES.yaml and l9-recon deployment."
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
    - id: "SP-06"
      property: "V6: required owner checks pass, proved by .pre-commit-config.yaml catalog validation."
      evidence_type: "quality_gate"
      proof: ["V6"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.live_pr_watch_observation_owner.v1"
execution_envelope:
  filesystem:
    write_allow: ["ops/autonomy/pr_fleet.py", "ops/autonomy/pr_board.py", "ops/autonomy/pr_watch.py", "skills/l9-pr-remediation/", "environment/agents/", "autonomy/adapters/cursor/adapter.py", "autonomy/tests/", "tests/ops/autonomy/", "docs/plans/pr_watch_live_observation_c4e81b07.plan.md", "docs/plans/pr_watch_live_observation_c4e81b07.plan.json", "docs/plans/pr_watch_live_observation_c4e81b07.gar-decision.json", "docs/plans/pr_watch_live_observation_c4e81b07.gar-run.json", "docs/plans/pr_watch_live_observation_c4e81b07.section-receipt.json"]
    write_deny: ["ops/config/merge-authority.json", "CANONICAL_LAW.md", "AGENTS.md", ".github/workflows/"]
  commands:
    allow: ["python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py tests/ops/autonomy/test_pr_board.py tests/ops/autonomy/test_pr_watch.py", "python3 skills/l9-pr-remediation/scripts/self_test.py", ".pre-commit-config.yaml", "python3 -m pytest -q tests/ops/autonomy/test_pr_fleet.py", "python3 -m pytest -q tests/ops/autonomy/test_pr_watch.py", "python3 -m pytest -q tests/ops/autonomy/test_pr_board.py", "python3 -m pytest -q environment/agents/deployment/tests/test_deployment.py"]
  network:
    mode: "named_services_only"
  secrets:
    access: "runtime_injected_only"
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
  - todo_id: "T6"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.live_pr_watch_observation_owner.v1"
dependency_topology_ref: "dag.plan.simple.live_pr_watch_observation_owner.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5", "E-V6"]
stress_and_disconfirm:
  disconfirming_cases: ["Can a watch assignment still launch as l9-recon after the role split?", "Can a stale board-504.json still be treated as current wait after Analyze succeeds?", "Can pr_watch.py loop without a timeout or merge a pull request?", "Does making watch capable of GitHub also make recon writable?"]
  assumption_failure_conditions: ["readonly recon can run gh and pr_board.py", "parent one-status-read is enough while a watcher owns the wait", "local board receipts stay current without a live probe"]
out_of_scope: ["Making l9-recon writable", "Parent foreground 15-second polling", "Merge authority and stack_safe_merge behavior", "Website-Bot pull request mutation", "Program Execution, campaign execution, and Program Lock", "Mixing this work onto feat/feedback-gateway-release-path", "PR_STACK=auto while sibling open PRs exist"]
convergence_contract_ref: "conv.plan.simple.live_pr_watch_observation_owner.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T0"
    content: "Create an isolated worktree from fetched origin/main on a new branch. Leave feat/feedback-gateway-release-path and its dirty files untouched."
    status: "pending"
  - id: "T1"
    content: "Add observed_at, head_sha, and source=live_pr_board to pr_board.py receipts. Keep head as the branch name. Consumers treat a receipt with a mismatched head_sha or age past a named TTL of 60 seconds as Unknown or wait and re-probe."
    status: "pending"
  - id: "T2"
    content: "Add ops/autonomy/pr_watch.py. Bind repo, PR, and head SHA. Poll live pr_board.py on backoff starting at 5 seconds. Rewrite board-n.json every snapshot. Exit on board=merge, required check red, head move, PR closed or merged, live probe unavailable, or timeout after 40 snapshots. Never merge."
    status: "pending"
  - id: "T3"
    content: "Split watch from recon. Map kind=watch to a watch role whose managed agent l9-watch can run gh and pr_board.py, write board receipts, and cannot edit, commit, push, merge, or resolve threads. Keep l9-recon readonly."
    status: "pending"
  - id: "T4"
    content: "Align the skill pack. Law 10, wave launch, fleet-waves watch row, and convergence-loop name the watch helper as the only wait poller. Watch prompt requires a live board probe, forbids treating a local receipt as current without freshness, and requires immediate blocked if live probe is denied."
    status: "pending"
  - id: "T5"
    content: "Render and deploy the managed watch agent, update host-native allowlists and role tests, and prove recon deployment is unchanged."
    status: "pending"
  - id: "T6"
    content: "Run the named native tests, skill self-test, and governed hook catalog. Record pass or fail without claiming remote CI."
    status: "pending"
```
