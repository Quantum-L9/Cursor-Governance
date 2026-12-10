# META-REL-01: l9-meta-injector release qualification (Meta half of the Meta→Topology pair)

| Field | Value |
|---|---|
| Repository | Quantum-L9/l9-meta-injector |
| Paired campaign | `../l9-constellation-topology/CAMPAIGN.md` (TOPO-REL-01). Both are run by **one** CTO, because the release pair is qualified together. |
| Status | deferred and out of scope for the running campaigns; launch on 2026-12-09 by operator |
| Reports to | master CTO (current: `session_01X2K62LK1ZCrB8z9G62ncGo`) |
| Predecessor | `docs/campaigns/12-03-26/CONSTELLATION-INTELLIGENCE-CURRENTNESS-v5/` (in this repo; its zip, sha256 `ea8f42c8…`, is authoritative; owner decisions are in Cursor-Governance `DECISIONS.yaml`). Resume it and narrow it. Do not restart it. |

## 1. Objective

Stop speculative capability expansion. Release a minimum *trustworthy* compatible Meta→Topology pair, then show measured value in a read-only advisory pilot. Limited but correct intelligence beats comprehensive but unreliable intelligence. Incorrect intelligence must never be presented as verified fact.

## 2. Baseline (census 2026-12-08)

All of it is re-verified at launch.

**Versions and PRs**
- `main` is `b581b78`; HEAD is the #191 merge.
- `package.json:3` declares 4.4.0.
- Releases: v4.4.0 (2026-11-14, `66aeecf`) and v4.3.0 (`c53ef3a`), back to v4.0.0.
- Merged: #187 (M-F2, revision-bound extraction), #189 (S07 capability extraction, ADR-102), #190 (S08 fixture vs production evidence, ADR-103), #191 (M-F9 declared cross-repo coupling, ADR-104).
- Open: Dependabot #172–#174 only.

**Interface**
- CLI `l9-meta-injector` (`scripts/operation-cli.js`) emits packet `l9.repository-model` (`src/repository_model.ts`).
- Golden bundle: `fixtures/repository-model/expected-bundle`.
- Semantics: `docs/repository-model-semantics.md`.
- **A Meta-side RMP JSON schema file was not found.** The consumer schema lives in Topology at `contracts/repository-model-packet.schema.json`.

**Defect register:** `docs/evidence/11-20-26/Meta-Injector-Diagnostic/7 — Source-specific defect register.md`. It records 20 defects (3 Critical, 7 High, 8 Medium, 2 Low), and a `defect-register.csv` is referenced. The criticals:
- D-01: cross-repo pipeline declaration not extracted. Probably addressed by #191.
- D-05: fixtures promoted to production claims. Probably addressed by #190.
- D-06: inverted SUPERSEDES edge. Topology side; status UNKNOWN.

**Conformance**
- `docs/topology-conformance.json` (`l9.topology-conformance/v1`) pins consumer revision `1adca2d…`. That is **33 commits behind Topology main**: a stale producer-consumer record, the same class of failure as the August L9-Ops-MCP witness.

**CI**
- PRs run smoke only. The full Vitest suite runs nightly or on dispatch (ADR-098).
- `topology-conformance.yml` runs on every PR and push (consumer pinned from the record) and weekly against consumer main.
- No self-hosted runners.

## 3. Lanes

Each lane is one bounded PR.

| ID | Lane | Acceptance |
|---|---|---|
| M-0 | **Defect disposition.** For each of the 20 register defects, set the disposition relevant to the pilot scope: fixed (cite PR and witness), deferred-and-reported-as-unknown, or must-fix. | Every Critical and High has evidence. "Probably fixed" is not a disposition. |
| M-1 | **Close must-fix correctness blockers only.** These are the items whose failure produces *wrong* claims: revision binding, fixture vs production, relationship direction and identity, evidence lineage, deterministic packet construction. Missing coverage reported as incomplete is acceptable. | A negative witness reproduces each old defect. |
| M-2 | **Producer schema ownership.** Establish where the RMP schema is owned, Meta or Topology. Record it in an ADR. Make Meta validate its own emitted packet against the owned schema. | No second copy of the schema drifts. |
| M-3 | **Conformance currentness.** Re-bind `topology-conformance.json` to the exact Topology release-candidate revision, with *independently verified* expectations. | Never regenerate golden evidence just to obtain PASS. A diff review of each changed expectation is recorded. |
| M-4 | **Release.** Pick the SemVer from the actual compatibility delta (v4.5.0 if backward-compatible). The operator cuts the release. Meta is released **first**. | An installed-package packet exchange with the released Topology candidate passes (TOPO-REL-01 T-2). |

## 4. Dependencies on running campaigns

These never block them.

- **None of the running campaigns needs Meta today.** This campaign touches no CG, Core, Foundation or Memory files.
- **Memory publication** (Topology plan → `l9-graphiti-memory` durable admission) is not part of this pack's pilot. All automatic Memory hooks stay disabled. There is no direct Graphiti, Neo4j or Postgres access.
- **Audits** come from the conformance-auditor CTO via the master.

## 5. Restrictions

- No routine LLM calls for mechanically determinable extraction.
- No full Meta+Topology compile added to every PR across the organization.
- No new dashboard, scheduler, database, MCP service, graph writer or metadata system.
- Publication is `PR_REMEDIATE=0 make pr` (governance `pr` target). Merge only on CTO DIRECTIVE.
- Releases are operator actions. No secret values anywhere.

## 6. Done

Meta is released at an exact tag. It is qualified against the Topology candidate through installed artifacts. Every Critical and High defect has a disposition. The conformance record is bound to the exact consumer release.
