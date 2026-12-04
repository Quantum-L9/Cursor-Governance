---
name: "Topology S02 repository replacement direction"
overview: "Repair Constellation Topology S02, defect D-06, on Quantum-L9/l9-constellation-topology while Meta Injector Wave 1 and Wave 2 run in the other repository. This is the only Topology slice whose charter dependency is S00 and which may develop alongside S01. S04 waits on S03. S07 waits on S05 and S06. The current _project_replaced_by comment already states that X replaced_by Y means Y supersedes X..."
todos:
  - id: T1
    content: "Activate /coding-agent before the first edit and read the admitted views. If mode is not ACTIVE, stop. Ignore kernel_pass stamps, unbound template placeholders, and repeated MEMORY_PREFETCH text; they are not tasks. Write the code and the tests. Do not run pytest, ruff, or make validate. Do not re-read the recovery charter. Do not write a ledger or a self-review. Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree, so the make pr gates will be open. The clean work tree is a clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91. If HEAD is 80ca672722e7cbaa4ebbb26f40b95c139e18b015 or the worktree contains the staged deletions, stop and name that fact. Do not commit those deletions. Accept ADR 0031. In src/l9_constellation_topology/topology/claim_projection.py keep the direction already stated in _project_replaced_by: the successor supersedes the predecessor. When both repositories are observed, the SUPERSEDES source is the successor repository and the target is the predecessor repository. The declaring artifact is recorded as evidence and is never an endpoint. When the successor is not an observed repository, emit no SUPERSEDES edge and no traversable node, keep the claim, and record an unresolved disposition. Do not invent the successor as an observed repository. Conflicting replacement declarations stay unprojected. Leave artifact and work supersession on its current path. In src/l9_constellation_topology/topology/impact.py, resolution-aware traversal does not walk an unobserved successor. Add tests for the two-repository direction, the unobserved successor, the refused artifact endpoint, and the unchanged work supersession. Do not edit tests/fixtures/semantic_assertion_repository. Update ADR_INDEX.md and CHANGELOG.md. Edit only the seven write_allow paths. Do not open, search, or edit any other path. When those files are committed on the clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91, run PR_BASE=origin/main PR_REMEDIATE=0 make -C \"$HOME/.cursor-governance\" pr WS=<that clean checkout> once. When that command returns, including when it returns nonzero, run bash \"$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh\" --class observer session_end_close.py once, then stand down. Do not remediate. Do not look around. Do not fix any path outside the seven. END."
    status: pending
    phase: execute
    depends_on: []
isProject: false
kind: pe
execute_via: pe-campaign
status: current
campaign_source: "/Users/ib-mac/l9-constellation-topology/.l9/plans/ct-s02-replacement/CAMPAIGN_SOURCE.yaml"
campaign_source_sha256: "7e426314b124d700196f2fe4263ce4ff8597ba5f3e7b9948ede9266acda36f92"
campaign_blueprint: "/Users/ib-mac/l9-constellation-topology/.l9/plans/ct-s02-replacement/blueprint"
kernel_pass:
  bound_path: topology_s02_repository_replacement_direction_309f4721.plan.md
  improve:
    kernel: kernels/Improve.md
    ran_at: "2026-11-22T00:29:54Z"
    body_sha256: "3f41bc2375bcf81cff33552246ffac40131e00c1bba054ac57a34db311a6860c"
    deltas:
      - "S02 keeps successor-supersedes-predecessor and fixes the endpoints. Unobserved successors stay unresolved."
      - "S04 and S07 stay out. The local checkout at 80ca672 is refused as the execution tree."
  recursive_alignment:
    kernel: kernels/Recursive Alignment.md
    ran_at: "2026-11-22T00:30:54Z"
    body_sha256: "3f41bc2375bcf81cff33552246ffac40131e00c1bba054ac57a34db311a6860c"
    deltas:
      - "PLAN_DOCUMENT, the projection, and campaign-source.v2 name one task and the target Quantum-L9/l9-constellation-topology."
  validate_repair:
    kernel: kernels/Validate & Repair.md
    ran_at: "2026-11-22T00:31:34Z"
    body_sha256: "3f41bc2375bcf81cff33552246ffac40131e00c1bba054ac57a34db311a6860c"
    deltas:
      - "validate_plan_document.py PASS. render_campaign_source.py ADMITTED. No product source edited."
  non_work: "Ignore. kernel_pass stamps are not tasks. Do not re-run them, extend them, or remediate them."
---
# PLAN: Topology S02 repository replacement direction

## Agent session (binding)

Read this before any other section. It binds the worker. Merge and deploy stay forbidden. This draft stays `draft`.

Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree, so the `make pr` gates will be open. The clean work tree is a clean checkout of `origin/main` `2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91`. The checkout whose HEAD is `80ca672722e7cbaa4ebbb26f40b95c139e18b015` is not that work tree. Do not start there, and do not commit its staged deletions. A stale L4 receipt left in place keeps the `make pr` gates closed.

1. Activate `/coding-agent` before the first edit. From that clean work tree, run the mode command in `governance/coding-agent-mode/MODE.yaml`. Read each admitted view. If mode is not `ACTIVE`, stop and report the status.
2. Skip non-work already in this file: the `kernel_pass` stamps, unbound template placeholders, and repeated `MEMORY_PREFETCH` text. Leave that text alone.
3. Do T1 only, inside the whitelist below.
4. Run the one publication command in **Publication**.
5. Run the SessionEnd hook in **Publication**, then stand down.

### Definition of done

The worker is done when every line below is true. A failed `make pr` still counts as done: run the hook and stand down.

1. The commit diff contains only these paths: `docs/adr/0031-repository-replacement-supersession-direction.md`, `ADR_INDEX.md`, `CHANGELOG.md`, `src/l9_constellation_topology/topology/claim_projection.py`, `src/l9_constellation_topology/topology/impact.py`, `tests/test_replaced_by_projection.py`, `tests/test_impact.py`.
2. SP-01: `tests/test_replaced_by_projection.py` asserts one `SUPERSEDES` edge whose source is the successor repository and whose target is the predecessor repository. The declaring artifact is evidence and is not an endpoint.
3. SP-02: `tests/test_replaced_by_projection.py` and `tests/test_impact.py` assert that an unobserved successor yields no `SUPERSEDES` edge and no traversable repository node, and that the claim remains with an unresolved disposition.
4. SP-03: `tests/test_replaced_by_projection.py` asserts that a repository-reference to a README artifact is not emitted, that artifact and work supersession stay on their current path, and that conflicting replacement declarations stay unprojected.
5. SP-04: the diff does not contain `tests/fixtures/semantic_assertion_repository`.
6. SP-05: `docs/adr/0031-repository-replacement-supersession-direction.md` is accepted and `ADR_INDEX.md` lists ADR 0031.
7. The stale L4 receipt from Claude Code session bootstrap was renewed by starting and executing this work from a clean work tree, and `make pr` has been run once from that work tree, with `PR_REMEDIATE=0` and `PR_BASE=origin/main`, so the `make pr` gates were open.
8. The SessionEnd hook has been run.
9. The worker has stood down: no further reads, searches, edits, commands, or tool calls.

The worker does not run pytest, ruff, `make sync`, `make test`, `make lint`, or `make validate`. Those commands are not the definition of done.

### Publication

Each Claude Code session bootstraps with a stale L4 receipt. The stale L4 receipt is renewed only by starting and executing this work from a clean work tree. That is what opens the `make pr` gates. Publishing from the bootstrapped tree leaves the receipt stale and the gates closed.

One publication act. From the governance root, with `WS` set to the clean work tree of `origin/main` `2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91` that holds the whitelist commit:

```bash
PR_BASE=origin/main PR_REMEDIATE=0 make -C "$HOME/.cursor-governance" pr WS=<that clean checkout>
```

`WS` is not the checkout whose HEAD is `80ca672722e7cbaa4ebbb26f40b95c139e18b015`. Do not pass `gh pr create`. Do not open a second pull request. Do not merge. Do not deploy. Do not publish to Graphiti or Neo4j. `autonomous_merge` stays `false`.

When that command returns, including when it returns nonzero, run the Claude Code SessionEnd hook once:

```bash
bash "$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh" --class observer session_end_close.py
```

Then stand down. A failing `make pr` is not a reason to edit, search, or run the command again.

### Hard stop outside the whitelist

From the first edit until stand-down, the only paths the worker may open, search, or edit are the seven paths in the definition of done. Every other path is a hard stop, including `tests/fixtures/semantic_assertion_repository`, `.l9/pipeline.yaml`, `.l9/publication-policy.yaml`, and `Quantum-L9/l9-meta-injector`.

The only commands are `git add` of those seven paths, `git commit` on the declared branch, the one `make pr` above, and the SessionEnd hook above. Looking around, fixing a file outside the seven, remediating a failed gate, and inspecting CI are forbidden before the pull request and after it. END.

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, run through **[@environment/program-execution](environment/program-execution/)** with autonomy as the subordinate orchestration plane — **[@autonomy](commands/autonomy.md)** / `l9-bounded-autonomy` under a Program lease. Do **not** free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to PE Task Cards + Phase-0 autonomy actions. Body is the binding contract.
> **File name:** `topology_s02_repository_replacement_direction_309f4721.plan.md`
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
  - commit_scoped_on_declared_branch
  - push_non_force_declared_branch
  - make_pr_once_with_remediate_0
  - run_session_end_hook_then_stand_down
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
  - remediate_until_green
  - inspect_ci_and_comments
  - wander_after_pull_request
  - fix_after_pull_request
  - look_around_after_pull_request
  - continue_after_end_session
  - gh_pr_create
  - second_make_pr
  - edit_or_read_outside_write_allow
  - run_pytest_ruff_make_lint_or_make_validate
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

**Stop / do not execute when:** `/coding-agent` mode is not `ACTIVE`; a path outside the seven `write_allow` files would be opened, searched, or edited; `make pr` has already been run. After that single `make pr` returns, run `bash "$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh" --class observer session_end_close.py` once, then stand down. Do not remediate. Do not look around. Do not fix any path outside the seven. END.

## Metadata

| Field | Value |
|-------|-------|
| plan_id | `plan.pe.topology_s02_repository_replacement_direction.v1` |
| name | Topology S02 repository replacement direction |
| overview | Repair Constellation Topology S02, defect D-06, on Quantum-L9/l9-constellation-topology while Meta Injector Wave 1 and Wave 2 run in the other repository. This is the only Topology slice whose charter dependency is S00 and which may develop alongside S01. S04 waits on S03. S07 waits on S05 and S06. The current _project_replaced_by comment already states that X replaced_by Y means Y supersedes X, and the edge is successor to claim.subject_id. On the frozen qualification packet that subject is the declaring README artifact and the successor is an unobserved repository-reference, so the edge is mixed-domain and resolution-aware impact can meet an entity that was never observed. Keep the successor-supersedes-predecessor direction. Point both ends at repositories when both are observed. When the successor is unobserved, emit no edge, keep the claim, and record an unresolved disposition. The declaring artifact stays evidence. Write the code and the tests. Do not run pytest, ruff, or make validate inside the task. Program Execution runs those commands. MEMORY_PREFETCH namespace l9-constellation-topology snapshot_digest 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945 checked_record_count 0 conflicts 0 policy_version memory-phase-lock/v2 state NO_HIT. |
| schema_version | `1.0.0` |
| status | `draft` — worker done means the seven-path diff, one `make pr`, the SessionEnd hook, then stand-down. U1 and U2 remain. |
| is_project | `false` |
| owner | program_owner |
| created_at | 2026-11-22T00:31:39+00:00 |
| updated_at | 2026-11-22T01:00:00+00:00 |
| depth | `deep` |
| estimate | One Topology slice |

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
| captured_at | `2026-11-22T00:31:39+00:00` |
| repository | `Quantum-L9/l9-constellation-topology` |
| workspace | `/Users/ib-mac/l9-constellation-topology` |
| branch | `main` |
| commit_sha | `80ca672722e7cbaa4ebbb26f40b95c139e18b015` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Repair Constellation Topology S02, defect D-06, on Quantum-L9/l9-constellation-topology while Meta Injector Wave 1 and Wave 2 run in the other repository. This is the only Topology slice whose charter dependency is S00 and which may develop alongside S01. S04 waits on S03. S07 waits on S05 and S06. The current _project_replaced_by comment already states that X replaced_by Y means Y supersedes X, and the edge is successor to claim.subject_id. On the frozen qualification packet that subject is the declaring README artifact and the successor is an unobserved repository-reference, so the edge is mixed-domain and resolution-aware impact can meet an entity that was never observed. Keep the successor-supersedes-predecessor direction. Point both ends at repositories when both are observed. When the successor is unobserved, emit no edge, keep the claim, and record an unresolved disposition. The declaring artifact stays evidence. Write the code and the tests. Do not run pytest, ruff, or make validate inside the task. Program Execution runs those commands. MEMORY_PREFETCH namespace l9-constellation-topology snapshot_digest 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945 checked_record_count 0 conflicts 0 policy_version memory-phase-lock/v2 state NO_HIT.

### Scope in

- S02 replacement projection and resolution-aware impact
- ADR 0031, ADR index, changelog
- projection tests and impact tests

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | Two observed repositories with a replaced_by declaration yield one SUPERSEDES edge whose source is the successor repository and whose target is the predecessor repository. The declaring artifact is evidence and is not an endpoint. | `test` | Definition of done item 2: `tests/test_replaced_by_projection.py` contains that assertion. The worker does not run it. | `true` |
| SP-02 | An unobserved successor yields no SUPERSEDES edge and no traversable repository node. The claim remains, with an explicit unresolved disposition. | `test` | Definition of done item 3: `tests/test_replaced_by_projection.py` and `tests/test_impact.py` contain that assertion. The worker does not run them. | `true` |
| SP-03 | A repository-reference to a README artifact is not emitted. Existing artifact and work supersession behavior stays intact. Conflicting replacement declarations stay unprojected. | `test` | Definition of done item 4: `tests/test_replaced_by_projection.py` contains that assertion. The worker does not run it. | `true` |
| SP-04 | The semantic assertion fixture README is not rewritten. The diff does not contain `tests/fixtures/semantic_assertion_repository`. | `diff` | Definition of done item 5. The worker does not run `make lint` or `make validate`. | `true` |
| SP-05 | ADR 0031 is accepted and listed in ADR_INDEX.md. | `file` | Definition of done item 6: `docs/adr/0031-repository-replacement-supersession-direction.md` and `ADR_INDEX.md`. | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.pe.topology_s02_repository_replacement_direction.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.pe.topology_s02_repository_replacement_direction.v1` |
| source_ref | `plan.pe.topology_s02_repository_replacement_direction.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.pe.topology_s02_repository_replacement_direction.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `git rev-parse origin/main in /Users/ib-mac/l9-constellation-topology` | origin/main is 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91 | `true` |
| P1 | pre-validation (status `passed`) | `git status and git rev-parse HEAD in the local Topology checkout` | HEAD is 80ca672722e7cbaa4ebbb26f40b95c139e18b015 with 546 staged deletions, and a later object lookup reported promisor corruption. This checkout is not the execution tree. | `true` |
| P2 | pre-validation (status `passed`) | `Read _project_replaced_by on origin/main` | The function emits SUPERSEDES from an unobserved repository-reference to claim.subject_id and records observed_in_constellation false. | `true` |
| P3 | pre-validation (status `passed`) | `Confirm .pre-commit-config.yaml is absent on origin/main` | origin/main has no .pre-commit-config.yaml. make lint and make validate are the gates. | `true` |
| P4 | pre-validation (status `passed`) | `plan_memory_prefetch.py and route_plan.py --risk high --evidence partial` | MEMORY_PREFETCH namespace l9-constellation-topology snapshot_digest 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945 checked_record_count 0 conflicts 0 policy_version memory-phase-lock/v2 state NO_HIT. Depth deep. | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `docs/adr/0031-repository-replacement-supersession-direction.md`, `ADR_INDEX.md`, `CHANGELOG.md`, `src/l9_constellation_topology/topology/claim_projection.py`, `src/l9_constellation_topology/topology/impact.py`, `tests/test_replaced_by_projection.py`, `tests/test_impact.py`
- **write_deny:** `tests/fixtures/semantic_assertion_repository`, `.l9/pipeline.yaml`, `.l9/publication-policy.yaml`, `Quantum-L9/l9-meta-injector`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `git add` of the seven `write_allow` paths, `git commit` on the declared branch, `PR_BASE=origin/main PR_REMEDIATE=0 make -C "$HOME/.cursor-governance" pr` once, `bash "$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh" --class observer session_end_close.py` once
- **deny:** `gh pr create`, a second `make pr`, `git push --force`, `git reset --hard`, admin merge, committing secrets, `pytest`, `ruff`, `make sync`, `make test`, `make lint`, `make validate`, `.pre-commit-config.yaml`, any command whose target is outside the seven paths

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `pypi.org`, `files.pythonhosted.org` |

### Secrets

| Field | Value |
|-------|-------|
| access | `none` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- Successor supersedes predecessor when both repositories are observed
- An unobserved successor is not fabricated and is not traversed
- The declaring artifact is evidence, not an endpoint
- Artifact and work supersession stays on its current path
- autonomous_merge stays false

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/adr/0031-repository-replacement-supersession-direction.md ADR_INDEX.md CHANGELOG.md src/l9_constellation_topology/topology/claim_projection.py src/l9_constellation_topology/topology/impact.py tests/test_replaced_by_projection.py tests/test_impact.py` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `runtime` | `Successor supersedes predecessor when both repositories are observed`, `An unobserved successor is not fabricated and is not traversed`, `The declaring artifact is evidence, not an endpoint`, `Artifact and work supersession stays on its current path`, `autonomous_merge stays false` | `tests/fixtures/semantic_assertion_repository`, `.l9/pipeline.yaml`, `.l9/publication-policy.yaml`, `Quantum-L9/l9-meta-injector` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.pe.topology_s02_repository_replacement_direction.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.pe.topology_s02_repository_replacement_direction.v1` |
| source_execution_ref | `plan.pe.topology_s02_repository_replacement_direction.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (projection tests show the two-repository direction and the withheld unobserved successor, and make validate passed under Program Execution) → Stop and revert the S02 commit |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Revert the S02 commit on the Topology branch. Meta Injector campaigns stay on their own branch. Do not publish. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `make sync`
- re-run `make test`
- re-run `make lint`
- re-run `make validate`
- re-run `.pre-commit-config.yaml`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 1 todo(s) |
| uncertainty | `medium` — 2 unknown(s), 0 blocking |
| blast_radius | `high` — Every repository.replaced_by projection changes. Packets that stored the inverted edge change their graph payload. Work and artifact supersession stays. Meta Injector files stay untouched, so this branch does not collide with Wave 1 or Wave 2. |
| architectural_boundaries_crossed | `claim projection edge direction`, `resolution-aware impact` |
| external_systems_touched | `pypi.org` |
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.pe.topology_s02_repository_replacement_direction.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.pe.topology_s02_repository_replacement_direction.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Activate /coding-agent before the first edit and read the admitted views. If mode is not ACTIVE, stop. Ignore kernel_pass stamps, unbound template placeholders, and repeated MEMORY_PREFETCH text; they are not tasks. Write the code and the tests. Do not run pytest, ruff, or make validate. Do not re-read the recovery charter. Do not write a ledger or a self-review. Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree, so the make pr gates will be open. The clean work tree is a clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91. If HEAD is 80ca672722e7cbaa4ebbb26f40b95c139e18b015 or the worktree contains the staged deletions, stop and name that fact. Do not commit those deletions. Accept ADR 0031. In src/l9_constellation_topology/topology/claim_projection.py keep the direction already stated in _project_replaced_by: the successor supersedes the predecessor. When both repositories are observed, the SUPERSEDES source is the successor repository and the target is the predecessor repository. The declaring artifact is recorded as evidence and is never an endpoint. When the successor is not an observed repository, emit no SUPERSEDES edge and no traversable node, keep the claim, and record an unresolved disposition. Do not invent the successor as an observed repository. Conflicting replacement declarations stay unprojected. Leave artifact and work supersession on its current path. In src/l9_constellation_topology/topology/impact.py, resolution-aware traversal does not walk an unobserved successor. Add tests for the two-repository direction, the unobserved successor, the refused artifact endpoint, and the unchanged work supersession. Do not edit tests/fixtures/semantic_assertion_repository. Update ADR_INDEX.md and CHANGELOG.md. Edit only the seven write_allow paths. Do not open, search, or edit any other path. When those files are committed on the clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91, run PR_BASE=origin/main PR_REMEDIATE=0 make -C "$HOME/.cursor-governance" pr WS=<that clean checkout> once. When that command returns, including when it returns nonzero, run bash "$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh" --class observer session_end_close.py once, then stand down. Do not remediate. Do not look around. Do not fix any path outside the seven. END. | program-execution controller | `high` | L | `[]` | `docs/adr/0031-repository-replacement-supersession-direction.md`, `ADR_INDEX.md`, `CHANGELOG.md`, `src/l9_constellation_topology/topology/claim_projection.py`, `src/l9_constellation_topology/topology/impact.py`, `tests/test_replaced_by_projection.py`, `tests/test_impact.py` |

**Critical path:** T1

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | Replacement edges are repository-to-repository in the successor-supersedes-predecessor direction, and unobserved successors stay unresolved | a later S04 campaign after Meta Injector S03 is accepted |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | projection tests show the two-repository direction and the withheld unobserved successor, and make validate passed under Program Execution | Stop and revert the S02 commit |

### Leverage

- **Ranked todos:** `T1`
- **Shared causes:** The projector treats the claim subject as the superseded entity and emits an unobserved successor
- **Deletions / consolidations:** Do not add a second replacement projector; Do not project S04 in this campaign

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| docs/adr/0031-repository-replacement-supersession-direction.md | `update` | `T1` | — |
| ADR_INDEX.md | `update` | `T1` | — |
| CHANGELOG.md | `update` | `T1` | — |
| AGENTS.md | `n_a` | — | No routing authority, packet schema, or CI topology change |
| .pre-commit-config.yaml | `n_a` | — | The file is absent on origin/main. make lint and make validate are the gates. |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | regression gate (no SP) | `quality_gate_evidence` | command | `make lint` | ruff check and ruff format --check exit 0 | `not_run` |
| E-V2 | regression gate (no SP) | `quality_gate_evidence` | command | `make validate` | compile, coverage, lint, type, contracts, workflows, architecture, readiness, generated checks, git integrity, determinism, hash locality, and build pass | `not_run` |
| E-V3 | regression gate (no SP) | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | Not applicable. The catalog is absent on origin/main. | `not_run` (not_applicable) |

**Worker proof:** SP-01 through SP-05 are proved by the whitelist files named in **Definition of done**. E-V1, E-V2, and E-V3 are not worker commands. The worker does not run them. A failing `make pr` is terminal.

## Stress and disconfirm

### Disconfirming cases

- Does an unobserved successor become a graph node that impact can traverse?
- Does the SUPERSEDES target remain the declaring README artifact?
- Does the slice reverse the edge so the predecessor is the source?
- Does the slice edit the fixture README so the declaration disappears?

### Assumption failure conditions

- The executor starts from the local checkout at 80ca672 and commits the staged deletions
- S04 is included before Meta Injector S03 is accepted
- Artifact and work supersession edges are rewritten by this slice

### Blast radius notes

- Every repository.replaced_by projection changes. Packets that stored the inverted edge change their graph payload. Work and artifact supersession stays. Meta Injector files stay untouched, so this branch does not collide with Wave 1 or Wave 2.

### Rollback constraints

- Revert the S02 commit on the Topology branch. Meta Injector campaigns stay on their own branch. Do not publish.

### Risks

| risk | mitigation |
|------|------------|
| The local Topology checkout is behind origin/main, has 546 staged deletions, and failed a promisor object lookup | Stop unless the worktree is a clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91. Do not commit the staged deletions. |
| A committed golden still expects the inverted edge | Update only the test fixture that asserts this projection. Leave tests/fixtures/semantic_assertion_repository byte-for-byte. |
| Running S04 in this same campaign would wait on an unlanded Meta Injector predicate | S04 stays out. This campaign is S02 only. |

## Out of scope

- S04 local-path resolution, which waits on Meta Injector S03
- S07 relationship projection, which waits on S05 and S06
- S12, S14, S16, S18, and S19
- Meta Injector predicate rewrites and pipeline extraction
- Rewriting tests/fixtures/semantic_assertion_repository to hide the declaration
- A second pull request, `gh pr create`, merge, deploy, Graphiti writes, and Neo4j writes
- Committing the staged deletions in the local checkout at 80ca672
- Filling `kernel_pass` stamps, template placeholders, or `MEMORY_PREFETCH` text
- Any open, search, or edit outside the seven `write_allow` paths
- Any action after `make pr` returns other than the SessionEnd hook and standing down: wandering, fixes, looking around, remediation, a second `make pr`, CI inspection
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.pe.topology_s02_repository_replacement_direction.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.pe.topology_s02_repository_replacement_direction.v1` |
| source_ref | `plan.pe.topology_s02_repository_replacement_direction.v1` |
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
  - the commit diff is limited to the seven `write_allow` paths
  - SP-01 through SP-05 hold in those files, as **Definition of done** states
  - `PR_BASE=origin/main PR_REMEDIATE=0 make -C "$HOME/.cursor-governance" pr` has returned once
  - `session_end_close.py` has been run once
  - the worker has stood down
  - out_of_scope respected (diff hygiene)
- **blocking_conditions:**
  - `preflight_blocked`
  - envelope breach
  - baseline drift
  - failed blocking property

### Evidence

- **required_evidence_refs:** E-V1, E-V2, E-V3
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3 are not worker commands. SP-01 through SP-05 are proved by the whitelist files in **Definition of done**.

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Which clean worktree will the operator use, given the checkout at /Users/ib-mac/l9-constellation-topology is not origin/main? — Execution stops until that worktree is a clean origin/main. The campaign files stay valid. | `accept_bounded` |
| `unknown` | U2 | Which committed golden encodes the old inverted SUPERSEDES edge? A golden outside the seven `write_allow` paths stays untouched. The worker stands down instead of editing it. | `accept_bounded` |
| `resolved` | SP-01 | proved by Definition of done item 2 | whitelist test file; the worker does not run it |
| `resolved` | SP-02 | proved by Definition of done item 3 | whitelist test files; the worker does not run them |
| `resolved` | SP-03 | proved by Definition of done item 4 | whitelist test file; the worker does not run it |
| `resolved` | SP-04 | proved by Definition of done item 5 | diff excludes the fixture |
| `resolved` | SP-05 | proved by Definition of done item 6 | ADR 0031 and ADR_INDEX.md |
| `resolved` | stop_reason | After the one `make pr` returns, run `session_end_close.py` and stand down. | worker terminal |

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
  plan_id: "plan.pe.topology_s02_repository_replacement_direction.v1"
  name: "Topology S02 repository replacement direction"
  overview: "Repair Constellation Topology S02, defect D-06, on Quantum-L9/l9-constellation-topology while Meta Injector Wave 1 and Wave 2 run in the other repository. This is the only Topology slice whose charter dependency is S00 and which may develop alongside S01. S04 waits on S03. S07 waits on S05 and S06. The current _project_replaced_by comment already states that X replaced_by Y means Y supersedes X, and the edge is successor to claim.subject_id. On the frozen qualification packet that subject is the declaring README artifact and the successor is an unobserved repository-reference, so the edge is mixed-domain and resolution-aware impact can meet an entity that was never observed. Keep the successor-supersedes-predecessor direction. Point both ends at repositories when both are observed. When the successor is unobserved, emit no edge, keep the claim, and record an unresolved disposition. The declaring artifact stays evidence. Write the code and the tests. Do not run pytest, ruff, or make validate inside the task. Program Execution runs those commands. MEMORY_PREFETCH namespace l9-constellation-topology snapshot_digest 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945 checked_record_count 0 conflicts 0 policy_version memory-phase-lock/v2 state NO_HIT."
  status: "draft"
  is_project: false
  owner: "program_owner"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/l9-constellation-topology"
  commit_sha: "80ca672722e7cbaa4ebbb26f40b95c139e18b015"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Repair Constellation Topology S02, defect D-06, on Quantum-L9/l9-constellation-topology while Meta Injector Wave 1 and Wave 2 run in the other repository. This is the only Topology slice whose charter dependency is S00 and which may develop alongside S01. S04 waits on S03. S07 waits on S05 and S06. The current _project_replaced_by comment already states that X replaced_by Y means Y supersedes X, and the edge is successor to claim.subject_id. On the frozen qualification packet that subject is the declaring README artifact and the successor is an unobserved repository-reference, so the edge is mixed-domain and resolution-aware impact can meet an entity that was never observed. Keep the successor-supersedes-predecessor direction. Point both ends at repositories when both are observed. When the successor is unobserved, emit no edge, keep the claim, and record an unresolved disposition. The declaring artifact stays evidence. Write the code and the tests. Do not run pytest, ruff, or make validate inside the task. Program Execution runs those commands. MEMORY_PREFETCH namespace l9-constellation-topology snapshot_digest 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945 checked_record_count 0 conflicts 0 policy_version memory-phase-lock/v2 state NO_HIT."
  success_properties:
    - id: "SP-01"
      property: "Two observed repositories with a replaced_by declaration yield one SUPERSEDES edge whose source is the successor repository and whose target is the predecessor repository. The declaring artifact is evidence and is not an endpoint."
      evidence_type: "test"
      proof: ["Definition of done item 2: tests/test_replaced_by_projection.py contains that assertion. The worker does not run it."]
      blocking: true
    - id: "SP-02"
      property: "An unobserved successor yields no SUPERSEDES edge and no traversable repository node. The claim remains, with an explicit unresolved disposition."
      evidence_type: "test"
      proof: ["Definition of done item 3: tests/test_replaced_by_projection.py and tests/test_impact.py contain that assertion. The worker does not run them."]
      blocking: true
    - id: "SP-03"
      property: "A repository-reference to a README artifact is not emitted. Existing artifact and work supersession behavior stays intact. Conflicting replacement declarations stay unprojected."
      evidence_type: "test"
      proof: ["Definition of done item 4: tests/test_replaced_by_projection.py contains that assertion. The worker does not run it."]
      blocking: true
    - id: "SP-04"
      property: "The semantic assertion fixture README is not rewritten. The diff does not contain tests/fixtures/semantic_assertion_repository."
      evidence_type: "diff"
      proof: ["Definition of done item 5. The worker does not run make lint or make validate."]
      blocking: true
    - id: "SP-05"
      property: "ADR 0031 is accepted and listed in ADR_INDEX.md."
      evidence_type: "file"
      proof: ["Definition of done item 6: docs/adr/0031-repository-replacement-supersession-direction.md and ADR_INDEX.md."]
      blocking: true
capability_preflight_ref: "preflight.plan.pe.topology_s02_repository_replacement_direction.v1"
execution_envelope:
  filesystem:
    write_allow: ["docs/adr/0031-repository-replacement-supersession-direction.md", "ADR_INDEX.md", "CHANGELOG.md", "src/l9_constellation_topology/topology/claim_projection.py", "src/l9_constellation_topology/topology/impact.py", "tests/test_replaced_by_projection.py", "tests/test_impact.py"]
    write_deny: ["tests/fixtures/semantic_assertion_repository", ".l9/pipeline.yaml", ".l9/publication-policy.yaml", "Quantum-L9/l9-meta-injector"]
  commands:
    allow: ["git add of the seven write_allow paths", "git commit on the declared branch", "PR_BASE=origin/main PR_REMEDIATE=0 make -C $HOME/.cursor-governance pr once", "bash $HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py once"]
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
rollback_contract_ref: "rollback.plan.pe.topology_s02_repository_replacement_direction.v1"
dependency_topology_ref: "dag.plan.pe.topology_s02_repository_replacement_direction.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3"]
stress_and_disconfirm:
  disconfirming_cases: ["Does an unobserved successor become a graph node that impact can traverse?", "Does the SUPERSEDES target remain the declaring README artifact?", "Does the slice reverse the edge so the predecessor is the source?", "Does the slice edit the fixture README so the declaration disappears?"]
  assumption_failure_conditions: ["The executor starts from the local checkout at 80ca672 and commits the staged deletions", "S04 is included before Meta Injector S03 is accepted", "Artifact and work supersession edges are rewritten by this slice"]
out_of_scope: ["S04 local-path resolution, which waits on Meta Injector S03", "S07 relationship projection, which waits on S05 and S06", "S12, S14, S16, S18, and S19", "Meta Injector predicate rewrites and pipeline extraction", "Rewriting tests/fixtures/semantic_assertion_repository to hide the declaration", "A second pull request, gh pr create, merge, deploy, Graphiti writes, and Neo4j writes", "Committing the staged deletions in the local checkout at 80ca672", "Filling kernel_pass stamps, template placeholders, or MEMORY_PREFETCH text", "Any open, search, or edit outside the seven write_allow paths", "Any action after make pr returns other than the SessionEnd hook and standing down"]
convergence_contract_ref: "conv.plan.pe.topology_s02_repository_replacement_direction.v1"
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
    content: "Activate /coding-agent before the first edit and read the admitted views. If mode is not ACTIVE, stop. Ignore kernel_pass stamps, unbound template placeholders, and repeated MEMORY_PREFETCH text; they are not tasks. Write the code and the tests. Do not run pytest, ruff, or make validate. Do not re-read the recovery charter. Do not write a ledger or a self-review. Each Claude Code session bootstraps with a stale L4 receipt. Renew that stale L4 receipt by starting and executing this work from a clean work tree, so the make pr gates will be open. The clean work tree is a clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91. If HEAD is 80ca672722e7cbaa4ebbb26f40b95c139e18b015 or the worktree contains the staged deletions, stop and name that fact. Do not commit those deletions. Accept ADR 0031. In src/l9_constellation_topology/topology/claim_projection.py keep the direction already stated in _project_replaced_by: the successor supersedes the predecessor. When both repositories are observed, the SUPERSEDES source is the successor repository and the target is the predecessor repository. The declaring artifact is recorded as evidence and is never an endpoint. When the successor is not an observed repository, emit no SUPERSEDES edge and no traversable node, keep the claim, and record an unresolved disposition. Do not invent the successor as an observed repository. Conflicting replacement declarations stay unprojected. Leave artifact and work supersession on its current path. In src/l9_constellation_topology/topology/impact.py, resolution-aware traversal does not walk an unobserved successor. Add tests for the two-repository direction, the unobserved successor, the refused artifact endpoint, and the unchanged work supersession. Do not edit tests/fixtures/semantic_assertion_repository. Update ADR_INDEX.md and CHANGELOG.md. Edit only the seven write_allow paths. Do not open, search, or edit any other path. When those files are committed on the clean checkout of origin/main 2c2c6286625c7c622b7dcfeb4b6f52c1b5e4eb91, run PR_BASE=origin/main PR_REMEDIATE=0 make -C \"$HOME/.cursor-governance\" pr WS=<that clean checkout> once. When that command returns, including when it returns nonzero, run bash \"$HOME/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh\" --class observer session_end_close.py once, then stand down. Do not remediate. Do not look around. Do not fix any path outside the seven. END."
    status: "pending"
```
