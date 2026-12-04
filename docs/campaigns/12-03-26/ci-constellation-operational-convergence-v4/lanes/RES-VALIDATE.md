<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# RES-VALIDATE — phase V, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-resolver`
- Base: `4da3302d8f2aa9fad35d47ac589c216fd9627ed5`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): RE-08, SD-08
- Acceptance cases: V01, V02, V03, V04, V05
- Findings: F21, AR02, NF14

## Required behaviour

Run the `original_failure` step before the patch and require fail-then-pass; compute boundaries/contracts/edges from the patched tree, not `expected_*`; make `graph_delta` a real comparison; mint `validation_result_id` from observed step digests; keep the offline JSON path but label its output non-authoritative.

## Allowed write scope

- src/l9_debt_resolver/validation/json_gateway.py
- src/l9_debt_resolver/validation/service.py
- src/l9_debt_resolver/runtime/remediation_service.py
- tests/validation/
- src/l9_debt_resolver/validation/models.py
- src/l9_debt_resolver/validation/protocol.py

## Read-only dependencies

- src/l9_debt_resolver/validation/runner.py (allowlist unchanged)
- remediation/policy.py

## Prohibited

- widening the command allowlist
- running commands from untrusted documents outside the allowlist
- an SDK schema

## Witnesses

- Known-bad: a supplied result id, copied expected deltas, a failure that does not reproduce before the patch, and an unexpected import each fail validation
- Known-good: a real bounded repair (fixture repo) passes with an observed, re-derivable result id

## Native validation (resolve from the target's Repo.mk before running)

- make check
- make test-fast
- make test

## Acceptance

V01-V05 pass on a fixture repository; R still requires E evidence before any remote use.

## Stop conditions

- Needs an SDK public contract (route SDK-EVAL-API)
- Needs remote execution

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
