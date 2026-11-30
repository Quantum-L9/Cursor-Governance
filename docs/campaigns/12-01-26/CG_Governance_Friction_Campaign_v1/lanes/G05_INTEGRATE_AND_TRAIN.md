# Lane G05: Integration covers every open PR on the base; the train proves byte identity

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G05` (INTEGRATE_AND_TRAIN), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `35161cfb`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: S40, T15 (integration), S33.
- Dependencies: none.

## OBJECTIVE

Integration builds base + train PRs only, so open PRs the swarm did not write are missed; the train does not check that the merged base equals the tested tree.

## EVIDENCE (verified 2026-11-30 on `main` @ `23e69af7`, rechecked at `35161cfb` where cited)

- `ops/autonomy/cto_integrate.py:980` merges base + every train PR head.
- `ops/autonomy/cto_train.py:1-41`, `:802-811` (plan|run|verify-head); no byte-identity step.

## PROPOSED FIX (one bounded change)

`cto_integrate build --include-open-on-base` (names each open non-train PR and whether it was included or excluded, with reason); `cto_train run` ends with a tree-hash comparison of the merged base against the integration-tested tree and reports a mismatch as a failure.

## WRITE PATHS

- `ops/autonomy/cto_integrate.py`
- `ops/autonomy/cto_train.py`
- `tests/ops/autonomy/test_cto_integrate.py`
- `tests/ops/autonomy/test_cto_train.py`

## TESTS

- a foreign open PR on the base is listed and included
- train run with an altered base tree reports MISMATCH

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
