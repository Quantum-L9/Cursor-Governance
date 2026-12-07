# Lane L5-P2D — evidence hygiene: cited commits must be on origin
Brief-Kind: builder

## EVIDENCE
PEC workers cited container-local SHAs that never reach origin, and counted tests in worktrees carrying unmerged commits. Reference implementation from the compiler campaign: "Fail when a document cites a commit of this repository that origin does not carry. Every 7-40 hex token that names a commit object must be reachable from refs/remotes/origin/* (or an explicitly fetched evidence ref) unless the same line marks it "container-local". Non-commit tokens are skipped." Core: for each token where `git cat-file -t tok` == commit, require `git merge-base --is-ancestor <full> <ref>` for some origin ref.

## WRITE PATHS
- `ops/scripts/validate_cited_commits.py` (new)
- `tests/ops/scripts/test_validate_cited_commits.py` (new)
- `docs/campaigns/pec-hardening-2026-12/lanes/L5-P2D.md` (spec)
- `docs/campaigns/pec-hardening-2026-12/EVIDENCE_RULES.md` (new)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L5-P2D.md`
- `validate_cited_commits.py <files...> [--repo <path>] [--evidence-ref <ref>...] [--json]` exits non-zero and names file, line and sha for every cited commit object of the repository not reachable from any `refs/remotes/origin/*` or a named evidence ref, unless that line marks it `container-local`.
- Tokens that are not commit objects (other hex, tree/blob ids, unknown objects) are skipped and never fail the run; abbreviated SHAs are resolved to full.
- Tests build a temporary repository with a fake origin and prove: reachable passes, unreachable fails, `container-local` on the same line passes, a non-commit hex passes, an ambiguous short sha is reported, not crashed.
- `EVIDENCE_RULES.md` states the counting rule: every test count names its command, its selection rule and the exact commit it ran at, and a count from a worktree with commits not on origin is labelled as such.
- No gate or hook is wired in this lane; wiring is proposed in the PR body as a follow-up for the CTO.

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
