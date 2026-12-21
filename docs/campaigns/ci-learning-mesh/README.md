# CI learning and prevention mesh — founder mandates and lane map (2026-12-21)

These files are the founder's mandates, committed verbatim so every agent reads the same bytes.

| File | sha256 | Scope |
|---|---|---|
| [CI-LEARNING-PREVENTION-MESH-MANDATE.md](CI-LEARNING-PREVENTION-MESH-MANDATE.md) | `d3e0b7b5b28a24053f6ca70b607c1a878acd5a22e545463837038f73988b006f` | Consolidated mandate: U0–U8, X01–X12. Its Appendix A carries the LSP mandate in full. |
| [LSP-PREVENTION-ACTIVATION-MANDATE.md](LSP-PREVENTION-ACTIVATION-MANDATE.md) | `28c37a6c325511069ff8525a849a95da038bdb4c511e80179e8af6035e6ac4a9` | The original LSP mandate (L0–L6, Q01–Q15), as first issued. |

The consolidated mandate controls. It adopts the existing CI-FR01, LSP and CI-SELECTIVE-REUSE-01 obligations; it does not start a competing campaign.

## Lane map

Lanes are split by owning repository, so no two agents write the same files. The master CTO owns integration and U8.

| Lane | Mandate work packages | Writes | Does not touch |
|---|---|---|---|
| **INTEL-LEARNING** | U1 evidence → C1 corpus; U4 attribution and qualified rule coverage; U5 signed Defense Pack lifecycle | `l9-ci-debt-intelligence`: ingestion, snapshot, analytics, scoring, compilation/regression mapping, publication. `l9-ci-sdk` only for a demonstrated blocker, after a CTO-QUESTION. | The incident-candidate and review modules (REPAIR-LOOP), LSP, Cursor-Governance |
| **REPAIR-LOOP** | U2 Resolver ↔ PR Repair bounded delegation; U3 shared cross-repository diagnosis | `l9-ci-debt-resolver`, `l9-pr-repair`; in `l9-ci-debt-intelligence` only the ADR-INTEL-034 incident-candidate and review modules | Intelligence ingestion, scoring, compilation and publication (INTEL-LEARNING) |
| **LSP-PREVENTION-ACTIVATION** | U6 (original L0, L2–L5, Q01–Q10); U7 LSP side (original L6, Q11–Q13) | `l9-ci-debt-lsp`; Cursor-Governance IDE extension list, Claude plugin reconciliation and the CI-parity observer | Intelligence (its original L1 moves to INTEL-LEARNING) |
| **CI-RECEIPT-INTEGRITY** (existing, CI-SELECTIVE-REUSE-01) | Upstream receipt completeness that U1 routes to it; X01 receipt reuse | `l9-ci-core` | — |

Dependencies follow the mandate's §3 table:
- U6 baseline work needs no upstream lane.
- Production learned-pack witnesses wait for U5.
- U7 effectiveness waits for U1, U5 and U6.

Every agent works on its own `agent/<id>/<task>` branch from fetched `origin/main` and never on another agent's branch.
