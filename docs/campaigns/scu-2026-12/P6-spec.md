# scu-2026-12 · Lane P6 — selective refresh of verified projections

Campaign scu-2026-12 (Semantic Capital Utilization), governance-consumer sub-campaign
scu-2026-12-gov. Status: **closed as evidence only** (CTO answer option (i), 2026-12-06). This lane changes no production code.

## Pattern applied

`l9.pattern/session-projection-cache@1`, Quantum-L9/.github
`semantics/architecture_patterns.yaml` line 560 @ `7ed3ac561c24443b4d687511beab8be940ef527f`:

- validity: `ValidProjection iff GoverningInputDigests == ProjectionInputDigests`
- guarantees: `cache_correctness_does_not_depend_on_ttl`,
  `changed_governing_input_yields_new_digest`, `cache_has_zero_authority`

## Intended behaviour

Each entry is one projection component. Its governing input digests are:

- the binding file
- the bundle lock
- the component content digests
- the verifier code identity
- the authority revision

An entry is reused, without re-running its verifier, only when all of these equal the current
digests. Changing any one digest re-verifies exactly that component. Age never makes an entry
valid or invalid. Three checks stay separate, and a cached entry satisfies none of them:

- artifact validity
- authorization to consume
- mission suitability

## CTO answer (option b), 2026-12-06

Reuse stays run-scoped and nothing is persisted (D8/D9 kept). `ops/autonomy/projection_mode.py`
and both byte-identity guards are untouched. Write paths:

- `ops/scripts/projection_verdict_reuse.py`
- `tests/ops/autonomy/test_projection_mode_reuse.py` (additions only)
- the multi-mode call sites, wiring only
- `tests/ops/autonomy/test_p6_selective_refresh.py`
- this spec

"Across launches" now means "across the mode evaluations of one process run".

Deferred:

- **Cross-process persistence**, pending the master's decision on D8/D9.
- **CI-receipt reuse, out of scope.** It would touch these files, which read CI results:
  - `ops/autonomy/pr_board.py`
  - `ops/autonomy/ci_triage.py`
  - `ops/autonomy/stack_safe_merge.py`
  - `skills/l9-pr-audit/scripts/collect_snapshot.py`
  - `skills/l9-pr-audit/scripts/assemble_audit.py`

## Evidence at origin/main 76fcb8c

[`tests/ops/autonomy/test_p6_selective_refresh.py`](../../../tests/ops/autonomy/test_p6_selective_refresh.py)
runs the real `ProjectionMode.evaluate` and `VerdictMemo` over a fixture mode with three
bindings. The verifier is a fake that counts its calls. All 14 cases pass **without any code
change**:

1. With every input unchanged, a second evaluation re-runs no verifier: the calls are `x, y, z`
   then nothing, the tally is `cold 3, reused 3`, and the two reports are byte-identical.
2. Changing the component, lock, composed view or binding of `y` re-verifies `y` only. A new
   authority revision, which every component shares, re-verifies all three.
3. An entry ten years old by any clock but with equal digests is reused. An entry fresh by the
   clock but with a different digest is re-verified. The key holds only digests and has no
   time field.
4. A warm cache does not stop a request from another session going `OFF`, or a changed contract
   going `STALE`. It does not load a projection the contract no longer selects. A failing
   verdict is never stored.

## Finding: no in-process call site repeats a verification

- `cto_mode.py` `launch-spec` and `child-prompt` evaluate no projection at all.
- Each `on` or `status` call evaluates one mode once, and its bindings are distinct.
- The memo key includes the mode (`test_2_another_mode_is_not_reused`).

So wiring the memo into the listed call sites would reuse nothing. Two brief criteria therefore
cannot be met by a code change in these write paths: the test must fail on main, and selective
reuse must take effect at the call sites. See the open question.

## Existing reuse path (observed at origin/main 76fcb8c)

- `ops/scripts/projection_verdict_reuse.py` (`VerdictMemo`, lane W4-DOG-REUSE) already keys
  verdicts on the exact inputs. It is **run-scoped by design**: CTO directives D8/D9 say
  "nothing written and nothing persisted beyond the one process". Its entries are sealed with
  a per-run secret, and `test_4_separate_runs_share_nothing` asserts that separate runs share
  nothing.
- No production caller wires the memo in. Only `tests/ops/autonomy/test_projection_mode_reuse.py`
  imports it.
- Two tests require `ops/autonomy/projection_mode.py` to be byte-identical to the merge base
  with `origin/main`:
  - `test_projection_mode_reuse.py::test_5_projection_mode_itself_is_unchanged`
  - the L4-P0 guard in `tests/ops/autonomy/test_lcto_pec_mode.py`, around line 456

## Decision: evidence only (CTO answer option (i), 2026-12-06)

- **What ships.** The 14-case suite and this spec. There is no production change.
- **"Fails on main" is waived by the CTO for this lane.** Every P6 correctness criterion already
  holds on main in the run-scoped `VerdictMemo`. Wiring the memo into the mode tools would be
  dead code, because no call site repeats an evaluation within one process.
- **Cross-process reuse is deferred to an operator decision on D8/D9.** The master logged it as
  an operator option, not a lane.
- **CI-receipt reuse is out of scope.** The files it would touch are listed above.

## Superseded: questions raised before the CTO answers

These were raised while the lane was blocked. Both are now answered: option (b), then option (i).


1. **The write path collides with two existing guards.** Any edit to
   `ops/autonomy/projection_mode.py`, the only production file in this lane's write paths,
   fails both byte-identity guards above. The brief requires `test_projection_mode_reuse.py`
   to stay green.
2. **Reuse across launches contradicts D8/D9.** Reusing a verified projection across CTO
   launches and re-assignments means persisting across processes, which the existing memo's
   directive forbids.
3. **CI-receipt reuse has no location in the write paths.** Building on the existing path
   means editing `ops/scripts/projection_verdict_reuse.py`, which is not in the write paths.
   I have not yet found where a consumer recomputes an exact CI receipt, or which file that is.
