<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# RES-KNOWLEDGE — phase E, wave 2, PROOF_REQUEST

- Repository: `l9-ci-debt-resolver`
- Base: `Resolver main at execution`
- PR ownership: new branch
- Order dependencies: RES-FEEDBACK merged, PROOF: producer and artifact name of an `l9.finding-bundle/v1` for a failed run
- Work units (V3): RE-02, SD-03
- Acceptance cases: E09, E10
- Findings: NF08, F09

## Required behaviour

Build `--SDK-knowledge` with the existing `build-sdk-knowledge <finding-bundle>` from the failed run's SDK `l9.finding-bundle/v1`; when the run has none, record an explicit no-SDK-evidence outcome instead of the hand-written empty document (requires `build-feedback-event` to accept absence). Recording absence needs a field in the `l9.intelligence-feedback-event/v1` schema, which l9-ci-debt-intelligence ingests; that schema change and its Intelligence reader are cross-repository and are scoped when the proof arrives.

## Allowed write scope

- .github/workflows/resolver-feedback.yml
- src/l9_debt_resolver/cli.py
- tests/feedback/

## Read-only dependencies

- src/l9_debt_resolver/sdk/finding_bundle_adapter.py

## Prohibited

- fabricated knowledge documents
- feeding `l9.evidence-bundle/v1` to the finding-bundle adapter

## Witnesses

- Known-bad: at the pin, a failed run whose SDK finding bundle has findings yields a knowledge document with `findings: []` (the workflow hand-writes it)
- Known-good: the same run yields a knowledge document whose findings equal the bundle's; a run with no finding bundle yields an explicit no-SDK-evidence outcome

## Native validation (resolve from the target's Repo.mk before running)

- make test-fast
- make test

## Acceptance

E09 and E10 on a real failed run (run id).

## Stop conditions

- No producer uploads a finding bundle for failed runs: owner decision for SDK/Core
- The feedback-event schema change is refused by the Intelligence owner

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
