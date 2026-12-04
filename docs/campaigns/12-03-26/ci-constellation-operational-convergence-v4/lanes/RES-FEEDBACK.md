<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# RES-FEEDBACK — phase E, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-resolver`
- Base: `4da3302d8f2aa9fad35d47ac589c216fd9627ed5`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): RE-01, RE-02, SD-03
- Acceptance cases: E01, E02
- Findings: F09, F26, NF08

## Frontier (amendment A1)

- Rank: 2 (with RES-FEEDBACK, RES-KNOWLEDGE)
- Objective: Real SDK evidence in failed-run feedback (producer found, NF17)
- Unlocks: E09/E10 on a real failed run; knowledge documents with real findings for Intelligence
- First real consumer: Intelligence corpus via resolver-feedback-listener
- Remaining blocker: feedback-event schema field for absence (Intelligence owner); a bundle with >=1 finding (owner: Intelligence owner)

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
