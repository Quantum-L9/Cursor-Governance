Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-TESTS
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 0b13bf011f022493f6ed33f12fcd94e01c87daa550957bc54752f086e59d5e1b

# P1-TESTS: root tests that test Program Execution belong to Program Execution

## CONTEXT
Lane P1-CI (#2491) makes the test runner, make targets and CI accept an absent PE. With PE absent, many root test files still fail, because they test PE itself or import its modules. P1-CI measured 1,085 passed, 36 failed and 21 errors in the root test files it ran in a PE-absent copy. Most are in `tests/environment/program-execution/`, `tests/environment/program_execution/` and `tests/skills/test_l9_plan_campaign_source.py`. The auditor also named `test_audit_controller_refuses_an_agent_named_receipt_store`, which imports `pec`.

A test of an optional consumer that is not installed has nothing to test. A test of root that needs PE to run is a real dependency. This lane tells the two apart.

## WRITE PATHS
- `conftest.py` (append-only) and `tests/environment/conftest.py`
- root test files that need PE, outside `tests/ops/autonomy/test_root_pe_boundary.py` and its allowlist
- `ops/config/python-contract.json` only if a suite entry must name a moved test; #2491 is changing that file, so merge main after it lands
- `docs/campaigns/12-31-26/autonomy/lanes/P1-TESTS.md` (this spec)

Tests inside an `AUDITOR-SECTION`, or in files an auditor wrote, are not yours to edit. If one needs a change, write a CTO-QUESTION that names it.

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-TESTS.md`.

- Measure the whole root suite in a temporary copy without PE, in parts that run in parallel. Record every failure and error with its cause in the pull request.
- Class A, the test tests PE's own code: it is collected only when `environment/program-execution/` exists. Use one rule in one place that names what it covers. The condition is only that the folder is absent. A present but broken PE still fails.
- Class B, the test tests root and reaches PE by accident, for example through a helper, a fixture or a constant: fix the test so it runs without PE, with its assertions as strict as before.
- Class C, the test shows that root code still needs PE: do not touch the test. Report the root code as a finding, with file and line, in a CTO-QUESTION.
- Trace the two errors P1-CI could not explain, in `test_required_contexts_merge_group.py`.

Acceptance criteria:
- With PE present, the collected test ids are identical before and after. Show the comparison.
- With PE absent in a temporary copy, the root suite has no failure and no error except the Class C findings, and the output says which tests were not collected and why.
- With the PE folder present and one of its modules deleted, the Class A tests fail instead of vanishing. This is a test.
- No skip marker is added to a single test, and no assertion is weakened.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

# Changes to the brief above, recorded by this lane

## The "no skip marker" rule: [AD-Q10], [AD-N2]

The brief says "No skip marker is added to a single test" and asks for one rule in one place that names what it covers. The coordinator replaced both. A test of Program Execution now says so itself with `@pytest.mark.optional_consumer`, or by its folder's `conftest.py`. The rule that acts on the mark stays in one place, the root `conftest.py`.

Why it changed: a central list of covered tests made root name more of Program Execution, which is the dependency this campaign removes.

Why it is safe:

- The mark skips nothing while the consumer is installed. The same test ids run.
- "Uninstalled" needs two facts: the folder is gone and its entry in `environment/contracts/autonomy/MANIFEST.yaml` is gone. With only one of them gone, or with a file that cannot be read, the tests run and fail.
- The run states how many tests were skipped, and for which folder and entry.
- The mark is only for a test of the consumer itself. A root test that reached the consumer by accident is repaired. A root test that fails because root needs the consumer is a finding.
- `tests/ops/scripts/test_optional_consumer_collection.py` tests this rule.

The mark can still be put on a test of root by mistake. The audit of #2503 found two root guards that were tested only by marked tests (F2503-1, F2503-2). The auditor's `tests/ops/autonomy/test_root_guards_without_consumer_audit.py` now tests both without the consumer:

- `test_f2503_1_directed_work_waits_for_a_qualified_dependency`
- `test_f2503_2_a_worker_flag_alone_never_waives_the_session_debt_gate`

## `tests/ops/autonomy/test_lcto_pec_multi_sub_cto.py`: [AD-R12]

This file changed on main after the lane's first measurement. Without the consumer it gave 10 errors and 2 failures. The 10 test root: their helpers now work when the manifest entry is already gone, and they carry no mark. The 2 start the `/lcto-pec` mode, which needs the consumer's runner, so they carry the mark.

## Other tests that start the `/lcto-pec` mode

The same change on main made 18 more tests fail without the consumer.

- 3 are the `lcto-pec` parameter of a test in `test_cto_proto_persist.py` and of two in `test_swarm_launch_seed_and_budget.py`. They start the mode, so that parameter carries the mark. The `lcto` parameter always runs.
- 15 are in `test_lcto_pec_mode.py` (12) and `test_lcto_pec_mode_audit.py` (3). The binding gate reserves both files for the auditor, so the auditor repaired them (F2503-3). Without the consumer, their helpers write the receipt with the function `on` calls, and a marked test proves that both leave the same bytes. Three more tests in these files had passed without holding a receipt; the helpers now require one. Only the tests that start the mode carry the mark. The restrictions root keeps without the consumer do not.

## Still open: three tests in the auditor's whole run without the consumer

In the auditor's whole run without the consumer, at `ff3ff23b` with the F2503-3 patch, three tests in `ops/scripts/tests/test_fixture_wrapper_reentry_guard.py` failed. That file allows 16 child processes under one test worker, and 32 were alive. The file passes alone, with and without the consumer. The cause is not known: neither which earlier test leaves the processes, nor whether it also happens with the consumer installed. The auditor is looking for it. In this lane's own run, in three parts at `da53e4e6`, these tests passed.
