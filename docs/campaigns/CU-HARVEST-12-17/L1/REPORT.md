# CU-HARVEST-12-17 L1 — CI root-cause inventory

**T0 is a sampling interval, not an instant:** from 2026-12-17T00:44:16Z to 2026-12-17T00:44:49Z.
- The start is the collector's start time, recorded as field `t0` in [`evidence/snapshot-t0.json`](../../../../tests/campaigns/cu_harvest_12_17/L1/evidence/snapshot-t0.json).
- The end is when the collector wrote its output file. That file's write time is not in the committed evidence.
- Because the REST reads ran one after another during the interval, two check runs (`consumer-node-floor (18)` and `consumer-node-floor (20)`) show `completed_at` of 00:44:18Z and 00:44:20Z, 2 and 4 seconds after the start. They are still inside the interval.
**Ledger:** [`tests/campaigns/cu_harvest_12_17/L1/findings.jsonl`](../../../../tests/campaigns/cu_harvest_12_17/L1/findings.jsonl), schema [`tests/campaigns/cu_harvest_12_17/schema/finding.schema.json`](../../../../tests/campaigns/cu_harvest_12_17/schema/finding.schema.json) (`l9.cu-harvest.finding/v1`), contract test [`tests/campaigns/test_cu_harvest_ledgers.py`](../../../../tests/campaigns/test_cu_harvest_ledgers.py).

## Counts at T0 (the 6 REST-reachable repos only)

**Scope:** every count below covers only the 6 repositories this session could read over REST at T0. The other 13 are read-only by Founder decision CU7 and are recorded as UNKNOWN rows (`L1-P01-unknown-<repo>`). None of these numbers describes the whole organization. The ledger test `test_l1_t0_counts_are_scoped_to_the_six_reachable_repos` pins this scope and the 31 / 10 / 170 counts against the snapshot.

| Measure | Value |
|---|---|
| Repos reachable over REST | 6 (Cursor-Governance, l9-deploy, l9-meta-injector, l9-constellation-topology, l9-state, l9-repo-template) |
| Open PRs | 31 |
| Red checks on open PR heads | **10**, on 6 PRs |
| Failed default-branch runs since 2026-12-03 | 170, of which 169 are superseded (head no longer the tip) and 1 is at the tip |
| Symptoms analysed (10 red checks + 1 at-tip run) | 11 |
| Upstream causes | **6** |
| **Compression ratio, symptom → cause** | **11:6** (red PR checks alone: 10:5) |

A red check is a check run whose conclusion is `failure`, `timed_out`, `startup_failure` or `action_required`. Minutes are wall-clock runner minutes, from the check run's `started_at`..`completed_at`.

## Causes, ranked by affected PRs × recurrence

Recurrence is the number of symptoms at T0. A Debt Intelligence recurrence ranking is UNKNOWN (row `L1-P02`).

| Rank | Cause row | Class | PRs × symptoms | Wall-clock min | Proposed route (CU4) |
|---|---|---|---|---|---|
| 1 | `L1-C01-dependabot-gh-token`: Dependabot `pull_request` runs lack `GH_TOKEN`, so two governance proofs end NOT_RUN (red) | gate_config | 2 × 4 = 8 | 0.50 | CTO 12-16 (cg-drain-12-16), CTO NOTICE |
| 2 | `L1-C02-memory-pin-bump-incomplete`: CG #2174 bumps memory to 3.4.10, but a test pin and the lifecycle proof's release_evidence stay at 3.4.8 | consumer_defect | 1 × 2 = 2 | 1.40 | CTO 12-16, CTO NOTICE |
| 2 | `L1-C05-deploy-l9meta-grants-file`: l9-deploy #151 adds `docs/campaigns/cg-drain-12-16/cto-grants.json` without an `L9_META` header | consumer_defect | 1 × 2 = 2 | 1.57 | CTO 12-16 (cg-drain-12-16), CTO NOTICE |
| 4 | `L1-C03-test-collection-shadowing`: in CG #2136, `peer_execution/autonomy/tests/test_cli.py` imports `autonomy.cli` and resolves the root `autonomy/` package (ImportError at collection) | consumer_defect | 1 × 1 = 1 | 1.57 | CTO 12-16, CTO NOTICE |
| 4 | `L1-C06-deploy-gitleaks-test-fixture`: in l9-deploy #150, placeholder URL credentials in a ReDoS test fixture match the org gitleaks rules | consumer_defect | 1 × 1 = 1 | 0.25 | CTO 12-16 (lane DEPLOY-REDOS), CTO NOTICE |
| 6 | `L1-C07-gate-image-named-user`: the l9-deploy main Deploy Dispatch refuses the Constellation.Gate image because it runs as the named user `gate`, not a numeric uid | consumer_defect | 0 PRs; 1 at-tip run | UNKNOWN (no PR check) | issue to Quantum-L9/Constellation.Gate |

No red check at T0 is a Core tool defect. Core Analyze failed on 3 of the 10 red checks. All 3 are consumer defects (C02, C03, C05), and the Core verdict machinery reported them correctly.

## Tooling-accuracy findings

| Row | Finding | Evidence |
|---|---|---|
| `L1-C04-resolver-omission-misattribution` (class `central_ci_defect`) | `core_receipt_authoritative_omission` produced one attribution at T0 (`category: core_tool_defect`, owner `l9-ci-core@26eefb3`). The job log shows a consumer-side ImportError at collection, and the record's own `limitations` field names exactly this case. That is 1 of 1 attributions contradicted. The other three receipts were refused ("no attribution"), which is not a consumer defect. `source_bound: true` (resolver from source at `9a45cb6`; release 0.7.0 predates the rule). | [`evidence/attr-49619495557.json`](../../../../tests/campaigns/cu_harvest_12_17/L1/evidence/attr-49619495557.json), [`evidence/generated/receipts/core-analyze-receipt-49619495557.json`](../../../../tests/campaigns/cu_harvest_12_17/L1/evidence/generated/receipts/core-analyze-receipt-49619495557.json), [`evidence/triage/Cursor-Governance-2136.json`](../../../../tests/campaigns/cu_harvest_12_17/L1/evidence/triage/Cursor-Governance-2136.json) |
| `L1-C08-ci-triage-log-unreadable` (class `infrastructure`: Cursor-Governance triage tooling, not the Core CI pipeline, so no owner attribution or Core receipt applies) | `ci_triage.py classify` returns `unknown` for 9 of the 10 red checks, because `gh api …/jobs/{id}/logs` refuses output that contains terminal escape sequences. The logs are readable with `--allow-escape-sequences`, which is how this lane read them. The one non-unknown verdict (l9-deploy #150, `code`) cites a Node.js 20 deprecation warning instead of the gitleaks error. | [`evidence/triage/`](../../../../tests/campaigns/cu_harvest_12_17/L1/evidence/triage/) |

## Core receipts

| Run | Repo / PR | Receipt core_sha | Receipt result | Artifact id | Zip sha256 |
|---|---|---|---|---|---|
| 49935214234 | Cursor-Governance #2174 | b791bb2 | fail (command) | 17061783237 | `085d4585…a90` |
| 49619495557 | Cursor-Governance #2136 | 26eefb3 | fail (command, omission gate fails) | 16917688761 | `25a49278…406` |
| 49936969164 | l9-deploy #151 | b791bb2 | fail (command) | 17063321550 | `521d1d8a…c6c` |
| 49930720881 | l9-deploy #150 | 478fcc4 | pass (the red check is Scanners) | 17060866946 | `4f66d0d0…9ba` |

The full sha256 values are in the ledger rows. Each `l9-core-analyze-receipt.json` is committed under [`evidence/generated/receipts/`](../../../../tests/campaigns/cu_harvest_12_17/L1/evidence/generated/receipts/). The larger `expected-tests.json` (up to 3.1 MB) is cited by artifact id and zip sha256, not committed.

## UNKNOWN

- **13 repos recorded UNKNOWN** (one row each, `L1-P01-unknown-<repo>`): l9-ci-core, l9-ci-sdk, l9-ci-debt-resolver, l9-ci-debt-intelligence, l9-ci-debt-lsp, l9-assurance, l9-harness, l9-conformance, l9-graphiti-memory, l9-semantic-compiler-engine, Cognitive.Engine.Graphs, Enrichment.Inference.Engine, l9-pr-repair. Reason: **access: read-only by Founder decision CU7.** REST reads of these public repos would need a push-scoped attach, which the Founder declined. Their red checks are not counted above.
- **command-center** (row `L1-P01-unknown-command-center`): no repository with that name appears in the organization's `list_repos`.
- **Debt Intelligence ranking** (row `L1-P02`): main `9affa8d` has no committed corpus snapshot, and a workflow artifact sits behind the same 403.
- Ledger, schema and evidence live under `tests/campaigns/cu_harvest_12_17/` (decisions CU6, CU8), so the contract test never reads `docs/` (INV-TESTS-NO-DOCS).

## Method

1. Snapshot (`gh api --method GET`, `per_page=100&page=N`): open PRs, the check runs on each head, failed default-branch runs since 2026-12-03, and each branch tip.
2. Triage of every red PR: `ops/autonomy/ci_triage.py classify --json` at Cursor-Governance `79e3f9d`. The job logs were then read directly (`gh api --allow-escape-sequences …/actions/jobs/{id}/logs`). Each ledger row cites the full log by that API URL and the sha256 of the raw bytes as downloaded at T0; the logs themselves are not committed (they are large raw dumps).
3. Each Core Analyze receipt artifact was downloaded and hashed, then run through `uv run l9-debt-resolver attribute-core-receipt` at l9-ci-debt-resolver `9a45cb6672b2`.
4. Superseded runs were excluded. Symptoms were grouped into causes by failing step and error line, because no `core_tool_defect` group key applied.
5. This lane filed no issue, sent no notice, and changed nothing in any other repository. Every `ROUTED` ref is `proposed` except `L1-C08`, which the CTO routed to issue [#2187](https://github.com/Quantum-L9/Cursor-Governance/issues/2187) under CU4 (cg-drain confirmed it is outside their scope; directive CU-D9).
