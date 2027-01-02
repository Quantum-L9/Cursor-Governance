# Lane STATE-CLIENT-ADVICE: the launch text, the environment check and the install proof follow the Gate SDK's owners

Campaign: L9-CONSUMPTION-12-31. Assigned by the CTO on 2027-01-01, extended on 2027-01-02.

## Context

Since #2557 a State call needs only the public Gate SDK, which is locked with the governance
environment. Some texts and one check still describe the package used before.

#2582, opened by the binding engine, moves the State client from 0.1.3 to 0.1.4. Its check "State
client and Gate SDK install" is red.

**Cause.** l9-state 0.1.4 requires constellation-node-sdk 1.4.1, and 0.1.3 requires 1.3.4. The proof
took the Gate SDK from a second pin, `gate_sdk` in `ops/config/state-binding.json`, which still named
1.3.4. No binding in `.l9/bindings.yaml` moves that entry, so the engine moved one half of a pair.

**Owner.** The Gate SDK that the proof installs is the one l9-state's own `uv.lock` names at
`state.ref`, with its PyPI address and sha256. The engine already moves `state.ref`, a full commit.

- This repository's `uv.lock` was not chosen: it locks 1.4.1, which the State client on main, 0.1.3,
  refuses. It owns the Gate SDK of the governance environment, not that of the State client.
- A `gate_sdk` binding of its own was not chosen: it would move apart from the State client again.

## Write paths

- `governance/cto-mode/MODE.yaml`, `governance/cto-mode/state/consumer-contract.yaml`
- `ops/scripts/ensure_uv_environment.sh`
- `ops/autonomy/session_state.py`
- `environment/agents/adapters/claude-code/hooks/session_state_hook.py` (header text only)
- `ops/config/state-binding.json` (description and `gate_sdk` only)
- `.github/workflows/state-client-install.yml`, `.l9/bindings.yaml` (comment only)
- `tests/ops/autonomy/fixtures/l9_state_contract/`
- `tests/ops/autonomy/test_cto_state_backend.py`, `test_launch_state_client_fallback.py`,
  `test_session_state.py`
- `tests/ops/scripts/test_uv_env_state_dir.py`
- `tests/ops/state/`
- this file

## Specification

1. The three launch texts tell a session without the State client to rebuild the locked environment.
2. That rebuild works: an environment without the pinned Gate SDK is never reported as complete.
3. The shapes of `state.operation.inspect` are compared with their published schemas.
4. A note moves the record's `updated_at`. A repeated note changes nothing.
5. The session hook's header names the time limits the code uses.
6. The installer and the version entries of the State client stay as they are.
7. The consumer contract describes the inbox read as #2565 built it: at most three State calls a
   page.
8. The install proof takes the Gate SDK from the bound State commit's `uv.lock`. The binding carries
   no Gate SDK version, address or digest.
9. The proof stays as strong: one exact wheel from PyPI, refused on any other digest, no VCS origin,
   RECORD equal, and never a skip.

## Acceptance

- AC1: this file names the cause of #2582's red check and the owner that now moves the Gate SDK.
- AC2: a test fails when the State client in the binding and the Gate SDK that the proof installs
  cannot be installed together.
- AC3: the install proof is green on #2577, and its steps pass for the content of #2582.
- AC4: main is contained in the head and every check is green.
