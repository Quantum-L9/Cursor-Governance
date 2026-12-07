# End-session brief 3 of 3 — the CTO protocol, seen from the EIE campaign

Session `session_01FYrDGXxmuAZbwsn2XV6M1m` · role: `/lcto` CTO, campaign `eie-capability-realization` · master CTO `session_01FYrDGY19Xaq4HRy7MFRg3g` · written 2026-12-06 (EST).

**Scope and evidence.** This brief covers only what this session ran: `/lcto` (`commands/lcto.md`, `governance/cto-mode/MODE.yaml`, `ops/autonomy/cto_mode.py`, `cto_campaign.py`, `stack_safe_merge.py`) across a pool of five builders, two independent auditors and one peer CTO (CEG, `session_01FYrDGZ1WdUuF6P9Arng2BZ`). This session never ran `/lcto-pec`. Every statement about it below is marked **UNKNOWN**.

## 1. What the run did

| Measure | Value |
|---|---|
| Wall time | 2026-12-02 22:45 EST to 2026-12-04 00:58 EST active; dormant until 2026-12-06 16:50 EST (section 2.1) |
| PRs merged by this CTO | EIE #521–#534, #536–#542, #544–#547, plus Gate #117. EIE #548 was merged later by the operator, on this CTO's audit request. |
| Pool | agent-1..5 (`eie-S10`, `eie-phase0`, `eie-R2-ad`, `eie-R2-bc`, `eie-audit`), plus a cross-repo auditor `eie-audit-x` launched 2026-12-03 22:53 EST |
| Operator decisions | D10–D19 in the EIE ledger (`.l9/cto-mode/decisions.json`, schema `l9.cto-decisions/v1`) |
| Cross-CTO contracts | Three, negotiated with CEG and admitted by both operators: retraction v1 (D15), conflict carrier v1 (D16), relationship withdrawal v1 (D19) |
| Real defects caught before production | 7 (section 3) |

## 2. Where coordination stalled

### 2.1 The wakeup is not durable (highest cost)
- **What happened.** `MODE.yaml:370` makes `cto_wakeup` a `send_later` into the CTO session. Check-in 43 (`trig_01RheW85b8AVnVpH2ML1t2VS`) was queued for 2026-12-04 00:58 EST and delivered 2026-12-06 16:50 EST, about 2 days 16 hours late.
- **The cost.** No session noticed the gap. The pool sat with open work:
  - #543 had a re-audit requested and never answered;
  - #549 was unaudited;
  - N19 was unpublished.

  Meanwhile a different campaign (EIE-DN, #550–#564) ran in the same repository and closed itself with #564. The protocol has no liveness signal from a CTO to its master, so a dead CTO looks identical to a quiet one.
- **The same failure on a smaller scale.** The 19:55 EST check-in on 2026-12-03 fired 69 minutes late, when the 5-hour usage limit hit every child together.

### 2.2 Child questions get lost in transcripts
- **What happened.** agent-2's N16 CTO-QUESTION, posted 2026-12-03 16:31 EST, sat unanswered for about 2 hours. The check-in read some children's `result` events but not all of them.
- **What works.** `get_session` `post_turn_summary.needs_action` reported every child's pending question in one call, but `cto_campaign.py tick` does not use it.
- **What it costs to read a verdict.** `list_events` with `kinds=[result]` often returns an empty page with `has_more=true`, and each result carries about 10 KB of usage metadata. Reading one auditor verdict cost 60 KB or more of CTO context.

### 2.3 Operator messages have no addressee
- **What happened.** An operator directive meant for the EIE Planner (`session_01FYrDGXC4pZSp5Gtk5BuULu`) arrived in this session. Its terms were plausible here too (G0, G2, merge rules), so this CTO recorded it as D18–D27 and mirrored it to the registry.
- **The correction.** The operator corrected it within minutes. `cto_campaign.py decide` has no retract verb, so the entries were removed by hand-editing `decisions.json` and re-pushing.

### 2.4 Ledger ids collide across sessions
- **What happened.** Pack #535 told its G0 to start at D15, while this CTO's ledger already used D15–D17.
- **Why.** Two sessions allocate ids in one repository namespace, with no reservation and no collision check.

### 2.5 Approvals do not reach children
- **What happened.** Twice, the auto-mode classifier denied the egress relay and the live-smoke harness inside child `eie-S10`: once for S10 and once for the P1/D14 smoke.
- **The cost.** An operator approval in the CTO session does not carry to the child, so the D14 live smoke never ran. Separately, a child setting `L9_TASK_BASE_AUTHORIZED` with the CTO's written ruling was classified as "Undermining Oversight".
- **The consequence.** A CTO ruling has no machine weight in a child, even where the gate names an env breakglass.

### 2.6 Merge mechanics on stacks
- **What happened.** `stack_safe_merge.py` forces a merge commit when the PR head is another open PR's base. EIE disallows merge commits, so the merges of #531 (base of #534) and #542 (base of #543) returned HTTP 405 until the child was retargeted by hand.
- **Publishing a stack.** `PR_STACK=auto` refused to stack the retirement PR because sibling chains (#488, #500, #502, #535) made the tip ambiguous, and an explicit `PR_BASE` hit E4. The work waited for its parent's merge, which is the wait the doctrine forbids.

### 2.7 PR ownership after a session halts
- **What happened.** The Planner session built W2/W3/W5-S/IV PRs (Gate #117, EIE #539/#540/#542/#543) and was then halted by its operator. Nothing in the protocol transfers ownership of a non-pool session's PRs, so this CTO adopted them informally ("CTO NOTICE") and routed #543's repair to agent-1.
- **Merge authority across CTOs was inconsistent:**
  - this CTO merged Gate #117 under EIE D18;
  - the CEG CTO declined to merge CEG #662, a lane PR with an audit PASS, as "the operator's own PR".

## 3. What scaled well

- **Independent auditors who push failing tests onto the builder's PR.**
  - **The defects they caught:**
    - #537 deleted the only guards keeping `simulate` out of the runtime;
    - #541 retained an unknown `op` as an assert;
    - #543 migrated the shared integration database;
    - #546 never asserted that `enrich` writes no graph;
    - #500 left an auditor-owned test thread open;
    - a SonarCloud refactor after a PASS on #544 got a targeted re-audit.
  - **Why it worked.** Byte-identity checks on auditor tests were reliable.
- **Specifying a downstream proof exposes upstream defects.** agent-3 found that merged N17 matched retractions on a key CEG never sends while writing the N19 rail SPEC, after the audit had passed. The fix was #545 (N17b). The audit had checked the CTO-relayed wire text, not CEG's code at the pin (section 4, change 5).
- **CTO-to-CTO negotiation.** Sending v0 with recommended amendments, getting peer acceptance, then putting one operator question gave fast admission: D16 went from proposal to CEG acceptance in about 2 minutes, and D19 in about 1 minute. The operator then answered a single, pre-agreed option.
- **The CTO running the rail itself before merging rail-changing lanes.** For #536 this caught nothing in the PR, but it twice caught the CTO's own harness misuse:
  - case ids were passed in place of scenario names;
  - boot environment variables were missing.

  The `rail.py` interface deserves a `--list-cases`.

## 4. Proposed changes, ranked by leverage

| # | Change | Where | Evidence |
|---|---|---|---|
| 1 | Make CTO liveness observable. A check-in records a timestamp in the campaign registry. The master (or a scheduled sweep) alerts when a CTO with open lanes has no check-in for 2× its cadence. Do not depend on a single `send_later` per cycle. | `governance/cto-mode/MODE.yaml:370` (`cto_wakeup`); `ops/autonomy/cto_campaign.py` (`tick` writes `last_checkin`); master runbook | 2.1 (2 d 16 h) |
| 2 | `tick` harvests every pool child's `post_turn_summary.needs_action` and `status_category`, and lists unanswered CTO-QUESTIONs with their age. | `ops/autonomy/cto_campaign.py` (`tick`) | 2.2 (a 2 h unanswered question; 60 KB per verdict) |
| 3 | Add `decide retract --id --reason`, which keeps a tombstone and re-mirrors. Add per-session id reservation, or a `<campaign>/<n>` id prefix, checked against the mirror before `ask`. | `ops/autonomy/cto_campaign.py`; `l9.cto-decisions/v1` schema | 2.3, 2.4 |
| 4 | `stack_safe_merge.py --run` retargets dependent open PRs to the base before merging a stack parent, or chooses squash when the repository forbids merge commits, and reports it. | `ops/autonomy/stack_safe_merge.py` | 2.6 (two 405s) |
| 5 | The auditor contract states that cross-engine wire claims are verified against the peer's code at the pinned SHA, not against the CTO's relay. | Auditor role text produced by `ops/autonomy/cto_mode.py child-prompt`; `MODE.yaml` auditor section | 3 (N17 key defect past audit) |
| 6 | Specify CTO-to-CTO protocol in MODE.yaml: verbs (NOTICE, ANSWER, ACK, REQUEST), contract versioning (v0, then v1 after amendments), and who merges a lane PR in a peer repository. Today one CTO merges and the other declines. | `governance/cto-mode/MODE.yaml`; `governance/cto-mode/ownership.yaml` | 2.7 |
| 7 | An operator directive carries an addressee (`TO: <session-id>`). A CTO that receives one addressed elsewhere records nothing and forwards it. | `commands/lcto.md` | 2.3 |
| 8 | Add an ownership-transfer verb for PRs whose session halts or stands down. It is the PR-level equivalent of CTO TRANSFER, recorded in the registry. | `MODE.yaml`; `ops/autonomy/cto_claims.py` | 2.7 |
| 9 | A sanctioned path for a CTO ruling to authorize a named gate breakglass in a child: a signed receipt, not an env variable the classifier reads as evasion. | `ops/scripts/main_bound_check.py` (E4); `ops/scripts/lib/resolve_pr_stack.sh`; classifier policy (owner UNKNOWN) | 2.5, 2.6 |
| 10 | The ADR-0052 file-scope gate allows auditor-authored new test files on a lane PR. | the ADR-0052 gate (file UNKNOWN to this session) | friction `eie-adr0052-scope-refusals` |
| 11 | `coding_agent_binding_gate.py`: make segment splitting quote-aware, never `rglob` outside the workspace, and stop failing closed on a 4 s budget for `git log`. | `ops/autonomy/coding_agent_binding_gate.py` | friction `eie-binding-gate-timeout`, open finding `coding-binding-gate-rglob-root` |
| 12 | A child-approval relay for egress or live-proof steps that need operator consent. If the platform cannot carry approvals, the campaign plan must schedule live proofs in the operator's presence. | platform (UNKNOWN); `MODE.yaml` live-proof guidance | 2.5 |

## 5. `/lcto` versus `/lcto-pec`

- **`/lcto`, as run here.** Children are Claude Code sessions. Reporting is by transcript lines, coordination is by `send_message`, wakeups are `send_later`, and merging goes through `stack_safe_merge.py`.
- **`/lcto-pec`: UNKNOWN.** This session did not run it and read only its command name (`commands/lcto-pec.md`).
- **Recommended convergence**, untested against PEC:
  - one decision ledger with collision-proof ids (change 3);
  - one liveness signal to the master (change 1);
  - one merge tool;
  - one auditor contract (change 5).
- **What may legitimately differ** is the worker transport and its approval model (section 2.5).

## 6. Unresolved findings carried forward

- EIE #543 has a re-audit requested at `8b2815e8` with no verdict. EIE #549 (N22) is unaudited. N19 is unpublished.
- EIE #488 needs a human CodeQL dismissal (D17 = A). The code-scanning API returns 403 to this surface.
- N15b (the plasticos 0.6.4 cartridge publication) needs a named human reviewer.
- The P1 (D14) live smoke never ran. Its relay must be approved inside `eie-S10`.
- CEG #662 is unmerged. EIE CI is pinned to its frozen head `f356d574`, and that pin must be refreshed when #662 merges or changes.
- G3 (UP-9) and Odoo W1 are deferred until CEG M2-L8 (#665) merges with its measured edgeless-facility table. The interim figure from the CEG CTO: 0.5 drops to 0.2 after Louvain, and the singleton flag restores 0.5.
- The open finding `coding-binding-gate-rglob-root` (brief 1).
