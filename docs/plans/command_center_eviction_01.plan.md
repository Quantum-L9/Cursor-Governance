---
name: "COMMAND-CENTER-EVICTION-01: move Command Center into Quantum-L9/l9-command-center"
overview: "Relocate the existing Command Center into its own private repository, deploy it independently to C2, point agents at it through the existing tool names, and then remove the original from Cursor-Governance, with no functional redesign."
todos:
  - id: T0
    content: "Read-only C2 probe before anything ships: dispatch l9-deploy Host Ops Read probes c2-docker-ps and c2-logs-containers. Record why the 4.0.1 container never answered, whether any cursor-governance container or collector is running on C2, which host ports are taken, and whether any snapshot exists on its volume. This is diagnosis only: no Cursor-Governance release or deploy is re-dispatched."
    status: pending
    phase: execute
    depends_on: []
  - id: T1
    content: "Extract from Cursor-Governance main at 74902eb into an l9-wip payload branch: ops/command_center to src/l9_command_center, web and scopes and the snapshot schema as package data, the five test modules, docs/command-center and the operator make targets. Copy first with import renames only, in its own commit, so the move is reviewable apart from the seam changes. Record the source SHA and per-file digests."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Cut the import seams. fleet: registry read by GET at a resolved .github commit through the existing budgeted client. foundation_releases, founder_decisions, agent_bindings, campaign_ledger, consumer_bindings: same content by GET at a resolved commit, same locators. cto_registry: port only the read half (find, parse, validate) against the published l9.cto-claims schema. session debt and handoffs: plain JSON read from an explicit path, otherwise unavailable. pr readiness: call pr_board's own CLI when a path is configured, otherwise unavailable with next proof. State: injected reader only, not_configured by default as hosted today. Remove sibling-directory and home-directory discovery."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Finish the standalone service using existing functions: unauthenticated /health returning status and version; authenticated GET /api/v1/status and /api/v1/read carrying the projections that live in the MCP tool module today; GET /api/v1/export for the daily and weekly brief. Keep the page, CSP, Host allow-list, token rule and GET-only refusal unchanged."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T4
    content: "Container and deployment contract: slim image with pinned uv and gh, numeric USER 10001:10001, no .github checkout and no session binding; an entrypoint that carries over the hourly collector loop and then serves. Contract: container-service, C2, Caddy hostname command-center.quantumaipartners.com, host port from T0, read-only root, one snapshot volume with a declared host directory owned by 10001, health version_field, Infisical project l9-command-center."
    status: pending
    phase: execute
    depends_on: [T0, T3]
  - id: T5
    content: "Prove standalone execution and parity. Run the suite and the image in a clean environment with no Cursor-Governance checkout, no ~/.cursor-governance and no sibling repositories. Replay one recorded GitHub fixture through old and new collectors at one fixed time and compare all six views; differences may only be the enumerated seam locators and limitations."
    status: pending
    phase: execute
    depends_on: [T4]
  - id: T6
    content: "Birth through the existing factory. Compile with make birth-payload, commit the contract on a separate bundle branch, run make new-repo locally with NO_REMOTE=1, then dispatch the same factory with make birth: private, CLASS non_constellation_python, RELEASE enroll. The dispatch runs make new-repo on a runner because a cloud session cannot create an organization repository. Read the receipt and birth-status; judge by them, not by the run colour."
    status: pending
    phase: execute
    depends_on: [T5]
  - id: T7
    content: "First repository PR: add the l9-release workflow in Cursor-Governance's tag-push form with a founder hold variable, the Core pin binding, a decision ledger with the birth coordinates, and an ADR recording ownership and the read-model rules. Its green required check earns BORN."
    status: pending
    phase: execute
    depends_on: [T6]
  - id: T8
    content: "Record the C2 budget for the new service as an additive ADR-0013 section in l9-deploy: 0.5 GB from the host line, checked against T0 and against measured use after go-live."
    status: pending
    phase: execute
    depends_on: [T0]
  - id: T9
    content: "Founder-only setup: Infisical project l9-command-center (prod) holding exactly L9_COMMAND_CENTER_TOKEN and GITHUB_TOKEN with the l9-deploy identity admitted; the same token under one name in the cursor-governance project for agents; a DNS-only A record for command-center.quantumaipartners.com to C2; then the hold variable, last."
    status: pending
    phase: execute
    depends_on: [T7]
  - id: T10
    content: "Release and deploy 0.1.0 through Core's release engine, l9-release and l9-deploy. Qualify live: /health version equals the tag, 401 without the token, all six views render, three hourly snapshots and one daily one, one digest across page, API and export. On a failed deploy, diagnose from logs first; no blind re-dispatch."
    status: pending
    phase: execute
    depends_on: [T8, T9]
  - id: T11
    content: "Switch consumers in Cursor-Governance. Replace the two tool handlers with a thin HTTPS client (fixed base URL, no redirects, bounded time and size, unavailable on failure) and repoint make cc-export at the remote API with the token bound in-process, so Cursor and Claude Code shells work even while the hosted governance MCP is down. Tool names and input schemas do not change."
    status: pending
    phase: execute
    depends_on: [T10]
  - id: T12
    content: "Evict the original: delete ops/command_center, its schema and application tests; remove the dashboard routes from the governance MCP, the collector block from the entrypoint, gh and the snapshot directory from the image, and the snapshot environment, volume and directory from the deployment contract. Update the affected container and MCP tests to assert absence. Leave Repo.mk untouched: its two Command Center lines keep pointing at the thin client targets and tests."
    status: pending
    phase: execute
    depends_on: [T11]
  - id: T13
    content: "Reconcile ownership documents: append an ADR-0062 amendment moving ownership and superseding the single-container text, an ADR-0061 note, the ARCHITECTURE.md row, the MCP template comment, a pointer from docs/command-center to the new repository, and a CHANGELOG entry."
    status: pending
    phase: execute
    depends_on: [T12]
  - id: T14
    content: "Measure before and after with one script: tracked files, runtime dependencies, image size, required-check duration, release duration and governance MCP startup. Report unchanged numbers as unchanged."
    status: pending
    phase: execute
    depends_on: [T12]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: COMMAND-CENTER-EVICTION-01: move Command Center into Quantum-L9/l9-command-center

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center_18e0debe.plan.md`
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
| plan_id | `plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| name | COMMAND-CENTER-EVICTION-01: move Command Center into Quantum-L9/l9-command-center |
| overview | Relocate the existing Command Center into its own private repository, deploy it independently to C2, point agents at it through the existing tool names, and then remove the original from Cursor-Governance, with no functional redesign. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2, U3, U4 |
| is_project | `false` |
| owner | l9.actor-registry/global@1#claude-code |
| created_at | 2026-12-22T12:49:29+00:00 |
| updated_at | 2026-12-22T12:49:29+00:00 |
| depth | `deep` |
| estimate | About 4 to 5 hours of my wall-clock time: roughly 2 hours is the hourly-refresh soak in T10 and most of the rest is CI, birth and deploy waits. Founder setup in T9 is not included. |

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
| captured_at | `2026-12-22T12:49:29+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/home/user/Cursor-Governance` |
| branch | `claude-code-web/clever-edison-ce8dq4` |
| commit_sha | `74902eb83b3ee3593d5635060003fcf1830a9225` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Relocate the existing Command Center into its own private repository, deploy it independently to C2, point agents at it through the existing tool names, and then remove the original from Cursor-Governance, with no functional redesign.

### Scope in

- Extraction, birth, deployment and qualification of Quantum-L9/l9-command-center
- Thin remote client behind command_center_status, command_center_read and make cc-export
- Removal of the original application from Cursor-Governance
- ADR, architecture and C2 budget records
- Before and after measurements

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1 the new service runs and passes its suite with no Cursor-Governance checkout present (hard gate before birth) | `quality_gate` | V1: `python -m pytest -q tests/test_standalone.py` → passes in a container with no governance checkout | `true` |
| SP-02 | V2 old and new collectors produce the same six views from one recorded input, apart from the enumerated seam locators | `quality_gate` | V2: `python -m pytest -q tests/test_parity.py` → six views equal apart from enumerated locators | `true` |
| SP-03 | V3 l9-command-center is BORN through l9-repo-template with a valid birth receipt | `quality_gate` | V3: `make birth-status REPO=l9-command-center` → BORN | `true` |
| SP-04 | V4 C2 serves the released version over HTTPS and refuses unauthenticated reads | `quality_gate` | V4: `curl -fsS https://command-center.quantumaipartners.com/health` → 200 with the released version, and 401 on /api/snapshot without a token | `true` |
| SP-05 | V5 hourly refresh is live, and page, API, export and agent tools report one digest | `quality_gate` | V5: `make cc-export WINDOW=1h FORMAT=json` → digest equals the page, API and tool digest across three hourly refreshes | `true` |
| SP-06 | V6 Cursor-Governance holds no collector, dashboard, snapshot store or Command Center deployment configuration | `quality_gate` | V6: `git grep -n ops.command_center -- ops environment tests Dockerfile .l9` → no match | `true` |
| SP-07 | V7 the remaining governance MCP and container suites pass | `quality_gate` | V7: `python -m pytest -q tests/ops/container environment/agents/adapters/manus/tests tests/ops/command_center` → all pass | `true` |
| SP-08 | V8 .pre-commit-config.yaml hooks pass through each repository's publish gate | `quality_gate` | V8: `pre-commit run --config .pre-commit-config.yaml --files <changed files>, run by make pr` → publish gate passes and the PR URL is shown | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| source_ref | `plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `Bind workspace Cursor-Governance at origin/main 74902eb, clean tree, coding-agent mode ACTIVE` | source SHA pinned and projection ADMITTED_AND_CURRENT | `true` |
| P1 | pre-validation (status `passed`) | `Run the existing Command Center and tool suites in place` | baseline green (observed 105 passed) | `true` |
| P2 | pre-validation (status `failed`) | `Run the application outside the checkout to expose real coupling` | standalone import succeeds (observed: cli, collect and fleet fail on org_dotgithub; 4 of 5 test modules fail to collect) | `true` |
| P3 | pre-validation (status `passed`) | `Confirm the name is free and the factory and l9-wip are reachable` | no l9-command-center in the organization list; both repositories cloned | `true` |
| P4 | pre-validation (status `failed`) | `Check production state of the current Command Center on C2` | a live snapshot to preserve (observed: deploys 51022289937 and 51056984557 both failed and the hostname answers 502) | `true` |
| P5 | pre-validation (status `passed`) | `Name the hook catalog .pre-commit-config.yaml and check open PR overlap` | PR 2291 touches Repo.mk, which this plan does not edit | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `environment/agents/adapters/manus/tools/command_center.py`, `environment/agents/adapters/manus/tests/test_tools_command_center.py`, `ops/make/command-center.mk`, `tests/ops/command_center/test_remote_client.py`, `ops/command_center/`, `schemas/command-center/`, `tests/ops/command_center/`, `environment/agents/adapters/manus/mcp_server.py`, `environment/agents/adapters/manus/contracts/tools.v1.yaml`, `environment/agents/adapters/manus/tests/test_mcp_server.py`, `ops/container/entrypoint.sh`, `Dockerfile`, `.l9/deployment.yaml`, `tests/ops/container/test_entrypoint.py`, `tests/ops/container/test_release_declarations.py`, `docs/decisions/ADR-0062-founder-command-center-read-model.md`, `docs/decisions/ADR-0061-cursor-governance-release-and-c2-deployment.md`, `ARCHITECTURE.md`, `docs/command-center/README.md`, `environment/agents/adapters/claude-code/mcp.template.json`, `CHANGELOG.md`, `docs/command-center/eviction-measurements.md`
- **write_deny:** `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/`
- **delete_allow:** `ops/command_center/`, `schemas/command-center/`, `tests/ops/command_center/`, `environment/agents/adapters/manus/mcp_server.py`, `environment/agents/adapters/manus/contracts/tools.v1.yaml`, `environment/agents/adapters/manus/tests/test_mcp_server.py`, `ops/container/entrypoint.sh`, `Dockerfile`, `.l9/deployment.yaml`, `tests/ops/container/test_entrypoint.py`, `tests/ops/container/test_release_declarations.py`

### Commands

- **allow:** `python -m pytest -q tests/ops/container environment/agents/adapters/manus/tests tests/ops/command_center`, `PR_REMEDIATE=0 make pr`, `python -m pytest -q tests/test_standalone.py`, `python -m pytest -q tests/test_parity.py`, `make birth-status REPO=l9-command-center`, `curl -fsS https://command-center.quantumaipartners.com/health`, `make cc-export WINDOW=1h FORMAT=json`, `git grep -n ops.command_center -- ops environment tests Dockerfile .l9`, `pre-commit run --config .pre-commit-config.yaml --files <changed files>, run by make pr`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `bounded_external_write` |
| allowed_services | `github.com`, `ghcr.io`, `pypi.org`, `command-center.quantumaipartners.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `runtime_injected_only` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- l9.command-center-snapshot.v1 schema and digest rules
- command_center_status and command_center_read names and input schemas
- ADR-0062 read-model and truth rules
- GET-only collection

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T0 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/plans/command_center_eviction_01.plan.md` | `false` |
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/ Quantum-L9/l9-wip:l9-command-center/tests/ Quantum-L9/l9-wip:l9-command-center/docs/ Quantum-L9/l9-wip:l9-command-center/pyproject.toml Quantum-L9/l9-wip:l9-command-center/.l9/architecture.yaml Quantum-L9/l9-wip:l9-command-center/Repo.mk` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/fleet.py Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/collect.py Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/receipts_source.py Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/snapshot.py Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/cto_registry.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/server.py Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/agent_api.py Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/cli.py` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-wip:l9-command-center/Dockerfile Quantum-L9/l9-wip:l9-command-center/ops/entrypoint.sh Quantum-L9/l9-wip:l9-command-center/.l9/deployment.yaml` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-wip:l9-command-center/tests/test_standalone.py Quantum-L9/l9-wip:l9-command-center/tests/test_parity.py Quantum-L9/l9-wip:l9-command-center/tests/fixtures/parity/` | `false` |
| T6 | `filesystem_mutation` | `non_idempotent` | `manual_only` | `git restore -- Quantum-L9/l9-wip:birth/l9-command-center.payload.json Quantum-L9/l9-command-center:.l9/birth-receipt.json` | `true` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-command-center:.github/workflows/l9-release.yml Quantum-L9/l9-command-center:.l9/bindings.yaml Quantum-L9/l9-command-center:docs/DECISIONS.md Quantum-L9/l9-command-center:docs/decisions/` | `false` |
| T8 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-deploy:docs/adr/0013-two-host-topology-and-security-baseline.md` | `false` |
| T9 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-command-center:docs/runbooks/go-live.md` | `false` |
| T10 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- Quantum-L9/l9-command-center:CHANGELOG.md Quantum-L9/l9-command-center:docs/evidence/go-live.md` | `false` |
| T11 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- environment/agents/adapters/manus/tools/command_center.py environment/agents/adapters/manus/tests/test_tools_command_center.py ops/make/command-center.mk tests/ops/command_center/test_remote_client.py` | `false` |
| T12 | `destructive_filesystem_mutation` | `unsafe_blind_repeat` | `manual_only` | `git restore -- ops/command_center/ schemas/command-center/ tests/ops/command_center/ environment/agents/adapters/manus/mcp_server.py environment/agents/adapters/manus/contracts/tools.v1.yaml environment/agents/adapters/manus/tests/test_mcp_server.py ops/container/entrypoint.sh Dockerfile .l9/deployment.yaml tests/ops/container/test_entrypoint.py tests/ops/container/test_release_declarations.py` | `false` |
| T13 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/decisions/ADR-0062-founder-command-center-read-model.md docs/decisions/ADR-0061-cursor-governance-release-and-c2-deployment.md ARCHITECTURE.md docs/command-center/README.md environment/agents/adapters/claude-code/mcp.template.json CHANGELOG.md` | `false` |
| T14 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- docs/command-center/eviction-measurements.md` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T0 | `docs/plans` | `ops` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T1 | `Quantum-L9/l9-wip:l9-command-center` | `runtime` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T2 | `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center` | `runtime` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T3 | `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center` | `runtime` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T4 | `Quantum-L9/l9-wip:l9-command-center` | `ops` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T5 | `Quantum-L9/l9-wip:l9-command-center/tests` | `assurance` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T6 | `Quantum-L9` | `external_system` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T7 | `Quantum-L9` | `ops` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T8 | `Quantum-L9/l9-deploy:docs/adr` | `docs` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T9 | `Quantum-L9/l9-command-center:docs/runbooks` | `external_system` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T10 | `Quantum-L9` | `external_system` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T11 | `repository root` | `control_plane` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T12 | `repository root` | `control_plane` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T13 | `repository root` | `docs` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |
| T14 | `docs/command-center` | `assurance` | `l9.command-center-snapshot.v1 schema and digest rules`, `command_center_status and command_center_read names and input schemas`, `ADR-0062 read-model and truth rules`, `GET-only collection` | `Repo.mk`, `Makefile`, `AGENTS.md`, `CANONICAL_LAW.md`, `pyproject.toml`, `ops/autonomy/`, `ops/memory/`, `generated/governance/` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| source_execution_ref | `plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `true` |
| trigger_conditions | C1 fails (V1 and V2 pass from a clean container) → Do not birth; fix the remaining seam in l9-wip; C2 fails (birth-status BORN and a valid receipt) → Preserve the repository, run MODE=reactivate; never delete it; C3 fails (Founder sets the hold variable, which authorizes the first production deploy) → Release stays held; all other work continues; C4 fails (V4 and V5 recorded from live endpoints) → Keep the original in place; report the failing step and logs; C5 fails (Same digest from Cursor and Claude Code) → Revert the client PR; eviction does not start |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | Before T11 nothing in Cursor-Governance has changed. T11 and T12 are separate PRs, each revertible. l9-deploy has no earlier version to restore on the first deploy, so a failed first deploy is stopped, not rolled back. A born repository is preserved, never deleted. |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- T6: Birth through the existing factory. Compile with make birth-payload, commit the contract on a separate bundle branch, run make new-repo locally with NO_REMOTE=1, then dispatch the same factory with make birth: private, CLASS non_constellation_python, RELEASE enroll. The dispatch runs make new-repo on a runner because a cloud session cannot create an organization repository. Read the receipt and birth-status; judge by them, not by the run colour.

### Rollback verification

- re-run `python -m pytest -q tests/ops/container environment/agents/adapters/manus/tests tests/ops/command_center`
- re-run `PR_REMEDIATE=0 make pr`
- re-run `python -m pytest -q tests/test_standalone.py`
- re-run `python -m pytest -q tests/test_parity.py`
- re-run `make birth-status REPO=l9-command-center`
- re-run `curl -fsS https://command-center.quantumaipartners.com/health`
- re-run `make cc-export WINDOW=1h FORMAT=json`
- re-run `git grep -n ops.command_center -- ops environment tests Dockerfile .l9`
- re-run `pre-commit run --config .pre-commit-config.yaml --files <changed files>, run by make pr`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `critical` — highest todo risk across 15 todo(s) |
| uncertainty | `medium` — 4 unknown(s), 0 blocking |
| blast_radius | `critical` — One new repository and one new C2 service; two Cursor-Governance PRs touching the MCP server, image and deployment contract; one additive l9-deploy record. Gate, State, Memory and CI are untouched. |
| architectural_boundaries_crossed | `governance runtime to standalone service`, `in-process import to authenticated HTTPS read`, `shared release to independent release` |
| external_systems_touched | `GitHub`, `GHCR`, `l9-deploy and C2`, `Infisical`, `DNS` |
| migration_required | `true` |
| unknown_dependency_count | `4` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Activated — irreversible todo(s): T6.

- **gates (ordered):**
  1. human approval recorded for T6 before any of them runs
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
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T0 | Read-only C2 probe before anything ships: dispatch l9-deploy Host Ops Read probes c2-docker-ps and c2-logs-containers. Record why the 4.0.1 container never answered, whether any cursor-governance container or collector is running on C2, which host ports are taken, and whether any snapshot exists on its volume. This is diagnosis only: no Cursor-Governance release or deploy is re-dispatched. | Cursor Build agent | `low` | S | `[]` | `docs/plans/command_center_eviction_01.plan.md` |
| T1 | Extract from Cursor-Governance main at 74902eb into an l9-wip payload branch: ops/command_center to src/l9_command_center, web and scopes and the snapshot schema as package data, the five test modules, docs/command-center and the operator make targets. Copy first with import renames only, in its own commit, so the move is reviewable apart from the seam changes. Record the source SHA and per-file digests. | Cursor Build agent | `medium` | M | `[]` | `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/`, `Quantum-L9/l9-wip:l9-command-center/tests/`, `Quantum-L9/l9-wip:l9-command-center/docs/`, `Quantum-L9/l9-wip:l9-command-center/pyproject.toml`, `Quantum-L9/l9-wip:l9-command-center/.l9/architecture.yaml`, `Quantum-L9/l9-wip:l9-command-center/Repo.mk` |
| T2 | Cut the import seams. fleet: registry read by GET at a resolved .github commit through the existing budgeted client. foundation_releases, founder_decisions, agent_bindings, campaign_ledger, consumer_bindings: same content by GET at a resolved commit, same locators. cto_registry: port only the read half (find, parse, validate) against the published l9.cto-claims schema. session debt and handoffs: plain JSON read from an explicit path, otherwise unavailable. pr readiness: call pr_board's own CLI when a path is configured, otherwise unavailable with next proof. State: injected reader only, not_configured by default as hosted today. Remove sibling-directory and home-directory discovery. | Cursor Build agent | `high` | L | `[T1]` | `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/fleet.py`, `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/collect.py`, `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/receipts_source.py`, `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/snapshot.py`, `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/cto_registry.py` |
| T3 | Finish the standalone service using existing functions: unauthenticated /health returning status and version; authenticated GET /api/v1/status and /api/v1/read carrying the projections that live in the MCP tool module today; GET /api/v1/export for the daily and weekly brief. Keep the page, CSP, Host allow-list, token rule and GET-only refusal unchanged. | Cursor Build agent | `medium` | M | `[T2]` | `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/server.py`, `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/agent_api.py`, `Quantum-L9/l9-wip:l9-command-center/src/l9_command_center/cli.py` |
| T4 | Container and deployment contract: slim image with pinned uv and gh, numeric USER 10001:10001, no .github checkout and no session binding; an entrypoint that carries over the hourly collector loop and then serves. Contract: container-service, C2, Caddy hostname command-center.quantumaipartners.com, host port from T0, read-only root, one snapshot volume with a declared host directory owned by 10001, health version_field, Infisical project l9-command-center. | Cursor Build agent | `high` | M | `[T0, T3]` | `Quantum-L9/l9-wip:l9-command-center/Dockerfile`, `Quantum-L9/l9-wip:l9-command-center/ops/entrypoint.sh`, `Quantum-L9/l9-wip:l9-command-center/.l9/deployment.yaml` |
| T5 | Prove standalone execution and parity. Run the suite and the image in a clean environment with no Cursor-Governance checkout, no ~/.cursor-governance and no sibling repositories. Replay one recorded GitHub fixture through old and new collectors at one fixed time and compare all six views; differences may only be the enumerated seam locators and limitations. | Cursor Build agent | `high` | M | `[T4]` | `Quantum-L9/l9-wip:l9-command-center/tests/test_standalone.py`, `Quantum-L9/l9-wip:l9-command-center/tests/test_parity.py`, `Quantum-L9/l9-wip:l9-command-center/tests/fixtures/parity/` |
| T6 | Birth through the existing factory. Compile with make birth-payload, commit the contract on a separate bundle branch, run make new-repo locally with NO_REMOTE=1, then dispatch the same factory with make birth: private, CLASS non_constellation_python, RELEASE enroll. The dispatch runs make new-repo on a runner because a cloud session cannot create an organization repository. Read the receipt and birth-status; judge by them, not by the run colour. | Cursor Build agent | `irreversible` | M | `[T5]` | `Quantum-L9/l9-wip:birth/l9-command-center.payload.json`, `Quantum-L9/l9-command-center:.l9/birth-receipt.json` |
| T7 | First repository PR: add the l9-release workflow in Cursor-Governance's tag-push form with a founder hold variable, the Core pin binding, a decision ledger with the birth coordinates, and an ADR recording ownership and the read-model rules. Its green required check earns BORN. | Cursor Build agent | `medium` | S | `[T6]` | `Quantum-L9/l9-command-center:.github/workflows/l9-release.yml`, `Quantum-L9/l9-command-center:.l9/bindings.yaml`, `Quantum-L9/l9-command-center:docs/DECISIONS.md`, `Quantum-L9/l9-command-center:docs/decisions/` |
| T8 | Record the C2 budget for the new service as an additive ADR-0013 section in l9-deploy: 0.5 GB from the host line, checked against T0 and against measured use after go-live. | Cursor Build agent | `low` | S | `[T0]` | `Quantum-L9/l9-deploy:docs/adr/0013-two-host-topology-and-security-baseline.md` |
| T9 | Founder-only setup: Infisical project l9-command-center (prod) holding exactly L9_COMMAND_CENTER_TOKEN and GITHUB_TOKEN with the l9-deploy identity admitted; the same token under one name in the cursor-governance project for agents; a DNS-only A record for command-center.quantumaipartners.com to C2; then the hold variable, last. | Cursor Build agent | `medium` | S | `[T7]` | `Quantum-L9/l9-command-center:docs/runbooks/go-live.md` |
| T10 | Release and deploy 0.1.0 through Core's release engine, l9-release and l9-deploy. Qualify live: /health version equals the tag, 401 without the token, all six views render, three hourly snapshots and one daily one, one digest across page, API and export. On a failed deploy, diagnose from logs first; no blind re-dispatch. | Cursor Build agent | `high` | M | `[T8, T9]` | `Quantum-L9/l9-command-center:CHANGELOG.md`, `Quantum-L9/l9-command-center:docs/evidence/go-live.md` |
| T11 | Switch consumers in Cursor-Governance. Replace the two tool handlers with a thin HTTPS client (fixed base URL, no redirects, bounded time and size, unavailable on failure) and repoint make cc-export at the remote API with the token bound in-process, so Cursor and Claude Code shells work even while the hosted governance MCP is down. Tool names and input schemas do not change. | Cursor Build agent | `medium` | M | `[T10]` | `environment/agents/adapters/manus/tools/command_center.py`, `environment/agents/adapters/manus/tests/test_tools_command_center.py`, `ops/make/command-center.mk`, `tests/ops/command_center/test_remote_client.py` |
| T12 | Evict the original: delete ops/command_center, its schema and application tests; remove the dashboard routes from the governance MCP, the collector block from the entrypoint, gh and the snapshot directory from the image, and the snapshot environment, volume and directory from the deployment contract. Update the affected container and MCP tests to assert absence. Leave Repo.mk untouched: its two Command Center lines keep pointing at the thin client targets and tests. | Cursor Build agent | `high` | M | `[T11]` | `ops/command_center/`, `schemas/command-center/`, `tests/ops/command_center/`, `environment/agents/adapters/manus/mcp_server.py`, `environment/agents/adapters/manus/contracts/tools.v1.yaml`, `environment/agents/adapters/manus/tests/test_mcp_server.py`, `ops/container/entrypoint.sh`, `Dockerfile`, `.l9/deployment.yaml`, `tests/ops/container/test_entrypoint.py`, `tests/ops/container/test_release_declarations.py` |
| T13 | Reconcile ownership documents: append an ADR-0062 amendment moving ownership and superseding the single-container text, an ADR-0061 note, the ARCHITECTURE.md row, the MCP template comment, a pointer from docs/command-center to the new repository, and a CHANGELOG entry. | Cursor Build agent | `low` | S | `[T12]` | `docs/decisions/ADR-0062-founder-command-center-read-model.md`, `docs/decisions/ADR-0061-cursor-governance-release-and-c2-deployment.md`, `ARCHITECTURE.md`, `docs/command-center/README.md`, `environment/agents/adapters/claude-code/mcp.template.json`, `CHANGELOG.md` |
| T14 | Measure before and after with one script: tracked files, runtime dependencies, image size, required-check duration, release duration and governance MCP startup. Report unchanged numbers as unchanged. | Cursor Build agent | `low` | S | `[T12]` | `docs/command-center/eviction-measurements.md` |

**Critical path:** T1 → T2 → T3 → T4 → T5 → T6 → T7 → T9 → T10 → T11 → T12 → T13

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | Standalone and parity proven in l9-wip | birth |
| M2 | Repository BORN and release-enrolled | founder setup and first release |
| M3 | Live on C2 with hourly refresh qualified | consumer switch |
| M4 | Consumers on the new service | eviction |
| M5 | Original removed, documents reconciled, deltas measured | done |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | T5 | V1 and V2 pass from a clean container | Do not birth; fix the remaining seam in l9-wip |
| C2 | T7 | birth-status BORN and a valid receipt | Preserve the repository, run MODE=reactivate; never delete it |
| C3 | T9 | Founder sets the hold variable, which authorizes the first production deploy | Release stays held; all other work continues |
| C4 | T10 | V4 and V5 recorded from live endpoints | Keep the original in place; report the failing step and logs |
| C5 | T11 | Same digest from Cursor and Claude Code | Revert the client PR; eviction does not start |

### Leverage

- **Ranked todos:** `T2`, `T1`, `T5`, `T3`, `T4`, `T6`, `T10`, `T12`, `T11`, `T7`, `T9`, `T0`, `T13`, `T8`, `T14`
- **Shared causes:** application ownership sits in the governance runtime; the application reads the governance checkout instead of a published interface
- **Deletions / consolidations:** About 5,400 lines under ops/command_center leave Cursor-Governance, plus their schema and tests; gh, the snapshot volume and the collector leave the governance image; The projections move server-side, so there is one implementation instead of one per consumer

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| ARCHITECTURE.md | `update` | `T13` | managed file; the ops/command_center row changes owner |
| CHANGELOG.md | `update` | `T13` | managed file |
| Repo.mk | `n_a` | — | additive_only; its existing include and test path stay valid because the thin client keeps both locations |
| AGENTS.md, CANONICAL_LAW.md, Makefile, pyproject.toml | `n_a` | — | additive_only and no Command Center content or exclusive dependency to remove |
| ADR-0062 and ADR-0061 | `update` | `T13` | ownership and single-container decisions are superseded by amendment |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python -m pytest -q tests/test_standalone.py` | passes in a container with no governance checkout | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python -m pytest -q tests/test_parity.py` | six views equal apart from enumerated locators | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `make birth-status REPO=l9-command-center` | BORN | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `curl -fsS https://command-center.quantumaipartners.com/health` | 200 with the released version, and 401 on /api/snapshot without a token | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `make cc-export WINDOW=1h FORMAT=json` | digest equals the page, API and tool digest across three hourly refreshes | `not_run` |
| E-V6 | SP-06 | `quality_gate_evidence` | command | `git grep -n ops.command_center -- ops environment tests Dockerfile .l9` | no match | `not_run` |
| E-V7 | SP-07 | `quality_gate_evidence` | command | `python -m pytest -q tests/ops/container environment/agents/adapters/manus/tests tests/ops/command_center` | all pass | `not_run` |
| E-V8 | SP-08 | `quality_gate_evidence` | command | `pre-commit run --config .pre-commit-config.yaml --files <changed files>, run by make pr` | publish gate passes and the PR URL is shown | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Does the new service still need Cursor-Governance to run? Today yes: five governance modules plus three on-disk reads. T2 removes them and T5 is the gate.
- Is there production history to preserve? Not observed: it never became healthy on C2. T0 checks the volume; valid snapshots found there or on the founder's workstation are copied and re-verified.
- Does Feedback Gateway prove the C2 path? It proves birth. No L9 Release run was found for it, and its hostname fails TLS from here. The proven C2 deploy precedent is l9-state.
- Can agents consume it while the hosted governance MCP is down? Not through the MCP tools. The repointed make target covers both hosts until that server is live.
- Does deleting this contradict the founder's keep-it-for-now rule of 2026-12-21? This request names the deletion explicitly and wins for these files only.

### Assumption failure conditions

- The 4.0.1 startup failure is caused by C2 or l9-deploy rather than by the governance image
- A cursor-governance container on C2 is already collecting
- GitHub reads for the .github and Cursor-Governance files exceed the existing 4000-request budget

### Blast radius notes

- One new repository and one new C2 service; two Cursor-Governance PRs touching the MCP server, image and deployment contract; one additive l9-deploy record. Gate, State, Memory and CI are untouched.

### Rollback constraints

- Before T11 nothing in Cursor-Governance has changed. T11 and T12 are separate PRs, each revertible. l9-deploy has no earlier version to restore on the first deploy, so a failed first deploy is stopped, not rolled back. A born repository is preserved, never deleted.

### Risks

| risk | mitigation |
|------|------------|
| Nominal independence: the new repository still needs the governance checkout | T5 hard gate: import guard plus a run with no checkout or sibling repositories present |
| Foundation, agent and campaign panels silently lose data when disk reads become API reads | Six-view parity replay; any unreadable source shows unavailable, never zero |
| First C2 deploy fails as both governance deploys did | T0 reads the logs first; T4 boots the image under the rendered C2 settings before release |
| Dashboard exposes private repository data | Private repository, dedicated read-only bearer token, fail-closed non-loopback bind; the governance token is not reused |
| Two collectors run at once | T0 checks C2; the hold variable is set only when no other collector runs |
| Birth dispatch reports failure although the repository was born, as with run 50538408196 | Judge by birth-status and the receipt, and reactivate rather than re-birth |

## Out of scope

- New views, metrics, dashboard redesign or new frameworks
- Gate node registration, Gate SDK or a CTO swarm
- Any Cursor-Governance release or C2 redeploy, and any repair of the 4.0.x hosted governance MCP
- New State, billing or intelligence sources that are unavailable today
- L9-Ops-MCP work
- Merging the Quantum-L9/.github registry PR, which stays with the founder
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
| source_ref | `plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1` |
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

- **required_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6, E-V7, E-V8
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6, E-V7, E-V8

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Why did the 4.0.1 container never answer on C2? — Decides whether the new service shares the fault | `probe` |
| `unknown` | U2 | Are there valid snapshots on the C2 volume or the founder's workstation? — Decides whether T10 includes a history copy | `probe` |
| `unknown` | U3 | Which credential authenticates readers? — Default chosen: a dedicated L9_COMMAND_CENTER_TOKEN, because reusing the governance bearer would let a Command Center compromise reach the governance MCP | `accept_bounded` |
| `unknown` | U4 | What are the governance image size and MCP startup time today? — Baselines for T14; does not block the move | `accept_bounded` |
| `open_blocker` | stop_reason | Plan complete. T0 to T8 can start on Build; T10 onward waits for the founder steps in T9. | planning convergence `partial` |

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
  plan_id: "plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1"
  name: "COMMAND-CENTER-EVICTION-01: move Command Center into Quantum-L9/l9-command-center"
  overview: "Relocate the existing Command Center into its own private repository, deploy it independently to C2, point agents at it through the existing tool names, and then remove the original from Cursor-Governance, with no functional redesign."
  status: "draft"
  is_project: false
  owner: "l9.actor-registry/global@1#claude-code"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/Cursor-Governance"
  commit_sha: "74902eb83b3ee3593d5635060003fcf1830a9225"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Relocate the existing Command Center into its own private repository, deploy it independently to C2, point agents at it through the existing tool names, and then remove the original from Cursor-Governance, with no functional redesign."
  success_properties:
    - id: "SP-01"
      property: "V1 the new service runs and passes its suite with no Cursor-Governance checkout present (hard gate before birth)"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2 old and new collectors produce the same six views from one recorded input, apart from the enumerated seam locators"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3 l9-command-center is BORN through l9-repo-template with a valid birth receipt"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4 C2 serves the released version over HTTPS and refuses unauthenticated reads"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5 hourly refresh is live, and page, API, export and agent tools report one digest"
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
    - id: "SP-06"
      property: "V6 Cursor-Governance holds no collector, dashboard, snapshot store or Command Center deployment configuration"
      evidence_type: "quality_gate"
      proof: ["V6"]
      blocking: true
    - id: "SP-07"
      property: "V7 the remaining governance MCP and container suites pass"
      evidence_type: "quality_gate"
      proof: ["V7"]
      blocking: true
    - id: "SP-08"
      property: "V8 .pre-commit-config.yaml hooks pass through each repository's publish gate"
      evidence_type: "quality_gate"
      proof: ["V8"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1"
execution_envelope:
  filesystem:
    write_allow: ["environment/agents/adapters/manus/tools/command_center.py", "environment/agents/adapters/manus/tests/test_tools_command_center.py", "ops/make/command-center.mk", "tests/ops/command_center/test_remote_client.py", "ops/command_center/", "schemas/command-center/", "tests/ops/command_center/", "environment/agents/adapters/manus/mcp_server.py", "environment/agents/adapters/manus/contracts/tools.v1.yaml", "environment/agents/adapters/manus/tests/test_mcp_server.py", "ops/container/entrypoint.sh", "Dockerfile", ".l9/deployment.yaml", "tests/ops/container/test_entrypoint.py", "tests/ops/container/test_release_declarations.py", "docs/decisions/ADR-0062-founder-command-center-read-model.md", "docs/decisions/ADR-0061-cursor-governance-release-and-c2-deployment.md", "ARCHITECTURE.md", "docs/command-center/README.md", "environment/agents/adapters/claude-code/mcp.template.json", "CHANGELOG.md", "docs/command-center/eviction-measurements.md"]
    write_deny: ["Repo.mk", "Makefile", "AGENTS.md", "CANONICAL_LAW.md", "pyproject.toml", "ops/autonomy/", "ops/memory/", "generated/governance/"]
  commands:
    allow: ["python -m pytest -q tests/ops/container environment/agents/adapters/manus/tests tests/ops/command_center", "PR_REMEDIATE=0 make pr", "python -m pytest -q tests/test_standalone.py", "python -m pytest -q tests/test_parity.py", "make birth-status REPO=l9-command-center", "curl -fsS https://command-center.quantumaipartners.com/health", "make cc-export WINDOW=1h FORMAT=json", "git grep -n ops.command_center -- ops environment tests Dockerfile .l9", "pre-commit run --config .pre-commit-config.yaml --files <changed files>, run by make pr"]
  network:
    mode: "bounded_external_write"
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
    idempotency: "non_idempotent"
    retry: "manual_only"
  - todo_id: "T7"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T8"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T9"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T10"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T11"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T12"
    side_effects: "destructive_filesystem_mutation"
    idempotency: "unsafe_blind_repeat"
    retry: "manual_only"
  - todo_id: "T13"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T14"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1"
dependency_topology_ref: "dag.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5", "E-V6", "E-V7", "E-V8"]
stress_and_disconfirm:
  disconfirming_cases: ["Does the new service still need Cursor-Governance to run? Today yes: five governance modules plus three on-disk reads. T2 removes them and T5 is the gate.", "Is there production history to preserve? Not observed: it never became healthy on C2. T0 checks the volume; valid snapshots found there or on the founder's workstation are copied and re-verified.", "Does Feedback Gateway prove the C2 path? It proves birth. No L9 Release run was found for it, and its hostname fails TLS from here. The proven C2 deploy precedent is l9-state.", "Can agents consume it while the hosted governance MCP is down? Not through the MCP tools. The repointed make target covers both hosts until that server is live.", "Does deleting this contradict the founder's keep-it-for-now rule of 2026-12-21? This request names the deletion explicitly and wins for these files only."]
  assumption_failure_conditions: ["The 4.0.1 startup failure is caused by C2 or l9-deploy rather than by the governance image", "A cursor-governance container on C2 is already collecting", "GitHub reads for the .github and Cursor-Governance files exceed the existing 4000-request budget"]
out_of_scope: ["New views, metrics, dashboard redesign or new frameworks", "Gate node registration, Gate SDK or a CTO swarm", "Any Cursor-Governance release or C2 redeploy, and any repair of the 4.0.x hosted governance MCP", "New State, billing or intelligence sources that are unavailable today", "L9-Ops-MCP work", "Merging the Quantum-L9/.github registry PR, which stays with the founder"]
convergence_contract_ref: "conv.plan.simple.command_center_eviction_01_move_command_center_into_quantum_l9_l9_command_center.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T0"
    content: "Read-only C2 probe before anything ships: dispatch l9-deploy Host Ops Read probes c2-docker-ps and c2-logs-containers. Record why the 4.0.1 container never answered, whether any cursor-governance container or collector is running on C2, which host ports are taken, and whether any snapshot exists on its volume. This is diagnosis only: no Cursor-Governance release or deploy is re-dispatched."
    status: "pending"
  - id: "T1"
    content: "Extract from Cursor-Governance main at 74902eb into an l9-wip payload branch: ops/command_center to src/l9_command_center, web and scopes and the snapshot schema as package data, the five test modules, docs/command-center and the operator make targets. Copy first with import renames only, in its own commit, so the move is reviewable apart from the seam changes. Record the source SHA and per-file digests."
    status: "pending"
  - id: "T2"
    content: "Cut the import seams. fleet: registry read by GET at a resolved .github commit through the existing budgeted client. foundation_releases, founder_decisions, agent_bindings, campaign_ledger, consumer_bindings: same content by GET at a resolved commit, same locators. cto_registry: port only the read half (find, parse, validate) against the published l9.cto-claims schema. session debt and handoffs: plain JSON read from an explicit path, otherwise unavailable. pr readiness: call pr_board's own CLI when a path is configured, otherwise unavailable with next proof. State: injected reader only, not_configured by default as hosted today. Remove sibling-directory and home-directory discovery."
    status: "pending"
  - id: "T3"
    content: "Finish the standalone service using existing functions: unauthenticated /health returning status and version; authenticated GET /api/v1/status and /api/v1/read carrying the projections that live in the MCP tool module today; GET /api/v1/export for the daily and weekly brief. Keep the page, CSP, Host allow-list, token rule and GET-only refusal unchanged."
    status: "pending"
  - id: "T4"
    content: "Container and deployment contract: slim image with pinned uv and gh, numeric USER 10001:10001, no .github checkout and no session binding; an entrypoint that carries over the hourly collector loop and then serves. Contract: container-service, C2, Caddy hostname command-center.quantumaipartners.com, host port from T0, read-only root, one snapshot volume with a declared host directory owned by 10001, health version_field, Infisical project l9-command-center."
    status: "pending"
  - id: "T5"
    content: "Prove standalone execution and parity. Run the suite and the image in a clean environment with no Cursor-Governance checkout, no ~/.cursor-governance and no sibling repositories. Replay one recorded GitHub fixture through old and new collectors at one fixed time and compare all six views; differences may only be the enumerated seam locators and limitations."
    status: "pending"
  - id: "T6"
    content: "Birth through the existing factory. Compile with make birth-payload, commit the contract on a separate bundle branch, run make new-repo locally with NO_REMOTE=1, then dispatch the same factory with make birth: private, CLASS non_constellation_python, RELEASE enroll. The dispatch runs make new-repo on a runner because a cloud session cannot create an organization repository. Read the receipt and birth-status; judge by them, not by the run colour."
    status: "pending"
  - id: "T7"
    content: "First repository PR: add the l9-release workflow in Cursor-Governance's tag-push form with a founder hold variable, the Core pin binding, a decision ledger with the birth coordinates, and an ADR recording ownership and the read-model rules. Its green required check earns BORN."
    status: "pending"
  - id: "T8"
    content: "Record the C2 budget for the new service as an additive ADR-0013 section in l9-deploy: 0.5 GB from the host line, checked against T0 and against measured use after go-live."
    status: "pending"
  - id: "T9"
    content: "Founder-only setup: Infisical project l9-command-center (prod) holding exactly L9_COMMAND_CENTER_TOKEN and GITHUB_TOKEN with the l9-deploy identity admitted; the same token under one name in the cursor-governance project for agents; a DNS-only A record for command-center.quantumaipartners.com to C2; then the hold variable, last."
    status: "pending"
  - id: "T10"
    content: "Release and deploy 0.1.0 through Core's release engine, l9-release and l9-deploy. Qualify live: /health version equals the tag, 401 without the token, all six views render, three hourly snapshots and one daily one, one digest across page, API and export. On a failed deploy, diagnose from logs first; no blind re-dispatch."
    status: "pending"
  - id: "T11"
    content: "Switch consumers in Cursor-Governance. Replace the two tool handlers with a thin HTTPS client (fixed base URL, no redirects, bounded time and size, unavailable on failure) and repoint make cc-export at the remote API with the token bound in-process, so Cursor and Claude Code shells work even while the hosted governance MCP is down. Tool names and input schemas do not change."
    status: "pending"
  - id: "T12"
    content: "Evict the original: delete ops/command_center, its schema and application tests; remove the dashboard routes from the governance MCP, the collector block from the entrypoint, gh and the snapshot directory from the image, and the snapshot environment, volume and directory from the deployment contract. Update the affected container and MCP tests to assert absence. Leave Repo.mk untouched: its two Command Center lines keep pointing at the thin client targets and tests."
    status: "pending"
  - id: "T13"
    content: "Reconcile ownership documents: append an ADR-0062 amendment moving ownership and superseding the single-container text, an ADR-0061 note, the ARCHITECTURE.md row, the MCP template comment, a pointer from docs/command-center to the new repository, and a CHANGELOG entry."
    status: "pending"
  - id: "T14"
    content: "Measure before and after with one script: tracked files, runtime dependencies, image size, required-check duration, release duration and governance MCP startup. Report unchanged numbers as unchanged."
    status: "pending"
```
