## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L3-P2A.md`
- `make pec-container CAMPAIGN=... WS=...` is the one entrypoint; every setting the hand-written outer.sh/inner.sh carried comes from `pec-container.yaml` or a variable, and nothing edits or patches a governance file at run time (a test scans the entry scripts for in-place edits of governance paths and fails on any).
- Secrets: the container receives Infisical machine-identity variable names and binds DEEPSEEK_API_KEY in-process for the worker only; no secret value is in argv, the YAML, a file or the log (a test asserts the rendered docker argv and env carry no secret value). An unbound key is BLOCKED, never a fall-back to Anthropic.
- A dry-run mode prints the exact docker command and in-container steps without running them; tests drive it.
- Any patch an operator previously had to apply by hand (for example session_debt_wrap under `L9_PE_WORKER=1`) is NOT applied by the runner; list each one you find in a CTO-STATUS so the CTO routes it to lane P2-B.
- No Dockerfile or compose file is created or edited without a CTO answer (protected); use an existing image or name the need as a CTO-QUESTION.
