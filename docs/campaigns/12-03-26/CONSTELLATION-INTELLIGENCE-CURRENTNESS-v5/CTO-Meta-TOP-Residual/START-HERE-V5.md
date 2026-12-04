# START HERE — V5 is the active plan

Campaign `CONSTELLATION-INTELLIGENCE-CURRENTNESS`, V5 successor package (2026-12-03). It continues the same campaign; it is not a new one.

- **Active:** [`v5/00-READINESS-VERDICT.md`](v5/00-READINESS-VERDICT.md), then `v5/01`–`v5/15`. The machine plan is [`v5/planning/task-graph.json`](v5/planning/task-graph.json) (revision 5) and [`v5/verification/acceptance-matrix.yaml`](v5/verification/acceptance-matrix.yaml).
- **Predecessor:** every V4 file at this root (`CTO-KICKOFF.md`, `01`–`04`, `planning/`, `verification/`, `workstreams/`, `provenance/`) is retained byte-identical and is now historical. Where V4 and V5 differ, V5 governs, and [`v5/13-predecessor-reconciliation.md`](v5/13-predecessor-reconciliation.md) says why. The original V4 upload is embedded unchanged as [`provenance/predecessor-v4.zip`](provenance/predecessor-v4.zip) (sha256 `94081c83313bfe792dcb51e0ed933b96312ec67de19c0adc49ad404e1a225e94`).
- **One V4 path changed:** `SHA256SUMS.json` at this root now covers every file in the V5 package. The V4 manifest is preserved byte-identical as [`provenance/v4-SHA256SUMS.json`](provenance/v4-SHA256SUMS.json), and inside `predecessor-v4.zip`.
- **Locked scope:** O10 (no new org CI, Core/SDK integration, automated metadata maintenance, automated TOP ingress or fleet rollout; Model B parked; R2 terminal). It is asserted mechanically by `v5/policy/v5-scope-policy.json`.
- **Not done by this package:** no implementation, merge, deploy, release or production change. The Strategic Plan revision candidate (`v5/14`) is a proposal only and is not admissible.
