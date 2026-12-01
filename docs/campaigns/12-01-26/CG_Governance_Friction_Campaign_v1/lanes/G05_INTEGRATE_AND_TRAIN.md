# Lane G05: Integration covers every open PR on the base

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G05` (INTEGRATE_AND_TRAIN), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: S40, T15 (integration).
- Dependencies: none.

## OBJECTIVE

Integration builds base + train PRs only, so open PRs the swarm did not write are missed.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/cto_integrate.py:980` merges base + every train PR head.

## PROPOSED FIX (one bounded change)

`cto_integrate build --include-open-on-base` names each open non-train PR on the base and whether it was included or excluded, with the reason. (The train's byte-identity check, S33, moved to G02 with `cto_train.py`.)

## WRITE PATHS

- `ops/autonomy/cto_integrate.py`
- `tests/ops/autonomy/test_cto_integrate.py`

## TESTS

- a foreign open PR on the base is listed and included
- an excluded PR carries its reason

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
