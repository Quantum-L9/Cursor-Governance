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
