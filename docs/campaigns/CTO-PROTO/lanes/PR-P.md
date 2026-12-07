# Lane PR-P — CTO protocol and coordinator tooling

Campaign: CTO-PROTO · Repository: Quantum-L9/Cursor-Governance · CTO session
`session_01FYrDGW2Q8cMDHfRpVvLxCH` · Builder session `session_01FYrDGZEYU1LJggCvcdpfSJ`.

Split, as the brief allows, into two PRs stacked by leverage: PR-P1 (#1559: A1-A3,
B1, B2, items 1, 2 and 18) on `origin/main`, and PR-P2 (B4/item 4, B7 coordinator half,
B9, B10/item 16, items 11, 13, 15, 17, C) stacked on it. This one spec covers both.

The brief is reproduced below as the builder received it (2026-12-06, EST), followed by
the CTO's acceptance list (CTO REMEDIATE #1559, 2026-12-06 19:10 EST).

## Brief

CTO ASSIGN UPDATE for lane CTO-PROTO, now PR-P. The operator has directed that the CTO protocol be enriched, so your scope is wider. The work is split into two PRs with disjoint files, both on origin/main and not stacked. You own PR-P: protocol and coordinator tooling. Gate fixes (L-2, coding_agent_binding_gate) move to lane PR-G on V0, so drop them from your PR.

YOUR FILES: governance/cto-mode/MODE.yaml (plus the lcto-pec mode file), commands/lcto.md, commands/lcto-pec.md, skills/l9-end-session/**, ops/autonomy/session_debt.py, ops/autonomy/cto_campaign.py, ops/autonomy/cto_mode.py (launch-spec), ops/autonomy/session_role.py, the owner of merge_precondition, and a regenerate of generated files. Do not touch: coding_agent_binding_gate.py, local_execution_gate.py, pr_overlap_check.py, pr_board.py, stack_safe_merge.py, ci_triage.py, cto_claims.py (PR-G owns them).

EVIDENCE: cite the end-session briefs on #1518 in the PR. Each one is docs/roadmap/end-session-briefs/<id>/03-cto-protocol-brief.md or 02-governance-friction-handoff.md, for these sessions: session_01FYrDGZqNxLcMEnYvoD6VhW (CTO PEC), session_01FYrDGZtEMK2zjLKwa2m6y3 (l9-conformance), session_01FYrDGWToMSJedoXF1PvsGW (CTO mode hook bugs), session_013kCcgKZEFHPYF58bB9JC5X, session_01FYrDGZjJbJujMWivKHEk5R (PEC hardening), and the master run. Read them with `gh api repos/Quantum-L9/Cursor-Governance/contents/<path>?ref=<#1518 head>`. Every change names its witness (session and incident).

SCOPE:
- A1 (replaces CP-1). Every CTO session automatically gets 03-cto-protocol-brief.md at end-session, gated on session_role.py saying the role is CTO; wire it into skills/l9-end-session and session_debt.py handoff. Fixed outline:
  - run outcome and timeline
  - where coordination stalled
  - waste in time, tokens and sessions
  - what scaled
  - gaps in MODE.yaml, commands, hooks and gates
  - changes ranked by leverage, each naming its files
  - /lcto vs /lcto-pec: converge or separate, UNKNOWN for anything not run
  Non-CTO sessions still emit exactly 2 briefs. Tests cover both cases.
- A2 (CP-2). Operator-facing times are EST, or EDT under daylight saving. Machine receipts may keep UTC in a field labelled as UTC.
- A3 (CP-3). Add `operator_reporting` in MODE.yaml and the same contract in both commands. The operator hears only:
  - MERGED
  - MERGE QUEUE, with exact heads
  - BLOCKERS, each with owner, the CTO's authority boundary and a recommendation
  Nothing else: no auditor progress, no relays, no "pushed". Escalation follows ADR-035 and L9-AUTONOMY-001..003: the smallest unresolved decision, with its coordinates, what remains undetermined, a recommendation, consequences with a counterexample, and the work that continues meanwhile.
- B1 (liveness). In MODE.yaml check_in, every tick runs list_sessions children and wakes any child that is failed, or idle with open work. After a usage-limit result, schedule the wake for the reset time plus 2 min. `cto_campaign.py tick` prints stalled children and sends that were never acknowledged. Every ANSWER/DIRECTIVE carries an id that the receiver echoes in its next CTO-* line; anything unacknowledged for more than one cadence is flagged.
- B2 (evidence for the merge bar). The only valid PASS evidence is an audit_verdict.py comment on the PR at the exact head. The auditor prompt and launch-spec emit the comment template. tick prints audit_comment_at_head yes|no for each PR. Add the pure-merge-of-main exemption to merge_precondition, matching the protocol text.
- B3 (doctrine and tooling only).
  - Every report restates each outstanding operator decision until it is answered; never rely on AskUserQuestion alone.
  - Draft the exact append-only text of a CANONICAL_LAW §6.2 amendment for an owner-decision receipt. The host prompt hook writes the receipt, like the §6.2.13 merge instruction. It binds the action and its arguments: a create_session brief digest, a waiver id, or a broadcast directive digest. Recipients verify the receipt instead of asking again. This also covers L-1, the fleet-wide operator broadcast.
  - Do NOT commit the amendment. Send me its text as `LANE PR-P AMENDMENT-TEXT:`; it goes to the master as a CTO-QUESTION.
- B4. Add invariants.cto_reports_to_master: a sub-CTO answers another master only through its coordinator. Pools move only by CTO TRANSFER plus a TRANSFER-PACKET covering:
  - lanes
  - PRs with heads
  - audit state
  - decisions
  - schedule
  - merge bar
  `session_role.py register-cto --reports-to` records the directive digest.
- B7, coordinator half. Child briefs are inline text or a committed path; a container-local path is refused at send. A no-messaging session uses the sanctioned transport: chunked transcript output with a sha256 header per chunk, reassembled through the API by `cto_campaign.py digest`.
- B9.
  - `pool set` accepts a pending-pr lane spec (G27).
  - A parked-on <pr> state counts toward ASSIGN eligibility.
  - Stand-down reconciles the host's unpushed_work with the child's final line.
  - Spec self-check: no acceptance criterion may forbid the change it requires.
- B10, /lcto-pec routing. Large byte-exact or generated outputs go to write-from-git, declared generators (P1-B) or a Claude lane, never to a Write-only PEC worker. Hybrid routing is explicit: PEC takes bounded code lanes; Claude lanes take auditors, gates, byte-exact artefacts and ops/autonomy.
- C. Items 1–6 and 8 converge into one shared MODE.yaml coordinator section. Executor choice, write mediation, worker timeouts and PATCH_LEDGER stay mode-specific.

If this exceeds one reviewable PR, you may split it into two stacked PRs ordered by leverage (A1–A3, B1, B2 first). Tell me if you do.

RULES:
- No test weakening, no new authority, no bypasses, no protected-root rewrites.
- Scoped commits.
- Write pr-intent.json, then run authorize-release and `PR_REMEDIATE=0 make pr` as separate calls.
- No merge.
- Times in EST.
- Report `LANE PR-P: PR #<n> head <sha> CI <state>` or `LANE PR-P BLOCKED: <reason>`.

## Addendum 1 (master, 17:40 EST)

CTO ASSIGN UPDATE for PR-P, addendum 1 from the master (17:40 EST). The new witnesses are the sce, EIE and PEC-hardening CTO briefs in the batched briefs PR stacked on #1518. Where an item already in your list is covered, reinforce it rather than repeating it.

Item 1, liveness (reinforce):
- Replace the chain of one-shot send_later calls with a single recurring create_trigger (cron) bound to the CTO session.
- The MASTER owns liveness. After any rate_limit_info.resetsAt it runs get_session on every sub-CTO and pool agent, and wakes any session that is FAILED or whose last event is older than 2× the cadence.
- tick writes last_checkin to the registry.
- Witness: 4 CTOs reported the same dormancies (~7 h, then ~2.5 days).

Item 2, merge bar (reinforce):
- `CTO-STATUS: ready-to-merge` is refused unless `audit_verdict.py` in check mode finds `AUDIT PASS <repo>#<n>@<head>` and required CI is green at that head.
- Auditor contract: cross-engine wire claims are verified against the peer's code at the pinned SHA, never against the CTO's relay.
- Witness: EIE N17 key defect.

Item 4, reparenting and direct addressing:
- Add `CTO REPARENT <new master>`. It is valid only with an operator-recorded instruction id from the prompt hook (the §6.2.13 mechanism).
- Operator directives carry `TO: <session-id>`. A CTO that receives one addressed elsewhere records nothing and forwards it.
- Add a PR-ownership transfer verb for halted sessions.
- Witness: EIE D18–D27.

New 11, decision ledger:
- `cto_campaign.py decide retract --id --reason` keeps a tombstone.
- Per-campaign id prefixes or reservations, checked against the mirror.
- Witness: the D15 collision between EIE and Pack #535.

New 13:
- A lane that introduces a repo-wide invariant (selection guard, lint rule, pin) declares `introduces_invariant` in commands/lcto.md and campaign.schema.json.
- The CTO then serializes that lane, or pre-applies the invariant to its siblings.
- Witness: sce #81/#83 forced re-push and re-audit on 6 PRs.

New 15:
- `cto_mode.py assign-spec --session --brief` renders the brief inline, the same way launch-spec does.
- tick lists, per pool session, post_turn_summary.needs_action and status_category, plus every unanswered CTO-QUESTION with its age.

New 16, routing rule only:
- commands/lcto-pec.md states it: byte-exact, golden and proof lanes go to Claude; bounded text lanes go to PEC.
- The PEC executor code gaps (P2/P3/P11/P14/P15, toolchain image) are NOT yours. I am routing them separately.

New 17:
- Add governance/authority-bindings/auditor-execution.yaml (GV2-01) so that audits run in auditor mode.
- Bind it through the existing binding schema. Grant no new authority.

C, the split between /lcto and /lcto-pec:
- Converge: liveness, merge bar, audit, publication and brief delivery.
- Keep separate: worker trust, write mediation and container lifecycle.

Two items in this addendum belong to PR-G (V0): New 12 (stack_safe_merge) and New 14 (generated manifests).

If the scope outgrows one reviewable PR, split it into at most two PRs stacked by leverage: A1–A3 and items 1, 2 first; then the rest. Tell me if you split. All other rules are unchanged.

## Addendum 2 (item 18, decide downstream)

CTO ASSIGN UPDATE for PR-P, addendum 2, item 18 "decide downstream". This is an operator requirement passed through the master at 17:18 EST.

Hard constraints: no new protocol, framework, subsystem or message type. Edit ONLY existing files:
- governance/cto-mode/MODE.yaml
- commands/lcto.md
- governance/lcto-pec-mode/MODE.yaml
- commands/lcto-pec.md
- the child-prompt text in ops/autonomy/cto_mode.py
You may add a check to cto_campaign.py tick only if it stays small. Add no new files except tests where unavoidable; extending the existing tests is preferred.

a. Escalation test, in MODE.yaml operating_protocol/decisions. A CTO-QUESTION goes upward only when one of these holds:
   (1) the decision exceeds the CTO's recorded authority: it crosses campaigns or repos the CTO doesn't own, or touches a contract or interface freeze, a gate, scope widening, or a protected path;
   (2) the CTO lacks context that only the master holds;
   (3) it needs an operator decision: merge or admission authority, a Docker or protected file, credentials, a dismissed security alert, or a production action.
   If the architecture, an operator directive, a prior master ANSWER or the decision ledger already settles it, the CTO resolves it, records it, and never escalates it for confirmation.
b. Every upward CTO-QUESTION names which of (1), (2) or (3) applies and why the CTO cannot close it. It also carries the existing fields: coordinates, recommendation, counterexample, and what continues meanwhile. A question that meets none of the three is resolved downstream.
c. Precedent. Write each master ANSWER as a reusable rule, record it in the existing decision ledger (item 11/15), and apply it to later questions of the same class without asking again.
d. Downstream first. The CTO answers a coding agent's or auditor's CTO-QUESTION in the same check-in. Agents keep working every lane that does not depend on it. Restate this rule in the child prompt in cto_mode.py.
e. Two-way liveness (extends item 1). An upward question gets an answer or a recorded hold within one master check-in. Otherwise, after 2 check-ins, the CTO re-sends it flagged OPERATOR-ESCALATION and the master relays it to the operator. The pool is never left idle.
f. Tests:
   - extend the existing MODE.yaml schema and contract tests;
   - assert the child prompt carries the downstream-first rule;
   - assert MODE.yaml carries the three-condition escalation test.

Cite the incident: the #1518 and #1558 briefs, plus today's case where the compiler CTO's pool sat idle from 14:27 to 17:13 EST waiting on the master. Everything else is unchanged.

## Acceptance

- A CTO session's end-session emits 03-cto-protocol-brief.md, gated on session_role, with
  the fixed outline. A non-CTO session emits exactly 2 briefs. Tests cover both cases.
- Operator-facing times are EST or EDT only. UTC appears only in labelled machine fields.
- MODE.yaml operator_reporting and both commands carry the MERGED / MERGE QUEUE /
  BLOCKERS contract and the ADR-035 escalation fields.
- Liveness: a recurring check-in with a stalled-child wake; a usage-limit wake at reset +
  2 min; `cto_campaign.py tick` reports stalled children, unacked sends, last_checkin,
  audit_comment_at_head, needs_action and question age. Tests cover these.
- ready-to-merge is refused without an audit_verdict.py PASS at the head plus required CI
  green. The pure-merge-of-main exemption is in merge_precondition.
- Reparenting: CTO REPARENT, TRANSFER-PACKET, `TO:` addressing, a PR-ownership transfer
  verb, and `register-cto --reports-to` recording the directive digest.
- Decision ledger: `decide retract` with a tombstone and per-campaign id prefixes.
  `introduces_invariant` is in lcto.md and campaign.schema.json. assign-spec renders the
  brief inline. auditor-execution binding (GV2-01). lcto-pec routing text.
- Item 18: MODE.yaml carries the three-condition escalation test, and the child prompt
  carries downstream-first. Tests assert both. No new files except tests and this spec.
- The CANONICAL_LAW §6.2 amendment is NOT committed; its text goes to the CTO.
- No test is skipped, weakened or deleted, and generated rules are regenerated.
