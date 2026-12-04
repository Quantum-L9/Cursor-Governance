# V4 scope amendment: manual qualification, no org CI activation

O10: Operator directive (2026-12-03): "I don’t want these two repos becoming part of org ci yet". No new org-CI onboarding, no use of either product as a central CI stage, no Core/SDK/ruleset or fleet activation change, including disabled-by-default integration scaffolding. Preserve existing required checks, existing inherited governance and native verification/release workflows. Existing CI is not to be disabled or bypassed. Any change to inherited participation requires separate explicit authority. Manual, authorized, revision-bound qualification only; a subsequent activation campaign requires explicit operator reauthorization.

## Changed dependency and priority decision
The original V2/V3 campaign envisioned automatic metadata and continuous topology updates via centralized CI after qualification. Operator now defers that activation. This is a schedule/scope decision, not a new semantic law or withdrawal of existing required checks. The highest-leverage proof remains the actual add/remove/restore cycle and evidence-backed blast radius; release candidate and installed pair proofs remain mandatory. Native repository CI, existing inherited mandatory Core checks, conformance and release mechanisms may continue exactly as required. No new organization integration, even behind a disabled flag. Do not modify or disable existing org rulesets to implement this scope decision.

| Work | V4 disposition | Wake |
|---|---|---|
| Meta/TOP producer fixes, manual coverage and currentness | Active, gated by existing authority | Current approved scope |
| Memory compatibility/lifecycle and graph fidelity | Active external-owner dependency | Owner evidence/permission |
| P5 bounded drift | Unchanged; only explicit deferral can waive | Actual evidence or separate approval |
| T6 manual boundary | Active, no automation work | Verify disabled ingress and carrier policy |
| H-CTRL / Model B automatic control plane | Parked (planning choice to avoid needless work) | New explicit automation decision |
| H-CI / P6 central CI and P7 fleet | Parked by operator | New explicit activation decision and requalification |
| R0/R1/R2 | Freeze, released pair, installed manual replay and manual closeout | Existing release approval and evidence |

Alternative considered: keep a dark org-CI integration ready for later. Rejected because even disabled scaffolding increases scope and violates the user's deferment; native manual interfaces already enable the protected proof. No current evidence makes new central integration necessary for manual qualification. Model B can be revisited independently if the operator separately requests it. No changes to repositories, secrets, rulesets or services were made by the package author.

## Provenance and closure
`provenance/predecessor-v3.zip` is the exact prior archive (0450d3e4acc189517eaee03345104254fd13c59a0a591b73813cfae6b482ccf2). V2 and original handoff remain byte-identical. All V3 task IDs and acceptance scenarios retained; 2 tasks parked, T6 narrowed, R0 gains T6 boundary verification, R2 terminal for manual scope. Original P7 Z02/Z03 retain manual closeout subclaims and future rollout obligations. New X25 tests scope non-expansion. No future task auto-dispatches on release. This is a non-admitted planning successor; fresh authority and implementation grants still required.
