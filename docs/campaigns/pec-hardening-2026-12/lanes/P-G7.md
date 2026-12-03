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
