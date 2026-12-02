# Lane SONAR-DEEP-CONTRACT

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, NIGHTLY-FIXES. Builder: b3. Route: master's ruling SONAR-ROUTE (option C), its own lane PR. Spec as handed over by the CTO (SPEC-IN-PR).

## Spec (CTO)

"The nightly .github/workflows/sonarcloud.yml deep admission has failed since at least 2026-11-29 (job 143296313158): deep_contract value 'cursor-governance-deep/v1' contains '/', rejected by the token regex ^[A-Za-z0-9._:-]{1,200}$. Acceptance: (1) diagnose which side owns the rule: find where the regex lives (this repo or l9-ci-core via a reusable workflow or pinned tool) and where 'cursor-governance-deep/v1' is set, plus every other consumer and producer of that token; (2) if the regex lives in l9-ci-core, change NOTHING and report the finding to the CTO; (3) if both live here, fix the side that is wrong per its own contract, and never widen the validation regex unless every other consumer is shown safe in the PR body; (4) a test or validator run proves the nightly admission passes."

Ruling: deep_contract is checked by exact equality with `cursor-governance-deep/v1`; the shared token regex is not widened and the other inputs keep it; no other workflow file is touched.

## Diagnosis

- **Producer (owns the identity):** l9-ci-core's nightly planner. Its registry `.github/nightly/deep-entrypoints.json` admits `{"repository": "Quantum-L9/Cursor-Governance", "workflow": ".github/workflows/sonarcloud.yml", "contract": "cursor-governance-deep/v1", "scheduling": "dispatch"}`, and `docs/nightly-deep-consumer-contract.md` records "Quantum-L9/Cursor-Governance (admitted 2026-11-20, `cursor-governance-deep/v1`)". l9-ci-core is not changed.
- **Consumer (the wrong side):** `.github/workflows/sonarcloud.yml`, step "Admit dispatch before any heavy step". Its `token_ok()` (`^[A-Za-z0-9._:-]{1,200}$`) was applied to `utc_slot`, `deep_contract` and `dispatch_key`. Applied to `deep_contract` it refuses the identity its own contract admits.
- **Effect:** every nightly `SonarCloud apply` run fails at admission. All of the last 10 runs, 2026-11-23 to 2026-12-02, failed, the latest being job 143296313158 at `2c703045` with `DEEP_CONTRACT: cursor-governance-deep/v1` and "deep_contract is missing or not a canonical token".
- **Every other consumer of the token:** in the same workflow it is only echoed into `nightly-suite-receipt.txt`. `ops/scripts/tests/test_sonarcloud_workflow.py` asserts only that the input exists. `ops/scripts/tests/test_l9_analysis_governance.py` names it in a comment. No other workflow or script reads it.
- **The other inputs:** `utc_slot` (`2026-12-02`) and `dispatch_key` (`nd1-<hex>`) satisfy the regex and keep it.

## Change

- `.github/workflows/sonarcloud.yml`: `token_ok deep_contract` is replaced by an exact-equality check against `cursor-governance-deep/v1`, which is stricter than the regex for this input. `token_ok` and its regex are unchanged for `utc_slot` and `dispatch_key`.
- `ops/scripts/tests/test_sonarcloud_workflow.py`: `DeepContractAdmissionTests` runs the admission step's own script under bash.
  - The producer's identity is admitted in plan and apply mode.
  - Another contract, a prefix and an empty value are refused.
  - Injection-shaped values (newline, trailing space, `;`) are refused.
  - The other two inputs still use the regex and refuse a `/`.

## Acceptance evidence

- New tests against `main`'s workflow: 3 fail, including the producer identity, which reproduces the nightly failure. With the change, `test_sonarcloud_workflow.py` passes 26 tests and 18 subtests. `actionlint` is clean.
- **Proof on GitHub is NOT RUN before merge.** It is the next nightly deep admission on `main` after merge, or a dispatch where permitted.

## Replacement record

This lane was first published as #1361. CI's gitleaks (default rules, every commit in `PR_BASE..PR_HEAD`) reported a `generic-api-key` hit at `ops/scripts/tests/test_sonarcloud_workflow.py:426`. The value was a nightly `dispatch_key` copied from a public run log into the test fixture. It is a non-secret idempotency key with no authentication power: the workflow uses it only for `run-name`, the `concurrency` group and duplicate-run detection. The replacement branch carries the low-entropy fixture `f"nd1-{_ADMIT_SHA}"` from its first commit, so the value is in no commit, and #1361 is closed naming this PR (§6.2.20 item 6 draft, LAW-PR-SPRAWL).
