<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# SDK-REL-2 — phase A, wave 1, OWNER_DECISION

- Repository: `l9-ci-sdk / l9-assurance`
- Base: `SDK pyproject 2.0.0, tags v1.0.0/v0.1.0 only; Assurance trusts >=2.0.0 <3.0.0`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): SD-06, AS-01, AS-03
- Acceptance cases: A06
- Findings: F14, NF09, NF13

## Lane state

- State: BLOCKED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- Blocker: no SDK release since v1.0.0 (2026-07-31, commit f546f122d33601ea5a4b2592e3482c5c39eddd82) (owner: SDK + Assurance owners)

## Frontier (amendment A3)

- Rank: 6 (with CORE-ATTEST, SDK-REL-2)
- Objective: Owner decisions on control-plane attestation and SDK 2.0.0 release
- Unlocks: G and A phases
- First real consumer: Assurance seam test
- Remaining blocker: CORE-ATTEST: attestation red on every Core main push (run 47473433554), operator decision D27=B; SDK-REL-2: no release since v1.0.0 (owner: Org admin; SDK + Assurance owners)

## Required behaviour

Owner decides: release SDK v2.0.0 (immutable tag + digests) or correct Assurance's trusted range; then pin digests in Assurance `registry/producers.yaml` and set `requireSignature`.

## Allowed write scope

- none until decided

## Read-only dependencies

- registry/producers.yaml

## Prohibited

- agent-cut releases or tags

## Witnesses

- Known-bad: untrusted SDK digest refused
- Known-good: pinned SDK digest admitted

## Native validation (resolve from the target's Repo.mk before running)

- Assurance make test (incl. scripts/verify_replay.py)

## Acceptance

Release record or range-correction decision in DECISIONS.md.

## Stop conditions

- Release blocked by SDK-154 or other SDK red

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
