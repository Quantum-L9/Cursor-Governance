<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# RES-FEEDBACK — phase E, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-resolver`
- Base: `4da3302d8f2aa9fad35d47ac589c216fd9627ed5`
- PR ownership: merged: l9-ci-debt-resolver#85
- Order dependencies: none
- Work units (V3): RE-01, RE-02, SD-03
- Acceptance cases: E01, E02
- Findings: F09, F26, NF08

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-resolver#85: merged as `fbad19417f635fedef7d9901b1d95de06501d2e4` into main; PR head `70d127f6c0482c225433f536a9191f92f4cf42ec`, audited head `70d127f6c0482c225433f536a9191f92f4cf42ec`

## Frontier (amendment A4)

- Rank: 2 (with RES-FEEDBACK, RES-KNOWLEDGE)
- Objective: Real SDK evidence in failed-run feedback (producer found, NF17)
- Unlocks: E09/E10 on a real failed run; knowledge documents with real findings for Intelligence
- First real consumer: Intelligence corpus via resolver-feedback-listener
- Remaining blocker: merged (#85 fbad1941; #86 0e392ae5, #88 a0c000ca); no bundle with >=1 finding has reached feedback, so E01/E02/E09/E10 stay IMPLEMENTED_NOT_RUN (owner: any consumer with a real finding; independent repeat (D23))

## Required behaviour

Iterate every `evidence/evidence_*.json` bundle (`l9.evidence-bundle/v1`) instead of `bundles[0]`, running the existing `build-feedback-event` once per bundle and `publish-feedback` once per event, inside the workflow only (the CLI takes one `--evidence-bundle`; no CLI change). Leave the `--SDK-knowledge` input as it is today: replacing it is RES-KNOWLEDGE. `RESOLVER_REF` is advanced in a separate follow-up commit after this PR merges, never in this PR (the pin must name an existing ancestor, as `4e0ecf05` does today). `event_id` and `idempotency_key` derive from the failure fingerprint, not the bundle (`feedback/builder.py:76-87`), so two bundles with the same fingerprint intentionally collapse to one event at the ingress.

## Allowed write scope

- .github/workflows/resolver-feedback.yml
- tests/feedback/test_feedback_workflow_bundles.py (new)

## Read-only dependencies

- src/l9_debt_resolver/cli.py (`build-feedback-event`, `build-sdk-knowledge`)
- src/l9_debt_resolver/acquisition/evidence_bundle.py
- docs/templates/resolver-feedback-listener.yml

## Prohibited

- SDK private imports
- changing the knowledge-document construction (RES-KNOWLEDGE)
- secret names or values

## Witnesses

- Known-bad: at the pin, two `evidence_*.json` bundles with different failure fingerprints produce one event (`bundles[0]`)
- Known-good: after the change the same fixture produces two schema-valid events with different `event_id`s; one bundle behaves as before

## Native validation (resolve from the target's Repo.mk before running)

- make test-fast
- make test

## Acceptance

Workflow-script test: N bundles in yield N events and N publish calls; 0 bundles yield none and the job reports `usable=false`.

## Stop conditions

- Per-bundle publishing needs a CLI or schema change: stop and re-plan with RES-KNOWLEDGE
- A distinct event per same-fingerprint bundle is required (builder change: re-plan)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
