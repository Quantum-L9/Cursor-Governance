<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# I-READBACK — phase I, wave 1, PROOF_REQUEST

- Repository: `feedback.quantumaipartners.com ingress (host owner)`
- Base: `listener deliveries 201 observed (latest run 47288716490, job 144891623354); storage unproven`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): IN-02, IN-05, RE-09
- Acceptance cases: I01, I02, I03
- Findings: F08, F13, U04, U16, NF19

## Lane state

- State: BLOCKED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- Blocker: host owner and storage root UNKNOWN; a 201 is admission, not storage (owner: Ingress host owner (operator))

## Frontier (amendment A4)

- Rank: 1 (with I-READBACK)
- Objective: Durable listener readback (201 is admission, not storage)
- Unlocks: T03 real corpus support, INT-EMIT stop condition, every corpus claim
- First real consumer: INT-EMIT (corpus-supported class)
- Remaining blocker: host owner and storage root UNKNOWN; I01-I03 and T03 BLOCKED (a 201 is admission only) (owner: Ingress host owner (operator))

## Required behaviour

Host owner of `serve-feedback-ingress` (feedback.quantumaipartners.com) runs, read-only: `l9-intelligence verify-store --storage-root <root>` (exit 0); looks up `feedback_event_14eb419d6237b3a43b9c6d5f9b8798fc66b95ccc3560d182507f7575d1d8d97b` in `ledger/events.jsonl` and confirms `records/<record_id>.json` exists; confirms an unknown id is absent; reports the deployed package version or digest and the storage root identity. The ingress has no read endpoint (NF19), so there is no remote readback.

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
