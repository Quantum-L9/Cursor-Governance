Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TYPE-CEILING
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: fdad5c6fe83133ed3cf85646f263023a553db2d57190b9a11c0eb106a4b830db

# TYPE-CEILING: the type-check ceiling moves down to today's count

## CONTEXT
`ops/config/mypy-error-ceiling.json` holds the highest number of mypy errors that a whole-tree run may have. The ceiling only goes down. It stands at 2809, and the count has fallen since it was set.

## WRITE PATHS
- `ops/config/mypy-error-ceiling.json`
- `docs/campaigns/12-31-26/autonomy/lanes/TYPE-CEILING.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/TYPE-CEILING.md`.

1. The count is measured with the repository's own whole-tree command on current main, in the locked environment, twice, with the same result.
2. The ceiling is set to exactly that count, and the file's other fields follow its own rules for a change.
3. No code, no configuration of the type checker and no exclusion changes.

Acceptance criteria:
- The whole-tree run passes at the new ceiling, and it fails at a ceiling that is one lower.
- The tests of the ceiling and of `ops/scripts/run_mypy_tree.py` pass.

## Result
The ceiling is 2748, the count of the whole-tree run at `main` `b4e0e6204afb652d2372af9213198c454f82f4c6`. It was measured twice in a fresh clone with the locked environment of the nightly job. The run passes at 2748 and fails at 2747.
