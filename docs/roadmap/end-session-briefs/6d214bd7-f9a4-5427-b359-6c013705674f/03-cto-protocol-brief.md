# End-session brief 3 of 3 — CTO protocol brief

Session `6d214bd7-f9a4-5427-b359-6c013705674f` · mode `/lcto` · PR #457 · written 2026-12-08 19:19 EST

**Contract.** This brief ranks above briefs 1 and 2 in value. It turns the CTO operating lens on the protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml`), with their commands, hooks and gates. Proposals here are proposals: none is admitted, and each needs the owner's decision before it changes a MODE file.

## Standing protocol lessons (governance/cto-mode/MODE.yaml protocol_lessons)

1. L-1 [proposal] PROPOSAL: a governed operator-broadcast record, one exact subject that the operator signs or records once (for example a GitHub record such as the merge line authorize_merge.py already checks). Each root session verifies that record instead of asking for its own paste, which ends the N manual confirmations. It needs an owner decision, and it adds no authority until admitted. — `governance/cto-mode/MODE.yaml`
2. L-2 [lane-pr-g] In lane PR-G: in ops/autonomy/coding_agent_binding_gate.py, admit exactly the three CP-1 brief files of one session folder for a CTO, and resolve a relative path at the workspace root. Every other CTO refusal is kept. — `ops/autonomy/coding_agent_binding_gate.py`

## Run outcome and timeline

- Sub-CTO M5 (legacy retirement) for Website-Bot campaign wb-c11-sce-gdr-02 ran 2026-12-08 15:50 EST to 2026-12-08 19:20 EST under master session_013kCcgPZVUuZAK3LKqtTMxQ. Nine M5 PRs merged: #444 logger stderr fix, #446 F02 assertion move, #448 machine-checked retirement plan, #449 R-15 anchor fix, #450 disposable e2e script retirement, #451 typed rollback refusal, #452 parity and rollback witnesses, #454 logger lane spec and repro test, #455 G01 witness flip and LOG_LEVEL removal. Open and do-not-merge, all waiting on Website-Bot #439 (M2): #457 RET-GEN (audit PASS at f65111e), #456 RET-ASM review vehicle and #458 F02-V0 child, both to be superseded by one full-footprint PR after #439 (M5D-9). M5 retirement itself (deleting SiteAssemblerStage) is NOT done. Decisions M5D-1..M5D-9 are recorded in website-bot .l9/cto-mode/decisions.json.

## Where coordination stalled

- Builder CTO-QUESTIONs sat unanswered 20-60 minutes (about 16:35-17:46 EST) because the CTO only polled list_sessions when prompted; builders write questions into their transcripts and nothing wakes the CTO. Fixed mid-run by putting list_sessions(children:true) plus need_input triage into every check-in text.
- Pure main merges cascaded: every merge of one M5 PR made all others behind (D-21 behind_by 0), costing one merge, CI and carried-verdict round per PR per merge (about 8 rounds).
- The ADR-0052 footprint gate blocked fixes the auditor demanded on #446/#450/#456 (new files on an open PR), forcing child PRs, auditor-committed edits and finally a supersession (M5D-9).
- Website-Bot #439 (M2) could not be published: the permission classifier refused PR_OVERLAP=ignore; RET-ASM and RET-GEN have been blocked on it since.

## Waste in time, tokens and sessions

- Roughly 40 relay and pure-merge messages that a 'builders auto-merge main on base move' rule would remove.
- The CTO wrote 10k-character system prompts inline into create_session five times per launch wave; launch-spec could emit a ready create_session payload file the tool accepts.
- A repair-write was re-run with placeholder values while inspecting it, queuing a junk continuation that had to be removed from the relay outbox by hand.
- M5-V2B was launched before checking whether a resolved COPY spec could be replayed without spend; a 2-minute probe would have shown it needs about 3 paid calls.

## What scaled

- Ten-agent sub-CTO pool with one bounded lane each: nine PRs merged in about three hours with no scope collisions after M5D-1.
- Auditor-committed failing tests (AUDIT-A1, B1, D1, E1) caught four real defects the builders missed, including coverage loss in the F02 obligation map.
- The decision ledger let precedents (M5D-1, M5D-4) settle repeat questions without escalation.

## Gaps in MODE.yaml, commands, hooks and gates

- merge_policy (ready-check) false negatives on a Node consumer repo: AUDIT_TEST_UNCOLLECTED read only REPO_TEST_FAST_PATHS (fixed upstream in Cursor-Governance#1713), and AUDIT_TEST_DISABLED scans the whole test file for todo markers instead of the audit block (lane CG-MP2).
- cto_campaign.py tick: UNACKED cannot see echoes without a list_events dump; it dropped open #456 from tracking; VERDICT_UNACTED fires for a PASS on a do-not-merge PR.
- send record refuses a second send with the same id, so one broadcast answer cannot be tracked across several receivers.
- The coding-agent binding gate misparses shell for-loops, variable-built command words and inline python writes in a CTO session, forcing helper scripts under .l9/.
- create_trigger minimum interval is one hour, but MODE.yaml cto_wakeup asks for 20 and 7 minutes; check-ins had to be chained with send_later.
- Brief-SHA256 tracking breaks when the CTO pastes a brief inline; the protocol should require briefs committed and cited by ref (B7).

## Changes ranked by leverage, each naming its files

1. Wake the CTO when a pool child ends a turn on CTO-QUESTION or CTO-BLOCKER (host event or tick --children need_input), instead of relying on the check-in poll. — `governance/cto-mode/MODE.yaml`, `ops/autonomy/cto_campaign.py`
2. Scope merge_policy's disabled-marker scan to the auditor's test block named in the verdict (lane CG-MP2). — `ops/autonomy/merge_policy.py`
3. Standing builder rule: on a base move, a PR holding an audit PASS performs a pure main merge without a CTO REMEDIATE, and the auditor carries verdicts for pure merges unprompted. — `governance/cto-mode/MODE.yaml`
4. Let a lane declare its full ADR-0052 footprint up front in the brief, so an auditor-required file inside the lane's declared paths is not a footprint violation. — `ops/scripts/pr_footprint_check.py`, `governance/cto-mode/MODE.yaml`
5. launch-spec writes a complete create_session payload file (system prompt plus brief) so the CTO does not paste 10k characters per launch. — `ops/autonomy/cto_mode.py`
6. tick: keep open PRs tracked, suppress VERDICT_UNACTED for PRs whose body declares DO-NOT-MERGE waits, and accept multi-receiver send ids. — `ops/autonomy/cto_campaign.py`

## /lcto vs /lcto-pec: converge or separate

- UNKNOWN: /lcto-pec was not run in this session; no comparison evidence.
