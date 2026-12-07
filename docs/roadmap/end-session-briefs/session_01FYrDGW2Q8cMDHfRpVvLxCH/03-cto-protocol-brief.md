# End-session brief 3 of 3 — CTO protocol brief

Session `75bb57bd-0366-52fc-a6be-22746331c886` · mode `/lcto` · PR #1591 · written 2026-12-07 05:04 EST

**Contract.** This brief ranks above briefs 1 and 2 in value. It turns the CTO operating lens on the protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml`), with their commands, hooks and gates. Proposals here are proposals: none is admitted, and each needs the owner's decision before it changes a MODE file.

## Standing protocol lessons (governance/cto-mode/MODE.yaml protocol_lessons)

1. L-1 [proposal] PROPOSAL: a governed operator-broadcast record, one exact subject that the operator signs or records once (for example a GitHub record such as the merge line authorize_merge.py already checks). Each root session verifies that record instead of asking for its own paste, which ends the N manual confirmations. It needs an owner decision, and it adds no authority until admitted. — `governance/cto-mode/MODE.yaml`
2. L-2 [lane-pr-g] In lane PR-G: in ops/autonomy/coding_agent_binding_gate.py, admit exactly the three CP-1 brief files of one session folder for a CTO, and resolve a relative path at the workspace root. Every other CTO refusal is kept. — `ops/autonomy/coding_agent_binding_gate.py`

## Run outcome and timeline

- CG CTO session_01FYrDGW2Q8cMDHfRpVvLxCH (reports to master session_01FYrDGY19Xaq4HRy7MFRg3g) coordinated CG-ARC-01 and the scu-2026-12 CG lanes in Quantum-L9/Cursor-Governance with a pool of builders (P4-census, V0, A1, ARC-G, ARC-L) and one auditor.
- Merged during the run: #1552, #1553, #1554, #1559, #1560, #1561, #1562, #1563, #1564, #1567, #1568, #1570, #1572, #1574, #1577, #1578.
- At stand-down (2026-12-07 04:28 EST) the open PRs were: #1579 D02-S head 5f7f5e3b12e56e3114d521b4d50df93ec841be42 audit PASS, L9-ORG-007 (bypass config and validators); #1580 D02-P head 70999af3864d1e1d8ca87d4803ba8405f26e607b audit PASS, L9-ORG-007, non-required GitGuardian incident 42801428 is a false positive awaiting the operator; #1583 COMPOSE-INTENT-2 head 3d3afb864ced8f855a4d1c103e58e34f0727ac20 audit PASS, L9-ORG-007 (renderer); #1587 TRAILER-PARSE head 638a32a6e5c16f9b5fbc4ea090428478b2cc6a2a audit PASS, L9-ORG-007 (validator); #1590 GEN-CLASS head 33805dbd6dd93b8b4d5344b9bab3a1459f83d796 audit PASS, L9-ORG-007 (gate config); #1588 CTO-PATHS-GRANT plus TRANSPORT head b47097491ac17569fd6f3f6a77dfa3b3b36359d1 not audited, L9-ORG-007 (authorization schema and validator).
- Every one needs operator authorization at its exact head; the master holds that tracking.
- Held work: ARC-L commit 1d39e2f0 (cg-cto brief index) published under operator option A as a stacked docs PR onto #1591.

## Where coordination stalled

- Merge-queue enqueue before L9-ORG-007 authorization: #1577 (b4b3acd8) and #1578 (e2375b89) merged from the queue with no operator authorization record. Owner: master.
- #1588 deadlock: the builder could not publish because an auditor-authored test encoded the removed contract, and the auditor could not read the unpushed head. Broken by a contract excerpt and a PR-comment patch.
- A plain push that adds files to an open PR is refused by the ADR-0052 file-scope gate, which blocked both the #1588 head and the briefs transport.
- The auditor was registered as a child, so the gate refused its test edits until it re-registered with register-auditor.

## Waste in time, tokens and sessions

- Retyping patches and diffs through the CTO to preserve sha256 cost turns and risked byte errors.
- Repeated check-in turns while heads waited on operator authorization, not on work.

## What scaled

- Exact-head audit verdicts posted as PR comments and verified by audit_verdict.verify.
- Auditor-authored failing-test patches applied unchanged with git am.
- Posting a patch as a PR comment and fetching it with gh api, verified by sha256.

## Gaps in MODE.yaml, commands, hooks and gates

- No mechanical guard stops an enqueue of an L9-ORG-007-class PR before authorization; merge-authority.json enforcement stays disabled (D-02 gap, R5 reserved for the operator).
- No sanctioned cross-container transport for patches and documents between sibling sessions.
- No step at auditor launch verifies the auditor is registered with register-auditor.
- No path for a CTO to publish brief bodies outside its own end-session-briefs directory.

## Changes ranked by leverage, each naming its files

1. Refuse stack_safe_merge --queue for a PR whose files match an L9-ORG-007 class unless an authorization record binds that head (lands with D02-S scoped mode). — `ops/autonomy/stack_safe_merge.py`, `ops/autonomy/merge_authority_switch.py`
2. Make PR-comment patch transport a sanctioned launch-spec transport: a header carrying sha256, with gh api fetch and verify. — `ops/autonomy/cto_campaign.py`, `governance/cto-mode/MODE.yaml`
3. launch-spec registers the auditor with register-auditor and refuses an auditor registered as a child. — `ops/autonomy/cto_mode.py`, `ops/autonomy/session_role.py`
4. Lane-CTO path grants only from a committed cto-grants.json at origin/main (#1588). — `ops/autonomy/coding_agent_binding_gate.py`, `governance/cto-mode/schemas/cto-grants.schema.json`

## /lcto vs /lcto-pec: converge or separate

- UNKNOWN: /lcto-pec was not run in this session; the PEC lanes this auditor verdicted ran under a separate PEC CTO.
