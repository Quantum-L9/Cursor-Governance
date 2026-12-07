# Lane L1-P1A — PEC path matching anchored at the repository root
Brief-Kind: builder

## EVIDENCE
`environment/program-execution/core/program-execution-controller-template/scripts/pec/contracts.py:68-77` `path_allowed` falls back to `PurePosixPath(normalized).match(pattern)`, which is right-anchored, so the do_not_build pattern `.github/**` also matched `authority/admitted/.github/*` in the compiler campaign. A bare-directory scope such as `tests/` is accepted at intake and refused at write time.

## WRITE PATHS
- `environment/program-execution/core/program-execution-controller-template/scripts/pec/contracts.py`
- `environment/program-execution/scripts/campaign_input.py` (the `--check-input` front door) and any intake validator it calls for scope/DNB patterns (name it in a CTO-STATUS before editing a file not listed here)
- new test file `environment/program-execution/scripts/tests/test_pec_path_anchoring.py`, and a test under the controller template's tests if it has its own
- `docs/campaigns/pec-hardening-2026-12/lanes/L1-P1A.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L1-P1A.md`
- Every write-scope pattern and every do_not_build pattern is matched from the repository root: `.github/**` matches `.github/workflows/x.yml` and does NOT match `authority/admitted/.github/x.yml`; `docs/*.md` does not match `a/docs/x.md`.
- `**` semantics stay as today for root-anchored paths (`a/**` matches `a/b/c.py`; exact file patterns match only that file).
- A bare-directory scope entry (`tests/` or `tests`) is rejected at `run_campaign.py --check-input` with a message naming the fix `tests/**`; it is no longer accepted at intake and refused at write time.
- Regression tests cover both directions: the false match is gone, a true match still matches, a true DNB hit is still refused, the bare-directory entry is refused at check-input.
- No other caller of `path_allowed` changes behaviour for root-anchored inputs; list every caller in the PR body with the evidence.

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
