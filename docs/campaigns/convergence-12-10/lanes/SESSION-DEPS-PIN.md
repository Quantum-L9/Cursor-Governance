# Lane SESSION-DEPS-PIN — the session-deps cache follows the memory pin (#1906)

Campaign: convergence-12-10 · Brief-Kind: builder · Repository: Quantum-L9/Cursor-Governance

## Defect

After the memory pin moved 3.4.5 → 3.4.7, a container's first SessionStart memory
probe could report `health=UNBOUND (package version 3.4.5 does not match expected
3.4.7)` until `runtime_binding` self-healed.

Two gaps let a venv be reported ready while its memory release differed from the pin:

1. `environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh` `fingerprint()`
   hashed `uv.lock`, `pyproject.toml` and other manifests, but not
   `ops/config/memory-binding.json`, which holds `expected_package_version` and the
   bound wheel digest. A pin moved there alone kept the old stamp.
2. The applied-state proof delegates to `ops/scripts/ensure_uv_environment.sh <repo>
   check`, whose cache hit compared only the pyproject/uv.lock/interpreter fingerprint
   and never the installed `l9-graphite-memory` version.

## Observation in the reporting container (2026-12-10)

There, `uv.lock` had also moved, so the stamp did invalidate: the 23:29 deps pass logs
`- l9-graphite-memory==3.4.5 / + l9-graphite-memory==3.4.7`. The UNBOUND line came from
the memory probe running before that sync finished. That ordering is outside this lane
and is reported to the CTO separately. Gaps 1 and 2 are real regardless, and they are
what this lane closes.

## Acceptance

- Changing only `ops/config/memory-binding.json` invalidates the session-deps stamp:
  `tests/environment/adapters/test_session_deps_cloud.py::test_a_moved_memory_pin_alone_invalidates_the_stamp`.
- The applied-state proof fails while the installed memory version differs from
  `expected_package_version`:
  `tests/ops/scripts/test_uv_env_state_dir.py::test_a_pin_moved_in_the_binding_alone_is_not_proven`,
  `::test_an_absent_memory_distribution_is_not_proven`, with the control
  `::test_check_proves_a_venv_holding_the_pinned_memory_release`.
- No new stamp or cache family. No assertion weakened. The existing session-deps and
  ensure tests pass.
- The PR says `Fixes #1906`.

## Decisions

- The binding joins the existing fingerprint file list. No new stamp.
- The pin comparison is part of `ensure_uv_environment.sh`'s cache-hit predicate,
  not a check-only branch. `check` falls through to "synchronization required", and
  `apply` re-synchronizes. `apply` is the heal `runtime_binding` runs, and a check-only
  guard would have left that heal reporting "cached" over a drifted venv. Covered by
  `::test_apply_resynchronizes_a_venv_that_drifted_off_the_pin`.
- Fail closed (L9-UNKNOWN-001): an unreadable binding, an absent distribution or a
  probe error is unproven. The comparison applies only where `uv.lock` carries
  `l9-graphite-memory` and a binding exists.
- Governing law: L9-COORD-001 says a derived result (the stamp, the cached fingerprint)
  is non-current after a material coordinate change. Source class: invariants,
  `l9.projection/coding-agent-execution@1`, bundle @acbd296b0714.
