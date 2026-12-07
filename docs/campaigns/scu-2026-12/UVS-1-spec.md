# UVS-1 — relocatable uv-environment state directory (`L9_UV_ENV_STATE_DIR`)

Campaign `scu-2026-12-governance` (parent `scu-2026-12`). Lane UVS-1, builder spec.

## Problem

A PEC run in the Memory lane mounts the governance clone read-only (invariant C6). The
writer [`ops/scripts/ensure_uv_environment.sh`](../../../ops/scripts/ensure_uv_environment.sh)
put all of the following under `$GOV_ROOT/.l9`, so the bootstrap blocked there:

- its lock (`uv-environment.lock`);
- its install marker (`uv-environment.installing`);
- its detached-run logs (`uv-environment.<pid>.log`, through both the util-linux path and
  the `uv_environment_lock.py launch --log-dir` path).

`$GOV/.l9` stays read-only; it also holds L4 release receipts and gate state.

## Contract

**One variable, one default, every side.** The state directory is `$L9_UV_ENV_STATE_DIR`
when set and non-empty, and `$GOV_ROOT/.l9` otherwise. An empty value counts as unset,
matching the shell's `${VAR:-default}`.

| Side | Resolution |
|---|---|
| Writer `ensure_uv_environment.sh` | `UV_STATE_DIR="${L9_UV_ENV_STATE_DIR:-$GOV_ROOT/.l9}"`. `LOCK_FILE`, `IN_PROGRESS`, the `mkdir -p`, the log sweep glob, `_log` and `--log-dir` all use it. A relative value is refused (`exit 2`, `UV: L9_UV_ENV_STATE_DIR must be an absolute path`). |
| [`ops/scripts/lib/venv_ready.sh`](../../../ops/scripts/lib/venv_ready.sh) | `_venv_ready_state_dir ROOT`, used by `venv_ready_wait`, `venv_ready_confirm` and `venv_ready_exec` |
| [`ops/memory/venv_ready.py`](../../../ops/memory/venv_ready.py) | `state_dir(root, env)`, `uv_lock_path`, `uv_in_progress_path`, used by `venv_ready` and the interrupted-install check. `LOCK_REL` and `IN_PROGRESS_REL` are kept, since the unset paths equal `root / *_REL`. |
| [`ops/memory/environment_heal.py`](../../../ops/memory/environment_heal.py) | `uv_env_lock(root)` delegates to `venv_ready.uv_lock_path`, the one Python resolver. It is used by `install_in_progress` and its reason text. `UV_ENV_LOCK_REL` is kept. |
| [`ops/scripts/uv_environment_lock.py`](../../../ops/scripts/uv_environment_lock.py) | Never resolves a path itself; the writer and the shell reader pass `--lock`, `--marker` and `--log-dir`. It adds `state_dir()` and a `state-dir --root ROOT` command that prints the resolution. |

Readers found by grep at `9fc7b0f` (`uv-environment.lock|installing|protected|log`): only the
four above. Every other caller reaches the state through them:
- `control_plane_client.py` and `runtime_binding.py` through `venv_ready.py`;
- `run_memory_mcp.sh` and `l9_hook_exec.sh` through `lib/venv_ready.sh`.

**`uv-environment.protected.d` stays at `$GOV_ROOT/.l9`.** The writer only reads it: it lists
`$PROTECTED/*` and runs `kill -0` on each pid. The only thing that writes it is the
repository `conftest.py`, for test sessions. Reading works on a read-only mount, so this
narrows brief item 1 as the CTO answer directed.

**Out of scope, and not blocking here:** the fingerprint
`$GOV_ROOT/.venv/.l9-uv-fingerprint`. A cached run, where the fingerprint matches and the
venv imports, writes nothing under `.venv`. Only a resync writes it, and a resync also
writes `.venv` itself through `uv sync`. No change is made to `pec_container` wiring
(the Memory lane sets `L9_UV_ENV_STATE_DIR`), to invariant C6 or to its test.

## Acceptance

[`tests/ops/scripts/test_uv_env_state_dir.py`](../../../tests/ops/scripts/test_uv_env_state_dir.py)
runs the real writer against a fixture governance root, with a stub `uv` on PATH that
creates `.venv/bin/python3`.

- **Unset.**
  - The writer's lock is at `$GOV/.l9/uv-environment.lock`, with no marker or log left.
  - Every reader resolves the exact main-`9fc7b0f` paths: `root / LOCK_REL`,
    `root / IN_PROGRESS_REL`, `root / UV_ENV_LOCK_REL`, and `root/.l9` for the shell and
    the helper.
  - An empty value behaves as unset.
- **Set, with `$GOV` read-only.** All write bits are removed and the tree is snapshotted
  (mode and mtime of every path), so this holds under root too.
  - The cached apply exits 0, and the snapshot is unchanged: nothing is written under
    `$GOV`.
  - The lock lands in the state directory, with no marker and no log left.
  - A failed verification leaves the marker in the state directory, not under `$GOV`.
  - A relative value is refused.
- **Same directory everywhere.** After a real writer run with the variable set, every reader
  resolves the directory where the lock actually landed: Python `venv_ready`,
  `environment_heal`, the shell reader and the helper. They also act on it: a marker there
  makes `venv_ready` and `venv_ready_wait` report interrupted (rc 2), and a lock held there
  makes `install_in_progress` true.
- **Red before.** 6 of the 7 tests fail on `origin/main` `9fc7b0f`. The 7th is the unset
  writer baseline, which passes on both by design.
- **Unchanged suites stay green and unmodified (297 passed):**
  - `test_venv_ready.py`, `test_environment_heal.py`, `test_agent_bootstrap_readiness.py`,
    `test_runtime_binding.py`, `test_session_deps_cloud.py`;
  - the hook interpreter contract and fail-closed tests that source `lib/venv_ready.sh`.
