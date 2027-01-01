Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: SELFTEST-PLAN-HOLD
Brief-Kind: builder
Brief-SHA256: c1a14c30ffd54865755ab1aa88d68468bf1ee1b52d2a3f967091fd696eb2ac6d
Repository: Quantum-L9/Cursor-Governance

# SELFTEST-PLAN-HOLD: the plan-simple self-test keeps its files outside the checkout

## CONTEXT
`skills/l9-plan-simple/scripts/self_test.py` renders plans and builds receipts in a working folder, and `tests/skills/l9_plan_simple/test_section_receipt.py` runs it. The suite runs in parallel, and one test compares the whole checkout before and after a hook run. The self-test therefore keeps its files in its own temporary directory.

## WRITE PATHS
- `skills/l9-plan-simple/scripts/self_test.py`
- `docs/campaigns/12-31-26/autonomy/lanes/SELFTEST-PLAN-HOLD.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/SELFTEST-PLAN-HOLD.md`.

1. The self-test makes its working folder in a temporary directory and removes it at the end, also after an error.
2. Every check of the self-test stays as it is, and its output and exit codes stay the same.
3. No other script and no test changes.

Acceptance criteria:
- The self-test passes from the repository root, as `SKILL.md` names it.
- While it runs, `git status --porcelain --untracked-files=normal` in the checkout shows nothing new.
- `tests/skills/l9_plan_simple`, `tests/skills/test_l9_plan_simple_embedded.py` and `ops/scripts/tests/test_governance_refresh_receipt.py` pass together in parallel.

## Result

- The self-test makes a small git repository in a temporary directory, with a copy of the one evidence file that its run names, and works there. The plan tools read only under their working directory and want the workspace in a git work tree.
- The temporary directory is removed at the end, also after an error.
- The small repository needs no network, no global git identity and no signing.
- All 20 checks, the output and the exit codes are unchanged. It passes from the repository root and from the skill's own folder.
