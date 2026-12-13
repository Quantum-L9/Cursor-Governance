# CIR-L6 — Night Two M4 regression: hydration tests broken by #2033, outside every required PR check

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). CTO ASSIGN msg CIR-A11.
Brief-SHA256: `f64107bbd2b2e2d7cb3383ff0fbdc8bf83b3766f972b2ea086bac0e8259a4883`.

Base: `origin/main` @ `9e6df080`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.

## Evidence

- **The run.** Scheduled "L9 Lint and Test" run 48943740846 (head `22f2298b4`),
  job Test Suite 150534562139: `2 failed, 15998 passed, 33 skipped`.
- **Reproduced on this lane's base:**
  ```text
  FAILED ops/graphiti/hydration/test_hydration.py::test_orchestrator_session_start_reads_no_memory_records
      AssertionError: canonical_hydrate   (test_hydration.py:555)
  FAILED ops/graphiti/hydration/test_hydration.py::test_orchestrator_resolves_one_lifecycle_id_before_open
      assert 'except Exception' not in <orchestrator text>
  2 failed, 46 passed in 1.13s
  ```
  The base tree is `origin/main` `9e6df080` plus one unrelated docs file.
- **Cause.** Both failures came from #2033 (MEM-ON, merge `88bddd7d6`). It added
  the bounded `canonical_hydrate` block to
  `ops/hooks/session_start_memory_orchestrator.sh`, wrapped in
  `except Exception`. Its Test Suite check was cancelled, and
  `ops/graphiti/hydration` was in no `REPO_TEST_FAST_PATHS` entry. So no
  required pull-request check collected these tests.

## Classification (rule 95), before any change

### Test 1, `test_orchestrator_session_start_reads_no_memory_records`: test defect

- **What it asserted.** "Cursor sessionStart makes one health call and no
  read": `canonical_hydrate` and `"hydrate"` are forbidden. That is the
  health-only contract of CANONICAL_LAW §8.9 item 1.
- **What changed.** CANONICAL_LAW §8.22 (`MEMORY_ON_V1`, 2026-12-11, operator
  directive M-DIR-CG-26) supersedes §8.9 item 1 for Cursor sessionStart. The
  contract is now one health call, then exactly ONE bounded canonical hydrate.
- **What the orchestrator does.** It matches the new law: a single
  `canonical_hydrate(..., surface="cursor-session-start", token_budget=2000,
  max_records=40, check_health=False)`, after the health call.
- **Reading confirmed.** The test encodes a superseded contract.

### Test 2, `test_orchestrator_resolves_one_lifecycle_id_before_open`: product defect

- **The contract.** The test asserts that the orchestrator "names the
  failures it tolerates" (`"except Exception" not in text`). That came from a
  Copilot review on the payload parsers.
- **The defect.** #2033's new hydrate block added a bare
  `except Exception  # noqa: BLE001` at orchestrator line ~177.
- **Reading confirmed.** The product broke a contract the test states correctly.

## Changes

| File | Change |
|---|---|
| `ops/graphiti/hydration/test_hydration.py` | Test 1 now asserts the §8.22 contract (details below). |
| `ops/hooks/session_start_memory_orchestrator.sh` | The hydrate block's `except Exception` is narrowed to the failures SessionStart tolerates (details below). |
| `ops/hooks/session_start_memory_orchestrator.sh` | The printed citation `CANONICAL_LAW 8.21` becomes `8.22`. §8.21 is the memory release 3.4.8 pin; Memory ON is §8.22. Found while citing the law; no test referenced the text. |
| `Repo.mk` | `REPO_TEST_FAST_PATHS += ops/graphiti/hydration`, with a CIR-L6 comment. |
| `ops/config/pr-test-coverage-baseline.json` | Shrink-only: removes the three `ops/graphiti/hydration` files, which now run on pull requests. `test_pr_ci_test_coverage.py::test_baseline_has_no_stale_entry` required this. |

### Test 1 in detail

The new assertions:

- exactly one `canonical_hydrate(` call;
- `surface="cursor-session-start"`;
- `max_records=40` and `token_budget=2000`;
- the health call comes before the hydrate.

Only the superseded assertion was replaced: `canonical_hydrate` is no longer
forbidden. These stay forbidden: `cli compile`, `compile_session_packet`,
`"hydrate"` (the CLI subcommand, which the script never calls), `"search"` and
`"conflicts"`. These must still be present: `resolve_or_create_session_id`,
`cli open`, `code-graph-health.sh`, the `gates_enabled` import and
`--record-session`. The docstring cites §8.22.

### Test 2 in detail

The handler is narrowed to `(ImportError, OSError, RuntimeError, ValueError,
subprocess.SubprocessError, AttributeError, TypeError)`. Test 2 is unchanged.

**Why this set** (evidence from the code it wraps):

| Exception | Where it comes from |
|---|---|
| `ImportError` | `ops.memory.hydration` failing to import, or `runtime_binding` raising when no contract module imports (`ops/memory/runtime_binding.py:219`) |
| `OSError`, `subprocess.SubprocessError` | filesystem and git probes (`namespace_context.py:145,172,179`) |
| `ValueError`, `RuntimeError` | a refused argument (`canonical_hydrate` raises `ValueError` on a bad policy, `hydration.py:430`) or binding (`runtime_binding.py:297,533`) |
| `AttributeError`, `TypeError` | rendering a section whose shape drifted |

Carrier and receipt errors never reach this handler: the client converts them
into typed outcomes (`control_plane_client.py:341,383,914,…`), and
`canonical_hydrate` returns a typed status for unbound runtimes, unresolved
namespaces and failed health.

**Fail-open is preserved.** This handler covers the expected failures and
prints `- session hydrate: failed (<Name>)`. Anything else exits the inline
program non-zero, and the shell's existing fallback (`… 2>/dev/null || printf
'### memory status' 'DEGRADED memory health check failed to run' …`) still
reports it. SessionStart therefore never fails and never goes silent. `bash -n`
passes on the script.

## Runs

| Run | Before (base tree) | After (this lane) |
|---|---|---|
| `ops/graphiti/hydration` | 2 failed, 46 passed | 48 passed in 1.08s (slowest test 0.12s) |
| Nearest group: tests that read the orchestrator (`tests/ops/hooks/test_session_start_close_gap.py`, `tests/ops/memory/test_session_start_close_disabled_2.py`, `tests/ops/memory/test_mem_on_config_and_receipts.py`, `tests/ops/memory/test_secret_isolation.py`) | not run | 28 passed |
| Coverage guards (`tests/ops/scripts/test_pr_ci_test_coverage.py`, `test_required_ci_collects_all_tests.py`, `test_required_ci_collects_all_tests_audit.py`) | not run | pass, after the shrink-only baseline edit |
| Combined final run (hydration + nearest group + coverage guard) | — | 106 passed |
| Full suite | — | NOT RUN (gate) |

## Lessons (recorded here, not in memory, per operator directive 2026-12-12)

- A test directory outside `REPO_TEST_FAST_PATHS` is checked only by the
  nightly run. A PR whose Test Suite was cancelled merges with no evidence for
  it. This is the same class as #2053 (`tests/github_workflows`).
- When law supersedes a contract a test pins, update the test in the PR that
  changes the law. Here MEM-ON changed §8.9's contract without touching the
  test that encoded it.
