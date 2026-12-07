# Lane P-G7 — gates the /lcto-pec path trips over
Brief-Kind: builder

## EVIDENCE
Ledger section G7 (PATCH_LEDGER in PR #1454). Read each issue and its comments first; they hold the session reports.
- G7a #1416, #1422: the coding-agent binding gate misjudges a session whose cwd is read through /proc (proc1-cwd, proc-cwd).
- G7b #1476 binding-gate-prose-as-path. Seen by this campaign's CTO at 22:00Z: a Bash heredoc that wrote a brief to the scratchpad was refused by `ops/autonomy/coding_agent_binding_gate.py`. It reported "tests/test_coding_projection_evaluator_unavailable_audit.py is auditor-authored; this command changes it" because a sentence inside the heredoc body ("- Never weaken a gate, test, schema or invariant ...") was read as a write to an auditor test.
- G7c #1477 gate-prose-as-command: an execution gate reads prose inside a command argument as a command.
- G7d #1390 heredoc-gate-misparse. Also seen by this campaign's CTO: `python3 -c "import json;..."` inside a shell for-loop was refused GATE_WRAPPER_UNPARSEABLE ("unterminated quote") by the execution gate, although bash parses it.
- G7e #1398 stop-hook-vs-first-publication.
PR #1435 (binding gate budget) has already merged; branch from fresh origin/main.

## WRITE PATHS
- `ops/autonomy/coding_agent_binding_gate.py`, `ops/autonomy/local_execution_gate.py`, and the shell-command parser they share (name it in a CTO-STATUS before editing a file not listed here)
- the Stop hook behind #1398 (name the file in a CTO-STATUS first)
- their existing test files under `tests/ops/autonomy/` (adding tests only; existing assertions unchanged), plus new `tests/ops/autonomy/test_gate_prose_and_proc_cwd.py`
- `docs/campaigns/pec-hardening-2026-12/lanes/P-G7.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-G7.md`
- Text inside a heredoc body, a quoted argument, or a `python -c` / `bash -c` program string is not treated as a write target or as a separate command, unless the command actually writes it (redirection target, `tee`, `cp`/`mv` destination, a Write/Edit tool path). A regression test reproduces each refusal quoted in EVIDENCE and shows it is gone.
- The real protections still refuse, each with a test: a builder's redirect, `cp`, `mv`, `sed -i` or `rm` of an auditor-authored test file; a CTO write outside `.l9/**`; a wrapped command that runs a denied command (for example `bash -c "git push --force"`).
- A command bash itself can parse (quoting across `for` loops, `$(...)`, nested quotes) is not refused as unparseable. A genuinely unparseable command still fails closed.
- The binding gate resolves a session's workspace from /proc cwd correctly in the cases #1416 and #1422 report, and still refuses a code change outside an ACTIVE coding-agent workspace.
- #1398: the Stop hook no longer demands publication that the first-publication gate forbids. Each of these is a test: a session with committed, unpublished lane work is told how to publish through `make pr`, not blocked in a loop; the session-debt obligation still applies.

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

## DECISIONS
OPERATOR DECISIONS (verbatim from decisions.json; binding on this lane; a superseded decision is omitted):
D1 [2026-12-03T22:19:53Z] P1-e: how are owner decisions recorded so a PEC task with required_decision_ids can be claimed?
  Answer: C — both, each labelled relayed or direct; agents set pending/rejected never accepted; set-decision --actor operator needs hook-receipt corroboration
  Note: Owner verbatim "1C 2A" (2026-12-03 ~22:20Z), relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW
D2 [2026-12-03T22:19:54Z] P1-d: scope-disjoint parallel mutation on one target lineage?
  Answer: A — adopt: opt-in scope_disjoint_mutation N<=8, recorded disjointness proof at base tree, fail-closed fallback to lineage lock, glob-aware per-scope locks, combined-head re-validation after each batch; default 1 unchanged
  Note: Owner verbatim "1C 2A" (2026-12-03 ~22:20Z), relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW
