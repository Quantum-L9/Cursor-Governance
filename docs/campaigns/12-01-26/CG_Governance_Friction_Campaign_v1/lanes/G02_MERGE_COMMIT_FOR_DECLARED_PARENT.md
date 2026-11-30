# Lane G02: `stack_safe_merge.py` honours a declared stack parent

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G02` (MERGE_COMMIT_FOR_DECLARED_PARENT), priority P1-HIGH, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `35161cfb`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T18.
- Dependencies: none.

## OBJECTIVE

The tool picks the merge method at merge time from the PRs that are open then. A stack parent whose child PR is not open yet is squashed (Constellation.Gate#57), and the caller cannot require a merge commit (Gate#59 got one only because the probe found a reason).

## EVIDENCE (verified 2026-11-30 on `main` @ `23e69af7`, rechecked at `35161cfb` where cited)

- `ops/autonomy/stack_safe_merge.py:152-153` `ANCESTRY_SAFE="merge"`, `UNSTACKED="squash"`.
- `ops/autonomy/stack_safe_merge.py:471-530` `select_merge_method`: merge only when open children, an open containing PR, a long-lived head, or a failed containment probe; otherwise squash.
- `ops/autonomy/stack_safe_merge.py:1163-1193` CLI: `--repo --pr --keep-branch --print|--json|--run|--queue --head-sha --long-lived-base`; no method input.
- `ops/autonomy/stack_safe_merge.py:549-573` `merge_argv` takes `chosen['method']` only.

## PROPOSED FIX (one bounded change)

Add `--require-merge-commit` (alias `--stack-parent`). It can only strengthen the method to `merge`, never select squash or rebase. `select_merge_method` takes it as an input, records `requested_by_caller: true` and a reason in the selection JSON, and still runs every existing probe, the authorization check, the live-head check and the never-waive set. With the flag, the head branch is also kept (`keep_head_reason`), so a child opened later still finds its base.

## WRITE PATHS

- `ops/autonomy/stack_safe_merge.py`
- `tests/ops/autonomy/test_stack_safe_merge.py`

## TESTS

- no children + flag ⇒ method `merge`, `requested_by_caller` recorded, head kept
- no children, no flag ⇒ unchanged (`squash`)
- children + flag ⇒ `merge` (no change), reason names both
- flag does not skip authorization, head-sha or never-waive refusals

## DECISION

none (strengthen-only; touches merge tooling, not merge authority). CTO confirms.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
