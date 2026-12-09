# CI-CORE-ECON-01: l9-ci-core verification efficiency and truth

| Field | Value |
|---|---|
| Repository | Quantum-L9/l9-ci-core |
| Status | deferred; launch on 2026-12-09 by operator |
| Reports to | master CTO (current: `session_01X2K62LK1ZCrB8z9G62ncGo`) |
| Predecessor campaigns, preserved, not restarted | `docs/campaigns/ci-core-analyze-01/` (Core repo); `docs/campaigns/pec-hardening-2026-12/` (CG) |
| Single-writer rule | The /lcto-pec CTO `session_01X2K62Gho9iFTjPiWxZt15v` owns the already-queued Core lanes listed in §3. This campaign takes over only what that CTO has not started. Confirm the split with it on day 1. |

## 1. Objective

Minimize the total cost of producing independently verified, correct changes through Core while preserving every required control. The metric is **billable cost per accepted change**, not workflow count or runtime alone. This is a convergence campaign over existing Core machinery: no tenth engine, no new telemetry backend, no new policy engine.

## 2. Baseline (census 2026-12-08)

All of it is re-verified at launch.

- `main` is `f750d4b` ("CI-LAT-2: scope merge groups by their range", #439).
- The only release is v2.0.0 (2026-08-29). Tags: v2.0.0 `450f6ec`, v2, v1.0.0, v1, v0.1.0.
- No open PRs.
- SDK consumption:
  - `.l9/sdk-compatibility.yaml:6-9` defaults to SDK `7de738e9`, with `4a887396` as the tested rollback.
  - The workflows' `provision-sdk` default is `bc678190` (e.g. `analyze-semgrep.yml:244`). **The two pins disagree.**
- `.l9/pr-classes.json`:
  - Cursor-Governance and l9-ci-core are both `shadow`;
  - `kill_switch: false`;
  - no repository is `on`.
- CI-CLASS promotion criteria (`docs/campaigns/ci-core-analyze-01/lanes/CI-CLASS-spec.md` §8, `:495-497`):
  - at least 48h AND at least 10 docs-class PRs with zero lean-vs-full mismatches;
  - one mismatch stops trust.
- Shadow counter: `shadow-mismatch.yml`, cron `41 */6 * * *`, rolling issue #421.
  - The CG CTO census says it hits its 30-min cap 3–4×/day (~100 runner-min/day) with no green run.
- `promotion-canary.yml`: 10,113 lines, **511,770 bytes**, against the 512,000 limit.
  - Shrinking it is owned by CG builder lane CORE-CANARY (in flight).
  - It costs about 45.8 runner-min and 100 jobs per Core PR.
- `control-plane-attestation.yml` fails closed without secret `L9_CONTROL_PLANE_TOKEN` (repo `administration:read`, Environment `control-plane-attestation`). Real settings drift is tracked in #226.
- `tools/nightly_sink.py` `retired()` (`:387-428`): a non-CodeQL tool with no SARIF tonight is retired and its alerts are closed as Fixed. This is lane SINK-RETIRE-Q1, already queued with the /lcto-pec CTO. Operator checklist item 1 (nightly App code-scanning write) is HELD on it.
- Cost judge (`tools/pr_expense_guard.py`): F-JUDGE-1 and F-JUDGE-2 are recorded in CG `docs/campaigns/pec-hardening-2026-12/lanes/CORE-JUDGE.md` §4. No issues exist. They block `.github#287`.
- No native gate-event emitter toward `l9-ci-debt-intelligence` exists.
- Open issues:
  - #440–#443
  - #429 (a base retarget does not trigger Analyze)
  - #427
  - #421
  - #380
  - #377 (service-backed test phase)
  - #354/#353 (duplicate)
  - #271
  - #226
  - #144 (Assurance mandates 7 controls; the constellation evidences 1; every run INDETERMINATE)

## 3. Lanes already owned elsewhere

Do not duplicate these.

| Lane | Owner |
|---|---|
| SINK-RETIRE-Q1, F-JUDGE-1/2, SEMGREP-PIN, CONTROL-PLANE-ATTEST, Core parts of CI-LAT-4 and CI-LAT-6 | /lcto-pec CTO |
| CORE-CANARY (canary shrink), Core pin PR, CI-LAT census and measurement, `pr-classes.json` `mode` key | CG CTO |

## 4. Lanes for this campaign

Each lane is one bounded PR.

| ID | Lane | Acceptance |
|---|---|---|
| ECON-0 | **Billing baseline.** Use the org billing usage API (repository, SKU, quantity, gross and net cost) and the detailed usage report (workflow path). Reconcile billed cost against runner-minute estimates. Public repositories on standard runners are free; say so. | ≥95% of billable usage attributed to repo/workflow, with the remainder explicit; billable cost per accepted change for each repo. A 403 becomes one operator-checklist item, never a guess. |
| ECON-1 | **CI-CLASS rollout.** Only after the /lcto-pec CI-LAT-4 lane qualifies the existing participants: expand to further repositories in descending *billed* savings. | Each repository passes the §8 criteria independently. Documentation consumed by validators, compilers or governance is never classed docs-only by extension alone. Kill switch and rollback are shown for each repo. |
| ECON-2 | **Same-subject reuse.** Census every trigger family (PR, merge_group, push, retry, schedule, reusable call) for re-execution of an already-verified subject, e.g. CG test-fast on push after a green merge group (DUP-CG-1, owned by CG CTO), or Core running make setup/validate/check/test in both Analyze and self-ci. Remove each duplicate with existing execution identity. | Every removal names the evidence that still covers the obligation. Base retarget (#429), policy change and merge-group subject change still re-evaluate. Success is never published because a check was skipped. |
| ECON-3 | **Setup overhead.** Measure checkout, tool acquisition, dependency install and classifier acquisition per job. Share a qualified input plan or cache only where required-check independence and isolation are preserved. | A measured before/after in billed minutes. No consolidation just to cut the job count. |
| ECON-4 | **Runner right-sizing.** Move lightweight jobs to the 1-core slim runner where capabilities allow. | Billed delta reconciled. No production host (C1) runs untrusted PR execution. |
| VER-1 | **Obligation-aware verification design** (doc 01, track D). This is a design-only spec. SDK resolves the affected scope; Assurance decides evidence sufficiency; Core orchestrates; Harness challenges. | The spec reuses Foundation requirement, evidence and currentness semantics. Unknown material dependency falls back to execution. No learned score waives a control. It must not depend on Cog. |
| VER-2 | **#144 Assurance INDETERMINATE.** Establish which of the 7 mandated controls have producers. Route the missing producers to their owners. | Each control is classified produced, unproduced (with owner) or not-applicable (with authority). |
| VER-3 | **Change-aware nightly scheduling.** Run deterministic validation on changed inputs or expired evidence, and vulnerability scans on advisory freshness. Keep independent periodic full-coverage witnesses. | No unchanged-input duplicate nightly; freshness bounds are declared. |
| VER-4 | **Native gate-event emitter** toward l9-ci-debt-intelligence (doc 01 C, first loop step). | It emits a canonical failure event from a real failing run; the Intelligence ingest reads it back. No fabricated attribution. |
| PIN-1 | **SDK pin reconciliation**: `.l9/sdk-compatibility.yaml` vs the `provision-sdk` default. Coordinate with the /lcto-pec CTO, which may already own it. | One pin source; a tested rollback is preserved. |

## 5. Dependencies on running campaigns

These never block them.

- **CG CTO.** It owns CG-side duplicates, the pr-classes `mode` key and the CORE-CANARY shrink.
- **/lcto-pec CTO.** It owns the queued Core truth lanes above. ECON-1 waits on its CI-LAT-4.
- **Foundation (`.github`, operator-launched sessions only).**
  - D7 (`check_admission_closure.py`) consumes Core's `Analyze (central Core)` job-log coordinates. A hosted receipt artifact from Core (D7 owner decision (d)) is a candidate VER lane, once the Foundation CTO files the issue.
  - `.github#287` waits on F-JUDGE-1/2.
- **Memory CTO.** None.
- **Conformance-auditor CTO.** It supplies independent audits of every PR.

## 6. Restrictions

- Publication is `PR_REMEDIATE=0 make pr` only.
- No raw push, `gh pr create`, force-push, admin-merge or hard reset.
- No skipped or xfail-ed tests, budget or cap raises, or renewed exceptions to get green.
- No secret values anywhere. No automatic Memory I/O. No C1 or deploy actions.
- Merge only on the master's CTO DIRECTIVE naming PR and head.
- Operator-reserved:
  - repo and org settings (CodeQL default setup, rulesets);
  - App permissions;
  - secrets;
  - release tags.

## 7. Done

- A billable cost per accepted change baseline and a reconciled post-change measurement.
- Each activated optimization has exact-subject qualification, adversarial comparison, rollback evidence and independent audit PASS.
- Required-check coverage is preserved.
- Zero known false-green regressions.
- Report verified outcomes and the exact remaining decisions, not a new roadmap.
