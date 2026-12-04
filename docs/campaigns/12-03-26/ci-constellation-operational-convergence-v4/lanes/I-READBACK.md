<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# I-READBACK — phase I, wave 1, PROOF_REQUEST

- Repository: `feedback.quantumaipartners.com ingress (host owner)`
- Base: `listener delivery 201 observed (run 47058892963); storage unproven`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): IN-02, IN-05, RE-09
- Acceptance cases: I01, I02, I03
- Findings: F08, F13, U04, U16

## Required behaviour

Host owner provides a read-only corpus readback for event `feedback_event_1c028202…` plus deployed package digest and storage identity.

## Allowed write scope

- none by agents

## Read-only dependencies

- Intelligence ingestion/http_ingress.py

## Prohibited

- production writes
- secret retrieval

## Witnesses

- Known-bad: unknown event id → not found
- Known-good: known event id → stored record

## Native validation (resolve from the target's Repo.mk before running)

- owner-run readback

## Acceptance

Readback receipt recorded.

## Stop conditions

- Owner declines: I live proof BLOCKED

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
