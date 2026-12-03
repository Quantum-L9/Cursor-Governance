## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L3-P2A.md`

Q11 (master CTO, 2026-12-03): root registration would need a CANONICAL_LAW amendment; entrypoint is the -f form.

- `make -f ops/make/program-execution.mk pec-container CAMPAIGN= WS= [WORKERS=] [CONFIG=]` (or the l9 dispatcher form) is the one entrypoint; every setting the hand-written outer.sh/inner.sh carried comes from `pec-container.yaml` or a variable, and nothing edits or patches a governance file at run time (a test scans the entry scripts for in-place edits of governance paths and fails on any).
- Secrets: the container receives Infisical machine-identity variable names and binds DEEPSEEK_API_KEY in-process for the worker only; no secret value is in argv, the YAML, a file or the log (a test asserts the rendered docker argv and env carry no secret value). An unbound key is BLOCKED, never a fall-back to Anthropic.
- A dry-run mode prints the exact docker command and in-container steps without running them; tests drive it.
- Any patch an operator previously had to apply by hand (for example session_debt_wrap under `L9_PE_WORKER=1`) is NOT applied by the runner; list each one you find in a CTO-STATUS so the CTO routes it to lane P2-B.
- No Dockerfile or compose file is created or edited without a CTO answer (protected); use an existing image or name the need as a CTO-QUESTION.

## SPEC addendum — ledger H1 (CTO directive, issue #1481)
- gh and gitleaks at pinned versions (gitleaks 8.24.3, the version the gate pins; read the gh pin from the repository) reach the container as declared, read-only mounts in pec-container.yaml. Changing the image is a Dockerfile change (protected): if the image route is better, write a CTO-QUESTION instead. GH_TOKEN/GITHUB_TOKEN pass by NAME only. Never set PR_OVERLAP_TELEMETRY=open, and never bypass a gate.
- `make pec-container` preflight names every tool `make pr` needs inside the container (at least gh, gitleaks, git, python, uv, plus whatever the gate scripts call; derive the list from the make pr recipe and state its source). It fails before dispatch, naming each missing tool. Test both directions: all present passes; a missing tool fails before any docker run.
- The publish entrypoint (#1482, H2) is NOT built in this lane.
