Brief-SHA256: 8846f6e527a8 (prefix; full sha in the CTO's pool record)

# PE-COMPILER — W1 PEC Reliability: base_ref agreement and compiler findings

## TASK

Fix in the existing PE campaign compiler and pec-fill code (ops/, Program Execution compiler and schema):
1. base_ref agreement between campaign_input and the compile schema (one spelling, one meaning, validated both sides).
2. Compiler findings: (a) bulleted write paths compiled as read_only; (b) validations capped at 6 and padded or truncated; (c) `_PATH_RE` / `lstrip("./")` mangling root dotfiles (e.g. `.github/…`, `.gitignore`); (d) the lane-spec template drift; (e) a continuation lane overlapping its own PR's footprint is treated as a collision; (f) the pec-fill queue-exit refill ignores operator HALT.
Source: CG #1710 docs/campaigns/handoffs/2026-12-08/master-cto-handoff.md (branch master-cto/handoffs-1709) "PE defects" and "PEC finding (f)", and CG #1711 (SCE-REL compiler handoff, branch agent/cto-compiler/sce-rel-handoff). Do not touch the verify/publish binding (lane PE-HARDEN owns it); if you need the same file, CTO-QUESTION.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/PE-COMPILER.md

- One failing-first test per finding (base_ref, a-f), each green after the fix.
- A test proves pec-fill launches nothing while HALT is set, including on queue exit.
- A test proves `.github/x.yml` and `.gitignore` write paths survive compilation unchanged.
- A test proves more than 6 validations compile without padding or truncation.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Dedicated worktree (`ops/scripts/agent_worktree_start.sh`) from fetched origin/main, or the existing PR branch when remediating. Remediate existing PRs; never replace them.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- ADOPT-WITH-CAUTION: #1694, #1695, #1714-#1717 were pushed by another account 22:38Z-23:12Z; re-read a PR's live head before pushing to any PR whose head moved in the last 2 hours; if it moves again, stop and CTO-BLOCKER.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim (as CTO-STATUS friction lines when a gate judges text not effect).
- Vault-first (`capability_bind.py --check`); never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Commit with explicit pathspecs; then two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr` (write `.l9/pr/pr-intent.json` first). The PR carries the lane spec with a `Brief-SHA256:` line.
