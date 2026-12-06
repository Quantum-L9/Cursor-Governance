<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-ATTEST — phase G, wave 1, OWNER_DECISION

- Repository: `org control plane (Quantum-L9 ruleset 21895545)`
- Base: `ruleset 21895545 required_status_checks strict=false; no merge_queue rule (observed)`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): CO-08, CO-07
- Acceptance cases: S02, G01, G03
- Findings: F03, DX02, NF12

## Lane state

- State: BLOCKED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- Blocker: attestation is red on every Core main push (e.g. run 47473433554 at 7d41ba9b: 'FAIL required status-check freshness'); operator decision D27=B in the CTO decisions record (owner: Org admin)

## Frontier (amendment A2)

- Rank: 6 (with CORE-ATTEST, SDK-REL-2)
- Objective: Owner decisions on control-plane attestation and SDK 2.0.0 release
- Unlocks: G and A phases
- First real consumer: Assurance seam test
- Remaining blocker: CORE-ATTEST: attestation red on every Core main push (run 47473433554), operator decision D27=B; SDK-REL-2: no release since v1.0.0 (owner: Org admin; SDK + Assurance owners)

## Required behaviour

Organization owner chooses: (a) strict required checks on ruleset 21895545, or (b) a merge queue on the governed repositories; and provisions `L9_CONTROL_PLANE_TOKEN` (Administration:read) in environment `control-plane-attestation`. Note (D19): option (a) forces branch-up-to-date on every consumer PR fleet-wide.

## Allowed write scope

- none by agents: GitHub organization settings only

## Read-only dependencies

- l9-ci-core .l9/release-plane.yaml:39-41
- tools/verify_control_plane.py:690-770

## Prohibited

- editing the attestation, release plane or check names
- agent settings mutation
- token provisioning by agents

## Witnesses

- Known-bad: stale-base PR cannot merge green
- Known-good: attestation run PASS on freshness and immutable releases

## Native validation (resolve from the target's Repo.mk before running)

- control-plane-attestation workflow run

## Acceptance

Attestation run green (run id).

## Stop conditions

- Owner declines both: G for remote canaries stays BLOCKED; local lanes continue

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
