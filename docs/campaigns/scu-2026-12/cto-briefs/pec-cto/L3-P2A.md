# Lane L3-P2A — one governed PEC container entrypoint
Brief-Kind: builder

## EVIDENCE
Every CTO hand-writes outer.sh and inner.sh: docker run with proxy, CA and Infisical names; clone; Claude Code CLI bootstrap; coding-agent mode; toolchain venv; `L9_PE_PYTHON`; `L9_PE_INFERENCE_ROUTE`; and sed patches of the governance clone. Design pack C9 (`docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/DESIGN.md`) names the one supported CLI entry: `environment/agents/adapters/claude-code/cli/bootstrap.sh`, the shared installer, the authority checkout, and a host-local route file (`L9_PE_INFERENCE_ROUTE`, `environment/program-execution/peer_execution/inference_route.py`) with DEEPSEEK_API_KEY bound from Infisical into the worker's environment only.

## INTERFACE (frozen by the CTO; lane L4-P0 builds on it)
`make pec-container CAMPAIGN=<campaign source path> WS=<target repository checkout> [WORKERS=<n>] [CONFIG=<path>]`, settings read from `environment/program-execution/container/pec-container.yaml` (non-secret: image, proxy and CA mount names, Infisical identity variable NAMES, route file path, worker count default, budget profile). A JSON receipt at `<WS>/.l9/pec-container/receipt.json` names container id, campaign and status. Changing this interface is a CTO-QUESTION.

## WRITE PATHS
- `ops/make/program-execution.mk` (add the target; the root Makefile is append-only and must not change)
- `environment/program-execution/container/**` (new: config YAML, its schema, entry scripts, README)
- new test `tests/environment/program-execution/test_pec_container_entrypoint.py` (or the nearest existing test directory for program-execution scripts; name it in a CTO-STATUS)
- `docs/campaigns/pec-hardening-2026-12/lanes/L3-P2A.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L3-P2A.md`
- `make pec-container CAMPAIGN=... WS=...` is the one entrypoint; every setting the hand-written outer.sh/inner.sh carried comes from `pec-container.yaml` or a variable, and nothing edits or patches a governance file at run time (a test scans the entry scripts for in-place edits of governance paths and fails on any).
- Secrets: the container receives Infisical machine-identity variable names and binds DEEPSEEK_API_KEY in-process for the worker only; no secret value is in argv, the YAML, a file or the log (a test asserts the rendered docker argv and env carry no secret value). An unbound key is BLOCKED, never a fall-back to Anthropic.
- A dry-run mode prints the exact docker command and in-container steps without running them; tests drive it.
- Any patch an operator previously had to apply by hand (for example session_debt_wrap under `L9_PE_WORKER=1`) is NOT applied by the runner; list each one you find in a CTO-STATUS so the CTO routes it to lane P2-B.
- No Dockerfile or compose file is created or edited without a CTO answer (protected); use an existing image or name the need as a CTO-QUESTION.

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
- Writing outside WRITE PATHS is a CTO-QUESTION first. Another CTO (session_01FYrDGWToMSJedoXF1PvsGW) owns `ops/autonomy/session_role.py` and `ops/autonomy/coding_agent_binding_gate.py` (PR #1435): never touch them.
- Audit flow: the CTO's auditor commits failing tests to your PR; you never change those test files; you fix the code until they pass.

## PUBLISH
Commit the SPEC section of this brief verbatim to the spec file it names, in the same PR as the code. When done: `python3 ops/autonomy/l4_local.py begin --contract-id <lane>` (if not begun), then as a SEPARATE call `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr`. Write `.l9/pr/pr-intent.json` first (title, problem, reviewer_focus) and link the friction issue the CTO names for your lane in the PR body. Subscribe to the PR, own it to ready-to-merge, then `CTO-STATUS: ready-to-merge <pr> <head>` and `CTO-STATUS: idle`.

## DECISIONS
OPERATOR DECISIONS (verbatim from decisions.json; binding on this lane; a superseded decision is omitted):
(none recorded)
