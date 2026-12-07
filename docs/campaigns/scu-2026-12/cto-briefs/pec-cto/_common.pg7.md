
## CAMPAIGN
Campaign `pec-hardening-2026-12`, CTO session `session_01FYrDGZjJbJujMWivKHEk5R`. Goal: make Program Execution (PEC) usable for ordinary repository changes (a pin move, a test, a doc) from intake to a published PR, without an operator patching a throwaway governance clone and without an agent choosing between a refusal and a workaround.
Campaign repository set: `Quantum-L9/Cursor-Governance` (lane repository and session source; attach nothing). Read-only: `Quantum-L9/.github`.
Design to stay consistent with (read first): `docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/DESIGN.md` and `DECISIONS.yaml`. If your fix conflicts with it, write a CTO-QUESTION naming the conflict.

## CONSTRAINTS
- Keep every protection. Never relax a gate, test, schema or invariant so PEC passes. Each fix removes the false refusal or adds the missing capability, and its regression tests prove both directions: the false refusal is gone, and the real protection still refuses.
- A change to a declared invariant (for example `EXECUTION_CONCURRENCY_POLICY.yaml`), to `CANONICAL_LAW.md` or to `AGENTS.md` is a CTO-QUESTION with a written proposal, never an edit.
- Docker files (`Dockerfile*`, `docker-compose*.yml`) are protected: creating or editing one is a CTO-QUESTION.
- Explicit-pathspec `git add` only. Never print a secret value; credentials are bound by name in-process (skill `l9-secrets`).
- Work in a dedicated worktree on a branch off fresh `origin/main` (`bash ops/scripts/agent_worktree_start.sh --agent-id <id> --task-id <lane>`).
- Tests: run the targeted tests that own your change; the full suite is CI's (report it as `full suite NOT RUN (gate)`).
- Writing outside WRITE PATHS is a CTO-QUESTION first. `ops/autonomy/session_role.py` is out of scope (role registration). PR #1435 on `ops/autonomy/coding_agent_binding_gate.py` has merged; for THIS lane that file is in WRITE PATHS.
- Audit flow: the CTO's auditor commits failing tests to your PR; you never change those test files; you fix the code until they pass.

## PUBLISH
Commit the SPEC section of this brief verbatim to the spec file it names, in the same PR as the code. When done: `python3 ops/autonomy/l4_local.py begin --contract-id <lane>` (if not begun), then as a SEPARATE call `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr`. Write `.l9/pr/pr-intent.json` first (title, problem, reviewer_focus) and link the friction issue the CTO names for your lane in the PR body. Subscribe to the PR, own it to ready-to-merge, then `CTO-STATUS: ready-to-merge <pr> <head>` and `CTO-STATUS: idle`.
