Brief-SHA256: 104c2e71486b (prefix; full sha in the CTO's pool record)

# CI-MAIN — W7 CI Convergence

## TASK

1. `tests/ops/scripts/test_core_binary_lock.py` dangling-symlink failure (#1693 was partial): reproduce on origin/main, fix at the root cause.
2. `tests/governance/` is not collected by any required check: add it to `REPO_TEST_FAST_PATHS` (ops/make Repo.mk) or the correct required job, and prove it runs.
3. session-role mypy errors (ops/autonomy/session_role.py and callers).
4. Remediate CG #1697 NIGHTLY-FIX (root pytest leaving bytecode in skill packs): read its checks and fix.
5. CORE-IDENTITY-REFRESH-CHECK: the canonical identity projection check must use `project_canonical_identity.py --check`, not a byte diff; stale projection evidence goes to the CTO as a finding.
One PR per item where footprints differ; stack where they share files. First check main CI (`gh api repos/Quantum-L9/Cursor-Governance/commits/main/check-runs`) to see which of these still reproduce at 57ddc30 or later; report already-satisfied items with evidence instead of changing them.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/CI-MAIN.md

- `L9 Lint and Test` is green on the PR head including test_core_binary_lock and tests/governance.
- A test or CI log proves tests/governance runs in a required check.
- mypy on ops/autonomy/session_role.py reports no errors.
- #1697 is green at its live head.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys. Cross-repo CI items (l9-ci-core, l9-ci-sdk) are not yours: report them to the CTO.
- Existing PR branch when remediating; dedicated worktree from fetched origin/main for new work. Never replace an existing PR.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim.
- Vault-first; never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Existing PR: `make precommit-repo` then an advancing `git push`. New PR: pathspec commit, then two separate calls `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`. Carry the lane spec with a `Brief-SHA256:` line.
