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

## Launch brief (verbatim)

CTO DIRECTIVE W6 asks for the brief as a separate `VAULT-ACCESS.brief.md`. The
ADR-0052 footprint check refuses a new file on this PR, so the seed prompt is
kept here, between the markers, unaltered.

<!-- BRIEF:START -->
````markdown
Brief-SHA256: 10797a7e430f (prefix; full sha in the CTO's pool record)

# VAULT-ACCESS — W5 Capability and Credential Access (A-D)

## TASK

Implement vault-access fix A-D (E and F wait on an operator decision; do not start them):
A. Doctrine: one place states availability, binding and authorization as three distinct facts (in the existing doc that owns secrets doctrine, e.g. docs/DEGRADED_MODE_CONTRACT.md or skills/l9-secrets; no new doctrine file).
B. Vault-first escalation: before any credential request, the agent runs `capability_bind.py --check`; a name that binds is a grant; remove unnecessary credential requests from skills/briefs.
C. `capability_bind.py --list` and `--for-host <host>`, plus `vault_http.py` (bound HTTP without printing the secret), in ops/secrets/.
D. Existing gates preserved (tests prove secret-printing and exfil denials still hold).
Also: discarded error evidence (keep the provider's redacted error body in refusals) and promotion-canary 403 diagnostics output. First search the tree and open PRs for an existing A-F implementation; reconcile with it instead of duplicating.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/VAULT-ACCESS.md

- Tests for `--list` and `--for-host` that never print a secret value.
- A test proves vault_http.py never writes the secret to stdout, stderr, argv or a file.
- Existing secret-gate deny tests stay green.
- A refusal test proves the redacted provider error body is preserved.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Dedicated worktree from fetched origin/main. Never replace an existing PR.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim.
- Vault-first; never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Pathspec commit, then two separate calls `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr` (write `.l9/pr/pr-intent.json` first). Carry the lane spec with a `Brief-SHA256:` line.
````
<!-- BRIEF:END -->
