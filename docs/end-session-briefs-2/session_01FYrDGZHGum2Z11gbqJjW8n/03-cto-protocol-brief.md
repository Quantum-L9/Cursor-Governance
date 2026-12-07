# End-session brief 3 of 3 — CTO protocol brief

Session `session_01FYrDGZHGum2Z11gbqJjW8n` (host id `39d26205-be94-587f-9cf7-b07263c38fca`) · mode `/lcto-pec` · PR #1591 · written 2026-12-07 05:03 EST

**Contract.** This brief ranks above briefs 1 and 2 in value. It turns the CTO operating lens on the protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml`), with their commands, hooks and gates. Proposals here are proposals: none is admitted, and each needs the owner's decision before it changes a MODE file.

## Standing protocol lessons (governance/cto-mode/MODE.yaml protocol_lessons)

1. L-1 [proposal] PROPOSAL: a governed operator-broadcast record, one exact subject that the operator signs or records once (for example a GitHub record such as the merge line authorize_merge.py already checks). Each root session verifies that record instead of asking for its own paste, which ends the N manual confirmations. It needs an owner decision, and it adds no authority until admitted. — `governance/cto-mode/MODE.yaml`
2. L-2 [lane-pr-g] In lane PR-G: in ops/autonomy/coding_agent_binding_gate.py, admit exactly the three CP-1 brief files of one session folder for a CTO, and resolve a relative path at the workspace root. Every other CTO refusal is kept. — `ops/autonomy/coding_agent_binding_gate.py`

## Run outcome and timeline

- Lane M (memory-lcto-pec, /lcto-pec, Quantum-L9/l9-graphiti-memory) ran 2026-12-05 to 2026-12-07 and ended in an operator-ordered stand-down.
- Merged to memory: #274 (intelligence: M5 advisory graph-discovery recipes, M6 record_reuse quarantine status), #276 (3.4.5 evidence correction), #278 (activation: M0 baseline, M1 learning-loop capture), #279 (native-first: M2 lifecycle, M3 census, M4 facts-v10 candidate), #280 (format drift), #281.
- Merged to Cursor-Governance: PEC repairs #1550, #1551, #1552, #1554, #1565, #1576; campaign sources #1553, #1566, #1582, #1584, #1586; M8 REFTIME sources #1589 (c61f6ee1).
- Held: Quantum-L9/l9-graphiti-memory#282 @8de1f1d2edb563bab5b7eecfd29be4b88f1b0d05 (M8 REFTIME). It has an audit PASS and green CI. It is held for operator exact-head authorization because it adds three entries to tools/assurance/suite_declared_removals.json, an L9-ORG-007 exemption list.
- M8 root cause was in the memory repository, not upstream: transport.py whitelisted out reference_time, though getzep/graphiti v0.30.2 add_memory declares it (mcp_server/src/graphiti_mcp_server.py L366-L373, L481; services/queue_service.py L164).

## Where coordination stalled

- Audit FAILs on unbound constraints recurred across several lanes (#1566, #1582, #1584, #1586, #1589 twice). Each time, a constraint the objective stated had no validation binding it.
- The binding gate refused CTO writes outside .l9/** because campaign.json had no cto_paths. Self-granting was refused as Undermining Oversight and reported. The master kept the assessment as a .l9 artifact.
- The PEC runner refused a run that lacked L9_PE_OPERATOR_INVOCATION, or that passed a WORKERS knob it does not enforce. Both cost a relaunch.
- The ADR-0052 file-scope gate refused the plain push of briefs to #1591. The operator chose a stacked docs PR (option A).

## Waste in time, tokens and sessions

- DeepSeek PEC workers took 15-30 minutes for edits of a few lines. Three early runs died on the 15-minute default lease or the 30-minute dispatch timeout before per-source budgets were declared.
- A source validation pinned a single-quoted spelling that ruff format rewrites to double quotes, so validations conflicted and the run had to be repeated (M8 run 1).
- Replacing tests without declaring the removals cost one CI round (V-001, ADR-101) on memory#282.

## What scaled

- The pinned-commit binding (git diff --exit-code <verified sha> -- <paths>) closes the unbound-constraint audit class for any objective that has a verified output.
- Taking the auditor's test byte for byte (with its sha256 recorded) converged audits in one round each time.
- Each PEC defect was repaired in PEC itself (D8): PEC-9, 11, 12, 13 and 14 landed as separate small PRs.

## Gaps in MODE.yaml, commands, hooks and gates

- PEC default lease (15 min) is shorter than the worker cap (30 min) (PEC-15); routed to the PEC lane.
- PEC workers cannot delete or rename files; #279 needed a one-time CTO git rm authorized by the master.
- PEC has no formatter_equivalence primitive, so 'equals transform(base)' must be bound by a pinned commit.
- The campaign.json schema and the binding gate disagree on cto_paths; routed to the CG CTO.
- Memory CI suite-base fails when a PR's base falls behind main; the remedy is merging main into the head.
- The ADR-0052 push file-scope gate has no carve-out for a consolidation PR that several sessions append to.
- session_debt.py handoff --session-id <CCR session id> passes that id to session_role.cto_session_mode, but the role registry is keyed by the host session UUID. The CTO mode is then not found and 03-cto-protocol-brief.md is silently omitted. This packet was generated under the host id and placed in the CCR-id folder.

## Changes ranked by leverage, each naming its files

1. Make every stated constraint carry a validation, and reject at intake an objective sentence with no bound validation — `environment/program-execution/peer_execution/campaign_input.py`, `governance/lcto-pec-mode/MODE.yaml`
2. Raise the PEC default lease to cover the worker cap, and classify an expiry as FAIL (PEC-15) — `environment/program-execution/container/pec-container.yaml`, `environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml`
3. Give PEC workers a delete/rename capability and a formatter_equivalence validation primitive — `environment/program-execution/peer_execution/pe_worker.py`, `environment/program-execution/peer_execution/campaign_input.py`
4. Teach a campaign source to declare test removals so V-001 declarations are planned rather than found in CI — `skills/l9-plan/SKILL.md`
5. Resolve CTO mode by host session id (or both ids) when --session-id names a different folder, and fail instead of silently dropping brief 3 — `ops/autonomy/session_debt.py`, `ops/autonomy/session_role.py`

## /lcto vs /lcto-pec: converge or separate

- Keep them separate. /lcto-pec trades worker latency (15-30 min per small edit) for cost and isolation. It works only when every constraint is machine-bound, because the CTO cannot write code itself.
- Converge the audit and publication protocol (relay at each head, ready-to-merge lines, exact-head merge directives); /lcto and /lcto-pec already share it.
