Brief-SHA256: 17026f54c7a7 (prefix; full sha in the CTO's pool record)

# GATE-EFFECT — W2 Governance Friction (P1; P0 where it deadlocks)

## TASK

The execution gates (ops/autonomy/local_execution_gate.py, worktree_isolation_gate.py, git_guardrails.py, first_publication_gate.py, coding_agent_binding_gate.py) refuse by command text where they must judge effect. Fix the existing classifiers for: read-only git/gh; `git apply --check`; shell redirects parsed as push refspecs; merges that integrate existing commits; `gh api` query strings; cwd different from the session root; editable installs; documents that merely mention protected paths; the CTO binding gate resolving a relative Bash output path against the hook cwd instead of the workspace root and refusing writes to the CTO's own `.l9/**` (witness: `cat a b > PE-HARDEN.md` run in .l9/cto-mode/briefs was resolved to /root/.cursor-governance/PE-HARDEN.md); stacked-footprint comparison against the correct base; footprint vs necessary remediation; duplicate enforcement of the same rule in two gates.
Corpus: friction issues CG #1678-#1680, #1688-#1689, #1698-#1703, #1705-#1707 (read each over REST) and docs/roadmap/end-session-briefs/session_01X2K62HQm161oxvQHXctmSb/02-governance-friction-handoff.md on branch agent/claude-code/CTO-HANDOFF-ci-core-analyze-01. Add no exception lists and no new layers. For every false refusal fixed, add the matching prohibited operation as a still-refused test. Split into stacked PRs per gate file if the diff exceeds ~400 lines.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/GATE-EFFECT.md

- Each fixed false refusal has an allow test, paired with a deny test for the prohibited operation it resembles.
- No allowlist or exception list is added; changes are in the existing classifiers.
- Every friction issue in the corpus is listed in the spec with fixed / already-satisfied / routed / blocked and evidence.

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
