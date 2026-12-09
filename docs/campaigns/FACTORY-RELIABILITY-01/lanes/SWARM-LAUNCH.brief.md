Brief-SHA256: ca06137942b4 (prefix; full sha in the CTO's pool record)

# SWARM-LAUNCH — W4 Swarm Reliability (P0): launch gate and sub-CTO auditor launch

## TASK

1. Establish CG #1684's actual disposition (no longer open: merged or closed? read it over REST). If its 3 builder tests were never rewritten to the deny-only, held-only cache contract, do that now (on #1692 if #1684 closed unmerged; else a new stacked PR).
2. Remediate CG #1692 SWARM-GATE-HOLD-CACHE-STORE (audit FAIL; read the verdict comment): the hold cache is a protected store. Contract: a slow registry never authorizes, malformed events are refused, a cached clearance never authorizes, protected-cache integrity is enforced, all within the 5 s budget.
3. Then remediate CG #1695 (lcto-pec: admit a sub-CTO's one auditor launch) and its stacked #1714 (adopt-with-caution: re-read live heads first).
4. Make `cto_mode.py launch-spec` emit the seed `prompt` (the brief text) in create_session so the CTO never pastes it by hand; fix it in the existing launch-spec code.
Fix the existing classifiers; add no exception lists and no new orchestration layer.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/SWARM-LAUNCH.md

- Tests prove: slow registry denies, malformed event refused, cached clearance never authorizes, tampered cache refused, decision within 5 s.
- A test proves launch-spec output carries create_session.prompt equal to the brief text.
- #1692, #1695 and #1714 are green at their live heads with every audit finding covered by a test.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Existing PR branch when remediating; dedicated worktree from fetched origin/main for new work. Never replace an existing PR.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- ADOPT-WITH-CAUTION: #1694, #1695, #1714-#1717 were pushed by another account 22:38Z-23:12Z; re-read a PR's live head before pushing to any PR whose head moved in the last 2 hours; if it moves again, stop and CTO-BLOCKER.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim.
- Vault-first; never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Existing PR: `make precommit-repo` then an advancing `git push`. New PR: pathspec commit, then two separate calls `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`. Carry the lane spec with a `Brief-SHA256:` line.
