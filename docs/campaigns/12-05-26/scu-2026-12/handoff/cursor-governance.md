# Cursor-Governance (Governance-consumer) — campaign scu-2026-12 lane brief

Repository(ies): Quantum-L9/Cursor-Governance (write); Quantum-L9/.github and Quantum-L9/l9-semantic-compiler-engine (read-only); Quantum-L9/l9-graphiti-memory (read-only, auditor only, Memory-lane audits) | Lane CTO: session_01FYrDGW2Q8cMDHfRpVvLxCH | Master: session_01FYrDGY19Xaq4HRy7MFRg3g | As of: 2026-12-06 17:52 EST (live REST read) | Coordinates: Quantum-L9/Cursor-Governance@59302a88929285aaaa496f909586c86a03f89061

Lane id prefix: **CG**. Sub-campaign records: `scu-2026-12-governance` (closed 2026-12-05 20:29 EST), then the CG-ARC-01 work and the CTO-PROTO lanes, which run under the same lane CTO.

Source key used throughout:
- `M <EST>` is a message in the master↔lane-CTO extract (TO = master→CTO, FROM = CTO→master).
- `OP <EST>` is a verbatim operator message in the master session.
- `R <EST>` is a message from the released-sessions extract.
- `PR #n@sha` is a live `gh api --method GET` read at 2026-12-06 17:51 EST.
- Global operator decisions are cited as `D1`–`D15` (decisions.json). The CG-ARC-01 census decisions are `D-01`–`D-09` (hyphenated). These are different namespaces.

---

## 1. Mission and scope

**Original mission (campaign scu-2026-12, Semantic Capital Utilization).** Make the consumers of established meaning productive: CTO mode, GAR (governance/architect-mode), Planner (governance/planner-mode), coding-agent and auditor modes. The lane owns:
- the consumer side of workstream P (projection resilience: P4, P5, P6);
- the consumer side of workstream A (pattern-first GAR: A1, A2);
- workstream V (qualitative Strategic Value: V0–V5).

Source: `briefs/CTO-governance.md`, and `OP 2026-12-05 15:49 EST`, §14: "Cursor-Governance | Actual consumer adoption, CTO invocation, role bindings and bounded replanning".

**Status of the original mission: closed.**
- All 14 governance-consumer lane PRs merged: #1523–#1527 and #1530–#1538.
- The campaign_close combined proof PASSed, receipt sha256 `f4a89e2577e59d00e7f58693952f15f37683aef229963fda9a0010403be01dca` (M 2026-12-05 20:27 EST).
- The master accepted it (M 2026-12-05 20:27 EST).

**Missions added since, all still live:**
1. **Service lanes for the Memory /lcto-pec lane (D8).** UVS-1 (#1542), PEC-5 (#1544), PEC-7 (#1547) and CWD-1 (#1549) are all merged. The auditor still audits Memory-lane PRs (#1552, #1553, #1554 open).
2. **CTO-PROTO** (operator, `OP 2026-12-06 16:56 EST`): CTO protocol enrichment (CP-1..CP-3, items 1–18). It is split into:
   - PR-P #1559 (open);
   - PR-G #1560 (open);
   - PR-X (approved, not yet published).
3. **CG-ARC-01** (rev 3.2): making Cursor-Governance the operating plane and .github the governance repository.
   - G0 census: delivered.
   - D-02 reconciliation: delivered.
   - Wave 1 (r3.2 operator direction, D12): ARC-G #1561 and ARC-L #1562 (open).
   - CG-ARC-01-BIRTH coordination with the .github Foundation CTO (D13): a 58-entry register was sent. The Foundation CTO dispositioned all 58 with 0 counters at 17:47 EST (CG-D63). The register went to BIRTH as its B0-5 input.
   - The D-02 R1–R5 realization lane is planned to start after PR-G merges.

A separate brief covers the CG-ARC-01 campaign itself. This brief carries only the parts the Cursor-Governance lane executes.

---

## 2. Authority boundary

**The lane CTO may do alone:**
- Assign, re-assign, reopen and stand down its own pool agents.
- Register claims under its campaign ids.
- Rule a predecessor claim stale when the evidence is plain (precedent CG-D21, CG-D27), and record the takeover on registry issue #1198.
- Resolve child CTO-QUESTIONs that settled authority already decides (item 18 "decide downstream", CG-D53, CG-D57).
- Narrow a lane's scope within its spec (CG-D29 P6 evidence-only, CG-D39 CWD-1 one-line widening).
- Publish lane PRs only via `PR_REMEDIATE=0 make pr`.
- Report `ready-to-merge`.
- Under the r3.2 direction (D12, CG-D60), proceed without escalation on:
  - evidence and equivalence analysis;
  - bounded candidates;
  - implementation and regression tests;
  - independently reviewed PRs;
  - consumer reconciliation;
  - retiring proven redundancy.
- Coordinate BIRTH classification directly with the Foundation CTO (CG-D58).

**Goes to the master:**
- **Every merge.** D4 lets a CTO merge on CI plus audit PASS, but the host classifier refused this lane's `stack_safe_merge.py --run` (CG-D15). Since then the master runs every merge (CG-D16).
- Cross-repository or cross-campaign scope.
- Producer/consumer interface changes with the compiler.
- Any .github successor (routed to the Foundation lane, D3/D6).
- Widening the auditor's repository set (CG-D40).
- The exact text of any CANONICAL_LAW amendment (CG-D49 item B3).
- Disagreements with the Foundation CTO that neither side can resolve (CG-D58).
- Escalation is allowed only under the three-condition test of item 18 (CG-D54).

**Reserved for the operator or the owner packet:** see §8.
- Docker and image files need explicit operator APPROVED (rule 93; D15 is pending).
- The CTO-PROTO PRs are merged on operator authorization ("The operator authorizes the merge", M 2026-12-06 16:56 EST).

**Write set:** Quantum-L9/Cursor-Governance only, in the lane-claimed paths. Per-lane write paths:

| Lane | Write paths |
|---|---|
| PR-P | `governance/cto-mode/MODE.yaml`, `governance/lcto-pec-mode/MODE.yaml`, `commands/lcto.md`, `commands/lcto-pec.md`, `skills/l9-end-session`, `ops/autonomy/session_debt.py`, `cto_campaign.py`, `cto_mode.py`, `session_role.py` |
| PR-G | `coding_agent_binding_gate.py`, `local_execution_gate.py`, the ADR-0052 scope rule, overlap, `pr_board.py`, `stack_safe_merge.py`, `ci_triage.py`, `cto_claims.py` |
| PR-X | `environment/program-execution/**` only |
| ARC-G | `schemas/org-invariants.schema.json`, `governance/ASSERTION_TYPES.yaml`, `releases/POLICY_RELEASE.schema.yaml` and their consumers (MD-01..03) |
| ARC-L | dated append-only amendments to `CANONICAL_LAW.md` and `AGENTS.md`; managed-doc fixes to `INVARIANTS.md`, `ARCHITECTURE.md` and rules 03/98 (MD-08) |

Sources: M 2026-12-06 17:10 EST and 17:43 EST; PR #1562 title.

**Forbidden:**
- Docker files, `docker-compose*`, `.env*` (rule 93; D15).
- Any write to Quantum-L9/.github (D6). Never clone, branch or push it.
- Rewriting the `additive_only` root files (`AGENTS.md`, `CANONICAL_LAW.md`, `ORG_INVARIANTS.yaml`, `CODEOWNERS`); append only.
- Hand-editing generated files.
- Editing the branches of #1502 and #1503 (PEC hardening).
- Retiring any CG control before the .github CTO resolves 4.0.0 continuing applicability (r3.2 D1).
- Activating Memory hooks.
- Changing the content or activation of the merge-authority class map (reserved, R5).

---

## 3. Pool roster

| Session | Role | Brief / lanes | Status |
|---|---|---|---|
| session_01FYrDGW2Q8cMDHfRpVvLxCH | Lane CTO (Governance-consumer) | `briefs/CTO-governance.md`; CG-ARC-01 census; CTO-PROTO | active (last report M 2026-12-06 17:43 EST) |
| session_01FYrDGZkHcvjgANpYL5TGsc | Independent auditor; also the G0 independent assessor (reports to the master for the assessment, S4) | audits of all lane PRs and the Memory-lane PRs; read-only l9-graphiti-memory | active |
| session_01FYrDGZEYU1LJggCvcdpfSJ | Builder "P4-census agent" | P4-census #1525, V2 #1535, CWD-1 #1549 → **PR-P #1559** | active |
| session_01FYrDGVg7jYBGUbk7iCTA2t | Builder "V0 agent" | V0 #1526, A2 #1530, P6 #1538, PEC-5 #1544, PEC-7 #1547 → **PR-G #1560** | active |
| session_01FYrDGX2b4dpWxkMQmMHptH | Builder "A1 agent" | A1 #1524, P4a #1527, P5 #1531, HT1 #1533, V1cd #1534, T1 #1536, UVS-1 #1542 → **PR-X** (assigned M 2026-12-06 17:16 EST) | active (PR-X not yet published) |
| session_01FYrDGYpQQ9Re7tvkYkh77q | Builder "G1 agent" (adopted by CTO TRANSFER) | G1 #1523, V1a #1532, V1b #1537, PEC-8 (cancelled; local cb148c56 abandoned, never pushed) | stood-down (M 2026-12-06 11:30 EST) |
| session_01FYrDGWa4P9u3cgvWLG7huM | Builder ARC-G | CG-ARC-01 MD-01..03 → **#1561** | active |
| session_01FYrDGXrwfkLZGE7PbdaKWi | Builder ARC-L | CG-ARC-01 MD-08 → **#1562** | active |

- Pool size: 6 of 10 active (M 2026-12-06 17:43 EST).
- The bootstrap cap of five was raised by the master's acceptance in M 2026-12-05 16:23 EST, together with "raise a CTO-QUESTION before exceeding it".
- No CTO-QUESTION was raised before the pool grew past five (lane CTO, 18:07 EST). The pool grew from 4 to 6 at 17:43 EST under the r3.2 autonomy grant (D12 / CG-D60), which the lane CTO treated as superseding CG-D05's "CTO-QUESTION before exceeding". If CG-D05 is read as still binding, this is a recorded lane-CTO deviation.

---

## 4. Work items

Merge SHAs and times come from the live REST read. "AUDIT PASS@head" means an `AUDIT PASS Quantum-L9/Cursor-Governance#<n>@<head>` comment exists at the PR's final head.

### 4a. Governance-consumer lanes (scu-2026-12-governance): all merged

| Item | Description | PR | Head | State | Evidence | Next |
|---|---|---|---|---|---|---|
| G1 | Restore the `governance/authority-bindings/auditor-execution.yaml` binding. Root cause: the binding was never written (#1408/#1419 shipped the bundle only). Also fixed a fail-open where auditor mode used the coding-agent verdict. | CG#1523 | 251ac7b5 | merged e94ed397 (2026-12-05 17:22 EST) | First audit FAIL at e3183167 (G1-3 malformed binding); AUDIT PASS@head; CI 6/6 | none |
| A1 | GAR pattern-first consumption | CG#1524 | 55e8041e | merged 820a0c0c (17:13 EST) | AUDIT PASS@head | none |
| P4-census | Consumer-side projection hard-coding census, findings F1–F10 | CG#1525 | e77e49ca | merged 60ca938d (18:52 EST) | three FAILs (missed sites, then two auditor-process defects); AUDIT PASS@head, incl. auditor-test sha256 identity | P4 proper is gated on compiler P2 (§6) |
| V0 | SV and signal binding reach matrix (planner, architect, CTO) | CG#1526 | ead6d529 | merged b637d081 (17:22 EST) | AUDIT PASS@head | gaps went to V1 |
| P4a | Pass `--binding` through `projection_mode`/`host_binding`; fail closed if the lock ref ≠ the binding ref | CG#1527 | 8ca5e96e | merged b8aff95b (17:24 EST) | AUDIT PASS@head | none |
| A2 | GAR hard constraints first, then qualitative SV among feasible alternatives | CG#1530 | 2294f175 | merged 0df46ef6 (18:07 EST) | FAIL at 0baba23 (order bypass); AUDIT PASS@head | none |
| P5 | CTO effective view carries L9-AUTONOMY-002 bounded replanning, plus a campaign witness | CG#1531 | edf20f16 | merged 76fcb8c7 (18:11 EST) | FAIL (test-environment defect); AUDIT PASS@head | none |
| V1a | Qualitative SV appraisal at the Planner campaign-allocation boundary | CG#1532 | 597ebbb6 | merged cd430e48 (18:45 EST) | FAIL (character-wise iteration); carried PASS for a pure base merge at 597ebbb | none |
| HT1 | Hook-timing rotation stderr flake (`l9_hook_exec.sh:187`); session_debt `hook-timing-rotate-stderr-flake` | CG#1533 | 36287d2b | merged 25c4aa79 (18:45 EST) | AUDIT PASS@head | none |
| V1cd | SV appraisal at the master-CTO scheduling and reporting-CTO replanning boundaries | CG#1534 | 851fa3e2 | merged 4c5c57f8 (19:23 EST) | AUDIT PASS@head | none |
| V2 (V2–V5) | One attributable observed utilization outcome; compounding UNRESOLVED | CG#1535 | 6da7f370 | merged 19648c9a (19:50 EST) | remediated at 6da7f37; AUDIT PASS@head | V3–V5 not separately executed (§10) |
| T1 | cto_claims: reporting-CTO adopt from a master-held claim; `release --superseded-by` | CG#1536 | 9080c682 | merged 2a55ce90 (20:05 EST) | AUDIT PASS@head; first live use released `scu-2026-12-gov` | claim-schema recording of moved lanes is deferred |
| V1b | SV appraisal at the GAR alternatives boundary | CG#1537 | bc7654e1 | merged 06bec4c9 (20:14 EST) | AUDIT PASS@head | none |
| P6 | Selective refresh; evidence-only (within-run reuse already correct) | CG#1538 | ff80770f | merged 9fc7b0f6 (20:28 EST) | AUDIT PASS@head; "fails on main" waived and stated | cross-launch reuse is an operator option (§8) |
| CLOSE | campaign_close combined proof over the 14 PRs at their audited heads | — | — | PASS | candidate `scu-2026-12-governance-21b0e19a15c3`, tree 52007aff, 557 passed; receipt f4a89e25…; full suite NOT RUN (gate) | none |

All times in 4a are on 2026-12-05.

### 4b. Service lanes for the Memory lane: all merged (2026-12-06)

| Item | Description | PR | Head | State | Evidence | Next |
|---|---|---|---|---|---|---|
| UVS-1 | `L9_UV_ENV_STATE_DIR` relocates installer state; unset is byte-identical | CG#1542 | d43c903a | merged da968510 (10:09 EST) | AUDIT PASS@head | none |
| PEC-5 | `run_campaign` isolation fetch/worktree under a writable root; authority reads stay read-only | CG#1544 | b6e7b04c | merged c8acc466 (10:57 EST) | AUDIT PASS@head | none |
| PEC-7 | Worker env applies `pec.exec_env` only in a genuine PEC context | CG#1547 | e0e25b9e | merged 08147af4 (12:19 EST) | FAIL at 2cca668 (non-PEC not byte-identical); AUDIT PASS@head | none |
| CWD-1 | `receipts.py:14` repo root `parents[3]`→`parents[4]` (product defect) | CG#1549 | d37d9b45 | merged 334c6ca5 (12:46 EST) | AUDIT PASS@head | none |
| PEC-8 | Batch reconciler "stranded sibling" | — | — | cancelled (Memory lane retracted; no defect) | M 11:23 EST | none |

### 4c. Memory-lane PRs this lane audits (Memory-owned; the master merges)

| PR | Head | State | Evidence | Next |
|---|---|---|---|---|
| CG#1528, 1529, 1539, 1540, 1543, 1545, 1546, 1548, 1550, 1551 | — | merged | AUDIT PASS@head on each (REST) | none |
| CG#1552 (PEC-11 teardown) | 0caa840a | open, blocked by audit | AUDIT FAIL@0caa840a: unbounded `docker stop` with signals ignored | Memory lane remediates; the auditor re-audits |
| CG#1553 (lint-fix specs) | 16621b77 | open, blocked by audit | AUDIT FAIL@16621b77: per-task directives missing in 2 of 3 sources | Memory lane remediates |
| CG#1554 (PEC-12 donor fetch) | 67e21967 | open; **AUDIT PASS@head exists**; checks success=22 skipped=1; mergeable_state clean | REST read | The lane CTO reported ready-to-merge at 18:05 EST (PASS@67e21967, 22 green with 1 skipped, clean). The master enqueued it with `stack_safe_merge.py --run`. |
| l9-graphiti-memory #274, ACTIVATION PR, NATIVE PR | UNKNOWN | UNKNOWN | auditor authorized read-only (CG-D40) | UNKNOWN; not visible to this read |

### 4d. CTO-PROTO and CG-ARC-01 (open)

| Item | Description | PR | Head | State | Evidence | Next |
|---|---|---|---|---|---|---|
| PR-P | CTO protocol enrichment: CP-1..CP-3, items A1–A3, B1–B4, B7 (coordinator half), B9, B10, C, addendum 1 (1, 2, 4, 11, 13, 15, 16-routing, 17), item 18 (a–f) | CG#1559 | a07f79e8 | open; clean and green at 18:07 EST (queued for audit after #1563, in the order #1561, #1562, #1559); earlier read: mergeable_state blocked; checks: 22 success, 1 in progress, 1 cancelled, 2 skipped; 15 commits / 21 files | no audit comment yet | CI green, then audit, then `ready-for-merge`. The operator authorizes the merge. |
| PR-G | Gates and merge/CI tooling: B5, B6 + the compound-`cd` gate gap (a501948), B7 #1505, B8, addendum 5-ext, 12, 14 | CG#1560 | 23472b68 (moved from 101e3fad) | open; blocked; 1 check in progress at 18:07 EST (`Analyze (central Core)` had failed at 101e3fad) | no audit comment | Diagnose the Core failure, then remediate, audit and report. The D-02 lane waits on this merge. |
| PR-X | PEC executor gaps P2, P3, P11, P14, P15 + missing-tool env-block classification. **Docker/image (gh, gitleaks) excluded** | not published | — | in build (A1 agent) | — | publish, audit, `ready-for-merge` |
| ARC-G | MD-01..03 (D5): consumer-mirror `$id` for org-policy schemas; ASSERTION_TYPES / POLICY_RELEASE as derived artifacts | CG#1561 | 1b88f146 | open; clean and green at 18:07 EST (queued for audit after #1563, in the order #1561, #1562, #1559); earlier read: blocked; 2 checks in progress | no audit | audit, then ready |
| ARC-L | MD-08: dated append-only structural corrections to CANONICAL_LAW, AGENTS, INVARIANTS, ARCHITECTURE, rules 03/98 | CG#1562 | 6e119778 | open; clean and green at 18:07 EST (queued for audit after #1563, in the order #1561, #1562, #1559); earlier read: blocked; 1 check in progress | no audit | audit; the auditor checks the two census errors (assessment.yaml) are carried |
| D-02 lane | R1–R5 merge-authority realization repair | not started | — | held until PR-G merges (both touch `stack_safe_merge.py`) | D02_reconciliation.md (lane CTO's `.l9/cto-mode/g0/`, content not in this pack; summary at M 17:37 EST) | start after PR-G; map content and activation are reserved |
| BIRTH register | 58 CG entries classified for CG-ARC-01-BIRTH: OPERATING-REALIZATION 40, DUPLICATE 13, GOVERNANCE-MEANING 5 | — | — | Foundation CTO dispositioned all 58 with 0 counters (17:47 EST). WIRE-13 and CLASS-08 were re-pinned; WIRE-13 is now CONFIRMED. CLASS-01 stays `default` and CLASS-03 stays UNKNOWN. Passed to BIRTH as its B0-5 input | M 17:43 EST; lane CTO 18:07 EST | reconcile; CG retirements/re-pointings go in the transplant register until authorized past G0 |
| D7 traceability | TRACE-1/2/3: stream sha256 64b0bfe4…1a1d, 11/11 chunks delivered, plus extract 7a453142… | — | — | reconciled by the Foundation CTO against POLICY P0 at 18:00 EST; no new P0 item. CF-01..07 ruled AGREE: CF-01..06 are realized in ARC-L #1562; CF-07's provenance moves to POLICY P1 (.github policies/ORG_INVARIANTS.yaml:725-727); §13-c3, §8.10-c2 and §6.2.15-c6 are citations, not transplants | lane CTO's `.l9/cto-mode/g0/TRANSPLANT_REGISTER.md` (gitignored) | none in this lane |
| ESB batch | Batched stacked end-session briefs (master-authored, on top of #1518) | CG#1558 | 6134691d (base `docs/roadmap-l9-blue-sky-series`) | open; clean; 10 success | no audit comment | stack parent #1518 at 6d4dfe79 (open, clean) must land bottom-up; see §6 |

---

## 5. Decision ledger

The operator's rows quote the operator verbatim. "Class" means the item-18 escalation class: (1) authority exceeded, (2) master-only context, (3) operator decision.

| Id | When (EST) | Question | Decision | Decided by | Authority basis | Source | Status | Downstream impact |
|---|---|---|---|---|---|---|---|---|
| CG-D01 | 2026-12-05 15:49 | What campaign runs next? | Semantic Capital Utilization, three lanes P/A/V; CG owns "actual consumer adoption, CTO invocation, role bindings and bounded replanning" | operator | campaign origin; .github PR #308 | OP 2026-12-05 15:49 | active | defines §1 scope |
| CG-D02 | 2026-12-05 15:52 | Who runs .github work? | "All work in … .github must be done by a session I start" | operator | D6 | OP 15:52; decisions D6 | active | CG never writes .github; successors go via the master to Foundation |
| CG-D03 | 2026-12-05 16:11 | Start the auditor fix? | "launch just the auditor-binding fix now" → lane G1 | operator | — | OP 16:11 | closed (G1 merged) | G1 became top priority; it unblocked the .github auditor (D7) |
| CG-D04 | 2026-12-05 16:16 | Topology, model, mutation surface, merge, witnesses | "D1: A, D2: A, D3: A, D4: A, D5: A" | operator | D1–D5 | OP 16:16; decisions D1–D5 | active (D4 realization modified by CG-D16) | CG CTO launched; pool ≤10; CTO merges on CI + audit PASS at the same head |
| CG-D05 | 2026-12-05 16:23 | Bootstrap pool: 5 (protocol) vs 10 (brief) | Pool of five accepted; CTO-QUESTION before exceeding; report G1 ready-to-merge at once | master | settled architecture (operating_protocol) | M 16:23 | active | §3 |
| CG-D06 | 2026-12-05 16:25 | How to adopt the master-held G1 claim | `cto_claims.py adopt … --from master` | master | — | M 16:25 | superseded by CG-D07 | — |
| CG-D07 | 2026-12-05 16:27 | Adoption has no tool path | Register lanes under `scu-2026-12-governance`; G1 claim stays on the master's record until merge; add backlog lane T1 for the tooling gap | master | evidence-determined | M 16:27 | closed (T1 #1536 merged) | T1 lane |
| CG-D08 | 2026-12-05 16:28 | Who audits G1's own PR while auditor mode is REJECTED on main | The auditor audits with auditor mode ACTIVE on G1's head and states that head, else BLOCKED | master | settled (independent audit) | M 16:28 | closed | precedent for bootstrap audits |
| CG-D09 | 2026-12-05 16:28 | Release the duplicate claim record `scu-2026-12-gov`? | Not released (would need fabricated stood-down lines); benign; second T1 gap | lane CTO | no self-authorization | M 16:28 (FROM) | closed by CG-D31a (released with T1 `--superseded-by`, M 20:16) | — |
| CG-D10 | 2026-12-05 16:39 | P4-census F1 silent acceptance: queue P4a? | Accepted; first free slot, ahead of others; scope: pass `--binding`, fail closed on ref mismatch, regression test | master | class 1 (new lane) | M 16:39 | closed (#1527 merged) | — |
| CG-D11 | 2026-12-05 16:39 | Merge #1523 | Merge at e3183167 on audit PASS + CI with stack_safe_merge; re-audit if the head moves | master | D4 | M 16:39 | superseded by CG-D16 (audit FAILed; master merged at 251ac7b) | — |
| CG-D12 | 2026-12-05 16:39 | Auditor binding before #1523 merges | .github and compiler auditors bind to #1523's head; all rebind to main after the merge | master | D7 | M 16:39 | closed (CG-D20) | — |
| CG-D13 | 2026-12-05 16:46 | Host refused the auditor's push of its failing test | Deviation accepted **campaign-wide**: the auditor posts `git format-patch` in its AUDIT FAIL comment; the builder applies it with `git am` byte-for-byte; the auditor verifies sha256 identity at the new head; no other workaround | lane CTO proposed; master ratified | rule 49; no gate bypass | M 16:46 (FROM, TO) | active | standard auditor transport for every lane |
| CG-D14 | 2026-12-05 16:55 | Merge #1524 and #1526 | DIRECTIVE: merge at 55e8041 / ead6d529 one at a time; a moved base needs a pure-merge carry-over verdict | master | D4 | M 16:55 | superseded by CG-D16 | carry-over verdict rule is active |
| CG-D15 | 2026-12-05 16:59 | Host classifier denied `stack_safe_merge.py --run` in the lane CTO's session | CTO-BLOCKER: not routed around; options: an operator allow rule, or the master merges | lane CTO | rule 54; no bypass | M 16:59 | closed by CG-D16 | — |
| CG-D16 | 2026-12-05 17:13 | Who executes merges? | "Merges run from the master session" (merge queue) | master | D4, adapted to the host refusal | M 17:13 | active | the lane reports ready-to-merge only |
| CG-D17 | 2026-12-05 16:59 | Claim overlap on `projection_mode.py` | P4a owns it; G1 keeps it untouched | lane CTO | claim registry | M 16:59 | closed | — |
| CG-D18 | 2026-12-05 17:17 | Audit lane M PRs (#1528, #1529)? | Yes: queued after #1525 with named criteria; report to the master; the master merges | master | D8 | M 17:17 | active as standing practice | the auditor serves lane M |
| CG-D19 | 2026-12-05 17:19 | Lane M heads moved | Audit live heads over REST (3788534, 74eeead) | master | — | M 17:19 | active (always use the live head) | — |
| CG-D20 | 2026-12-05 17:24 | Auditor binding after G1 | `/ff` and rebind `auditor_mode` from main | master | — | M 17:24 | closed | — |
| CG-D21 | 2026-12-05 17:25 | P5 claim conflicts (gov-swarm-friction A1, pec-hardening L4-P0) | Both stale; proceed; record the takeover; stop if overlap_check flags | master | evidence-determined | M 17:25 | closed; **precedent** | takeover comment 7446690891 on #1198 |
| CG-D22 | 2026-12-05 17:32 | #1528 pin criterion out of the auditor's repo scope | Master relayed the uv.lock evidence (sha256 0d768e1e…, 17/17 pins equal); the verdict stays the auditor's call; completeness is a separate criterion | master | class 2 | M 17:32 | closed | #1528 PASS rested on relayed evidence |
| CG-D23 | 2026-12-05 17:55 | Intermittent CI ejecting #1528 | ASSIGN HT1: product defect (nondeterministic, 1/64), fix `{ wc -c < …; } 2>/dev/null`, deterministic test, existing test kept | master | rules/95 | M 17:55 | closed (#1533) | — |
| CG-D24 | 2026-12-05 18:12 | Republishing after merges | Merge main into each branch before republishing | master | — | M 18:12 | active | — |
| CG-D25 | 2026-12-05 18:15 | Hold the #1532/#1533 heads (no base merge)? | Lane CTO held | lane CTO | — | M 18:15 | superseded by CG-D26 | — |
| CG-D26 | 2026-12-05 18:16 | #1532 head moved to 597ebbb | stack_safe_merge refused it; the auditor must post PASS at 597ebbb (verify pure merge) | master | merge gate checks the live head | M 18:16 | closed | precedent: a PASS never carries over implicitly |
| CG-D27 | 2026-12-05 19:28 | T1 claim conflicts (CG-GOV-FRICTION GV2-05, gov-swarm B1) | Stale (GV2-05 landed as 24f23279); proceed; build on GV2-05's adopt path | master | evidence-determined | M 19:28 | closed; precedent | T1 #1536 |
| CG-D28 | 2026-12-05 19:37 | P6 brief conflicts with the run-scoped reuse directives "D8/D9" behind `projection_verdict_reuse.py` | Option (b): within-process digest-keyed reuse, no persistence, no `projection_mode.py` edit, CI-receipt reuse dropped. Cross-launch persistence logged as an **operator option**, not a lane. | master (on lane CTO recommendation) | class 1 / existing directives | M 19:37 | active | §8 item |
| CG-D29 | 2026-12-05 19:46 | P6 under (b) | Every criterion already holds on main → evidence-only PR; "fails on main" waived and stated | lane CTO | rules/95 exception stated | M 19:46 | closed (#1538) | — |
| CG-D30 | 2026-12-05 20:27 | campaign_close proof | Receipt f4a89e25 accepted; stand down after #1538 | master | — | M 20:27 | closed | — |
| CG-D31 | 2026-12-05 20:29 | Stand down | #1538 merged 9fc7b0f6 → stand the pool down; campaign record closed; deferred items logged for the operator | master | — | M 20:29 | closed | — |
| CG-D31a | 2026-12-05 20:16 | Release the duplicate record | Released with `release --superseded-by scu-2026-12-governance` (first live T1 use) | lane CTO | T1 | M 20:16 | closed | — |
| CG-D32 | 2026-12-06 09:33 | PEC read-only governance mount blocks the uv bootstrap | ASSIGN UVS-1: env var `L9_UV_ENV_STATE_DIR`; master **declined** making `$GOV/.l9` writable (holds L4 receipts); C6 untouched | master | invariant C6 | M 09:33, 09:35 | closed (#1542) | Memory lane wiring #1543 |
| CG-D33 | 2026-12-06 10:18 | `make campaign` fetches into a read-only `.git` | ASSIGN PEC-5, option B: authority reads read-only; isolation in a writable root. **Rejected:** a writable authority copy (defeats C6). | master | C6 | M 10:18 | closed (#1544) | — |
| CG-D34 | 2026-12-06 11:10 | cwd-dependent test failure | ASSIGN CWD-1 (rule 42: a pre-existing defect is in scope); classify first | master | rules 42/95 | M 11:10 | closed (#1549) | — |
| CG-D35 | 2026-12-06 11:16 | Audit #1545/#1546? | Yes | master | D8 | M 11:16 | closed | — |
| CG-D36 | 2026-12-06 11:16 | Worker missing pydantic | ASSIGN PEC-7: merge `resolve_exec_env` PATH/VIRTUAL_ENV(/PYTHONPATH) into the worker env. **Rejected:** container-wide PATH. | master | class 4 environment defect | M 11:16 | closed (#1547) | unblocked the Memory containers |
| CG-D37 | 2026-12-06 11:21–11:23 | Is all-or-nothing batch commit intended? | Lane CTO evidence (run_campaign.py:5077-5094, :4943-4968, :3712): not intended → master ASSIGN PEC-8 → Memory lane retracted (TASK-001 integrated cb730ed) → stand down | lane CTO evidence; master | evidence-determined | M 11:21, 11:21:56, 11:23 | closed (cancelled) | no change to the batch contract |
| CG-D38 | 2026-12-06 11:30 | Auditor priority | #1547 first (unblocks three containers), then #1545, #1546, #1548, CWD-1 | master | — | M 11:30 | closed | — |
| CG-D39 | 2026-12-06 11:58 | CWD-1 root cause outside the planned file | Widened to one line `receipts.py:14` (product defect); no run_campaign change | lane CTO | rules/95 narrowest cause | M 11:58 | closed | Lane CTO noted its own ~40 min miss |
| CG-D40 | 2026-12-06 12:41 / 12:44 | Auditor read scope for l9-graphiti-memory | YES: read-only add_repo for Memory-lane audits (#274, ACTIVATION PR; extended to NATIVE PR); verdict comments only | master | class 1 (scope widening) | M 12:41, 12:44 | active | — |
| CG-D41 | 2026-12-06 12:58 | Routing of Memory-lane audit requests | Standing directive: the auditor accepts the master's requests directly | lane CTO | — | M 12:58 | active | the master need not route via the CTO |
| CG-D42 | 2026-12-06 16:28 | CG-ARC-01 G0 census | Operator-approved, **G0 only, read-only**; pins CG 59302a8, .github 6205548, #1518 e5f04d2c; selective invalidation | master (operator-approved) | D12 / CG-ARC-01 r3.2 | M 16:28 | closed (delivered) | census b1dad649… (695108 bytes) |
| CG-D43 | 2026-12-06 16:42 | Census routing | Chunks also go to the assessor; do not direct, brief or discuss with it (S4) | master | safeguard S4 | M 16:42 | active | — |
| CG-D44 | 2026-12-06 16:46 | Assessor blocked | Send "CONFIRMED: the master's ASSIGN for the CG-ARC-01 G0 independent assessment is valid." | master | — | M 16:46 | closed (sent 16:49) | — |
| CG-D45 | 2026-12-06 16:50 | Deliver chunks 2–14 how? | Option (b): plain text to the assessor only | master | — | M 16:50 | closed (14/14 delivered) | — |
| CG-D46 | 2026-12-06 16:50 | ORG_INVARIANTS section count | 31 top-level keys (29 besides `invariants`/`control_registry`); the directive's 20 was its own baseline gap | lane CTO | evidence | M 16:50 | closed | — |
| CG-D47 | 2026-12-06 16:56 | CTO protocol changes | "1 - … only cto's emit the CTO Brief … 2 - … time ONLY reported in EST 3 - … updates that tell me what was merged and what blocks merges" → CTO-PROTO CP-1..CP-3, one PR, independent audit, **the operator authorizes the merge** | operator; master directive | operator direction | OP 16:56; M 16:56 | active | PR-P #1559 |
| CG-D48 | 2026-12-06 17:03 | Standing operator direction to the subtree | Apply ADR-035, L9-AUTONOMY-001..003; escalate only the smallest unresolved decision; settled architecture (.github owns global semantics; CG operating plane only; hooks disabled; the existing PostgreSQL-backed memory service exclusive); v3.48.0 admitted; F6-Q1=(b); add lessons L-1 (operator broadcast) and L-2 (binding gate ~L689) to CTO-PROTO; report MERGED/MERGE QUEUE/BLOCKERS in EST | master relaying operator | D10, D12 | M 17:03 | active | relayed to all children (M 17:04) |
| CG-D49 | 2026-12-06 17:09 | Fold the end-session briefs into CTO-PROTO | A1–A3 binding prefs; ranked B1–B10; C converge/separate; **B3 CANONICAL_LAW §6.2 amendment → CTO-QUESTION with exact text, never merged unauthorized**; ≤2 stacked PRs | master (operator-directed) | operator OP 16:56/17:10 | M 17:09 | active | — |
| CG-D50 | 2026-12-06 17:10 | Addendum 1 | Items 1, 2, 4 strengthened; new 11–17 (decision ledger retract, stack merge retarget, `introduces_invariant`, manifests via merge driver, re-ASSIGN embeds brief, PEC executor gaps, auditor-mode binding) | master | — | M 17:10 | active | — |
| CG-D51 | 2026-12-06 17:10 | How to package CTO-PROTO | Two file-disjoint PRs on origin/main: PR-P (P4-census agent), PR-G (V0 agent); the #1518 README edit stays out of both | lane CTO | ≤2-PR bound | M 17:10 (FROM) | active | #1559, #1560 |
| CG-D52 | 2026-12-06 17:15 | Item 16 executor code doesn't fit two PRs | **APPROVED** a third PR, PR-X (P2, P3, P11, P14, P15), on the A1 agent. **Docker (gh, gitleaks in image) excluded entirely**, no workaround; taken to the operator | master | class 1 (lifts ≤2 bound); class 3 Docker (rule 93) | M 17:15 (FROM 17:15, TO 17:15) | active | PR-X; global D15 pending |
| CG-D53 | 2026-12-06 17:16 | P4-census CTO-QUESTION (/lcto output comparison vs file-diff precondition) | Keep the behavioural comparison; drop only the precondition contradicting the required change (B9); stop if a test or gate would weaken | lane CTO | item 18 downstream | M 17:16 | closed | — |
| CG-D54 | 2026-12-06 17:18 | Agents wait on decisions flowing upward | "the CTO must resolve the most it can without the Master CTO … no new protocol no new framework no new subystem" → item 18 a–f in PR-P, existing files only | operator; master directive | operator | OP 17:18; M 17:18 | active | PR-P; the lane CTO applies it now |
| CG-D55 | 2026-12-06 17:19 | Reporting noise | "IF nothing needs me then don't bother upating me … i need blockers, recommendations and more autonomy" | operator | — | OP 17:19 | active | CP-3 |
| CG-D56 | 2026-12-06 17:24–17:25 | Other CTOs (EIE, PEC hardening, sce, l9c, CEG) | "do NOT adopt the EIE cto"; "the other cto's that published their endsession briefs are to be released and NOT directed by you" | operator | — | OP 17:24, 17:25; R 17:24–17:25 | active | #1558 briefs land without further direction of those sessions |
| CG-D57 | 2026-12-06 17:29–17:30 | D-02: exemption vs restore strict | "Neither proposed option is the correct architectural resolution … Do not create an invalid exemption … Do not blindly restore the old strict mechanism" → read-only D-02 reconciliation task | operator; master directive | D11 | OP 17:29; M 17:30; decisions D11 | active | CG-D59 |
| CG-D58 | 2026-12-06 17:33–17:34 | CG vs .github roles; BIRTH | "Cursor-Governance must become the operating plane and .github is to become the governance repo"; coordinate BIRTH directly with the Foundation CTO; classify GOVERNANCE-MEANING / OPERATING-REALIZATION / DUPLICATE; CG retirements wait past G0 | operator; master directive | D13 | OP 17:33; M 17:34 | active | 58-entry register |
| CG-D59 | 2026-12-06 17:37 | D-02 outcome | Admitted/candidate semantics sufficient → **realization repair only**. Root cause: (scope) every merge needed a human, though L9-ORG-007 covers only the governance-sensitive classes (boundary removed in #742); (transport) prompt-hook receipts are host-local instead of the GitHub record. R1 scoped-strict class map in `ops/config/merge-authority.json`; R2 GitHub record primary for sensitive PRs; R3 routine = audit PASS + CI at head; R4 Cursor gate parity + fail-open fixes; R5 activation is governance-sensitive, needs the operator's GitHub authorization. Master: U1 folded into D-03; U2 non-blocking; R1–R5 one CG lane after G0; R5 under operator authorization; send to the auditor for R07 assessment. | lane CTO analysis; master disposition | D11, D12 | M 17:37 (FROM, TO) | active | D-02 lane; gap stays explicit (no mechanical human-approval control today) |
| CG-D60 | 2026-12-06 17:39–17:40 | r3.2 D1–D8 direction | "An organization-specific policy can be owned by the Foundation without becoming a universal L9 semantic primitive." CG: no authority vacuum (4.0.0 stays canonical); keep the lifecycle dimensions; one grammar per identity (MD-01); normalize by owner; no whole-file transplant; audit strengthening; autonomy granted; owner packet reserved; ≤2 successor ADRs | operator; master relay | D12; pack `G0/operator-direction-2026-12-06.yaml` sha256 07d810ab | OP 17:39; M 17:40 | active | wave 1 |
| CG-D61 | 2026-12-06 17:43 | Start CG-ARC-01 wave 1 | ARC-G (MD-01..03) and ARC-L (MD-08) launched; D-02 lane after PR-G (shared `stack_safe_merge.py`); audit strengthening relayed; BIRTH register sent (O-R 40, DUP 13, GM 5) | lane CTO | autonomy CG-D60 | M 17:43 | active | #1561, #1562 |
| CG-D62 | 2026-12-06 17:46 / 17:51 | Tracking and handoff | "where's the decision ledger and campaign files"; "the briefs you publish must be able to stand as independed campaign handdoffs" | operator | — | OP 17:46, 17:51 | active | this document |
| CG-D63 | 2026-12-06 17:47 | BIRTH register | All 58 entries dispositioned with 0 counters; WIRE-13 and CLASS-08 re-pinned (WIRE-13 CONFIRMED); CLASS-01 `default`, CLASS-03 UNKNOWN; register is BIRTH's B0-5 input | Foundation CTO with lane CTO | D13 | lane CTO 18:07 EST | active | BIRTH B1 proceeds on agreed classifications |
| CG-D64 | 2026-12-06 17:52 | CF-01..07 transplant rulings | AGREE. CF-01..06 realized in ARC-L #1562; CF-07 provenance moves to POLICY P1; three items are citations, not transplants | Foundation CTO with lane CTO | D12, D13 | lane CTO 18:07 EST | active | no duplicate meaning across the two repositories |
| CG-D65 | 2026-12-06 18:00 | D7 traceability reconciliation | Reconciled against POLICY P0; no new P0 item. The extract was cancelled after it had already been sent | Foundation CTO | D12 | lane CTO 18:07 EST | closed | none |

**Cross-reference to global decisions.**
- D1–D5, D6 and D7 bind the lane (CG-D04, CG-D02).
- D8 governs the Memory-lane service and audits.
- D11 = CG-D57/D59.
- D12 = CG-D48/D60.
- D13 = CG-D58 (BIRTH).
- D15 (Docker gh+gitleaks, pending) = CG-D52.
- D9, D10 and D14 concern .github only.

---

## 6. Cross-lane dependencies

- **Compiler (session_01FYrDGWqhjEWLQJ6VRnx46H).** P4 proper (consumer rollout of computed closure) is gated on compiler P2. Only the census (#1525) and P4a (#1527) landed. Status of P2: UNKNOWN in this extract.
- **Foundation .github (session_01FYrDGWbkprVzGm95NW8jvC; BIRTH agent session_01FYrDGVy7S4MbZyiTPUSNeu).**
  - BIRTH register reply is pending.
  - D-03 (4.1.0 successor) blocks R1–R5 activation semantics. U1 is folded into D-03.
  - D-01 and the upstream equivalences are owned there (U-02).
  - CG may not retire controls before 4.0.0 applicability is resolved.
- **Memory /lcto-pec (session_01FYrDGZHGum2Z11gbqJjW8n).**
  - The lane's auditor audits Memory PRs.
  - #1552 and #1553 are FAIL and need Memory remediation.
  - #1554 is PASS and awaits the master's merge.
- **PEC hardening (session_01FYrDGZjJbJujMWivKHEk5R, released by the master, CG-D56).** Its stack #1502 → #1503 → #1556/#1557 touches `run_campaign.py`, `provider.py` and `l9_hook_exec.sh`.
  - This lane never edits those branches; stop on a real merge-tree conflict.
  - PR-X shares `environment/program-execution/**`. Run the overlap check at `make pr`.
- **#1518 / #1558.**
  - #1558 is the master's batched end-session briefs PR, stacked on #1518's branch (`docs/roadmap-l9-blue-sky-series`). It was opened via `PR_STACK=auto PR_REMEDIATE=0 make pr` because the ADR-0052 file-scope gate refused direct pushes of new brief folders (R 2026-12-06 17:05, 17:17).
  - PR-G item B6 declares `docs/roadmap/end-session-briefs/<session-id>/**` in scope.
  - PR-G also closes the compound-`cd` gate gap that let a501948 (and dfb18fe) through (M 17:09; R 17:17).
  - Merge order is bottom-up: #1518 first, then the rest.
  - The #1518 README fix is not in PR-P or PR-G (CG-D51). Owner of that edit: UNKNOWN (lane CTO said "I'll report it").
- **PR-G → D-02 lane.** They share `stack_safe_merge.py`, so the D-02 lane starts after PR-G merges.
- **PR-P ↔ PR-G.** They are file-disjoint by design (CG-D51).

---

## 7. Open blockers, risks and UNKNOWNs

1. **PR-G #1560@101e3fad: `Analyze (central Core)` failure.** No diagnosis is in the extract. It blocks PR-G, which blocks the D-02 lane.
2. **No audit verdict yet** on #1559, #1560, #1561, #1562 or #1558.
3. **PR-X is not published.** The Docker part waits on D15.
4. **BIRTH register agreement is pending** from the Foundation CTO.
5. **Merge execution relies on the master session.** The lane CTO's host refuses `stack_safe_merge.py --run` (CG-D15).
6. **The B3 CANONICAL_LAW §6.2 amendment text was never sent** as a CTO-QUESTION (status UNKNOWN).
7. **Gate-gap risk.** The compound `cd … && git push` passed the ADR-0052 scope check with the repository unresolved. It stays open until PR-G merges.
8. **Enforcement gap (explicit).** No mechanical human-approval control exists for governance-sensitive merges while `merge-authority.json` enforcement is disabled (CG-D59).
9. **#1518 head moved** from b19d3387 (G0 assembly) to 6d4dfe79. The census overlap row for #1518 needs re-validation under selective invalidation.
10. **UNKNOWNs:**
    - the D02_reconciliation.md full content (held in the lane CTO's gitignored `.l9/cto-mode/g0/`);
    - the l9-graphiti-memory #274, ACTIVATION and NATIVE PR states;
    - compiler P2 status;
    - whether pool growth past five got its CTO-QUESTION;
    - the G0 census U-01..U-08 (Memory internals, the .github authoritative side, l9-ci-core/L9-Ops-MCP 403, live hook carrier, `.mcp.json`, rules-vs-AGENTS precedence, external `$id` consumers, tests NOT RUN).
11. **Deferred, not lost:**
    - cross-launch projection reuse (operator option, CG-D28);
    - CI-receipt reuse (out of P6 scope);
    - T1 claim-schema recording of moved lanes and supersession.

---

## 8. Reserved for the operator owner packet

- **D15:** "Docker — add gh and gitleaks to the PEC worker image (Cursor-Governance)". Pending. Exact approval text the lane named: "APPROVED: add gh+gitleaks to PEC toolchain image". Unblocks the remainder of item 16 (sce brief G9).
- **CTO-PROTO merges:** operator authorizes merge of PR-P #1559 and PR-G #1560 (and PR-X) at the exact audited heads (CG-D47).
- **B3:** the append-only CANONICAL_LAW §6.2 amendment for owner-decision receipts and the operator broadcast (exact text to be produced).
- **D-02 R1/R5:** the content of the scoped-strict class map and its activation. Activation needs the operator's GitHub authorization (CG-D59).
- **D-03:** admit the 4.1.0 successor and provision trust roots (`.github policies/admission-trust.yaml` keys: []). U1 is folded in here.
- **r3.2 reserved set (D12):**
  - final org-policy and global admission;
  - trust roots;
  - material authorization-policy changes;
  - live org control changes;
  - Memory hook activation (hooks stay disabled).
- **Operator option (not requested):** cross-launch persistence of projection verdicts, which would lift the run-scoped reuse directives behind `projection_verdict_reuse.py` (CG-D28).

---

## 9. Next actions (owner, trigger)

| # | Owner | Trigger | Action |
|---|---|---|---|
| 1 | Lane CTO + V0 agent | now | Diagnose `Analyze (central Core)` failure on #1560@101e3fad (rules/95 classify), remediate, merge main if behind, re-audit |
| 2 | Auditor | each PR's CI green | Audit #1559, #1560, #1561, #1562 at their live heads; post `AUDIT PASS|FAIL Quantum-L9/Cursor-Governance#<n>@<sha>`; for ARC-L verify the two census corrections (assessment.yaml `census_errors`) |
| 3 | Lane CTO | AUDIT PASS + CI green at the same head | Send the master `ready-for-merge <pr> <sha>` (CTO-PROTO) or `ready-to-merge` (ARC). CTO-PROTO waits for operator authorization. |
| 4 | A1 agent | build done | Publish PR-X via `PR_REMEDIATE=0 make pr`; Docker excluded; stop on a real conflict with #1503 |
| 5 | Lane CTO | PR-X ready | Raise the B3 CANONICAL_LAW §6.2 amendment text to the master as a CTO-QUESTION (class 3) |
| 6 | Lane CTO | PR-G merged | Launch the D-02 R1–R5 lane (realization only; map content and activation reserved) |
| 7 | Lane CTO ↔ Foundation CTO | reply arrives | Reconcile the 58-entry BIRTH register; record CG-side retirements in the transplant register; escalate only unresolvable disagreements |
| 8 | Master | now | Verify and merge Memory #1554@67e21967 (AUDIT PASS at head, 22 success, clean) |
| 9 | Memory lane | — | Remediate #1552 (bounded teardown) and #1553 (per-task directives); the auditor re-audits |
| 10 | Master | after #1518 lands | Land #1558 bottom-up |
| 11 | Operator | at will | D15 Docker decision |

---

## 10. Roadmap alignment

Sources:
- .github PR #308 roadmap `docs/roadmap/12-05-26/01-activating-the-semantic-foundation.md`;
- `docs/campaigns/01-foundation-compiler-cto-campaign.md`;
- `docs/campaign/12-05-2026/views-and-patterns/01-views-and-patterns-utilization.md`;
- `02-master-cto-execution-contract.md`;
- the operator's launch message (OP 2026-12-05 15:49 EST, §§12–17).

CG lane specs: `../../../scu-2026-12/<X>-spec.md`.

| Roadmap id | Intended (roadmap/operator) | Actual (evidence) | Gap | Next |
|---|---|---|---|---|
| P0 auditor regression reproduction | Replay the auditor admission scenario without avoidable CTO activation failure | G1 #1523 (e94ed397) restored the binding; auditor mode ACTIVE; spec `../lanes/G1-auditor-binding.md` | none on the CG side | — |
| P1–P3 census, computed closure, dedup | Compiler/.github owners | not this lane | — | compiler lane |
| P4 compatible consumer rollout | Consumers detect incompatible successors before activation | Census `../../../scu-2026-12/P4-census.md` (#1525) + P4a `../../../scu-2026-12/P4a-spec.md` (#1527) closed silent acceptance (F1); rollout is gated on compiler P2 | consumer rollout over P2 not done | when P2 lands, implement the census's "Recommended consumer-side change set" |
| P5 CTO effective view + bounded replanning witness | Blocker restricted to its dependency closure; unaffected lanes continue | `../../../scu-2026-12/P5-spec.md`, `P5-witness.md` (#1531; witness: the #1523 FAIL while #1524–#1527 continued) | none | — |
| P6 selective refresh + admission friction | Reuse verified projections across launches; CI-receipt reuse | `../../../scu-2026-12/P6-spec.md` (#1538): evidence-only; within-run reuse already correct | cross-launch reuse and CI-receipt reuse are not done (operator option) | operator decision |
| A0, A3–A5 | Compiler/witness owners (A5 read-only D5) | not this lane | — | — |
| A1 GAR pattern-first | Architecture as a delta over existing patterns; reuse architecture_synthesis outputs | `../../../scu-2026-12/A1-spec.md` (#1524) | Acceptance item "use existing patterns in a real GAR architecture decision": UNKNOWN whether exercised on a real decision | find a real GAR decision witness |
| A2 applicability/composition | Hard constraints first; SV only among feasible | `../../../scu-2026-12/A2-spec.md` (#1530) | none recorded | — |
| V0 SV reach | Verify the SV/signal bindings reach Planner, GAR, CTO | `../../../scu-2026-12/V0-spec.md` (#1526); CTO/GAR gaps went to V1 | — | — |
| V1 four boundaries | Planner, GAR, master-CTO, reporting-CTO only; never per-task | V1a/V1b/V1cd specs (#1532, #1537, #1534) | "Use qualitative SV to improve a real discretionary decision": UNKNOWN whether witnessed | — |
| V2–V5 receipts → outcome; compounding | One attributable outcome; compounding unresolved unless evidenced | `../../../scu-2026-12/V2-utilization-outcome.md` (#1535): 7 AUDIT FAILs over 5 PRs caught real defects; compounding **UNRESOLVED** | V3 (forward/backward trace) and V5 (compounding) not established | evidence-gated |
| Acceptance: "Demonstrate reduced admission or coordination effort" | — | CTO-PROTO item 18 (decide downstream) and the liveness items target coordination effort | not yet measured | after PR-P merges |
| Execution contract: "make the campaign its own first consumer" | — | P5 witness used this campaign's own blocker; T1 tooling was used live (CG-D31a) | — | — |
| CG-ARC-01 (operator OP 2026-12-06 14:00 EST "Regarding ADR's"; pack `../../../scu-2026-12/CG-ARC-01/`) | Consolidate CG into the operating plane; ≤2 successor ADRs | G0 census delivered; independent assessment done (`G0/assessment.yaml`); wave 1 #1561/#1562 open; D-02 lane planned | G1–G6 gates not passed; transplants not started | separate CG-ARC-01 brief |

---

## 11. How to resume (successor CTO runbook)

1. **Re-verify state first. Assume it moved.**
   - `gh api --method GET repos/Quantum-L9/Cursor-Governance/commits/main` (was 59302a88).
   - Open PR heads for #1559–#1562, #1558, #1518 and #1552–#1554.
   - Check runs at each head.
   - The `AUDIT PASS` comment at each head, via `gh api --method GET repos/Quantum-L9/Cursor-Governance/issues/<n>/comments`.
   - Use REST only; GraphQL may 403 on this surface.
2. **Register.** `python3 ops/autonomy/session_role.py register-cto --reports-to <master session>`, then `/lcto` on.
   - If you are taking over this lane CTO's pool, the outgoing CTO (or the master) must send `CTO TRANSFER <you>` to each pool session.
   - Re-register claims with `cto_claims.py adopt` (T1 path, #1536) under the campaign id. Use `release --superseded-by` for any record you replace.
   - Record stale-claim takeovers on registry issue #1198.
3. **Message the active sessions by id:**
   - A1 agent session_01FYrDGX2b4dpWxkMQmMHptH (PR-X);
   - V0 agent session_01FYrDGVg7jYBGUbk7iCTA2t (PR-G);
   - P4-census agent session_01FYrDGZEYU1LJggCvcdpfSJ (PR-P);
   - ARC-G session_01FYrDGWa4P9u3cgvWLG7huM (#1561);
   - ARC-L session_01FYrDGXrwfkLZGE7PbdaKWi (#1562);
   - auditor session_01FYrDGZkHcvjgANpYL5TGsc.

   Re-ASSIGN with the brief inline. To relaunch a lost agent, use `ops/autonomy/cto_mode.py launch-spec` with `Brief-Kind: builder`, or `Brief-Kind: auditor` for the auditor, and paste the lane spec.
4. **Decisions.**
   - Record each ruling with `ops/autonomy/cto_campaign.py decide` (ids `CG-Dnn`; retract with a tombstone, never reuse).
   - Run `cto_campaign.py tick` every check-in to list stalled children, unanswered CTO-QUESTIONs, and `audit_comment_at_head` per PR.
5. **Cadence.** Check in every 7 minutes (campaign.json `cadence_min: 7`). After a usage-limit reset, wake every child whose state is FAILED or whose last event is older than two cadences.
6. **Audit and merge bar.**
   - Merge only when CI is green and `AUDIT PASS Quantum-L9/Cursor-Governance#<n>@<sha>` (`ops/autonomy/audit_verdict.py` format) sits at the same head.
   - A head that moved needs a fresh or carried verdict (pure merge of main only).
   - If the host refuses the auditor's push, use the patch-in-comment transport (CG-D13).
   - Report `ready-to-merge <pr> <sha>` to the master. The master merges with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo Quantum-L9/Cursor-Governance --pr <n> --head-sha <sha> --run`.
   - The CTO-PROTO PRs additionally need operator authorization.
7. **Publish.** Make a scoped commit, then `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr` as a separate call. Write `.l9/pr/pr-intent.json` first. Never use a raw push or `gh pr create`.
8. **Watch.** `subscribe_pr_activity` on #1559, #1560, #1561, #1562 and PR-X once it opens.
9. **Report** to the master and operator only in the MERGED / MERGE QUEUE / BLOCKERS shape, in EST. Escalate only under the item-18 three-condition test, stating the class, coordinates, recommendation, counterexample and the work that continues.

---

## 12. Operator intent (verbatim extracts)

- 2026-12-05 15:49 EST: "Make L9 increasingly capable of selecting, composing, communicating and utilizing already-established architectural meaning, while directing discretionary effort toward the greatest evidenced organizational return."
- 2026-12-05 15:49 EST: "The campaign must produce actual consumer witnesses, not only canonical declarations, generated artifacts or producer-side test results."
- 2026-12-05 15:52 EST: "All work in Quantum-L9/.github must be done by a session I start".
- 2026-12-06 12:26 EST: "Requiring evidence of realized architecture before permitting its realization creates a factory that refuses to manufacture anything new. Conversely, treating declared architecture as proof that it has been realized creates false confidence."
- 2026-12-06 14:00 EST: "Cursor-Governance needs an architectural consolidation, not another layer of governance."
- 2026-12-06 16:56 EST: "i want the 3rd brief added to endSession but so that only cto's emit the CTO Brief … i want the time ONLY reported in EST … less questions from you - hence why the campaign demands removing ambiguity before starting it".
- 2026-12-06 17:13 EST: "i only launch agents that need access to Quantum-L9/.github don't ask me to launch any others that's your job".
- 2026-12-06 17:18 EST: "the CTO must resolve the most it can without the Master CTO … no new protocol no new framework no new subystem - extend CTO Protocol limit new files use what exists".
- 2026-12-06 17:19 EST: "IF nothing needs me then don't bother upating me … i need blockers, recommendations and more autonomy".
- 2026-12-06 17:29 EST: "L9-ORG-007 is critical … Do not create an invalid exemption … The October 20 kill switch was a response to a defective, excessively restrictive realization of merge authorization. It was not a decision to abandon human authority."
- 2026-12-06 17:29 EST: "All automatic Memory hooks remain disabled."
- 2026-12-06 17:33 EST: "Quantum-L9/Cursor-Governance must become the operating plane and Quantum-L9/.github is to become the governance repo".
- 2026-12-06 17:39 EST: "An organization-specific policy can be owned by the Foundation without becoming a universal L9 semantic primitive."
- 2026-12-06 17:51 EST: "the briefs you publish must be able to stand as independed campaign handdoffs".

---

## 13. Glossary

- **scu-2026-12 / scu-2026-12-governance:** the parent campaign, and this lane's (now closed) sub-campaign record.
- **P / A / V:** the roadmap workstreams: projection resilience, architecture pattern activation, Strategic Value utilization.
- **G1:** the auditor-execution binding restoration lane (not CG-ARC-01 gate G1).
- **P4-census / P4a:** the consumer hard-coding census, and its binding pass-through fix.
- **HT1, T1, UVS-1, PEC-5/7/8, CWD-1:** one-off defect and tooling lanes (hook flake, claims tooling, uv state dir, read-only governance isolation, worker exec env, batch reconciler (cancelled), cwd off-by-one).
- **CTO-PROTO:** the operator-directed CTO protocol enrichment.
  - CP-1: automatic CTO brief.
  - CP-2: EST times.
  - CP-3: reporting contract.
  - Items 1–18 are the ranked changes; item 18 is "decide downstream".
- **PR-P / PR-G / PR-X:** the CTO-PROTO protocol/tooling PR, the gates/merge PR, and the PEC executor PR.
- **CG-ARC-01:** the Cursor-Governance architectural consolidation campaign. G0 is the read-only census gate; G1–G6 are later gates.
- **MD-01..09:** census minimum deltas.
  - MD-01..03: grammar identity.
  - MD-04: ORG_INVARIANTS as a generated mirror.
  - MD-05: transplant 15 files.
  - MD-06: 653 retire candidates.
  - MD-07: rules migration.
  - MD-08: law/AGENTS structural defects.
  - MD-09: validate-org-policy as a required check.
- **D-01..D-09:** census decisions. D-02 is merge-authority vs L9-ORG-007; D-03 is 4.1.0 admission.
- **D-02 R1–R5:** the realization repair (class map, GitHub record, routine bar, Cursor parity, governed activation).
- **U1/U2, U-01..U-08:** D-02 unknowns; census unknowns.
- **ARC-G / ARC-L:** CG-ARC-01 wave-1 lanes (grammar identity; law structural corrections).
- **BIRTH:** CG-ARC-01-BIRTH, normalizing repository birth/distribution into one .github policy. Its register classes are GOVERNANCE-MEANING (GM), OPERATING-REALIZATION (O-R) and DUPLICATE (DUP).
- **ESB:** end-session briefs (01 repository handoff, 02 governance friction, 03 CTO protocol brief).
- **S4:** the assessor-independence safeguard.
- **R07:** the G0 independent assessment criteria.
- **C6:** the PEC invariant that the governance clone is mounted read-only.
- **"D8/D9" in P6:** the run-scoped reuse directives in `projection_verdict_reuse.py`. They are not operator decisions D8/D9.
- **D1–D15:** operator decisions in decisions.json.
