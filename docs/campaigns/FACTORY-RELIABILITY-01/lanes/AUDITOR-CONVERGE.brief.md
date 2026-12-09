Brief-SHA256: 3402121f3981 (prefix; full sha in the CTO's pool record)

# AUDITOR-CONVERGE — W3 Auditor Convergence (P0)

## TASK

1. Remediate CG #1708 AUDITOR-ATTEST per master decision FR-M1: adopt the additive `--commission-event` flag plus a governance/cto-mode/MODE.yaml parent-event step. The PR description must state that #1623 closes on merge only for commissioning, not for broader observer or transcript-integrity closure.
2. Reconcile CG #1685 AUD-FRICTION and its stacked #1696 (F6): read each audit verdict comment, fix every finding, keep them stacked.
3. Land the auditor commits 122b4f46 (binary-lock fixture) and 0f3cfd75 (MEM-G6's 6 locked tests) through AUD-PATCH-ROUTE (#1647): find them (`git fetch origin`, `git cat-file -t`, search branches over REST), apply unchanged (`git am` / cherry-pick) onto the owning PR branch. You never edit a locked test. If a commit cannot be found or belongs to another repository, write CTO-BLOCKER naming the sha and where you looked.
4. Revision-bound verdicts: ready-check must void a verdict whose head differs from the live head (verify; add a test if missing).
Do not touch #1692/#1695 (lane SWARM-LAUNCH) or #1681/#1690 (lane PROTO-SWARM).

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/AUDITOR-CONVERGE.md

- #1708 carries a test proving an auditor whose parent is not a commissioned CTO is refused, and one proving the commission event is accepted.
- #1685 and #1696 are green at their live heads with each audit finding covered by a test.
- A test proves ready-check refuses an AUDIT PASS at a head other than the live head.
- A test proves an unauthorized edit of verification evidence is still refused.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Existing PR branch when remediating; dedicated worktree from fetched origin/main for new work. Never replace an existing PR.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- ADOPT-WITH-CAUTION: before pushing to any PR whose head moved in the last 2 hours, re-read its live head; if it moves again, stop and CTO-BLOCKER.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim.
- Vault-first; never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Existing PR: `make precommit-repo` then an advancing `git push`. New PR: pathspec commit, then two separate calls `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`. Carry the lane spec with a `Brief-SHA256:` line.
