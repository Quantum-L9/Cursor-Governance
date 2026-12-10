# End-session brief 3 of 3 — CTO protocol brief

Session `fc781622-808b-50c5-8891-df60c7f6d2ea` · mode `/lcto` · PR #1591 · written 2026-12-07 05:46 EST

Folder named for the cloud session `session_01FYrDGY19Xaq4HRy7MFRg3g` (master CTO); `fc781622-…` above is the same session's host id, which the generator requires to detect `/lcto` (see protocol gaps).

**Contract.** This brief ranks above briefs 1 and 2 in value. It turns the CTO operating lens on the protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml`), with their commands, hooks and gates. Proposals here are proposals: none is admitted, and each needs the owner's decision before it changes a MODE file.

## Standing protocol lessons (governance/cto-mode/MODE.yaml protocol_lessons)

1. L-1 [proposal] PROPOSAL: a governed operator-broadcast record, one exact subject that the operator signs or records once (for example a GitHub record such as the merge line authorize_merge.py already checks). Each root session verifies that record instead of asking for its own paste, which ends the N manual confirmations. It needs an owner decision, and it adds no authority until admitted. — `governance/cto-mode/MODE.yaml`
2. L-2 [lane-pr-g] In lane PR-G: in ops/autonomy/coding_agent_binding_gate.py, admit exactly the three CP-1 brief files of one session folder for a CTO, and resolve a relative path at the workspace root. Every other CTO refusal is kept. — `ops/autonomy/coding_agent_binding_gate.py`

## Run outcome and timeline

- Role: master /lcto CTO for campaign scu-2026-12, coordinating the Compiler, .github Foundation, Cursor-Governance, Memory and PEC CTOs, their auditors, and the D15-A, D15-B, CORE-PINS and CORE-JUDGE lanes.
- Merged this period, each under audit PASS at the live head with green required CI: sce #146 (5fdd66d7); l9-graphiti-memory #281 (d436d719); Cursor-Governance #1582 (4dedae8e), #1584 (6cbb2251), #1586 (e261947d) and #1589 (c61f6ee1).
- At the stand-down (2026-12-07 04:28 EST), these PRs held for operator exact-head authorization under L9-ORG-007: Cursor-Governance #1575@112fd947, #1579@5f7f5e3b, #1580@70999af3, #1583@3d3afb86, #1585@6bdbb10b, #1587@638a32a6 and #1590@33805dbd; l9-ci-core #437@5cfbee59 and #438@2ca07485; l9-graphiti-memory #282@8de1f1d2.
- Cursor-Governance #1588@b4709749 is not audited at its head.
- .github: no PR merged; the master merges none. Audit PASS: #308, #316, #317, #319, #322, #323, #325 and #330. #320 waits on the l9-state ruling. #321, #324 and #326-#329 are held on the operator's A/C ruling. #293-#296 wait on D19W. #331 was closed with a lineage comment.
- Operator instruction 2026-12-07 04:11 EST, verified in the Compiler CTO transcript: every CTO publishes its briefs to one PR, then stands down. Delivered through option A: one stacked docs PR per CTO into #1591's branch, merged there, so main receives #1591 only.

## Where coordination stalled

- Brief transport into #1591 stalled about 50 minutes. The ADR-0052 file-scope gate correctly refuses a plain push that adds new files to an open PR, and three CTOs hit it one after another before the operator chose option A.
- The end-session packets were missed at stand-down. Every CTO, the master included, read 'briefs' as the lane directive briefs only. The operator caught it.
- Open L9-ORG-007 authorizations piled up at the operator: ten exact-head PRs plus .github rulings, all reported as pending with no ranking by unblock value.

## Waste in time, tokens and sessions

- Base64 bundles and PR-comment transport of brief bodies were tried and refused by the classifier, so effort went into routes that could not be sanctioned.
- PEC's option-A publish ran three times. Two runs were lost to publication-script defects (see protocol_gaps), not to anything in the content.

## What scaled

- Stacked docs PRs, each scoped to a CTO's own two directories, published in parallel without sibling conflicts. One master-authored README PR then adds the index rows.
- An independent auditor applying explicit numbered pass criteria, with master rulings on criterion interpretation, kept the verdicts consistent across six PRs.

## Gaps in MODE.yaml, commands, hooks and gates

- session_debt.py handoff --session-id X uses X both as the folder name and as the CTO-role lookup key (session_debt.py:479 -> session_role.cto_session_mode). The role registry keys on the host session UUID, so passing the cloud session id silently drops 03-cto-protocol-brief.md. Every CTO hit this.
- open_pr_after_gate.sh: PR_STACK=auto re-resolves the base to an overlapping open PR's head even when an explicit PR_BASE was given and accepted by main_bound_check.
- pr_overlap_check receipt cache key is the open PR numbers plus this head and base, with no per-PR head shas. A stale STACK_BASE survives a sibling PR changing.
- The publish path's push gate misparses a trailing '2>&1' on git push as a force-push refspec.
- MODE.yaml stand-down has no explicit step that writes the three-file end-session packet before a CTO stops.

## Changes ranked by leverage, each naming its files

1. Make session_debt.py handoff resolve the CTO role from the host session even when --session-id names the cloud session id, and fail loudly instead of silently omitting brief 03. — `ops/autonomy/session_debt.py`, `ops/autonomy/session_role.py`
2. Make an explicit PR_BASE win over PR_STACK=auto re-resolution in the publish script. — `ops/scripts/open_pr_after_gate.sh`, `ops/scripts/lib/resolve_pr_stack.sh`
3. Key the overlap receipt on every open PR's head sha. — `ops/scripts/pr_overlap_check.py`
4. Add 'write and publish the three-file end-session packet' to the CTO stand-down sequence. — `governance/cto-mode/MODE.yaml`
5. Stop the push gate reading shell redirections as refspecs. — `ops/autonomy/git_guardrails.py`

## /lcto vs /lcto-pec: converge or separate

- UNKNOWN for anything this session did not run. The master ran /lcto only; the PEC CTO's packet covers /lcto-pec.
