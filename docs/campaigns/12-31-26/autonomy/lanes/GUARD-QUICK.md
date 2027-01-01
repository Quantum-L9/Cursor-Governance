Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: GUARD-QUICK
Brief-Kind: builder
Brief-SHA256: 89c8e7bb917acf66bfadc7c0b1e63fbc9d4e44fe8e214a9e5e42c7640428b022
Repository: Quantum-L9/Cursor-Governance

# GUARD-QUICK: the boundary test runs on every pull request

## CONTEXT
`tests/ops/autonomy/test_root_pe_boundary.py` reads every root file, so any changed file can change its result. `make test-fast` runs the quick set (`REPO_TEST_QUICK_PATHS` in `Repo.mk`) on every pull request, and after it the tests that a change reaches through its code. A test that reads the whole tree belongs to the quick set.

## WRITE PATHS
- `Repo.mk`: added lines only
- `AGENTS.md` and `CANONICAL_LAW.md`: added text only
- `tests/ops/scripts/test_fast_quick_set.py`
- `tests/ops/scripts/test_fast_quick_set_audit.py`: the auditor's test, applied unchanged
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/GUARD-QUICK.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/GUARD-QUICK.md`.

1. The quick set contains the boundary test. The readers of `Repo.mk` (`merge_policy.py`, the capability graph test and Core's judge) see it there as a literal path.
2. The quick set stays a matter of seconds: the lane document names its time before and after.
3. One entry leaves the quick set for it, because the set is capped. That test runs when its code changes, and every night. No other part of the phase changes.
4. `AGENTS.md` and `CANONICAL_LAW.md` each gain one short section. It says that the quick set also holds `tests/ops/autonomy/test_root_pe_boundary.py`, because that test reads every root file and must hold whatever changed, and it names the earlier text that it amends. Every other condition for an entry stays. The `AGENTS.md` section also says that the last `REPO_TEST_QUICK_PATHS` assignment in `Repo.mk` is the live one, however many there are.

Acceptance criteria:
- A test shows that the boundary test is in the live quick set.
- With Program Execution absent, the quick set still runs to its end.
- `make test-fast` with no selected tests runs the boundary test.

## Result

- `Repo.mk` names the quick set again with the boundary test in it, as literal paths. The file takes added lines only, so the list is stated anew, as it was once before. It still has 13 entries.
- `tests/ops/autonomy/test_command_unwrap.py` left. It imports `command_parse.py` and nothing else of this repository, and reads no file, so a change to that module selects it. `test_command_parse.py` covers the same module and stays, and the quick tests of the gates run commands through the same code. No other entry fits as well: the others cover a gate by themselves or read more than their imports.
- Time on 4 workers, as pytest reports it: 8.3 s before, 13.4 s and 15.5 s in two runs after. The boundary scan alone takes about 7 s.
- A test runs the real recipe with a stub interpreter and finds the boundary test in its first call, with and without a selection from Core. Another one holds that no quick path lies in the folder of an optional consumer, so none of them disappears with it.
- `AGENTS.md` and `CANONICAL_LAW.md` say that the quick set also holds the boundary test. The auditor's test reads both texts.
