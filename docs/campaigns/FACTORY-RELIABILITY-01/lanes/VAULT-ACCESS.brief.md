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
