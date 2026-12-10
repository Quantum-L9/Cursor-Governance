# Lane PEC-CONVERGE: W1 PEC Reliability, converge the open PEC PRs

Campaign FACTORY-RELIABILITY-01. Coordinator: CTO session_0144YsRzwidan5yND3hXgRHp. Repo: Quantum-L9/Cursor-Governance.

Brief-SHA256: 6ec99d343475 (prefix; full sha in the CTO's pool record)

## TASK

Remediate (never replace) these open CG PRs to green, in this order, one at a time: #1717 PEC-HOST-FLOOR-R (CPU floor from /proc/stat), #1712 PEC-GENERATORS-3 (exec_env interpreter, pins_resolvable vs generator outputs, origin/<base> in replay), #1716 PEC-STACK-PROOF, #1691 PEC-GENERATORS-2 (audit FAIL: read its verdict comment and fix every finding), then #1694 PEC-TARGETS-META-TOP and its stacked #1715.
For each: re-read the live head (adopt-with-caution applies to #1694, #1715, #1716, #1717), merge origin/main in if behind, read every failing check and audit verdict comment, fix the root cause, push within the PR's footprint, and report `CTO-STATUS: published <repo>#<n> <head>`. Also cover, where these PRs own the code: TARGET/TARGET_CHECKOUT/CONFIG/STACK_ON propagation, import roots after a cwd change, shallow-clone preflight, and the inner.sh shared node_modules race. Target support for meta-injector, constellation-topology, l9-state, semantic-compiler-engine, EIE and CEG goes through shared machinery plus config only. Lanes PE-HARDEN (verify/publish binding) and PE-COMPILER (compiler, pec-fill HALT) own those areas; do not edit them.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/PEC-CONVERGE.md

- Each listed PR is green at its live head with every audit finding addressed by a test.
- No per-target code path is added; target differences live in config.
- A test proves TARGET/TARGET_CHECKOUT/CONFIG/STACK_ON reach the container unchanged.
- A test proves the host CPU floor is measured from /proc/stat idle and re-measured before refusal.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Work on each existing PR's branch. Remediate existing PRs; never replace them.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- ADOPT-WITH-CAUTION: #1694, #1695, #1714-#1717 were pushed by another account 22:38Z-23:12Z; re-read a PR's live head before pushing to any PR whose head moved in the last 2 hours; if it moves again, stop and CTO-BLOCKER.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim (as CTO-STATUS friction lines when a gate judges text not effect).
- Vault-first (`capability_bind.py --check`); never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

On an existing PR: `make precommit-repo` then an advancing `git push` to its branch. New PRs: commit with pathspecs, then two separate calls `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`. Carry the lane spec with a `Brief-SHA256:` line in the first PR you touch (#1717).
