Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TEST-HYDR
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 00353310213f52a04b3d34d4d83bbfb886a0de845d9ee4cc3d551dac1f62f7fb

# TEST-HYDR: the hydration tests must not depend on the session that runs them

## CONTEXT
Seven tests in `ops/graphiti/hydration/test_hydration.py` fail on unmodified main in every governed Claude session and pass in CI. They inherit `L9_CTO_STATE_BACKEND=1` and `L9_SESSION_STATE=1` from the session. With both on, `state_owns_close()` in `close_session.py` correctly gives the close to State, while the tests expect the Memory close. They also send requests to live State. `tests/ops/memory/conftest.py` already clears both switches for the same reason. The product code is right.

## WRITE PATHS
- `ops/graphiti/hydration/test_hydration.py`
- `docs/campaigns/12-31-26/autonomy/lanes/TEST-HYDR.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/TEST-HYDR.md`.

- Clear the two switches in the existing autouse fixture of `test_hydration.py`, in the way `tests/ops/memory/conftest.py` does.
- Change no assertion, no product code and no setting.
- Look for other test files that fail for the same reason, by reading: tests that reach `state_owns_close()` or the State backend without clearing the switches. List them in the lane document; do not change them.

Acceptance criteria:
- The whole file passes with both switches set to 1, with only one set, and with neither. Record the three results.
- With both switches set, the tests send no request to State. Say how you checked it.
- The number of tests and their assertions are unchanged.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Results (builder, 2026-12-31, base 7086109d)

## The file, by switch

| Switches set to 1 | Before | After | Connections to State before / after |
|---|---|---|---|
| both | 7 failed, 38 passed | 45 passed | 7 / 0 |
| `L9_CTO_STATE_BACKEND` only | 45 passed | 45 passed | not counted / 0 |
| `L9_SESSION_STATE` only | 45 passed | 45 passed | not counted / 0 |
| neither | 45 passed | 45 passed | not counted / 0 |

"Before" ran on 8da9b974, whose copy of the file is the same as at 7086109d.

**How the connections were counted.** `GATE_URL` pointed at a listener on 127.0.0.1 that counts each
connection and closes it. The State client uses a `GATE_URL` it is given, so nothing reached live State.
The unfixed file is the control: 7 connections, one for each failing test. The State client (0.1.3)
was installed in both environments, so a zero is not a missing client.

43 test functions before and after; no line with an assertion changed.

## Other files

None found that fails for this reason or contacts State. The files were found by searching every
`test_*.py` for the close, session-state, claims and backend modules, and the hooks that use them.
Each was run with both switches on, with the same counter.

| Where | Files | Result with both on | Why it is safe |
|---|---|---|---|
| `tests/ops/memory` and `tests/ops/autonomy` | 40 | all pass, 0 connections | each `conftest.py` clears `L9_CTO_STATE_BACKEND`; the memory one clears both |
| elsewhere | 29 | all pass, 0 connections | those that reach a close replace `close_session` with a stub |

Two to know about, not defects today. They inherit the session's switches and are safe only because
`close_session` is stubbed, so a new test there that calls the real one would need to clear them:
`environment/agents/adapters/claude-code/tests/test_session_end_close.py` and
`test_memory_writeback_multi_repo.py` in the same directory. The other stop-hook tests there
(`test_memory_writeback_announcement.py`, `test_publish_handoffs.py`,
`test_post_publish_stop_state_machine.py`) use the same stub.
