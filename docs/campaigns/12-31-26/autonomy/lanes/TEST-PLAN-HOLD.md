Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TEST-PLAN-HOLD
Brief-Kind: builder
Brief-SHA256: d48ccb6fddfbfcd89e0c85102527ad4a79513db69340f09d0d8c6831bfe036ad
Repository: Quantum-L9/Cursor-Governance

# TEST-PLAN-HOLD: the plan pipeline tests keep their folders outside the checkout

## CONTEXT
`tests/skills/l9_plan_simple/test_plan_pipeline.py` creates a working folder for each test. The suite runs in parallel, and `ops/scripts/tests/test_governance_refresh_receipt.py` compares the whole checkout before and after a hook run. Each test therefore keeps its files in its own temporary directory.

## WRITE PATHS
- `tests/skills/l9_plan_simple/test_plan_pipeline.py`
- `docs/campaigns/12-31-26/autonomy/lanes/TEST-PLAN-HOLD.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/TEST-PLAN-HOLD.md`.

1. The folders of `_hold` are made in the temporary directory that pytest gives to each test.
2. Every assertion stays as it is. No test is skipped, removed or serialized.
3. No other test and no product code changes.

Acceptance criteria:
- The two test files pass together in parallel, repeated at least ten times.
- While `test_plan_pipeline.py` runs, `git status --porcelain --untracked-files=normal` in the checkout shows nothing new.
- All tests in `tests/skills/l9_plan_simple` pass.

## Result

- `_hold` makes a small git repository in the test's temporary directory, with a copy of the one evidence file that the plans name, and returns a folder inside it. The tools run from that repository, because they write only under their working directory and want the workspace in a git work tree.
- The small repository needs no network, no global git identity and no signing.
- The latch of `test_v8_pipeline_clears_only_a_matching_latch` lies at the top of its own repository and the workspace is a subfolder, so the test covers clearing the latch at the top.
- All 35 assertions are unchanged, and the tests stay in their xdist group.
