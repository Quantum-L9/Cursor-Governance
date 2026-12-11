# MEM-PROBE-ORDER — SessionStart memory health must not report a stale binding while the apply is in flight

Lane: MEM-PROBE-ORDER (builder), 2026-12-11. Authority: CTO-MEMORY confirmation (2026-12-11 02:21Z), MEMORY OPERATIONAL
ACTIVATION P0; master closure directive (correctness fixes to existing mechanisms). Architecture frozen; no new mechanism.

Evidence: CG#1926 `docs/campaigns/mem-conv-12-10/evidence/MEM-HOOK-CANARY-2.md` row F0. Reproduced again in this lane's own
session (2026-12-11, container start 02:22:43Z): `memory_prefetch.py` and `session_deps_cloud.sh` both started at 02:22:43.99Z.
The SessionStart receipt was written at 02:22:49.27Z with `health=UNBOUND (package version 3.4.5 does not match expected 3.4.7 in
/root/.cursor-governance/.venv/bin/python)`. `l9_graphite_memory-3.4.7.dist-info` appeared in that venv at 02:22:54.14Z.

## Ordering and concurrency map

| Step | Where | What |
|---|---|---|
| Registration | `environment/agents/adapters/claude-code/settings.template.json:108`, `:113` | `memory_prefetch.py` and `session_deps_cloud.sh` are sibling SessionStart hooks. Claude Code runs them in parallel with no ordering. |
| Apply (writer) | `environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh:746-752` → `ops/scripts/ensure_uv_environment.sh:41-42` | `ensure_uv_environment.sh <repo> apply` holds `.l9/uv-environment.lock` exclusively for the whole mutation and leaves `uv-environment.installing` only when interrupted. |
| Rebind (writer, second path) | `environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh:566` → `ops/scripts/lib/bind_memory_interpreter.sh:24-35` | Unsets `L9_MEMORY_INTERPRETER`, re-resolves, and heals drift through `ops/memory/environment_heal.py` (`ensure_uv_environment.sh apply` again). In this session `.l9/memory-env-heal.lock` was touched at 02:22:50.36Z. |
| Probe (reader) | `environment/agents/adapters/claude-code/hooks/memory_prefetch.py:439` → `_memory_health` `:236-250` → `environment/agents/adapters/claude-code/memory/memory_bridge.py:67-78` → `ops/memory/runtime_binding.py` `resolve_runtime_binding` | One bounded binding plus `health`. `binding.ok` false → `health=UNBOUND (<reasons>)` (`memory_prefetch.py:244-246`). |
| Existing in-flight signal | `ops/memory/venv_ready.py:125` (`DEFAULT_WAIT_S = 15.0`, `:62`), used at `ops/memory/runtime_binding.py:706-711` | The reader takes the writer's lock shared, waiting a bounded time. Past the wait it reports `… not probed: governance venv install still in progress …` with `environment_heal = skipped:install-in-progress`. |
| Existing drift repair | `ops/memory/runtime_binding.py:651` (`healable`), `:749` (heal), `ops/memory/environment_heal.py:296` (`install_in_progress` skip) | Drift found in a governance `.venv` is healed once, through the same locked writer, then re-probed. |

## Root cause

Both protections above key on `InterpreterCandidate.governance_root`. SessionStart does not discover the interpreter. Claude Code
injects `L9_MEMORY_INTERPRETER` as session env from `settings.local.json`, put there by
`environment/agents/adapters/claude-code/overlay_hosted_settings_env.py:93`.
`interpreter_candidates` turned that pinned value into
`InterpreterCandidate(configured, MODE_PINNED)` **with no governance root** (`ops/memory/runtime_binding.py`, the `if configured:`
branch, formerly `:568-570`). As a result:

- `runtime_binding.py:703-705` treated it as ready, with no lock wait, so the probe never waited for the apply;
- `runtime_binding.py:651` made it non-healable, so drift was neither repaired nor serialized behind the writer;
- the reasons carried only the version mismatch, a definitive UNBOUND, for a venv the parallel apply replaced 5 s later.

The same interpreter, discovered as `$HOME/.cursor-governance/.venv/bin/python` (`governance_roots`), carried its root and got
both protections. Fresh start and resume diverged only in how the interpreter was named.

## Fix (smallest, at the owner)

`ops/memory/runtime_binding.py`: `_venv_governance_root` (`:516`) maps a path of the form `<root>/.venv/bin/python*` to `<root>`,
but only when `<root>` carries the governance marker (`ops/memory/control_plane_client.py`, the same marker `governance_roots`
uses). It resolves the checkout directory and never the interpreter symlink. The pinned branch (`:592-600`) still returns exactly one
candidate with no fallback, now carrying that root. Nothing else changes:

- an apply in flight is waited for, bounded by `L9_VENV_READY_WAIT_S` (15 s default, inside the 25 s hook registration). Past the
  wait the probe reports the existing `install still in progress` / `skipped:install-in-progress` state, never the stale version;
- a real mismatch with no apply in flight is healed once through the existing locked heal. If the heal fails or is skipped, the result
  stays `UNBOUND`, fail-closed (`environment_fault`);
- a pinned interpreter outside a governance checkout's `.venv`, or the explicit `interpreter=` argument, keeps no root and is never
  healed (`test_explicit_interpreter_drift_is_never_healed` unchanged).

No new status, no new lock, no daemon. `ops/config/memory-binding.json` `environment_heal` already scopes heal to "a governance
.venv"; this fix applies that scope to the pinned spelling of the same venv.

## Interpreter selection on resume

The resume probe in CG#1926 named `/home/user/Cursor-Governance/.venv/bin/python`, the workspace venv. The reasons list held
exactly one entry, so the candidate list was the single pinned `L9_MEMORY_INTERPRETER`. A discovered list would have named every
governance `.venv` it tried. The pinned value comes from the per-workspace `settings.local.json`
(`overlay_hosted_settings_env.py:93`). `bind_memory_interpreter.sh:24-35` re-proves a prior pinned value first and keeps it when it
proves, so an interpreter once proven stays pinned across sessions. `memory_prefetch.py` runs in parallel with that rebind and reads
the session env, not the fresh rebind.

Verdict: the selection is intended. The pinned interpreter is order 3 in `memory-binding.json` `interpreter_resolution_order`, and
`<this checkout>/.venv` is a declared governance candidate (order 6). The defect was in the handling, not the choice: the pinned
form lacked the governance root its discovered form carries. After the fix, resume and fresh start yield the identical candidate
(`test_pinned_interpreter_resolves_like_the_fresh_start_discovery`). A pinned workspace venv is now also waited for and healed
against its own checkout. Which process first wrote the workspace path into that container's `settings.local.json`: UNKNOWN (that
container is gone; this container pins `/root/.cursor-governance/.venv/bin/python`).

## Tests (`tests/ops/memory/test_runtime_binding.py`)

| Test | On main | With fix |
|---|---|---|
| `test_pinned_governance_venv_waits_for_an_in_flight_apply` | FAIL (UNBOUND, stale version) | PASS (bound after the apply releases the lock) |
| `test_pinned_governance_venv_never_probed_while_the_apply_outlasts_the_wait` | FAIL (probed, stale UNBOUND) | PASS (bounded, `install still in progress`) |
| `test_pinned_governance_venv_mismatch_with_no_apply_is_still_unbound` | FAIL (heal never attempted) | PASS (healed once, failure stays UNBOUND) |
| `test_pinned_interpreter_resolves_like_the_fresh_start_discovery` | FAIL (no root when pinned) | PASS |
| `test_a_pinned_interpreter_outside_a_governance_venv_carries_no_root` | PASS (guard) | PASS |

Scoped runs: `tests/ops/memory/test_runtime_binding.py`, `test_venv_ready.py` and `test_environment_heal.py` gave 147 passed. The
neighbouring memory, interpreter and binding suites (front door, MCP instantiation and surfaces, assertion export, secret
isolation, bind_memory_interpreter, emit_claude_readiness, the claude-code adapter tests) gave 268 passed. Full suite NOT RUN
(gate); CI owns it.
