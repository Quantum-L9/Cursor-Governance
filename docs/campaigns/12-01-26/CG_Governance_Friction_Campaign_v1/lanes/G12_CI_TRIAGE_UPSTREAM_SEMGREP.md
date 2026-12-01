# Lane G12: Route Core-owned Semgrep findings upstream in `ci_triage.py`

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G12` (CI_TRIAGE_UPSTREAM_SEMGREP), priority P3-LOW, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T14 (CG side), S11.
- Dependencies: none.

## OBJECTIVE

Core central Semgrep reports false positives on consumer test code (91 on CEG); `ci_triage` classifies every semgrep finding as `code` and routes it to the lane owner.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/ci_triage.py:13` semgrep ⇒ `code`.
- No repo doc says Semgrep waivers live in l9-ci-core (grep for semgrep + waiver/exempt outside `docs/plans`).
- CEG CTO triage table: `.l9/cto-mode/semgrep-triage-2026-11-30.md` in the CEG CTO's workspace (not readable here).

## PROPOSED FIX (one bounded change)

Add an `upstream:core` class for Semgrep findings from Core rule ids on test paths, with the message naming l9-ci-core as the waiver owner.

## WRITE PATHS

- `ops/autonomy/ci_triage.py`
- `tests/ops/autonomy/test_ci_triage.py`

## TESTS

- Core rule id on a test path ⇒ `upstream:core`
- same rule on product code ⇒ `code` (unchanged)

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
