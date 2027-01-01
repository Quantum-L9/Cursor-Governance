Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TEST-PROC
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 4806d68cb807cee21f2e9b5ba4195cbe9ee832a14d26efd260cbd5b12596c3c3

# TEST-PROC: skill tests must not leave git processes behind

## CONTEXT
Three tests in `ops/scripts/tests/test_fixture_wrapper_reentry_guard.py` fail in a wide run, on main at a5736c9b too, with and without Program Execution. Auditor 2 found the cause: `skills/l9-coding-agent/scripts/admission_evidence.py` keeps one `git cat-file --batch` process open for each authority folder and closes them only when Python exits. Many tests create their own temporary authority folder, so each leaves a process in the test worker. Above 16 live children the guard file fails, as it should. Traced so far: `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`, `tests/skills/l9_coding_agent/` (`test_pinned_sibling_loader.py`, `test_admission_evidence_reuse.py`, `test_packet_admission.py`) and `tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py`.

Reproduce in about 20 seconds: run pytest without `-n` on `tests/skills/l9_coding_agent`, followed by `ops/scripts/tests/test_fixture_wrapper_reentry_guard.py`. On main this gives 3 failed.

## WRITE PATHS
- test fixtures: `conftest.py` files under `tests/skills/` (existing or new), and the test files named above
- `docs/campaigns/12-31-26/autonomy/lanes/TEST-PROC.md` (this spec)
- not the root `conftest.py`: #2503 is changing it

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/TEST-PROC.md`, with the `Brief-SHA256:` line in its header.

- After each test that uses the module, close its processes with the function the module already has (`_close_batch()`), through one shared fixture. The module can be loaded more than once under different names; close every copy.
- Do not raise the limit of 16, do not change the guard file, do not change the product module. In a real session it runs once and ends, so it is right as it is; if you find that this is not so, tell me.
- Files that an auditor wrote are not yours. If one leaves a process, name it in a CTO-QUESTION.

Acceptance criteria:
- The reproduction above passes, in both orders.
- After the files named above have run in one worker, no `git cat-file` child is alive. Show the count before and after.
- No test is slower in a way you can measure, no assertion changes, and no test is skipped or moved.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Results (builder, 2026-12-31, started from a19cf6fc)

**Changes to the write paths, by the CTO.** AD-Q44 added `tests/test_coding_projection.py`,
`tests/ops/autonomy/test_strategic_planner_binding_bundle.py` and a `conftest.py` in
`skills/l9-coding-agent/tests`. AD-Q46 moved the fixture to a new `tests/conftest.py`, which made
every change to a test file under `tests/` unnecessary: none is left.

`close_admission_readers` in `tests/conftest.py` runs after each test under `tests/`. It finds loaded
copies of the module by file, not by name, and calls `_close_batch()` on each.
`skills/l9-coding-agent/tests/conftest.py` takes the same fixture by path.

## `git cat-file` children alive at the end, each file in its own process

| Files | Before | After |
|---|---|---|
| `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py` | 43 | 0 |
| `tests/skills/l9_coding_agent` (four files) | 40 | 0 |
| `tests/test_coding_projection.py` | 22 | 0 |
| `skills/l9-coding-agent/tests` (three files) | 20 | 0 |
| `tests/skills/l9_pr_audit/test_canonical_authority_binding.py` | 14 | 0 |
| `tests/tools/authority/test_reconcile_projection_bundles.py` | 6 | 0 |
| `tests/ops/autonomy/test_strategic_planner_binding_bundle.py` | 5 | 0 |
| `tests/ops/autonomy/test_p4a_binding_passthrough.py` | 4 | 0 |
| `tests/test_coding_projection_evaluator_unavailable_audit.py` (an auditor's; not edited) | 4 | 0 |
| `tests/ops/autonomy/test_cnv17_evidence_provenance_rebind.py` | 2 | 0 |

56 test files name the module or a script that loads it. All 56 leave none.

## The guard in a wide run: one worker, all 56 files

| Run | Guard file | All tests | Alive |
|---|---|---|---|
| Unfixed tree (92b9f636), guard last | 3 failed | 1994 passed, 3 failed | see below |
| This branch, guard last | passes | 1997 passed | 0 right before the guard |
| This branch, guard after the first 28 files | passes | 1997 passed | 0 at the end |

**Never count after the guard file.** Its own budget test kills every child process of the worker, so
the count is 0 after it even on the unfixed tree. Count right before it, or in a run without it.

## Cost, and what is collected

- A look through all loaded modules (about 3,000) after every test costs 0.31 s for 1,000 tests, so
  about 6 s for the 19,417 tests under `tests/`. The fixture therefore looks only when the number of
  loaded modules has changed, and checks the names it found every time. That check costs under
  0.001 s for 1,000 tests.
- Limit of that: a test that loads a copy under a new name and unloads another module in the same
  step leaves the number unchanged, so its reader is closed only after a later test changes it.
  A copy registered through `monkeypatch`, or never registered in `sys.modules`, is not found by
  the fixture.
- Collected ids are identical before and after the move: 21,947 with Program Execution, its own
  `conftest.py` files included, and 19,188 in a temporary copy without it. The collection errors of
  these mixed-root commands are the same before and after too (1 and 26).
- No assertion changed; no test skipped or moved.
