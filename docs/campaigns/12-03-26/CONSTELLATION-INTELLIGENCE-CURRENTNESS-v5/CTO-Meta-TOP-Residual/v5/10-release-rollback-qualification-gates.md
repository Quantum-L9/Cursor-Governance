# Release, rollback and qualification gates

No gate in this document is opened by the planning assignment. Freeze and release require the operator (OD-10).

## Q1 — manual candidate qualification (S0–S7)
Protocol: [`../verification/manual-qualification.md`](../verification/manual-qualification.md) (V4, unchanged). Entry requires all of these:
- M3b green (exact Meta candidate plus TOP T2 head);
- T5 compiled-topology oracle green;
- H-MEM candidate reader plus H-MEM-REVIEW;
- H-ENV isolated stack provisioned (owner P3-TARGET; C1 untouched).

Run S0–S7 with an independent oracle, comparing the accepted source vector, the canonical frontier and the graph frontier at each step. Each step gets a receipt: PASS, FAIL, BLOCKED or NOT_RUN; a PASS is never recorded without a receipt. X27 and X31 are run here as consumer-side proofs. No production write.

## H-GRAPH
The TOP-owned typed blast-radius view (owner VIEW-OWNER), reading Memory-served records, equals the independent oracle on the same compiled topology. Native versus fallback is labelled explicitly, and the graph stays advisory.

## P5 — H-DRIFT
Either a bounded drift witness (OD-07 a) or an explicitly recorded deferral (OD-07 b). A missing witness without a recorded deferral blocks R0.

## R0 — freeze and release permission (operator)
All of the following must hold:
- M3b, T1b, Q1, H-GRAPH and H-DRIFT receipts;
- T6 O10 boundary still holds;
- H-MEM-REL released reader with release-container smoke green and the deployed build read back;
- compatibility proof: 1.0.0 consumer accepts with no retirement, and 1.1.0 consumer honours scope;
- rollback rehearsal plan written.

The operator authorizes the freeze and the release in writing (OD-10).

## R1 — ordered release (OD-09)
1. **Memory reader** released first, accepting 1.0.0 and 1.1.0 with scope retirement off until qualified.
2. **TOP exact `meta_ref`** already pinned (T1a). No floating tag is consumed.
3. **Meta** release: GitHub release plus Action at an exact tag. npm stays blocked (`docs/package-publication-decision.json`).
4. **TOP** release, pinning that exact Meta SHA.
5. **Installed replay:** S0–S7 again on the published, installed artifacts (Z02.m2).

## Rollback levers
- The consumer keeps accepting 1.0.0. Scope-driven retirement is off by default until Q1 proves it.
- No producer emits 1.1.0 to a production consumer before the Memory reader is released.
- Rollback is a forward patch release. Never move or delete a tag (X26). Never force-push.
- Each lane is reversible by a revert PR through `make pr`.
- No destructive deletion in Memory. The graph projection is rebuildable (ADR-074), and history intervals are preserved.

## R2 — terminal manual closeout
- X25 compare against [`evidence/o10-baseline.json`](evidence/o10-baseline.json), re-captured with [`tools/x25_baseline.py`](tools/x25_baseline.py). It must show no new workflow, ruleset, enrollment, variable, trigger or Core/SDK reference.
- Closure register (Z03).
- Campaign close per [`12-closeout-continuity.md`](12-closeout-continuity.md).
- R2 is terminal: H-CTRL and H-CI do not wake automatically.
