# Cursor-Governance — architecture index

**Version:** 1.4.1
**Updated:** 2026-12-23
**Role:** this-repo map. Not Program Execution architecture. Not the L9 Coding Control Plane kernel doc.

This file indexes live trees and owners so an agent can find the right SSOT. It does **not** outrank the authority chain. Do not copy CI tables, skill registries, or PE Controller law here — refresh those from the cited files.

## Authority

Highest first. This file is an index, not a rung.

0. `Quantum-L9/.github` global semantics and org policy rank above every rung
   below. Rungs 1–4 form the `repository_governance_files` tier of the org
   `authority_order` (`CANONICAL_LAW.md` `ORG_AUTHORITY_ABOVE_CG_LAW_V1`;
   [`rules/01-authority-chain.mdc`](rules/01-authority-chain.mdc)).
1. [`CANONICAL_LAW.md`](CANONICAL_LAW.md) — constitution
2. [`ops/autonomy/surface_profile.yaml`](ops/autonomy/surface_profile.yaml) — autonomy / L4 / campaign / overlap
3. [`AGENTS.md`](AGENTS.md) — operating instructions
4. `skills/l9-*` — task-scoped procedures

Subsystem architecture stays in its home (cite, do not restated):

- Program Execution — [`environment/program-execution/ARCHITECTURE.md`](environment/program-execution/ARCHITECTURE.md)
- Claude Code gold-standard pack — `environment/agents/adapters/claude-code/`
- Org policy — [`ORG_INVARIANTS.yaml`](ORG_INVARIANTS.yaml) (see also [`INVARIANTS.md`](INVARIANTS.md))

## Module index

Verified on disk 2026-08-21 against the repository root (not recalled from [`README.md`](README.md), which can lag). Supporting/legacy trees exist; treat `CANONICAL_LAW.md` and `skills/*/SKILL.md` as authority over any listing.

| Path | Owns |
|---|---|
| `skills/` | Live `l9-*` skill packs (`SKILL.md` each). Retired packs live in `skills/_archived/`. |
| `commands/` | Slash-command protocols. Map: `commands/COMMANDS_MANIFEST.yaml`. |
| `rules/` | Cursor `.mdc` rules SSOT. Projected peers: `environment/generated/llm-rules/` (do not hand-edit). |
| `ops/hooks/` | `sessionStart` / `sessionEnd` activation. Entry: `ops/hooks/session_start_bootstrap.sh`. |
| `ops/scripts/` | Wiring, backup, validators, publish helpers. Path resolver: `ops/scripts/resolve_governance_paths.sh`. |
| `ops/graphiti/` | Session hydration/close composition (`hydration/`): gather, redact, latch, build `ContinuationCapsuleV2`, then hand the close and the redacted excerpt to memory (`close`, `l9-memory distill`). Holds no memory cognition — Phase B extraction, promotion rules, the scorer, the S3 distill queue and the provider client (`graphiti_memory_client.py`) were deleted at C15 (ADR-0033). Namespace registry is hints only. |
| `ops/memory/` | Memory boundary (hook lane + operator form): runtime binding anchored to the governance `.venv` with one-shot lock-drift heal (`runtime_binding.py`, `environment_heal.py`), `MemoryControlPlaneClient(surface=…)` bounded by `ops/config/memory-hook-envelopes.json` (`hook_envelope.py`), namespace hints, ContinuationCapsuleV2, R0–R9 readiness, typed fault classes (`ENVIRONMENT_FAULT` vs memory degradation, ADR-0032). Agents do **not** route through here: the agent lane is the public `l9-memory` / `l9-graphite-memory` MCP surface (`memory.write_agent`), ungated (INV-03b). Binding SSOT: `ops/config/memory-binding.json`. Egress firewall + lane scan: `ops/scripts/validate_memory_egress_boundary.py` (`make memory-egress-check`). See `ops/memory/README.md`. |
| `ops/command_center_client.py` | The shell reader of Command Center, which is its own service: `Quantum-L9/l9-command-center` (ADR-0062, amended 2026-12-22). GET only, one fixed host, token bound in-process. `make cc-status` / `cc-read` / `cc-export`. Agents use the service's own MCP endpoint through the `l9-command-center` bridge. Guide: `docs/command-center/README.md`. |
| `ops/autonomy/memory_lane_exemption.py` | Recognizer for memory-lane shell invocations (`l9-memory`, `python -m ops.memory.cli`, `memory_prefetch.py`) so the Claude hydration gate (`memory_gate.py`) never denies a memory write. |
| `ops/secrets/` | Infisical secret store (`infisical-cursor-governance.yaml`, `capability_bind.py`); AWS inventory for Cursor's bootstrap, in place of a `.env` (ADR-0053). Skill: `l9-secrets`. |
| `ops/autonomy/` | Shared autonomy brain (Cursor-primary). Profile: `ops/autonomy/surface_profile.yaml`. |
| `ops/ui-operator/` | SaaS UI console (explicit-only). |
| `ops/config/` | Gate contracts, including [`ops/config/root-file-protection.json`](ops/config/root-file-protection.json). |
| `environment/contracts/` | First-class execution / autonomy contracts and the executable-plan template. |
| `environment/ide/` | Editor profile (`policy.json`). |
| `environment/program-execution/` | Program Execution System. Architecture SSOT is the file linked above. |
| `environment/agents/adapters/` | Thin surface adapters (`claude-code`, `codex`, `gemini`, `manus`). Cursor-primary owns shared capability (`CANONICAL_LAW.md` §2.1). |
| `autonomy/` | Provider-neutral autonomy runtime (subordinate to PE Controller; `owns_program_state: false`). |
| `learning/` | Curated lessons / failures. Resume SSOT is Graphiti, not this tree. |
| `docs/plans/` | Machine-global Cursor plans store (via `~/.cursor/plans`). |
| `kernels/` | Recursive Alignment / Validate & Repair and related kernels. Cite by path; do not land KERNEL packs on an unrelated dirty branch. |

Root agent-doc surface (this change): `CANONICAL_LAW.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `ORG_INVARIANTS.yaml`, this file, [`INVARIANTS.md`](INVARIANTS.md).

## Repository documentation obligation compiler

`skills/l9-update-agent-docs` is the repository documentation obligation compiler. Its durable unit of work is a typed, target-resolved `DocumentationObligation`, not a whole documentation surface.

- [`skills/l9-update-agent-docs/references/doc-surface-policy.yaml`](skills/l9-update-agent-docs/references/doc-surface-policy.yaml) owns documentation topology, impact routing, owners, create/refresh policy, and semantic-qualification triggers.
- [`skills/l9-update-agent-docs/contracts/documentation-obligation.schema.json`](skills/l9-update-agent-docs/contracts/documentation-obligation.schema.json) defines the per-target machine obligation; [`skills/l9-update-agent-docs/contracts/repo-docs-receipt.schema.json`](skills/l9-update-agent-docs/contracts/repo-docs-receipt.schema.json) defines the receipt envelope.
- [`skills/l9-update-agent-docs/scripts/repo_docs.py`](skills/l9-update-agent-docs/scripts/repo_docs.py) compiles repository delta + topology into obligations and records base, source-head, and tested-revision identity.
- Deterministic obligations are resolved locally. Semantic obligations are qualified only through canonical `l9-intelligence-harvest` evidence; Repo Docs does not copy Harvest reasoning or mutate on Harvest's behalf.
- Rendering remains owner-native: module READMEs stay with `readme-pipeline-v1`; specialist/external surfaces remain with their declared owners.
- `.github/workflows/governance-self-check.yml` is a thin advisory CI consumer: it invokes the compiler, surfaces open obligations, and uploads the machine receipt. It does not reimplement obligation semantics.

## CI/CD architecture

Local publish path (authoritative procedure): [`AGENTS.md`](AGENTS.md) §4–6.

```text
make pr          quality only (changed-file hooks + ruff / security + scoped pytest; full catalog is make pr-full)
PR_REMEDIATE=0 make pr  sole path to GitHub (gate + open_pr_after_gate.sh)
```

There is no git commit hook. Do not run `pre-commit install`. Live hook list and toolchain pins stay in `AGENTS.md` §4–6 and [`.pre-commit-config.yaml`](.pre-commit-config.yaml).

### Workflow map (17 files under `.github/workflows/`)

Index only. Job tables and pin versions live in the workflow files and `AGENTS.md`.

**PR-triggered workflow callers** (these files run on pull_request; they are not automatically required merge checks — required contexts are branch-protection names, not this index):

- `l9-lint-test.yml` — jobs `scope`, `lint`, `test`
- `governance-self-check.yml` — job `governance-self-check`
- `root-file-protection.yml` — job `append-only`
- `validate-org-policy.yml` — job `validate-org-policy`
- `repo-hygiene.yml` — job `repo-hygiene`
- `governance.yml` — jobs `pr`, `issue`
- `supply-chain.yml` — jobs `dependency-review`, `license-and-sbom` (the license report and the CycloneDX SBOM as two groups of one job)
- `codeql.yml` — job `codeql` (calls `codeql-reusable.yml`). `workflow_dispatch` only, default query suite (2026-12-29: no `push` trigger; no `pull_request` trigger since CI-DEDUP-CG). Pull requests are scanned by Core's `CodeQL` job; `main` is scanned nightly by `codeql-nightly.yml` and by Core's nightly findings sink.
- `memory-cross-repo.yml` — job `proof` (exact-head memory lifecycle against the
  wheel rebuilt from `ops/config/memory-binding.json` `source.ref`; job `scope`
  runs it on a change to what it covers, and it runs nightly; once it runs it may
  not skip — see `ops/memory/README.md` "Proof")
- `claude-preservation.yml` — job `claude-preservation` (also dispatch)
- `post-merge.yml` — job `decide` names the checks the pull request already passed on
  the landed tree (`ops/scripts/post_merge_reuse.py`); the other jobs call the rest of
  `claude-preservation`, `governance-self-check`, `memory-cross-repo`, `repo-hygiene`,
  `state-client-install` and `supply-chain`, which have no push trigger of their own;
  `generated-artifacts` covers the whole tree when `governance-self-check` is skipped
- `l9-canonical-identity-projection.yml` — jobs `verify`, `refresh` (also push, schedule, dispatch, `repository_dispatch`)
- `l9-projection-bundle-verify.yml` — job `verify` (also push, schedule, dispatch, `repository_dispatch`)
- `l9-projection-bundle-trusted-replay.yml` — jobs `replay`, `status` (`pull_request`, same-repository only and advisory: no commit status; push and dispatch post the authoritative `l9/projection-bundle-trusted-replay/<bundle>` statuses)

**Not a PR merge gate** (schedule, dispatch, or post-merge janitor):

- `branch-hygiene.yml` — schedule / dispatch
- `codeql-reusable.yml` — `workflow_call` only (not a standalone trigger)
- `codeql-nightly.yml` — schedule / dispatch on `main` only. Runs `security-extended`. Not a pull-request check and not a required check.

### Verified exclusions (do not treat as silent skips)

- `l9-lint-test.yml` `lint` / `mypy` step: no longer `continue-on-error` (2026-12-29). The whole-tree run (nightly, dispatch, `make lint-mypy`) fails above the count in `ops/config/mypy-error-ceiling.json`; the changed-files run on other events reports the count and fails only when mypy gives no count (see that file’s comment).
- CodeQL: no local workflow runs on a pull request or on push; `tests/github_workflows/test_codeql_main_coverage.py` holds the nightly scan of `main`.
- Pre-commit global `exclude` and ruff/mypy excludes: see [`INVARIANTS.md`](INVARIANTS.md) false positives.

Hook count at write time: **15** hooks in `.pre-commit-config.yaml` (5 `pre-commit-hooks` + 8 local + 2 ruff). Recount from that file on refresh.

## Refresh

Use skill `l9-update-agent-docs` with adapter [`.claude/adapters/cursor-governance-update-agent-docs.md`](.claude/adapters/cursor-governance-update-agent-docs.md). Keep this file a pointer index. Bump **Version** when the module list or workflow map changes.

<!-- MAKEFILE_CAPABILITY_GRAPH_V2 -->
## Make capability graph

`ops/make/` contains included domain fragments of the root Make capability
graph. The root `Makefile` owns global variables, complete target
registration, `CONSUMER_SAFE` classification, interpreter gating, and
introspection. Fragments compose capabilities and do not define a second
policy authority.
