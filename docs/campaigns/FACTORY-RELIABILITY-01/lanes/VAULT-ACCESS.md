# VAULT-ACCESS — W5 capability and credential access (A–D)

Campaign: FACTORY-RELIABILITY-01 · CTO session `session_0144YsRzwidan5yND3hXgRHp`
Brief-SHA256: 10797a7e430f (prefix; full sha in the CTO's pool record)

## Task

Implement vault-access fix A–D. E and F wait on an operator decision and are
not started.

- **A. Doctrine.** One place states availability, binding and authorization as
  three distinct facts, in the existing doc that owns secrets doctrine (no new
  doctrine file).
- **B. Vault-first escalation.** Before any credential request the agent runs
  `capability_bind.py --check`; a name that binds is a grant. Remove
  unnecessary credential requests from skills and briefs.
- **C. Tools.** `capability_bind.py --list` and `--for-host <host>`, plus
  `vault_http.py` (bound HTTP without printing the secret), in `ops/secrets/`.
- **D. Existing gates preserved.** Tests prove secret-printing and exfil
  denials still hold.
- **Also.** Keep the provider's redacted error body in refusals (discarded
  error evidence), and promotion-canary 403 diagnostics output.

First search the tree and open PRs for an existing A–F implementation and
reconcile with it instead of duplicating.

## Acceptance

- Tests for `--list` and `--for-host` that never print a secret value.
- A test proves `vault_http.py` never writes the secret to stdout, stderr,
  argv or a file.
- Existing secret-gate deny tests stay green.
- A refusal test proves the redacted provider error body is preserved.
