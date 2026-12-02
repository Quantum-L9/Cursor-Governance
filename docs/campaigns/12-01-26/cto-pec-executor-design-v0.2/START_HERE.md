# CTO-PEC hosted execution | candidate design pack v0.2

**Date:** 2026-12-01 (operator local date); v0.2 operator revision  
**Status:** DESIGN_CANDIDATE / NOT_FROZEN / NOT_ADMITTED / NO_EXECUTION_GRANT  
**Locked sole host platform:** dedicated Hetzner x86-64 Linux executor (SKU and purchase still pending)  
**Implementation and dispatch owner:** Quantum-L9/Cursor-Governance (same repository; private conversion is a hard prerequisite)  
**First proof:** one authorized lane, one disposable DeepSeek-backed Claude Code CLI worker, one existing governed publication, one independent Claude Code Web audit, one bounded same-PR repair, one verified merge and closeout.

## Read order

1. `OPERATOR_INTENT.yaml` -- intent supported by the conversation; no invented approval.
2. `DECISIONS.yaml` -- settled boundaries versus recommended choices and unresolved operator decisions.
3. `ARCHITECTURE.md` -- authority, transport, runtime topology, alternatives, ownership and failure model.
4. `DISPATCH_AND_RECOVERY.md` -- exact behavioral interface and state/evidence flow, including same-PR remediation.
5. `IMPLEMENTATION_PLAN.yaml` -- dependency-ordered lanes, repository anchors, scope, deliverables, blockers.
6. `ACCEPTANCE_MATRIX.yaml` -- independent positive and negative criteria, including real-host tests.
7. `HOST_OPERATIONS.md` -- provisioning, isolation, budgets, rollout, recovery, and runbook.
8. `SOURCE_EVIDENCE.md` -- immutable source references and limits.
9. `IMPLEMENTER_HANDOFF.md` -- read-only discovery entry; when approved, derive bounded execution briefs through existing governance machinery.
10. `PACK_VALIDATION.json` and `SHA256SUMS` -- packaging checks only.

## Critical finding

The operator locked Hetzner and removed all workstation execution from scope. After the current deployment sprint, the operator will make Cursor-Governance private. Independently verify the same repository ID and private visibility before deploying governance to the host, registering its runner, installing hosted dispatch credentials or executing a campaign. At revision time the repository is still public; this is a pending activation prerequisite, not a completed change. Design and separately authorized code work may proceed before the cutover, but not live hosted installation or dispatch.

The selected design uses a dedicated protected dispatch workflow inside the same private Cursor-Governance repository. Do not create a dispatch-only repository. Private visibility alone is insufficient: restrict the runner to the trusted workflow and protected ref, exclude normal CI and untrusted PR execution, and prove the restriction independently. If that cannot be enforced, stop and route the transport blocker. No arbitrary command endpoint, no new scheduler, no new model agent identity, no production deployment runner reuse. No workstation bootstrap or fallback.

The existing campaign front door requires genuine explicit operator invocation plus a matching ACTIVE coding-agent projection. Do not fabricate operator words, bypass the mode gate, or equate a CTO message with authorization. Remote delegation requires an approved, enforced binding to the original operator's scope. The first pilot can use an exact per-job operator approval. Standing grants are a later explicitly approved policy choice.

This is a detailed proposal for review and implementation planning. It is not a canonical L9 projection, GARReceipt, compiled execution contract, deploy manifest, actual provisioned runner, or permission to mutate a repository. The GAR observer profile was located but a current produced bundle and producer verification receipt were not obtained. Resolve that gap before any architecture freeze or canonical conformance claim. The source owner must re-resolve live revisions before executing. No live tests or deployment were performed.
