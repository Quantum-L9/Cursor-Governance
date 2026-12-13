# CIR-L4 — root cause of the `test_refusal_commands_runnable` merge_group failure

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). Evidence for the CI-CLASS shadow
mismatch recorded in Quantum-L9/l9-ci-core
`docs/campaigns/ci-fr01/lanes/VELOCITY-SHADOW.md:169,200` (Core issue
Quantum-L9/l9-ci-core#421). The mismatch itself stays in that evidence. This lane
explains it and checks whether the cause is still present.

Governing projection: `l9.projection/coding-agent-execution@1`, bundle
`@acbd296b0714`, authority checkout `Quantum-L9/.github@88fa4077` (source class:
authority model, invariants, contracts).

## Verdict

- **Classification: test/fixture defect, exposed by a semantic conflict between
  two PRs in the merge queue.** Not a flake or race: it reproduces
  deterministically on the failing head.
- **Status: already repaired on `main`.** The repair is commit `393c4ef4`, which
  reached main through merge `767c0b7b` (#1406, 2026-12-03T18:28Z).
- **This PR carries no code change**, only this record. The narrowest true cause
  is already fixed, and nothing in this lane's write paths is still wrong.

## Failing assertions

Run 47156605166 (`Organization CI (Core)`, merge_group, head `edb0ffb3`), job
144432228278, `make test-fast` → `Repo.mk:233: repo-test-fast`:

```text
tests/ops/scripts/test_refusal_commands_runnable.py:166: in test_branch_reuse_refusals_name_a_fresh_branch_the_gate_accepts_dirty
    assert command_violates_worktree_isolation("git checkout main", root=root) is not None
E   AssertionError: assert None is not None
tests/ops/scripts/test_refusal_commands_runnable.py:265: in test_negative_control_checking_out_a_branch_is_refused_on_a_dirty_tree
    assert command_violates_worktree_isolation("git checkout feature-existing", root=root)
E   AssertionError: assert None
```

### Every occurrence in CI history

I scanned all 325 failed `Organization CI (Core)` runs from 2026-11-17 to
2026-12-12. Job logs were read over REST with `--allow-escape-sequences`; without
that flag they come back empty.

The same two tests failed in exactly five jobs:

| Job | Started (UTC) | Head |
|---|---|---|
| 144429882560 | 2026-12-03 16:53 | `84ac6f09` |
| 144429899068 | 2026-12-03 16:53 | `84ac6f09` |
| 144432228278 | 2026-12-03 16:56 | `edb0ffb3` |
| 144439629096 | 2026-12-03 17:07 | `7a845682` |
| 144449476504 | 2026-12-03 17:21 | `7a845682` |

- The failures were spread over xdist workers gw0 to gw3, so no single worker's
  state explains them.
- Nothing failed after 17:21.
- Job 144039129714 (2026-12-03 05:38) failed other tests in the same file
  (`test_branch_refusal_*[detached|on_main]`), on refusal wording. That is a
  separate, earlier defect and is not this mismatch.

## Root cause

1. **The gate change.** GV2-04 (commit `4e9b9967`, PR #1406) added a scratch-clone
   exemption to `ops/autonomy/worktree_isolation_gate.py`. A repository strictly
   inside `tempfile.gettempdir()` (`_scratch_root`) is disposable, so the
   dirty-tree branch-switch rule does not apply to it.
2. **The tests.** GV2-02 (PR #1405) added
   `tests/ops/scripts/test_refusal_commands_runnable.py`. It builds its "shared
   clone" stand-ins under pytest's `tmp_path`, which lies inside
   `tempfile.gettempdir()`.
3. **Together they fail.** With both PRs in one tree, every dirty-tree negative
   control in that file is judged as running in scratch. The gate returns `None`
   and the tests fail. Each PR passed on its own, and the two merge textually
   clean.
4. **How a docs-only PR inherited it.** `edb0ffb3` is the merge-queue tip for
   #1413 (four docs files, +385 lines). It was built on #1407, then #1406
   (`84ac6f09`), then #1405. So #1413's group contained the conflict from the PRs
   ahead of it.
5. **The repair.** `393c4ef4` ("test(GV2-04): pin scratch root in GV2-02
   refusal-command tests") adds the autouse fixture `_scratch_root_elsewhere`.
   It pins `tempfile.tempdir` to a sibling folder, `tmp_path/_scratch_root`, so
   the test repositories are no longer scratch. Test intent is unchanged: the
   negative controls still require a refusal.

### Ancestry checks

These are `git merge-base --is-ancestor` results and greps of the file at each
head:

| Head | Gate has `_scratch_root` | Test has `_scratch_root_elsewhere` |
|---|---|---|
| `edb0ffb3` | yes | no |
| `84ac6f09` | yes | no |
| `7a845682` | yes | no |

`4e9b9967` was not on main before #1406 merged (`767c0b7b^1` = `462d648c`).

### Hypotheses ruled out

- **Leaked `L9_*` breakglass variables:** both fixtures delete them.
- **Leaked `GIT_DIR`, `GIT_CONFIG_GLOBAL` or `HOME`:** every fast-suite setter
  restores them.
- **A global `subprocess.run` swap:** restored in `finally`.
- **Timer threads:** cancelled and joined.
- **A deleted working directory:** `git -C` still reports the tree as dirty.
- **Order dependence:** a serial (`-n 0`) run of all of `tests/ops/scripts`
  passed, with 1805 passed and 2 skipped.

## Reproduction

The pre-fix tree is `git archive edb0ffb3 ops tests/ops/scripts/test_refusal_commands_runnable.py pyproject.toml`,
run with the lane venv:

```text
$ python -m pytest tests/ops/scripts/test_refusal_commands_runnable.py -q \
    -k "branch_reuse_refusals or negative_control_checking_out"
E       AssertionError: assert None is not None
E        +  where None = command_violates_worktree_isolation('git checkout main', root=PosixPath('/tmp/pytest-of-root/pytest-3/test_branch_reuse_refusals_nam0/ws'))
E       AssertionError: assert None
E        +  where None = command_violates_worktree_isolation('git checkout feature-existing', root=PosixPath('/tmp/pytest-of-root/pytest-3/test_negative_control_checking0/ws'))
2 failed, 116 deselected in 0.75s
```

Same tree, with only the test file replaced by its `393c4ef4` version (the gate
is still `edb0ffb3`'s):

```text
2 passed, 116 deselected in 0.43s
```

Current main (`5600204a`), same selection:

```text
2 passed, 132 deselected in 13.28s
```

Nearest group on current main: the test file plus `test_worktree_isolation_scope`,
`test_worktree_isolation_runtime_state`, `test_worktree_isolation_gate` and
`test_segment_target_root`, at `-n 4`:

```text
200 passed in 5.66s
```

- The targeted file alone: 134 passed.
- Full suite: NOT RUN (gate). The chat-turn gate refuses an unscoped suite. CI
  runs it.

## Residual risk (outside this lane's write paths)

This kind of failure can come back. A test that builds a "shared clone" under
`tmp_path` and expects a dirty-tree refusal fails as soon as the gate treats
`gettempdir()` as scratch. A test that expects an *allow* on such a tree is worse:
it passes for the wrong reason and hides missing coverage.

Of the gate test files that call `command_violates_worktree_isolation` or
`local_execution_gate.evaluate`:

- **Five pin `tempfile.tempdir`:** `test_gate_heredoc_data`,
  `test_segment_target_root`, `test_worktree_isolation_runtime_state`,
  `test_worktree_isolation_scope` and `test_refusal_commands_runnable`.
- **Six do not:** `test_gate_effect`, `test_gate_named_roots`, `test_git_guardrails`,
  `test_l4_local`, `test_publish_path_gate` and `test_worktree_isolation_gate`.
  All six are under `tests/ops/autonomy/`. They pass on main, but whether any of
  their "allow" assertions pass only because of the scratch exemption is NOT
  checked here.

A shared autouse pin in `tests/ops/autonomy/conftest.py`, or an audit of those six
files, would close this. Both are outside this lane's paths and are raised to the
CTO as a question.

The cause in the merge queue also has a CI-side reading: two PRs can merge
textually clean yet conflict in meaning (a test and a gate written in parallel).
The merge-group run caught it, as designed, and blamed the docs PR that happened
to be tip. A shadow classifier that attributes a merge-group failure to the tip PR
alone will count this as a mismatch for that PR. That observation belongs to the
CI-CLASS lane, not here.

## Lessons (recorded here, not in memory, per operator directive 2026-12-12)

- A merge_group failure on a docs-only PR can belong to a PR ahead of it in the
  queue. Check `git log --first-parent <head>` before classifying it as flaky.
- When a gate treats `tempfile.gettempdir()` as disposable scratch, every gate
  test that stands a `tmp_path` repo in for a shared clone must pin
  `tempfile.tempdir` elsewhere.
- `gh api .../actions/jobs/<id>/logs` returns an empty body without
  `--allow-escape-sequences`. An empty scan is not evidence of absence.
