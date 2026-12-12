# CIR-L9 — make pr gate: false STOP LOOPING latch and donor-environment leak

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). CTO ASSIGN msg CIR-A21.
Brief sha256: `2a9a46bbd98a7de626d70996ec3d38ca6b99c2a48d691160481476b2f87698f5`.
Finding: CIR-F-GATE-FALSE-LATCH. This lane blocks CIR-L8's publication.

Base: `origin/main` @ `6708c140`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.

No existing `gate-failure.json` receipt was deleted or edited (CIR-A20 stands).

## Root causes

### 1. A signal-ended run latched as a red tree

- **The latch had no "how did the run end" check.**
  `ops/scripts/run_pr_gate.sh` `_gate_latch_receipt` (base L368-386) wrote the
  STOP LOOPING receipt whenever `_gate_failed=1` and no environment block was
  set. It never checked how the run ended. `_gate_failed=1` is the default from
  L295 onward, so any exit after that point counts as red.
- **What happened in CIR-L8's run 1** (`make pr 2>&1 | grep | head -12`):
  1. `head` exited and the core phases' `tee` died.
  2. The `_gate_run_core_phases` subshell writing into it was killed by SIGPIPE
     (`_core_rc` ≥ 128).
  3. The gate printed `FAIL: core phases failed` and exited 1.
  4. The EXIT trap latched a receipt for a run that never finished.
- **The latch blocked recovery.** `pr_gate_failure.py cmd_refuse` (base
  L291-296) then refused every rerun on that tree.

### 2. The failed-node parser read fixture text as failures

- **The regex matched any line starting with `FAILED`.**
  `ops/scripts/pr_gate_failure.py:22` was `FAILED_NODE_RE = ^FAILED\s+(\S+)`.
  It matched runner summaries (`FAILED (errors=1)`) and node-id-shaped text
  printed by *passing* tests. Core's tests exercise nested runners and print
  `FAILED tests/test_x.py::test_y`, `FAIL: test_one (tests.test_a…)` and
  similar.
- **Real unittest failures were missed.** It never read unittest's own
  `FAIL: name (dotted)` headers, so Core's genuine unittest failures yielded no
  nodes.
- **The base comparison was broken the same way.**
  `run_pr_gate.sh _core_failure_signature` / `_core_failure_inherited` (base
  L1225-1233, L1272-1273) grepped the same lines and passed them to the base
  re-run as pytest arguments. Run 2's base log reads "file or directory not
  found: (errors=1)", so no real base comparison happened.

### 3. The donor environment leaked into the consumer's own processes

`run_pr_gate.sh _core_make` (base L1184-1193) runs a donor-backed isolate's
phases with:

- **`PATH="$(dirname "$_CORE_DONOR_PY"):…"`.** The donor venv's whole `bin` came
  first, so its executables shadowed the consumer's tools. Core's bandit test
  ran the donor's bandit 1.8.6, which has no `-f sarif`.
- **`make … PYTHON="$_CORE_DONOR_PY"`.** A command-line variable goes into
  `MAKEFLAGS`, which every recipe's children inherit. Core's
  `tools/l9_release/build.py` copies `os.environ` (MAKEFLAGS included) into
  the nested `make` its tests run. The fixture `Repo.mk`'s own `PYTHON :=` then
  lost to the donor ("PYTHON resolved to /root/.cursor-governance/.venv/bin/python
  before setup created .venv"), and 8 `tests.release_engine.test_build_phases`
  nodes failed in the gate only.

The donor is the intended contract for a donor-backed isolate. Cursor-Governance's
own `Repo.mk:45` is `PYTHON := $(CURDIR)/.venv/bin/python`, which only a
command-line override beats, and an isolate has no `.venv`. So the override
stays, scoped to the facade itself.

## Fixes

| Defect | Change |
|---|---|
| 1 | `_gate_on_exit` captures the exit status first. Status ≥ 128 sets `_gate_interrupted`. |
| 1 | INT/TERM/HUP/PIPE traps set `_gate_interrupted` and exit 130/143/129/141. |
| 1 | A core-phase run ending ≥ 128 is reported `INTERRUPTED` and exits with that status. |
| 1 | `_gate_latch_receipt` writes nothing for an interrupted run and says so on stderr. |
| 1 | Once interrupted, further SIGPIPEs are ignored, so cleanup (the repo-write lock release) completes. |
| 2 | `parse_failed_nodes(log, workspace)` counts pytest `FAILED/ERROR path[::name]` only when `path` is a `.py` file, and, given the workspace, only when that file exists there. |
| 2 | Unittest `FAIL:/ERROR: name (dotted)` headers whose module is a workspace file become pytest node ids. |
| 2 | A new `nodes` subcommand exposes the parser, and the receipt writer gets `--workspace "$WS"`. |
| 2 | `_core_real_nodes` (one parser) feeds both the failure signature and the base re-run, so only real node ids reach pytest. |
| 3 | `_core_donor_shim` puts only `python` and `python3` (each `exec`s the donor) ahead of the caller's PATH, never the donor's whole `bin`. |
| 3 | The facade keeps the command-line `PYTHON=` override, plus `MAKEOVERRIDES=`, so the override is not exported through MAKEFLAGS to anything a recipe starts. The base re-run gets the same treatment. The shim is removed on exit. |

Not weakened: a genuinely red run still latches, naming its real failing node,
and refuses the next run. A test proves this.

## Tests

Added to the existing gate test files.

**`tests/ops/scripts/test_pr_gate_failure.py`:**

| Test | What it checks |
|---|---|
| `test_runner_summary_text_is_never_a_node` | `(errors=1)` is dropped without a workspace |
| `test_fixture_text_a_passing_test_prints_is_not_a_failure` | Core's printed fixtures → no nodes |
| `test_real_pytest_and_unittest_failures_are_the_nodes` | pytest and unittest (3.11+ and pre-3.11 headers, subtest labels) map to pytest ids |
| `test_the_nodes_command_prints_real_nodes_only` | the `nodes` subcommand |
| `test_a_run_ended_by_a_signal_writes_no_receipt[sigpipe, sigterm, sigint, exit-141]` | executes the gate's own latch block, `_gate_on_exit` and signal traps; no receipt, refuse is 0, cleanup ran |
| `test_a_genuinely_red_tree_still_latches_its_real_node` | `exit 1` latches with only the real node, refuse is 2 |

**`tests/ops/scripts/test_pr_gate_core_phases.py`** (executes the gate's own
core-phases block against a CG-style donor isolate whose `Makefile` has
`PYTHON := .venv/bin/python` and runs a nested `make` with its own `PYTHON :=`):

| Test | What it checks |
|---|---|
| `test_a_donor_override_never_reaches_a_nested_make` | the phases see the donor; the nested make sees its own `PYTHON` |
| `test_the_donor_bin_never_shadows_a_consumer_tool` | a decoy `bandit` in the donor `bin` is not on the phase's PATH; `python3` execs the donor |

### Runs

**New tests against unmodified `origin/main`** (scratch worktree with only
these two test files copied in):

```text
11 failed, 50 passed
FAILED test_runner_summary_text_is_never_a_node / test_fixture_text_..._not_a_failure /
       test_real_pytest_and_unittest_failures_are_the_nodes / test_the_nodes_command_... /
       test_a_run_ended_by_a_signal_writes_no_receipt[sigpipe|sigterm|sigint|exit-141] /
       test_a_genuinely_red_tree_still_latches_its_real_node /
       test_a_donor_override_never_reaches_a_nested_make / test_the_donor_bin_never_shadows_a_consumer_tool
```

**This lane:**

```text
tests/ops/scripts/test_pr_gate_failure.py tests/ops/scripts/test_pr_gate_core_phases.py
tests/ops/autonomy/test_gate_prose_and_proc_cwd.py (runs the latch block)   -> 167 passed
bash -n ops/scripts/run_pr_gate.sh                                           -> OK
ruff check / ruff format --check (changed Python)                            -> clean
shellcheck -S warning ops/scripts/run_pr_gate.sh                             -> only SC2034 tracked_before (L491, unrelated to this lane)
full suite                                                                   -> NOT RUN (gate)
```

### First publish attempt: what the gate caught

The first `make pr` (head `ee7095d78`, output to a file) went red on two real
nodes from this lane's own change. Both are repaired.

1. **Latch harness.**
   `tests/ops/autonomy/test_gate_prose_and_proc_cwd.py::test_a_genuine_hook_failure_still_latches_and_stops_the_loop`
   got `[] == ['tests/test_x.py::test_y']`.
   - *Classification:* fixture defect. The gate's pytest wave exports its own
     `WS`, and the harness inherited it, so the latch scoped nodes to the lane
     worktree, where the fixture's file does not exist.
   - *Repair:* `_run_latch` now `unset WS`, so it runs workspace-less whatever
     the caller exports. The test's assertions are unchanged.
2. **Swallow ratchet.**
   `ops/scripts/tests/test_bootstrap_invariants.py::SwallowedFailureTests::test_swallow_count_does_not_grow`
   failed for `ops/scripts/run_pr_gate.sh`.
   - *Cause:* the lane had added two `|| true` swallows (shim `rmdir`, parser
     fallback `grep`).
   - *Repair:* both were removed rather than raising the baseline: `rm -f`
     then `rm -d` on the shim's two files, and a single `sed -n` filter for the
     fallback.

After the repair, with `WS` exported as the gate does: the three gate test
files plus `ops/scripts/tests/test_bootstrap_invariants.py` give 182 passed,
12 subtests passed.

### CI: expected-red per-file probe inherited Core's test scope

`Analyze (central Core)` on head `9c53f38d6` failed the same way on run and
re-run. Three tests in `tests/ops/autonomy/test_run_pr_gate_expected_red.py`
hit their 120 s subprocess timeout. They pass locally in seconds, including
under the exact `make repo-test-fast` recipe.

- *Root cause:* a product defect in `_gate_expected_red`.
  - Core's pr-test-scope passes the scoped decision as
    `PYTEST_ADDOPTS=@argsfile`. That argsfile names every selected test file
    by absolute path as a positional argument
    (l9-ci-core `tools/pr_test_scope.py`).
  - The gate's "does this file fail alone?" probe inherited the variable. It
    therefore ran all 25 selected repository files, this test file among them,
    alongside the contributed one, and that took longer than 120 s.
  - Only the three cases whose contributed file actually runs a test hang. The
    broken-file case stops at its collection error.
- *Why this PR:* `run_pr_gate.sh` is a changed path, so the scoped selection
  reaches this test file. A full-phase run (no argsfile) never had the
  variable to leak, and a scoped run that does not select this file never ran
  the probe.
- *Repair:* the probe runs `env -u PYTEST_ADDOPTS`, so "alone" means alone. The
  final "rest of the run" call keeps the caller's options.
- *Regression test:*
  `tests/ops/scripts/test_pr_gate_failure.py::test_an_inherited_pytest_addopts_selection_never_joins_the_per_file_probe`
  sets `PYTEST_ADDOPTS` to a broken file elsewhere. It fails on unmodified main
  (exit 2: "not a failing criterion") and passes with the fix.
  - It lives in a file this PR already touches. The §6.2.10 / ADR-0052 footprint
    check refused a push that touched `test_run_pr_gate_expected_red.py`, and
    that file is unchanged from main.
  - Its existing cases need no change: with the probe hermetic, they no longer
    inherit the CI scope.

## Residual risk

- **A fixture could still slip through.** A node-id string printed by a passing
  test that names a real test file in the workspace would still be counted.
  Mitigation: it then needs to fail at the base too, or it is reported as
  introduced, which is visible in the receipt.
- **Some consumers may have relied on donor tools on PATH.** A consumer facade
  that invoked a bare donor tool from PATH (e.g. `pytest` rather than
  `$(PYTHON) -m pytest`) on a donor-backed isolate no longer finds it. Core's
  and Cursor-Governance's facades use `$(PYTHON) -m`.

## After merge

CIR-L8 (l9-ci-core `agent/claude-code/cir-l8` @ `b056fe52`) reruns its
`make pr` once, per CIR-A21.

## Lessons (recorded here, not in memory, per operator directive 2026-12-12)

- A loop-breaker must key on a finished verdict. An interrupted run is not a
  red tree.
- Pass an interpreter override so it binds only the process it is meant for.
  Use `MAKEOVERRIDES=` with command-line variables, and a two-file shim rather
  than a whole venv `bin` on PATH.
