Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: NIGHTLY-LEFTOVERS
Brief-Kind: builder
Brief-SHA256: cc7503b92b322ad9d80e444c59900a63fbda881b5715058954253e1a065873e0
Repository: Quantum-L9/Cursor-Governance

# NIGHTLY-LEFTOVERS: the remaining test helpers write outside the checkout

## CONTEXT
The suite runs in parallel, and one test compares the whole checkout before and after a hook run. Tests and self-tests therefore keep their files in temporary directories. Two places still write in the checkout while they run, and two helpers that make a small git repository take over the caller's git environment.

## WRITE PATHS
- `skills/l9-plan/scripts/self_test.py`
- `skills/l9-plan-simple/scripts/self_test.py`
- `tests/skills/l9_plan_simple/test_plan_pipeline.py`
- `tests/environment/program_execution/test_core_manifest_shapes.py`
- `tests/skills/test_l9_plan_simple_embedded.py`: only the comment above the `git ls-files` call
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/NIGHTLY-LEFTOVERS.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/NIGHTLY-LEFTOVERS.md`.

1. `skills/l9-plan/scripts/self_test.py` keeps its campaign files in a temporary directory outside the checkout. When a tool it calls accepts only paths under its workspace, the self-test gives it a small workspace there, as the plan-simple self-test does.
2. `test_core_manifest_shapes.py` generates each template's manifest in a temporary copy of the template and compares it with the checked-in file, which it never writes.
3. The helpers in `test_plan_pipeline.py` and the plan-simple `self_test.py` that make a small git repository run git without inherited `GIT_*` variables.
4. The comment in `test_l9_plan_simple_embedded.py` describes where the self-test renders today.
5. Every check stays as it is, with the same output and exit codes.

Acceptance criteria:
- While the l9-plan self-test and the changed tests run, `git status --porcelain --untracked-files=normal` in the checkout shows nothing new, and the checked-in manifests keep their modification time.
- A manifest changed by hand in a copy still makes the manifest check fail.
- With `GIT_DIR` and `GIT_INDEX_FILE` set to another repository, both helpers work and that repository is unchanged.
- The changed tests, both self-tests and `ops/scripts/tests/test_governance_refresh_receipt.py` pass together in parallel.

## Result

- The l9-plan self-test keeps its campaign files in the system's temporary directory. The campaign renderer accepts paths there, so no small workspace is needed.
- The manifest check generates in a temporary copy of each template. A second test changes one digest in such a copy and expects the check to notice it.
- Both helpers run git without `GIT_*` variables. One test sets `GIT_DIR` and `GIT_INDEX_FILE` to another repository for each helper and compares that repository's files before and after.
- The comment in `test_l9_plan_simple_embedded.py` names the temporary directory.
- Every existing check, its output and its exit codes are unchanged.
