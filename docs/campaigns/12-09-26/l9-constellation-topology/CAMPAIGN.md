# TOPO-REL-01: l9-constellation-topology release qualification and read-only advisory pilot

| Field | Value |
|---|---|
| Repository | Quantum-L9/l9-constellation-topology |
| Paired campaign | `../l9-meta-injector/CAMPAIGN.md` (META-REL-01), run by the **same** CTO. Launch it with `--lane-repo Quantum-L9/l9-meta-injector --lane-repo Quantum-L9/l9-constellation-topology`. |
| Status | deferred and out of scope for the running campaigns; launch on 2026-12-09 by operator |
| Reports to | master CTO (current: `session_01X2K62LK1ZCrB8z9G62ncGo`) |
| Predecessor | Meta repo `docs/campaigns/12-03-26/CONSTELLATION-INTELLIGENCE-CURRENTNESS-v5/` and both repos' `docs/campaigns/meta-topology-dogfood/`. Resume them. |

## 1. Objective

Release Topology bound to the verified Meta release. Then run a read-only, advisory, on-demand pilot that gives real CTO, Architect and CI-planning decisions measurably useful intelligence: release, consume, observe, measure, improve.

## 2. Baseline (census 2026-12-08)

All of it is re-verified at launch.

**Versions and PRs**
- `main` is `308c514`; HEAD is #90 (T-F9, predicate policy 1.7.0).
- `pyproject.toml:7` declares 3.0.0.
- Releases: v3.0.0 (2026-11-15, `b444ec6`) and v2.0.0.
- Merged: #83 (T-F5, consistent producer identity, producer.version 3.0.0) and #87 (T-F6, static import dependency projection, policy 1.5.0).
- No open PRs.

**Contracts and CLIs**
- Consumes `contracts/repository-model-packet.schema.json` and emits `contracts/topology-packet.schema.json`.
- CLIs: `l9-topology`, `l9-topology-worker`, `l9-topology-control-packet`.

**Reusable workflow:** `.github/workflows/compile.yml:13-55` is a `workflow_call` workflow.
- Inputs:
  - `source_repository`
  - `source_revision` (40-hex)
  - `source_name`
  - `meta_ref` (default `v4`, a floating tag)
  - `publish` (default true)
  - `packet_registry` (GHCR)
- Outputs:
  - `packet_id`
  - `packet_semantic_hash`
  - `packet_bundle_manifest_digest`
  - `packet_oci_ref`

**Publication boundary** (`docs/publication-boundary.md`, ADR-0021)
- A Topology Packet becomes a derived `l9.topology-publication-plan` of `memory.ingest` intents.
- The repo has no Neo4j, Graphiti or memory client.
- `l9-graphiti-memory` owns durable admission.

**Stale pins**
- `l9-pr-validate.yml:155` pins `meta_ref: c53ef3a` (v4.3.0), not v4.4.0.
- The Meta conformance record pins this repo at `1adca2d`, 33 commits behind.

**Cost**
- `l9-pr-validate.yml:137-157` (`direct-compile-smoke`) runs a full compile **with `publish: true` to GHCR on every PR into main and on merge_group**.
- No self-hosted runners.

**Defect D-06** (inverted SUPERSEDES from `repository.replaced_by`) is a Topology projection defect. Its fix status is UNKNOWN.

## 3. Lanes

Each lane is one bounded PR.

| ID | Lane | Acceptance |
|---|---|---|
| T-0 | **D-06 and Topology-side defects.** Establish the status of D-06 and of any other register defect projected here. Fix only must-fix items: direction, identity, lineage. | A negative witness reproduces the inverted edge. Unsupported relationships are reported, never invented. |
| T-1 | **Pin currentness.** Bind `meta_ref` to the exact released Meta tag, not the floating `v4` nor stale `c53ef3a`, in both `compile.yml` and `l9-pr-validate.yml`. | Exact SHA or immutable tag. A pin change is qualified by T-2. |
| T-2 | **Release-pair qualification.** The installed released Meta package emits RMPs for real subjects. The installed Topology candidate accepts, validates, compiles and exposes them through its supported interfaces. Real subjects: Meta, Topology, L9-Ops-MCP (the August witness) and the pilot pair below. | Deterministic replay, integrity verification, correct dependency direction, preserved evidence lineage, rejection of unsupported inputs, tamper rejection. |
| T-3 | **PR-cost correction.** Stop GHCR publication from PR and merge_group smoke compiles; publish only from accepted main or release. Reuse unchanged packets where the currentness contract permits. | Billed minutes before/after. The PR still validates the compile. |
| T-4 | **Release.** Pick the SemVer from the actual delta (v3.1.0 if backward-compatible). The operator cuts it after Meta (META-REL-01 M-4). | Release coordinates recorded. Qualified against the *released* Meta, not main. |
| T-5 | **Advisory pilot.** Read-only, on demand, for the connected pair **l9-ci-sdk + l9-ci-core**, subject to confirming their actual bindings (Core pins SDK at `.l9/sdk-compatibility.yaml`). Use the existing CLI, packet, workflow and report interfaces. | Three decision-support witnesses, each traced to exact source evidence: (1) a CTO discovers an existing reusable capability; (2) an Architect identifies an affected downstream consumer; (3) a planner finds a missing integration. Measure tokens, elapsed time, cost and correctness against manual investigation. Graph size is never a measure of value. |

## 4. Dependencies on running campaigns

These never block them.

- **The T-5 pilot is read-only against Core and SDK.** It writes nothing there and adds no blocking check.
  - Its findings may *inform* the /lcto-pec CTO (Core/SDK lanes) and the deferred CI-CORE-ECON-01 / CI-SDK-REL-01 campaigns.
  - They are advisory only and never a reason to skip a required check.
- **Memory publication qualification** stays with the Memory owner. This pilot does not need live Memory publication.
  - All automatic Memory hooks stay disabled.
  - No direct Graphiti, Neo4j or Postgres access.
  - The authorized shared Memory service on C1 is the only durable destination when it is later qualified.

## 5. Restrictions

- No full topology compilation added to every PR across the organization.
- No new dashboard, scheduler, database, MCP service, graph writer or metadata system.
- No routine LLM calls for mechanically determined extraction.
- Publication is `PR_REMEDIATE=0 make pr`. Merge only on CTO DIRECTIVE.
- Releases, GHCR settings and production writes are operator actions. No secret values anywhere.

## 6. Done

- A released Meta/Topology pair qualified through installed artifacts.
- PR publication cost removed.
- Three independently verified pilot witnesses with measured cost and value.
- Remaining correctness defects listed, with the next smallest useful improvement.
- No broad roadmap.
