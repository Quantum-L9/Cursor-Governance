# scu-2026-12 · Lane P6 — selective refresh of verified projections

Campaign scu-2026-12 (Semantic Capital Utilization), governance-consumer sub-campaign
scu-2026-12-gov. Status: **draft, blocked on a CTO-QUESTION** (below). No code change yet.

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

## Open CTO-QUESTION (blocks implementation)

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
