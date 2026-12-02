# What v0.3 corrects or supersedes in v0.2

| v0.2 statement | v0.3 |
| --- | --- |
| START_HERE and D06: a cloud CTO dispatches each job through a protected `workflow_dispatch` workflow. | The host pulls approved plans from a queue on `main` (DESIGN C1). Dispatch by a cloud session is optional and unproven. |
| D09: the first pilot uses an exact per-job operator approval; standing grants are a later policy choice. | Unchanged for the pilot. For operation, approval of the plan pull request is proposed as the grant (DESIGN C2, HX1). |
| START_HERE "First proof": publication, independent audit, "one bounded same-PR repair". | Kept, with the owner's lane flow stated exactly: spec and code in one pull request, audit findings as failing tests on it (DESIGN C3). |
| IMPLEMENTATION_PLAN: P3 (dispatch) before P4 (publication and exact-head remediation). | P4 first (DESIGN C5). |
| D07 and ARCHITECTURE "Mandatory privacy cutover": private "before deploying it to the Hetzner host" and "before deployment to any host". | An older release is already deployed on C1 for Manus. The surviving rule is private before the executor host receives the runtime, a runner or credentials (DESIGN C11). |
| OPERATOR_INTENT non-goal: no workstation, IDE or relay. | Unchanged. v0.3 adds: the Manus adapter and its C1 deployment are also outside this work (DESIGN C10). |
| P1: "Pin Linux toolchain and governance runtime; prove bootstrap and provider probe directly on the Hetzner host." | The bootstrap is its own lane first, `CLI-BOOTSTRAP`, provable in a clean container before any host exists (DESIGN C9, build step 0). |
| OPERATOR_INTENT: "Operator reports that Program Execution campaigns already run with DeepSeek-backed Claude Code in a local development environment." | Still true as the owner's report. v0.3 adds what was read: that local route is `scripts/claude-deepseek.sh` with the key in `.env.local`, which the governed skill marks as a failure, and the governed route is absent from the settings template (EVIDENCE section 2). |
| D15: provider data eligibility must be expressly approved. | The owner approved the DeepSeek pre-pilot on Cursor-Governance source (decision HX-PREPILOT). Standing use for hosted execution is still open (HX2). |
| D17: spending ceilings pending. | Still pending (HX5). |
| Nothing on a live-run gate. | A live rail run is an acceptance gate where one exists (DESIGN C12). |
