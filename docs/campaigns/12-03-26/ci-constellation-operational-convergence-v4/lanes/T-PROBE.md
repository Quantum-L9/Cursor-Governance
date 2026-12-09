<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# T-PROBE — phase T, wave 1, READY_LOCAL

- Repository: `l9-ci-sdk`
- Base: `e9407b71054eca7d2c1c2fdef9e63e6dbf268a02`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): SD-09, IN-10
- Acceptance cases: T01, T02
- Findings: F22, U14, DX07, NF23, NF24

## Lane state

- State: RECEIPT_RECORDED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- Note: Receipt evidence/T-PROBE-RECEIPT-2026-12-04.md exists; no D23 repeat and no SDK-owner class acceptance, so T01/T02 stay NOT_RUN.

## Frontier (amendment A3)

- Rank: 2 (with T-PROBE)
- Objective: Evaluator-control receipt and evidence-backed failure-class selection (A1 receipt R7: 49/49 canonical, 0 on held-out and decoy; class L9-PYTHON-BROAD-EXCEPT)
- Unlocks: INT-EMIT input; T03 once I-READBACK lands
- First real consumer: INT-EMIT; CEG (run 47301120016 ratchet co-cause)
- Remaining blocker: receipt recorded; independent repeat by a different agent (D23); owner acceptance of the class; NF23 SDK coverage, NF24 rule gap (owner: SDK owner)

## Required behaviour

With the pinned semgrep binary, run AST-ROUTING-001..004 through the public `SemgrepProvider` path on the fixtures plus held-out known-good/unrelated sources and a literal `L9_CANDIDATE_` decoy; record canonical identity via `l9_ci.identity.resolve_rule_identity`.

## Allowed write scope

- none in any repository: probe output goes to the lane receipt

## Read-only dependencies

- l9_ci/rulesets/semgrep/python/l9-routing.yml
- tests/fixtures/semgrep/rules/python/l9-routing.py*
- tests/rulesets/test_semgrep_rule_fixtures.py

## Prohibited

- claiming corpus support
- new rule IDs

## Witnesses

- Known-bad: fixture positives detected with canonical ids
- Known-good: held-out good + decoy produce no finding

## Native validation (resolve from the target's Repo.mk before running)

- pytest -q tests/rulesets/test_semgrep_rule_fixtures.py (semgrep present: must not skip)

## Acceptance

Evaluator-control receipt; T03 (real corpus support) stays BLOCKED on I-READBACK. A1 receipt (evidence R7) is EVIDENCE_READY for T01 and half of T02; both stay NOT_RUN until a different agent repeats it and the owner accepts the selected class.

## Stop conditions

- semgrep not installable at the pinned version

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
