# W4-DOG-REUSE — run-scoped reuse of projection verdicts: design

Lane W4-DOG-REUSE, campaign `sce-realization-fidelity-w4`, CTO directives D8 and D9 (write
authority over the projection-mode seam, released from gov-cto-01 lane A on registry issue
#1198, comment 7291464878). Measurement: [REUSE-RESULT.md](REUSE-RESULT.md). Baseline without
reuse: [BASELINE.md](BASELINE.md) (PR #1511).

## Change

| File | Change |
|---|---|
| [`ops/scripts/projection_verdict_reuse.py`](../../../ops/scripts/projection_verdict_reuse.py) | new: `reuse_key`, `VerdictMemo` |
| [`tests/ops/autonomy/test_projection_mode_reuse.py`](../../../tests/ops/autonomy/test_projection_mode_reuse.py) | new: acceptance 1–5 |
| `ops/autonomy/projection_mode.py` | **unchanged** |

A caller that evaluates modes more than once in one process builds one `VerdictMemo` and passes
`memo.wrap(mode, run_verifier)` as the `verify` argument `ProjectionMode.evaluate` already
takes. Nothing else calls it, so every CLI call is unchanged.

**Why not inside `projection_mode.py` (lane decision).** An earlier revision added
`evaluate(reuse=...)` there. `tests/ops/autonomy/test_lcto_pec_mode.py::test_lcto_output_is_byte_identical_to_origin_main`
(campaign pec-hardening, lane L4-P0) fails on any byte change to that file. `evaluate` already
accepts a `verify` callable, so the memo needs no change to the file. Keeping it unchanged
satisfies that freeze; `test_5_projection_mode_itself_is_unchanged` asserts it.

## Exact-input key (`l9.projection-verdict-reuse-key/v1`)

| Field | Content |
|---|---|
| `mode` | the mode name (kept in the key: CTO answer 2) |
| `verify`, `verify_instance` | the verifier callable's qualified name, and its identity within this memo |
| `binding` | sha256 of the binding file |
| `bundle` | sha256 of every file in the binding's bundle directory: lock, composed view, projections, receipts |
| `verifier_code` | sha256 of every file in the directory of each declared verifier (resolved by `projection_mode.resolve_verifier`), in `tools/authority/` and `skills/l9-coding-agent/scripts/` (the shared core verifier and its `selector_parity.json`), and of `projection_mode.py`: the code a verification executes, not only the files a binding names (PR #1515 review). A missing file or directory declines reuse |
| `authority_revision` | `refs/remotes/origin/main` of the authority checkout |

A composition digest is never a key on its own; it is one field inside the hashed lock. No
authority revision, or any unreadable input, gives no key, and then nothing is reused.

## Rules

- Only `ADMITTED_AND_CURRENT` is stored; BLOCKED, STALE and REJECTED are re-verified on every
  call (L9-UNKNOWN-001).
- The key is computed before and after the verifier runs; if inputs moved, nothing is stored.
- Each entry is sealed with HMAC-SHA256 under a secret drawn per memo. An entry whose key,
  seal or shape fails is refused, deleted and re-verified. A verdict resealed under another
  run's secret is refused.
- A reused verdict is a deep copy.
- Nothing is written to disk, persisted across processes or shared between memos (CTO answer
  3). The memo grants nothing (L9-AUTH-002).

## Acceptance (red before, green after)

35 tests. Before the module exists the file cannot be collected (`FileNotFoundError` for
`ops/scripts/projection_verdict_reuse.py`); at `origin/main` with the first revision of these
tests, all 28 failed (27 `AttributeError`, 1 `TypeError`). With the module: 35 passed. The transitive-code cases (verifier sibling, core verifier, core
fixture, runner helper; missing core or runner directory) fail on the module before the review
fix (7 failed) and pass after. The 20
existing test files that touch the modes: 591 passed, the `/lcto` guard included.

| Item | Tests |
|---|---|
| 1 cold run verifies | `test_1_cold_run_verifies` |
| 2 exact key only | `test_2_identical_inputs_in_the_same_mode_are_reused`, `test_2_a_composition_digest_match_alone_is_never_reused`, `test_2_a_changed_component_under_an_unchanged_lock_is_not_reused`, `test_2_another_mode_is_not_reused`, `test_2_another_verifier_callable_is_not_reused`, `test_2_the_key_names_every_exact_input` |
| 3 invalidation | `test_3_a_relevant_change_invalidates` ×12 (component, lock, composed view, added file, verifier, shared verifier, binding, authority revision, verifier sibling, core verifier, core fixture, runner helper), `test_3_unprovable_verifier_code_declines_reuse` ×3, `test_3_a_non_admitted_verdict_is_never_reused`, `test_3_no_authority_revision_means_no_reuse`, `test_3_inputs_moving_during_verification_are_not_stored` |
| 4 tamper refusal | `test_4_a_tampered_entry_is_refused_and_verification_reruns` ×4, `test_4_a_verdict_resealed_without_this_runs_secret_is_refused`, `test_4_a_reused_verdict_is_a_copy`, `test_4_separate_runs_share_nothing` |
| 5 byte-identical decisions | `test_5_decisions_are_byte_identical_with_reuse_on_and_off` ×2 (all admitted; two required projections blocked) over the real CTO, architect and planner contracts, two rounds each; `test_5_projection_mode_itself_is_unchanged` |
| 6 live measurement | [REUSE-RESULT.md](REUSE-RESULT.md) |
