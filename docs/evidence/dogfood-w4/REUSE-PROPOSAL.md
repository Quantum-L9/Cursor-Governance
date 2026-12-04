# W4-DOG-REUSE — run-scoped reuse of projection verdicts: design

Lane W4-DOG-REUSE, campaign `sce-realization-fidelity-w4`, CTO directives D8 and D9 (write
authority over `ops/autonomy/projection_mode.py`, released from gov-cto-01 lane A on registry
issue #1198, comment 7291464878). Measurement: [REUSE-RESULT.md](REUSE-RESULT.md). Baseline
without reuse: [BASELINE.md](BASELINE.md) (PR #1511).

## Change

All in [`ops/autonomy/projection_mode.py`](../../../ops/autonomy/projection_mode.py):

| Symbol | Role |
|---|---|
| `reuse_key(binding, authority_root, mode, verify)` | the exact-input key, or None |
| `VerdictMemo` | one run's memo: `wrap(mode, verify)`, `tally()`, `events` |
| `ProjectionMode.evaluate(..., reuse=None)` | when a memo is given, each binding is verified through `reuse.wrap(self.name, verify)` |

`reuse=None` is the default. `main()` does not pass a memo, so every CLI call behaves exactly
as before. Reuse is opt-in for a caller that evaluates more than once in one process.

## Exact-input key (`l9.projection-verdict-reuse-key/v1`)

| Field | Content |
|---|---|
| `mode` | the mode name |
| `verify` / `verify_instance` | the verifier callable's qualified name, and its identity within this memo |
| `binding` | sha256 of the binding file |
| `bundle` | sha256 of every file in the binding's bundle directory: lock, composed view, projections, receipts |
| `verifier_code` | sha256 of the declared verifier and shared verifier, resolved by `resolve_verifier` |
| `authority_revision` | `refs/remotes/origin/main` of the authority checkout |

A composition digest is never a key on its own; it is one field inside the hashed lock. No
authority revision, or any unreadable input, gives no key, and then nothing is reused.

## Rules

- Only `ADMITTED_AND_CURRENT` is stored. BLOCKED, STALE and REJECTED are re-verified on every
  call (L9-UNKNOWN-001).
- The key is computed before and after the verifier runs. If inputs moved during
  verification, nothing is stored.
- Each entry is sealed with HMAC-SHA256 under a secret drawn per memo. An entry whose key,
  seal or shape fails is refused, deleted and verified again. A verdict resealed under another
  run's secret is refused.
- A reused verdict is a deep copy.
- Nothing is written to disk, persisted across processes or shared between memos. The memo
  grants nothing (L9-AUTH-002): it can only return what the verifier said for identical inputs
  in the same run.

## Acceptance (red before, green after)

[`tests/ops/autonomy/test_projection_mode_reuse.py`](../../../tests/ops/autonomy/test_projection_mode_reuse.py):
28 tests. At `origin/main` `07d16018` all 28 fail (27 `AttributeError`: no `VerdictMemo` /
`reuse_key`; 1 `TypeError`: `evaluate()` has no `reuse`). With the change all 28 pass.

| Item | Tests |
|---|---|
| 1 cold run verifies | `test_1_cold_run_verifies` |
| 2 exact key only | `test_2_identical_inputs_in_the_same_mode_are_reused`, `test_2_a_composition_digest_match_alone_is_never_reused`, `test_2_a_changed_component_under_an_unchanged_lock_is_not_reused`, `test_2_another_mode_is_not_reused`, `test_2_another_verifier_callable_is_not_reused`, `test_2_the_key_names_every_exact_input` |
| 3 invalidation | `test_3_a_relevant_change_invalidates` ×8 (component, lock, composed view, added file, verifier, shared verifier, binding, authority revision), `test_3_a_non_admitted_verdict_is_never_reused`, `test_3_no_authority_revision_means_no_reuse`, `test_3_inputs_moving_during_verification_are_not_stored` |
| 4 tamper refusal | `test_4_a_tampered_entry_is_refused_and_verification_reruns` ×4, `test_4_a_verdict_resealed_without_this_runs_secret_is_refused`, `test_4_a_reused_verdict_is_a_copy`, `test_4_separate_runs_share_nothing` |
| 5 byte-identical decisions | `test_5_decisions_are_byte_identical_with_reuse_on_and_off` ×2 (all admitted; two required projections blocked) over the real CTO, architect and planner contracts, two rounds each; `test_5_reuse_off_is_the_default_and_unchanged` |
| 6 live measurement | [REUSE-RESULT.md](REUSE-RESULT.md) |

## Bound on the benefit

`ProjectionMode.main` evaluates one mode once per process
(`ops/autonomy/projection_mode.py`, `main`). With `mode` in the key and no persistence, as D8
and D9 require, the CLI path gains nothing. The memo pays off only when one process evaluates a
mode more than once; REUSE-RESULT.md measures that case.
