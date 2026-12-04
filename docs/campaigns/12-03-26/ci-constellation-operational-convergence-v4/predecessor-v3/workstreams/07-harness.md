# Harness: qualify the production execution and replay boundary

**Owner:** `l9-harness`. Main `dcd461c26417020523cf0fa26b2a9ba119ee5360`; no visible GitHub release. Lane A/H. F15/F19; U08/U09. Local functionality and wheel validation are substantial; do not repeat the implementation roadmap. `VALIDATION.md` reports production cross-repository integration blocked by external authority.

| Work unit | Work and acceptance |
|---|---|
| HA-01 | Resolve four named external blockers independently: immutable Assurance production release tuple; actual production plan/schema/vectors; trusted SDK producer/build/check tuple; Core hosted shadow parity. Verify current applicability and route to correct owner. No invented trust data or local shadow fixture passed off as hosted proof. |
| HA-02 | Re-run native validation on exact candidate and actual package/install; prove admitted plan subject/profile/contract compatibility, deterministic bounded execution/replay, actual witness identities, relevant refusal on tampered or stale plan and incompatible versions. Compare historical local proof rather than rewriting it. |
| HA-03 | Execute one actual owner-authorized Assurance plan with trusted SDK and Harness binding on isolated exact subject. Verify clean and failing witnesses, incomplete execution and cancellation, evidence producer/build/check provenance, resource/permission bounds and immutable replay receipts; do not alter check semantics. |
| HA-04 | Independently verify returned evidence in Assurance and actual Core hosted shadow evaluation where applicable. Harness may execute/replay but cannot issue policy verdict, publish required check, repair or authorize. Record actual Core shadow parity or explicit external blocker. Do not add mandatory PR hop. |
| HA-05 | Publish verified compatible artifact only when owner release gates satisfied; install from exact release and replay representative plan. If external dependency unproved, distinguish package readiness from production integration and defer production-ready claim. Governed CI restore #32 if still applicable. |

**Wake condition:** actual trusted plan and release identities from Assurance and SDK. Local qualification can proceed before those dependencies; hosted acceptance cannot. No new orchestration service or runtime host unless existing environment demonstrably insufficient and separately approved.

## Noncircular realization
Run local inventory, package validation and fixture-only probes early after P0 (HA-01/02 preparation); H exit depends on actual approved Assurance release/trust tuple A and applicable Core hosted conditions. A's producer release is not gated on H. Publish a scoped Harness package only on its own compatible proof; hosted claims require H04, never infer from packaging. A/H are not required debt-loop phases unless actual applicable authority at G proves a narrower required seam.
