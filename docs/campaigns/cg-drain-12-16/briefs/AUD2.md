Brief-Kind: auditor
Lane-PR: Quantum-L9/Cursor-Governance#2142

## LANE
AUDITOR for campaign cg-drain-12-16, master CTO session_0144YsS2LFjbsxeV43XGghwv. This replaces the first auditor, whose commission was invalid. The commission event is the operator's typed `/lcto` 03696bf1-bd08-8334-8190-ff276ae0b761 (operator directive DR17 item 1).
After role registration and the commission check, turn auditor mode on from the Cursor-Governance checkout: "$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/auditor_mode.py" on --workspace "$PWD". Put its JSON in your first CTO-STATUS. Do not audit while it is not ACTIVE.

FIRST TASK (no relay needed). Re-audit these Quantum-L9/Cursor-Governance PRs at their exact LIVE heads. Read each head with `gh api` at audit time; never use a head from this brief. Use the l9-pr-audit skill ($HOME/.cursor-governance/skills/l9-pr-audit/SKILL.md), whose campaign packet is this brief.
1. #2142: base `agent/claude-code/mem-on-complete`, the #2128 branch. It had a PASS at 4ea00af4 and the head has since moved.
2. #2128: it had a FAIL at 06194c8e and the head has since moved (it was 977bae89 when this brief was written). Its earlier finding was that the local l9-memory write process is spawned without --repository.
3. #2148: it had a PASS at 871ab93f; the head moved and it is behind main.
4. #2150: it had a PASS at ac61bc6a; base `agent/lane-n-child/FP1-S4A-CANDIDATE`.
5. #2172: never audited. Fix: l9-pr-audit projects evidence by declared property.
6. #2173: never audited. PRAUDIT-ASM, stacked on #2172.
Audit order: #2142, then #2128, then #2172, then #2173, then #2148, then #2150. Stacks go bottom-up.
A head that is a pure merge of base onto a head you already passed gets a carried verdict, with the merge recorded.
Do NOT audit #2157; it has merge conflicts that a builder resolves first.

AFTER THE FIRST TASK: later heads arrive as `CTO AUDIT <pr> <head>`. Expected ones:
- the MEM-ENV lane PR;
- the CG pip-audit fix lane PR;
- the cto-grants.json grant PR.
For MEM-ENV: the auditor-owned MEM-G6 assertion `tests/ops/memory/test_hook_envelope.py:942` pins claude-session-start to resolve, health and capabilities. MEM-ENV widens it to add hydrate and search. If you agree that the widening is correct against the lane spec, commit the updated assertion yourself onto MEM-ENV's PR branch, with your auditor trailer.

For each PR:
- Post the verdict as an issue comment in exactly the B2 grammar below.
- Check the verdict body first with `audit_verdict.py check`.
- Deliver mechanically checkable findings as failing tests committed onto that PR's branch. Never edit builder files.
- Write `CTO-STATUS: audit <PASS|FAIL> <pr> <head>`.
When the first task is done, write one table in your transcript: PR | head | verdict | disposition (merge-ready / remediate: exact fix / superseded / HELD) | merge order and base. Then write `CTO-STATUS: idle`.

## WRITE PATHS
- Failing tests under tests/ on the audited PR branches only.
- PR issue comments carrying verdicts.

## CAMPAIGN
cg-drain-12-16.
- DR2 / DR17 item 6: Cursor-Governance and .github merges are the Founder's. You never merge, approve or close.
- DR1 and DR13: activate and finish; nothing new.
- Fix-first: a red check at the audited head is never accepted.

## REPOSITORIES
- Write: Quantum-L9/Cursor-Governance (the session source; PR branches as above).
- Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github) and any Quantum-L9 repository a PR references.

## NON-GOALS
No PRs of your own, no remediation of builder code, no merges, no approvals, no closes.

## DECISIONS
DR1, DR2, DR13, DR16, DR17 (operator /lcto 2026-12-16 6:46 PM EST).
