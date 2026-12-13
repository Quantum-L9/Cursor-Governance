# CIR-L4B — which gate tests pass only because of a scratch exemption

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). Follow-on to CIR-L4 (#2055),
assigned by CTO ANSWER CIR-A2.

CIR-L4 found that a test can pass because a scratch exemption returns *allow*
instead of the branch the test means to exercise. This lane audits six gate test
files under `tests/ops/autonomy/` that do not pin `tempfile.tempdir`:
`test_gate_effect`, `test_gate_named_roots`, `test_git_guardrails`, `test_l4_local`,
`test_publish_path_gate` and `test_worktree_isolation_gate`.

Base: `origin/main` @ `b0e57840`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.

## Verdict

- **The temp-dir scratch exemption** (`worktree_isolation_gate._scratch_root`,
  GV2-04) decides the outcome of none of the 478 tests. Eight tests (11 calls)
  reach the scratch branch, and it has no effect on their verdicts. None needed a
  pin.
- **A second scratch branch did decide an outcome.** The coding-agent binding
  gate's session-scratchpad check (`coding_agent_binding_gate.in_session_scratchpad`)
  decided `test_gate_effect.py::test_a_swarm_child_repository_write_still_needs_mode`
  whenever `tmp_path` lay inside a Claude Code scratchpad. In that case the module
  also wrote the machine's real claim store, `~/.l9/scratchpad-claims`.
  - Classification: fixture defect.
  - Repair: a module autouse fixture in `tests/ops/autonomy/test_gate_effect.py`.
  - The repair weakens no assertion and adds no skip, xfail or deleted test.
- **No shared conftest.** Only one file needed a fixture; the brief allows a
  shared one only when three or more files need the same pin.

## Method

`tempfile.gettempdir()` is read in exactly one place under `ops/autonomy/`:
`worktree_isolation_gate._scratch_root`. Its verdict is
`_segment_targets_scratch`, and `scratch=True` changes only two rules:

- the dirty-tree branch-switch refusal (`_deny_shared_git`, `not scratch`);
- the raw `git worktree add` refusal (`_deny_raw_worktree_add`).

I used three configurations:

| Configuration | How | Effect |
|---|---|---|
| Unpinned | default, `TMPDIR=/tmp`; `tmp_path` under `/tmp/pytest-of-root` | `tmp_path` repositories are scratch: exemption active |
| Pinned outside the layout | `TMPDIR=<dir A>`, `--basetemp=<sibling dir B>`; neither is inside the other or inside a Claude scratchpad | the 393c4ef4 technique: test repositories are outside `gettempdir()`, exemption inactive |
| Pinned inside a scratchpad | as above, but `--basetemp` under `/tmp/claude-<uid>/s/<id>/scratchpad/` | also exposes the binding gate's scratchpad branch |

- **Per-test evidence.** A temporary probe at the end of
  `_segment_targets_scratch` appended `PYTEST_CURRENT_TEST` and the segment to a
  log whenever the verdict was true. It was removed with `git restore` before any
  commit; the published tree has no probe.
- **Why a probe.** The gate refuses `pytest -p` plugins in a swarm-child session.

## Per-test table: temp-dir scratch branch (`_segment_targets_scratch` = true)

| Test | Segment judged | Rule its verdict comes from | Scratch changes that rule? | Unpinned | Pinned |
|---|---|---|---|---|---|
| `test_git_guardrails.py::TestGateWiring::test_isolation_gate_delegates_forced_clean_to_the_guardrail` (2 calls) | `git clean -fd` | `_deny_never_lose_scratch` → `git_guardrails` | no | pass | pass |
| `test_publish_path_gate.py::test_a_backgrounded_push_without_cd_is_still_judged` | `git push origin feat/l4-stack` | publish-path gate | no | pass | pass |
| `test_publish_path_gate.py::test_cd_into_the_repository_with_the_open_pr_is_judged_there` | `git push origin feat/l4-stack` | publish-path gate | no | pass | pass |
| `test_publish_path_gate.py::test_piped_git_push_matches_bare_verdict` | `git push origin HEAD` | publish-path gate | no | pass | pass |
| `test_publish_path_gate.py::test_remediator_git_push_of_an_open_pr_is_not_denied[4 params]` | `git push` / `git push origin HEAD` | publish-path gate | no | pass | pass |
| `test_worktree_isolation_gate.py::test_evaluate_shell_does_not_block_git_on_isolation` | `git revert --no-edit HEAD` | revert rule (not scratch-gated) | no | pass | pass |

- **Probe in the pinned configuration:** zero hits. Every test ran its non-scratch
  path and passed.
- **The other 470 tests** never reached the scratch branch with a true verdict.
  None of their outcomes can depend on it.
- **Tests that deliberately exercise the exemption** live in the five files that
  already pin `tempfile.tempdir` (e.g. `test_worktree_isolation_scope.py`), not in
  these six.

## Finding: `test_gate_effect.py` and the binding gate's scratchpad claim

The first pinned run put `--basetemp` inside this session's own Claude scratchpad.
One test then failed:

```text
FAILED tests/ops/autonomy/test_gate_effect.py::test_a_swarm_child_repository_write_still_needs_mode
E       AssertionError: assert not True
E        +  where True = Decision(allow=True, reason='no active coding-agent run', run=None).allow
```

What happened, step by step:

1. `in_session_scratchpad` treats a path matching
   `<tmp>/claude-<uid>/s/<id>/scratchpad/...` as the judging session's scratchpad.
2. `claim_scratchpad` gives that scratchpad to the first session that asks.
3. `test_gate_effect.py`, unlike `test_gate_scratchpad.py` and `test_gate_fx_2.py`,
   did not redirect `SCRATCHPAD_CLAIMS_DIR`. So the probe session `sess-1` claimed
   the real scratchpad in `~/.l9/scratchpad-claims`.
4. The lane checkout under `tmp_path` then counted as `sess-1`'s scratchpad, and
   the "repository write still needs mode" assertion got an allow.

Classification and repair:

- **Fixture defect.** The gate is correct: a path in the session's own scratchpad
  is not a repository change. The test's premise ("the lane is a repository, not
  a scratchpad") was simply not established.
- **The fixture.** The module now has an autouse fixture, `_claims`. It redirects
  the store to `tmp_path / "claims"`, the same isolation as
  `test_gate_scratchpad.py:31-35`. It also records that `sess-1` already owns
  another scratchpad, so the lane can never be claimed as `sess-1`'s, wherever
  `tmp_path` sits.
- **What the fixture leaves alone.** Scratchpad allows in this module come from
  `L9_SCRATCH_ROOT` (`test_a_swarm_child_writes_its_scratchpad_before_mode_is_on`),
  not from a claim, so they are unaffected.

Proof, with `TMPDIR` pinned and `--basetemp` inside the scratchpad:

```text
pre-fix tree (HEAD b0e57840, git archive):  1 failed, 105 passed   (test_a_swarm_child_repository_write_still_needs_mode)
fixed tree:                                  106 passed
```

## Runs on the fixed tree (six files, `-n 4`)

```text
unpinned:                     478 passed in 16.01s
pinned outside the layout:    478 passed in 14.86s
pinned inside a scratchpad:   478 passed in 16.18s
```

- Pre-fix, for comparison: unpinned 478 passed; pinned outside the layout 478
  passed; pinned inside a scratchpad 1 failed and 477 passed.
- `ruff check` and `ruff format --check` on the changed file: clean.
- Full suite: NOT RUN (gate). CI runs it.

## Side effect to clean up (operator, not this lane)

The pre-fix measurement run wrote a real claim. `~/.l9/scratchpad-claims/165884820641`
now holds `sess-1`, and `~/.l9/scratchpad-claims/by-session/sess-1` holds
`165884820641`.

- Only the binding gate may write that store, so this session leaves it as found
  and reports it.
- It affects only this container and this session's scratchpad. Writes there by
  this session may now be refused as another session's.
- The fixture closes this hole for `test_gate_effect.py`.

## Lessons (recorded here, not in memory, per operator directive 2026-12-12)

- Pass/fail parity between pinned and unpinned runs is not enough on its own: an
  allow assertion can hold on both paths. Log the branch's verdict per test.
- A Claude Code scratchpad is a second "scratch" notion beside `gettempdir()`, and
  it has machine state: a first-claim store under `$HOME`. A gate test whose
  `tmp_path` can lie in a scratchpad must redirect `SCRATCHPAD_CLAIMS_DIR`.
- Measuring inside your own scratchpad changes the thing measured. Pin
  `--basetemp` outside every scratch layout first.
