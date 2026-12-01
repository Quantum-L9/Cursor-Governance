# Lane G09: Facade guard compares with Core; `ops/scripts/tests` joins the fast list

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G09` (FACADE_GUARD_AND_FAST_TESTS), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: F1 (guard); F3 fast-list join behind D11.
- Dependencies: none.

## OBJECTIVE

The Makefile guard compares against a hard-coded hash prefix and never reads Core, so Core drift shows up only as a red required check; `ops/scripts/tests` is not in `test-fast` although its fork loop is fixed.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `tests/ops/scripts/test_makefile_capability_graph.py:29-33,179-190` (`FACADE_SHA256_PREFIX="7ac0aec8e961d2b7"`), `:218` bounded literal selection.
- #1166 merged as `12808098`.
- `Repo.mk:208-212` `REPO_TEST_FAST_PATHS`; `ops/scripts/tests` never listed (`8295a3ce`).
- F3 fix: `c95e14f9` (#1203); `ops/scripts/tests/conftest.py:28-151`; `ops/scripts/tests/test_fixture_wrapper_reentry_guard.py` (26 passed, 2026-11-30).

## PROPOSED FIX (one bounded change)

Add a test that fetches Core's `tools/l9_repo/facades/make-v2.mk` at a pinned Core ref over REST and compares bytes with the root `Makefile`; it reports UNKNOWN (never PASS) when the fetch fails. Re-adding `ops/scripts/tests` to `REPO_TEST_FAST_PATHS` is NOT a default: it is decision D11, because Core's expense judge must keep classifying `test-fast` as BOUNDED_FAST and the suite's cost there is unmeasured. Only after D11 = yes, measure `make test-fast` time and coverage with the suite and append it.

## WRITE PATHS

- `tests/ops/scripts/test_makefile_capability_graph.py`
- `Repo.mk` (only after D11)

## TESTS

- one-byte-different fixture fails the compare
- fetch failure ⇒ UNKNOWN/skip-with-reason, not pass (documented exception per rule 95)
- bounded-literal-selection test still passes with the new path
- measured test-fast duration and coverage recorded in the PR

## DECISION

D11 for the `Repo.mk` part; the facade guard needs none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
