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

## Scope changes after launch (CTO answers)

- **F** (FR-M3): a vault-bound call through `vault_http.py` goes only to the
  host the credential's own capability binding declares, decided from the call
  and not from a static host list. Undeclared hosts and raw secret egress stay
  denied; deny-side tests come first. Environment and settings changes are
  operator-only, so the settings pre-approval for `vault_http.py` is not part
  of this lane.
- **E2** (FR-M5): read code-scanning alerts with the run's own token through a
  `workflow_dispatch` workflow holding `security-events: read`.
- **E1** (FR-M5): the promotion-canary 403 is routed to the l9-ci-core owner
  (`tools/promotion_canary.py`), not fixed here.
- **Replacement** (2026-12-09): #1729 and #1735 are replaced by one PR off
  `main`, because their first commit carried a token-shaped test canary that
  history-scanning gitleaks and GitGuardian keep finding. No ignore entry is
  added and no history is rewritten.

## Synthetic test fixtures (security disposition)

Every credential-shaped value in this lane's tests is synthetic and either
built at run time or deliberately not shaped like any provider token:

- `CANARY` and `EGRESS_CANARY` in `tests/ops/secrets/test_vault_access.py`
  are plain uppercase words with hyphens and digits. They carry no provider
  prefix and match no gitleaks or GitGuardian token rule. They exist only so
  tests can assert that the value never reaches stdout, stderr, argv or a file.
- `JWT_SHAPED` is assembled at run time with `".".join(...)` from fragments
  that are not each JWT-shaped, so no file holds a JWT-like literal.
- `CANARY_BOOTSTRAP_SECRET_VALUE` and similar identity fixtures are plain words.

Witness: `gitleaks git . --log-opts=origin/main..HEAD` with the l9-ci-core
Core rules (`presets/security/.gitleaks.toml`) reports "no leaks found" on the
replacement branch.
