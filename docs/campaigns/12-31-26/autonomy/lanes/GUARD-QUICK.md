Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: GUARD-QUICK
Brief-Kind: builder
Brief-SHA256: 31b06b12d6a405afca5181cd94522d18912486a207793ff647675ca68b5d93a5
Repository: Quantum-L9/Cursor-Governance

# GUARD-QUICK: the boundary test runs on every pull request

## CONTEXT
`tests/ops/autonomy/test_root_pe_boundary.py` reads every root file, so any changed file can change its result. `make test-fast` runs the quick set (`REPO_TEST_QUICK_PATHS` in `Repo.mk`) on every pull request, and after it the tests that a change reaches through its code. A test that reads the whole tree belongs to the quick set.

## WRITE PATHS
- `Repo.mk`: added lines only
- `tests/ops/scripts/test_fast_quick_set.py`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/GUARD-QUICK.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/GUARD-QUICK.md`.

1. The quick set contains the boundary test. The readers of `Repo.mk` (`merge_policy.py`, the capability graph test and Core's judge) see it there as a literal path.
2. The quick set stays a matter of seconds: the lane document names its time before and after.
3. No other test moves, and no other part of the phase changes.

Acceptance criteria:
- A test shows that the boundary test is in the live quick set.
- With Program Execution absent, the quick set still runs to its end.
- `make test-fast` with no selected tests runs the boundary test.

## Result

- One added line in `Repo.mk` puts the boundary test in the quick set, as a literal path. No other test moved.
- The quick set has 14 entries, one more than its cap allowed. The cap in `test_fast_quick_set.py` is now 14, and its comment names the boundary test as the one exception to "an entry in, an entry out".
- Time on 4 workers: 9.9 s before, 17.3 s after. `make test-fast` with no selected tests takes 19.5 s.
- A test runs the real recipe with a stub interpreter and finds the boundary test in its first call, with and without a selection from Core. Another one holds that no quick path lies in the folder of an optional consumer, so none of them disappears with it.
