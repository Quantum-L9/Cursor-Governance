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

# Results (builder, 2026-12-31, base a19cf6fc)

**Change to the write paths (CTO answer AD-Q44, 2026-12-31).** Added: `tests/test_coding_projection.py`,
`tests/ops/autonomy/test_strategic_planner_binding_bundle.py` and a `conftest.py` in
`skills/l9-coding-agent/tests`. Same fixture, one definition.

The fixture is `close_admission_readers` in `tests/skills/conftest.py`. It finds loaded copies of the
module by file, not by name, and calls `_close_batch()` on each. The files outside `tests/skills` take
that same fixture by path.

## `git cat-file` children alive at the end of one worker

| Files | Before | After | Seconds before / after |
|---|---|---|---|
| all named files, one worker | 72 | 0 | 38.7 / 38.1 |
| `l9_global_architect/test_architecture_intelligence_binding.py` | 43 | 0 | 20.0 / 18.4 |
| `l9_coding_agent/test_admission_canonical_form.py` | 13 | 0 | 2.7 / 2.3 |
| `l9_coding_agent/test_pinned_sibling_loader.py` | 12 | 0 | 1.9 / 1.9 |
| `l9_coding_agent/test_packet_admission.py` | 9 | 0 | 2.7 / 2.5 |
| `l9_coding_agent/test_admission_evidence_reuse.py` | 6 | 0 | 12.4 / 12.0 |
| `test_cnv17_evidence_provenance_rebind.py` | 2 | 0 | 1.0 / 1.0 |
| `l9_pr_audit/test_canonical_authority_binding.py` (not named; same `conftest.py`) | 14 | 0 | 8.0 / 7.0 |

Counted from `/proc` by a last test in the same process.

- The reproduction: 3 failed before; 69 passed after, in both orders.
- Two copies under different names, each with an open reader: both closed after the test.
- No assertion changed; no test skipped or moved.

## The files added by AD-Q44

| Files | Before | After |
|---|---|---|
| `tests/test_coding_projection.py` | 22 | 0 |
| `skills/l9-coding-agent/tests` (three files) | 20 | 0 |
| `tests/ops/autonomy/test_strategic_planner_binding_bundle.py` | 5 | 0 |

## The goal: the guard passes in a wide run

56 test files name the module or a script that loads it. Each combined run is one worker with all of them.

| Run | Guard file | All tests |
|---|---|---|
| Unfixed tree (92b9f636), guard last | 3 failed | 1994 passed, 3 failed |
| This branch, guard last | passes | 1997 passed |
| This branch, guard after the first 28 files | passes | 1997 passed |
| This branch, the three files below, then the guard | passes | 28 passed |

**Do not count after the guard file.** Its own budget test kills every child process, so the count is 0
after it even on the unfixed tree. The counts here are taken without it or before it.

## Still open: three files leave 14 readers together

Counted one file at a time, 53 of the 56 leave none. These three do, and are outside the write paths:

| File | Alive |
|---|---|
| `tests/tools/authority/test_reconcile_projection_bundles.py` | 6 |
| `tests/ops/autonomy/test_p4a_binding_passthrough.py` | 4 |
| `tests/test_coding_projection_evaluator_unavailable_audit.py` (written by an auditor) | 4 |

14 is under the limit of 16, so the guard passes after them, with a margin of two. The end count of a
wide run is therefore not 0: it was 10 with the guard in the middle.
