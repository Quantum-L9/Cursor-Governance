## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-G7.md`
- Text inside a heredoc body, a quoted argument, or a `python -c` / `bash -c` program string is not treated as a write target or as a separate command. The exception is when the command actually writes it: a redirection target, `tee`, a `cp`/`mv` destination, or a Write/Edit tool path. A regression test reproduces each refusal quoted in EVIDENCE and shows it is gone.
- The real protections still refuse, each with a test:
  - a builder's redirect, `cp`, `mv`, `sed -i` or `rm` of an auditor-authored test file;
  - a CTO write outside `.l9/**`;
  - a wrapped command that runs a denied command (for example `bash -c "git push --force"`).
- A command bash itself can parse (quoting across `for` loops, `$(...)`, nested quotes) is not refused as unparseable. A genuinely unparseable command still fails closed.
- The binding gate resolves a session's workspace from /proc cwd correctly in the cases #1416 and #1422 report, and still refuses a code change outside an ACTIVE coding-agent workspace.
- #1398: the Stop hook no longer demands a publication that the first-publication gate forbids. A session with committed, unpublished lane work is told how to publish through `make pr` instead of being blocked in a loop, and the session-debt obligation still applies. Each of these is a test.

### Added by CTO DIRECTIVE (G7f, #1483; `ops/scripts/run_pr_gate.sh` added to WRITE PATHS)
- A missing required tool is classified as an environment block, in the same way as the telemetry case `_gate_env_block` (run_pr_gate.sh:296-330). It writes no red-tree receipt, and the next run after the tool is installed evaluates the tree normally.
- Writing a red-tree receipt whose failed_nodes, failed_hooks and recheck_command are all empty is refused.
- Tests for both directions: a missing tool gives an env block with no latch; a genuine hook failure still writes a red-tree receipt with its fields filled, and still stops the loop.

### Added by CTO DIRECTIVE (G7g, #1487; belongs with G7b #1476)
- The gate infers write targets only from what the command actually writes, and gives the same verdict in every workspace for the same command. Regression tests: `cto_mode.py launch-spec --workspace <repo>`, `python3 <validator>` and `grep … fnmatch` against an auditor test are admitted, while a real write to an auditor test is still refused.

### Added by CTO DIRECTIVE (F3, #1484; `ops/autonomy/first_publication_gate.py` and the ADR file added to WRITE PATHS)
- The admission is narrow. Only a test path the auditor declared in the lane spec before audit is admitted, only when pushed by the auditor identity (the session registered as auditor or child of the campaign CTO; prove how identity is established, and do not trust a free-form env var), and only under tests/ or a */tests/ directory. Anything else is still refused, with a negative test for each: a builder pushing the same path; an undeclared path; a path outside tests/; a non-test file.
- Amend ADR-0052 in the same PR with a dated section explaining the change. If the change would reach CANONICAL_LAW.md, stop and write a CTO-QUESTION; never edit the law.
- Placeholder rule until this lands: a placeholder `_audit.py` must never be left empty at a head you report ready. The auditor fills it, or you remove it before you report ready.
