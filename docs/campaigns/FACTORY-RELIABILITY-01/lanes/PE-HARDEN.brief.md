Brief-SHA256: 38350ffeab62 (prefix; full sha in the CTO's pool record)

# PE-HARDEN — W1 PEC Reliability (P0): verify fail-open

## TASK

Program Execution's verifier returns PASSED_LOCAL with outcome "changed" while candidate_sha == base_sha (reproduced 3 times: runs pec-campaign_source-20261208T210548Z-f7d013, -20261208T211023Z-04bc82, -20261208T211213Z-0a5932; see CG #1710 docs/campaigns/handoffs/2026-12-08/master-cto-handoff.md "PE defects", branch master-cto/handoffs-1709). The result is NOTHING_TO_PUBLISH or a PR of the unchanged base. Fix it in the existing verify/publish code under ops/ (locate `pec verify` and the publish stage); add no new layer.

Required behavior: verification binds to the committed candidate revision; publication consumes exactly the verified revision; a no-change run stays distinguishable from a changed one (never "changed" when candidate == base); a dirty tree never passes. Write the failing-first tests reproducing the three runs' shape before the fix.

Downstream: UV-PIN-RANGE and MEM-I9b-R-S resume through their owners only after this merges; never rerun them on the defective verifier.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/PE-HARDEN.md

- A test fails on origin/main and passes after the fix when verify is given candidate_sha == base_sha with outcome "changed".
- A test proves publication refuses a revision other than the verified one.
- A test proves a dirty working tree never yields PASSED_LOCAL.
- A no-change run reports a distinct no-change outcome, covered by a test.
- Existing PE verify/publish tests stay green and unweakened.

## RULES

- Campaign FACTORY-RELIABILITY-01; your CTO is session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until it reports ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines in your own transcript.
- Campaign repository set: Quantum-L9/Cursor-Governance (write). Read-only access to any other Quantum-L9 repository is pre-authorized. Never push to Quantum-L9/.github. No C1 changes, no deploys.
- Work in a dedicated worktree (`ops/scripts/agent_worktree_start.sh`) from fetched origin/main, unless you are remediating an existing PR: then work on that PR's branch. Remediate existing PRs; never replace them.
- Advancing pushes only within an open PR's own footprint; anything else goes in a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge or hard reset.
- ADOPT-WITH-CAUTION: PRs #1694, #1695 and #1714-#1717 were pushed by another account on 2026-12-08 22:38Z-23:12Z. Before pushing to any PR whose head moved in the last 2 hours, re-read its live head over REST; if it moves again, stop touching that PR and write CTO-BLOCKER.
- Fix-first: every failing check on your PR, required or not and even red at base, is yours to fix at the root cause. Failing test first for every defect. Never weaken, skip, quarantine or delete a test; never extend a security exception; never route around a gate. Report a gate refusal verbatim.
- Gates that judge command text rather than effect: report as CTO-STATUS friction lines with the verbatim refusal, then continue by a sanctioned path.
- Vault-first: a name that binds via `capability_bind.py --check` (source=infisical) is a grant; never print it. Never ask for breakglass, a typed approval, or a token.
- GitHub is REST only (`gh api`); GraphQL and `gh pr` are blocked.
- You never merge. When your PR is green at its live head, write `CTO-STATUS: published <repo>#<n> <head>`.
- When idle with every PR merged or closed: /end-session, publish your 2 end-session briefs, branch inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Commit with explicit pathspecs, then as two separate tool calls: `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr`. Write `.l9/pr/pr-intent.json` first. On an existing PR, an advancing `git push` after `make precommit-repo` is allowed. Your PR carries the lane spec named under SPEC, with a `Brief-SHA256:` line.
