# What v0.3 changes or corrects in v0.2

| v0.2 | v0.3 |
| --- | --- |
| START_HERE ("dedicated protected dispatch workflow inside the same private Cursor-Governance repository"), D06 ("narrowly scoped GitHub workflow-dispatch ingress", proposed) and P5 (the CTO requests work and observes the run). | The host pulls approved plans from a queue on `main` (DESIGN C1). Dispatch by a cloud session is optional and unproven. |
| D09 (proposed): the first pilot requires "an exact, independently verified operator-approved campaign grant"; standing grants are a later policy choice. | Unchanged for the pilot. For operation, approval of the plan pull request is proposed as the grant (DESIGN C2; HX1, HX9). |
| START_HERE "First proof": publication, independent audit, "one bounded same-PR repair". | Kept, with the owner's lane flow stated exactly: spec and code in one pull request, audit findings as failing tests on it (DESIGN C3). |
| IMPLEMENTATION_PLAN: P3 (dispatch) and P4 (publication and exact-head remediation) both depend on P1 and P2, with no order between them. | P4 is built first (DESIGN C5). |
| OPERATOR_INTENT: private "before deployment to any host". D07 and ARCHITECTURE say before the Hetzner host receives the runtime. | The owner reports an older release already on C1 for Manus, so the OPERATOR_INTENT sentence no longer holds as written. D07 and ARCHITECTURE stand unchanged (DESIGN C11). |
| OPERATOR_INTENT non-goal: no workstation, IDE or relay. | Unchanged. v0.3 adds: the Manus adapter and its C1 deployment are also outside this work (DESIGN C10). |
| P1: "Pin Linux toolchain and governance runtime; prove bootstrap and provider probe directly on the Hetzner host." | The bootstrap is its own lane first, `CLI-BOOTSTRAP`, to be proven in a clean container before any host exists (DESIGN C9, build step 0). |
| OPERATOR_INTENT: "Operator reports that Program Execution campaigns already run with DeepSeek-backed Claude Code in a local development environment." | Still the owner's report. What was read: the repository's only DeepSeek launcher is `scripts/claude-deepseek.sh`, which takes the key from `.env.local` and which the governed skill marks as a failure, and the governed route is absent from the settings template (EVIDENCE section 2). Whether the owner's local setup uses that script is UNKNOWN. |
| D15 (proposed): provider data eligibility must be expressly approved. | The owner said yes to trying the pre-pilot (HX-PREPILOT); the master read that as covering Cursor-Governance source for that one run. Standing use is open (HX2). |
| D17: spending ceiling per lane and campaign, API rate ceiling, region, retention, access identity, provider model version: pending. | Still pending, all of it (HX5). |
| ACCEPTANCE_MATRIX and `release_condition` require real-host proof; there is no gate on a product live rail. | A live rail run is an acceptance gate where one exists (DESIGN C12). |
