# Lane P-CI — required CI collects every test root

Campaign `pec-hardening-2026-12`. Spec section of the lane brief, committed verbatim.
Friction issue: #1489. Fixes #1480 (T1, test defect in `test_live_provider_seams.py`).

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-CI.md`
- REPO_TEST_FAST_PATHS gains, in one appended hunk, the literal directories environment/program-execution/scripts/tests, environment/program-execution/tests, environment/program-execution/conformance, autonomy/tests and tests/environment. The selection stays BOUNDED: literal paths only; no `.`, `tests`, $VAR, @argfile or registry runner; the expense judge still passes.
- Every test in those roots that is red on main gets a rule-95 classification in the PR: product, test, fixture, environment or flake. It is either fixed in this PR, or, if its owner is outside the campaign, recorded with an issue AND raised as a CTO-QUESTION with the evidence BEFORE anything is excluded. No skip, xfail or exclusion to make it green. T1 #1480 (test_live_provider_seams captures the git argv; test defect; capture the first argv whose argv[0] == "claude"; keep every isolation assertion; add the argv[0] guard) is fixed here.
- Runtime and coverage are measured on 4 workers, as the G30 note in Repo.mk did, and the numbers go in the Repo.mk comment and the PR. If the Test Suite job comes near its timeout, write a CTO-STATUS with the numbers; do not drop directories.
- ops/config/pr-test-coverage-baseline.json only tightens: no file leaves coverage and no threshold drops. REPO_TEST_FAST_COV_FAIL_UNDER does not drop.
- New guard test tests/ops/scripts/test_required_ci_collects_all_tests.py fails if any test directory exists under the five roots, or under any other test root in the repository, that REPO_TEST_FAST_PATHS (or another required check, named in the test) does not collect. Test both directions: a planted uncollected test dir fails it, and the real tree passes.
