# Lane STATE-CLIENT-ADVICE: the launch text and the environment check follow the public Gate SDK

Campaign: L9-CONSUMPTION-12-31. Assigned by the CTO, session_01X2K62LPs1QWoDYU3XjrXYi, on 2027-01-01.

## Context

Since #2557 a State call needs only the public Gate SDK, which is locked with the governance
environment. Some texts and one check still describe the package used before.

## Write paths

- `governance/cto-mode/MODE.yaml`, `governance/cto-mode/state/consumer-contract.yaml`
- `ops/scripts/ensure_uv_environment.sh`
- `ops/autonomy/session_state.py`
- `environment/agents/adapters/claude-code/hooks/session_state_hook.py` (header text only)
- `ops/config/state-binding.json` (description only)
- `tests/ops/autonomy/fixtures/l9_state_contract/`
- `tests/ops/autonomy/test_cto_state_backend.py`, `test_launch_state_client_fallback.py`,
  `test_session_state.py`
- `tests/ops/scripts/test_uv_env_state_dir.py`
- this file

## Specification

1. The three launch texts tell a session without the State client to rebuild the locked environment.
2. That rebuild works: an environment without the pinned Gate SDK is never reported as complete.
3. The shapes of `state.operation.inspect` are compared with their published schemas.
4. A note moves the record's `updated_at`. A repeated note changes nothing.
5. The session hook's header names the time limits the code uses.
6. The installer, its version entries and its workflow stay as they are.
7. The consumer contract describes the inbox read as #2565 built it: at most three State calls a
   page.
