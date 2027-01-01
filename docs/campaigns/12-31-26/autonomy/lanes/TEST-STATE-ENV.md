Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TEST-STATE-ENV
Brief-Kind: builder
Brief-SHA256: d1f8f0ba33e01baa68063b04ff70dbf927cd5cfce6b3e1b194b9c11f3da2b312
Repository: Quantum-L9/Cursor-Governance

# TEST-STATE-ENV: one session-state test sets its own environment

## CONTEXT
`test_the_hook_with_state_unreachable_exits_0_with_one_line_in_time` starts the session-state hook with State unreachable and expects one line within 15 seconds. That is the normal time budget. A cloud session (`CLAUDE_CODE_REMOTE=true`) has a longer budget on purpose, while the State client is being installed. The test covers the normal case, so it sets that case itself and gives the same result wherever it runs.

## WRITE PATHS
- `tests/ops/autonomy/test_session_state.py`
- `docs/campaigns/12-31-26/autonomy/lanes/TEST-STATE-ENV.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/TEST-STATE-ENV.md`.

1. The test removes `CLAUDE_CODE_REMOTE` from the environment that it gives to the hook, and one comment line says why.
2. The limit of 15 seconds and every other assertion stay as they are.
3. The hook and every other test stay unchanged.

Acceptance criteria:
- The test passes with `CLAUDE_CODE_REMOTE=true` set by the caller and without it, in an environment without the State client.
- All tests in `tests/ops/autonomy/test_session_state.py` pass.
- `git diff 5df1578d^ 5df1578d | git apply -R --check` succeeds on the head of the pull request.

## Result

- The test takes `CLAUDE_CODE_REMOTE` out of the environment it gives to the hook, with one comment line. Nothing else changed.
- In an environment without the State client it passes in about one second, with `CLAUDE_CODE_REMOTE=true` set by the caller and without it.
- In the locked environment all 67 tests of the file pass.
