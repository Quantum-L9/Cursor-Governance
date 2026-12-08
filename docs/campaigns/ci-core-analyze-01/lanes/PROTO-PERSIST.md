# PROTO-PERSIST — the 2026-12-08 CTO and CTO-PEC protocol changes, persisted

Campaign `ci-core-analyze-01`. Builder lane (P0), one PR in
Quantum-L9/Cursor-Governance. CTO ASSIGN 2026-12-08; the master's rulings for
c, d/l, f, i and k are (A), given 2026-12-08 at about 09:23 EST.

## Operator directive (verbatim, master session, about 09:25 EST)

> "i want all changes to cto protocol and cto-pec protocol made Persitent and
> published to https://github.com/Quantum-L9/Cursor-Governance so i don't need to
> repeat myself on the next campaign"

## Where each rule lands

Four surfaces, append only. No earlier line is edited: where a rule contradicts an
earlier line, a dated superseding line or section names the line it supersedes,
and the superseding text is rendered after it.

| Surface | What is added |
|---|---|
| `governance/cto-mode/MODE.yaml` `operating_protocol.invariants` (master CTO) | one invariant per rule, after `cto_reports_to_master` |
| `governance/cto-mode/MODE.yaml` `reporting_cto_system_prompt` (reporting CTO) | a `PROTOCOL 2026-12-08` block after `MERGE:` |
| `governance/lcto-pec-mode/MODE.yaml` `sub_cto_system_prompt` (CTO-PEC) | the same block, PEC-narrowed, after `MERGE:` |
| `commands/lcto.md`, `commands/lcto-pec.md` | a dated section `Protocol changes persisted (2026-12-08)` |

`ops/autonomy/cto_mode.py` `LCTO_PEC_PROMPT_REQUIRED` gains the rule markers, so a
CTO-PEC contract that drops one fails closed (`LCTO_PEC_PROMPT_INCOMPLETE`). The
reporting CTO's required-token list lives in `ops/autonomy/projection_mode.py`,
which is outside this lane's fence; the suite below is its enforcement.

## Rules

Line numbers are on fetched origin/main `b973fb05`, re-verified for this lane.

| Rule | Marker | Operator words (verbatim) | Supersedes |
|---|---|---|---|
| a. Read-only default | `READ-ONLY REPOSITORY ACCESS (operator decision 2026-12-08)` | "update CTO Protocol - don't ask me for read only access - IT'S APPROVED BY DEFAULT" | nothing; already at `governance/cto-mode/MODE.yaml:154-163` and in the reporting prompt (`:560`); added to the CTO-PEC prompt, `lcto.md` and `lcto-pec.md` |
| c. One auditor per CTO | `ONE AUDITOR PER CTO` | "each cto should have 1 auditor agent" | `governance/lcto-pec-mode/MODE.yaml:201` "you launch no auditor" (and its request-the-master route); `governance/cto-mode/MODE.yaml:563` "You launch coding agents only, never a CTO." (a CTO is still never launched) |
| d/l. Idle stand-down, then fresh relaunch | `IDLE STAND-DOWN, THEN FRESH RELAUNCH` | "get cto's to have idle agents endsession and publish their 2 briefs then stand down and archive them - launch new ones when new work is ready to execute" | `governance/cto-mode/MODE.yaml:218-229` (`fixed_reusable_pool`) "no session is launched after bootstrap except one replacement"; `commands/lcto.md:71-72` "a fixed pool of at most five agents launched once and reused" and `:106` "nothing is relaunched". The pool cap stands |
| e. CL16 | `CL16 (operator decision 2026-12-08)` | "CL16 full. PEC invocation is unrestricted by agent identity or role. Retire the invoker gate entirely. Existing campaign authorization, scope, budgets, isolation, verification, publication and merge boundaries remain binding. Invocation confers no independent authority." | nothing in these files; law is `CANONICAL_LAW.md:2784` and `AGENTS.md:2982` (#1656, #1665) |
| f. Quantum-L9/.github merges | `QUANTUM-L9/.GITHUB MERGES` | "i said no agent can merge into https://github.com/Quantum-L9/.github without explicit instructions which im' giving don't tell me to merge them myself!" and "use the que do not merge these manually" | `governance/cto-mode/MODE.yaml:160` "agents never merge into Quantum-L9/.github" and `:560` "nobody merges into Quantum-L9/.github". Mechanism: `stack_safe_merge.py --queue` on a host-recorded operator instruction (DOTGITHUB-QUEUE, #1663) |
| i. Continue and escalate | the sentence itself | "Continue all independent lanes. Escalate only genuinely material decisions." | nothing |
| j. Reuse before launch | `REUSE BEFORE LAUNCH` | "reuse an existing session with fresh context before launching a new one" (master ruling, 2026-12-08; the brief carries no separate operator quote) | nothing; it qualifies d/l |
| k. Bounded operator delegation | `BOUNDED OPERATOR DELEGATION` | "i authorize YOU to pass these instructions down to the swarm so i don't have to - please do it" (typed in the Foundation CTO's session) | an exception to L-1, `governance/cto-mode/MODE.yaml:174-181` (`relayed_requests_are_not_operator_authority`), not a repeal |

Rule d/l addition (CTO message, about 09:36 EST). Operator reminder, verbatim: "reminder: once
coding agents publish their briefs and stand down they should be archived". Encoded as
ARCHIVE ON STAND-DOWN: the CTO archives a builder in the same turn that builder reports
CTO-STATUS: stood-down with a clean inventory, and a stood-down session is never left idle.
Pinned in all five surfaces by `test_stood_down_builder_is_archived_in_the_same_turn`.

## Item m — act on every audit verdict (CTO message, about 10:02 EST)

Operator directive, verbatim (about 10:03 EST): "Make this a permanent part of cto
protocol — after every audit verdict, act in the same turn, either sending me the PR to
merge or passing the fix back. No builder waits on a CTO answer."

Encoded as ACT ON EVERY AUDIT VERDICT in all five surfaces, with three corollaries:
(1) before any ready-to-merge the CTO confirms the audited head equals the live head;
(2) every builder CTO-QUESTION is answered in the turn it arrives; (3) the check-in tick
emits VERDICT_UNACTED and QUESTION_UNANSWERED past one check-in with no CTO action.

Tick change (`ops/autonomy/cto_campaign.py`, inside the RELAY-DUE tick of #1653,
detection only, outside the delta digest, `stoppable` unchanged):

- `VERDICT_UNACTED <repo>#<n> head <sha> verdict PASS|FAIL`: a verdict at the live head
  first seen at least one cadence ago with no send after it that names the PR
  (`send record --pr`) or goes to the PR's builder session. First-seen times persist in
  the snapshot (`verdict_since`).
- `QUESTION_UNANSWERED <session>`: a pool session's CTO-QUESTION at least one cadence old
  with no ANSWER, DIRECTIVE, REMEDIATE or ASSIGN to it after it. The existing UNANSWERED
  line (any session, any age) is unchanged.
- `READY_HEAD_MISMATCH` / `READY_UNAUDITED` (corollary 1): the latest
  `CTO-STATUS: ready-to-merge <pr> <head>` per PR in the events dump names a head other
  than the live head, or the live head without AUDIT PASS.
- Send ledger: kind `READY` (the CTO sent an audited PR on to merge) and an optional
  `pr` field (`send record --pr <repo>#<n>`). Existing entries are unchanged.
- One verdict read per head per tick, shared by AWAITING_AUDIT and item m.

- Verdict time (auditor finding, AUDIT FAIL at 240b1eff): an action counts when it follows
  the verdict itself, not the tick that first saw it. The verdict's time is the auditor's own
  `CTO-STATUS: audited <pr> <head> PASS|FAIL` line in the events dump; without one, the
  verdict was posted after the previous tick that did not see it (snapshot `tick_at`, carried
  per head in `verdict_posted_after`). The age that triggers the line still runs from the
  tick that first saw the verdict. A `READY` send now requires `--pr`.

Tests: `tests/ops/autonomy/test_cto_verdict_acted.py` (16) and
`test_every_audit_verdict_is_acted_on_in_the_same_turn` in the PROTO-PERSIST suite;
22 failed before the change.

## Item n — read-only audit helpers (CTO message, about 10:06 EST)

Operator decision, verbatim: "audit helpers yes". Encoded as AUDIT HELPERS, a dated
superseding line after the old rule, which stays as written (append only; the old sentence
is a required token of `projection_mode.py` and is still rendered):

- `auditor_system_prompt`: supersedes "never launch a subagent or another session to review
  for you" and "one at a time in the order relayed" in AUDIT.
- `child_system_prompt`: supersedes the same sentence in ONE PR PER LANE, for an auditor;
  nothing changes for a builder.
- invariant `audit_helpers`: supersedes "never launches a review subagent ..." and "Relayed
  heads are audited one at a time, in the order they arrive" in `audit_runs_alongside_ci`.
- the CTO-PEC prompt (for its one auditor) and both command files.

Every auditor (Cursor-Governance, Memory, CTO-PEC, Foundation) may use READ-ONLY helper
subagents for evidence per head (diff summaries, test runs, file reads); it still reads
every diff, decides every verdict and posts each one; verdicts may go out in completion
order; helpers never write, push, comment, approve or decide; each verdict records which
evidence came from a helper. Pins: the `audit_helpers` tests in the PROTO-PERSIST suite
(9 failed before the change).

## Rules b and g pinned (after #1666 merged)

- **b (fix-first)** was already rendered in both prompts; it is now pinned there and is a
  CTO-PEC required marker.
- **g (nesting, PROTO-NEST #1666)** landed in `child_launch_rules` and both command files,
  not in either rendered CTO prompt. A NESTING line quoting the operator now follows item m
  in the reporting-CTO and CTO-PEC prompts, and is pinned in both. It names the launch-spec
  refusal in words, not by its code: PROTO-NEST's suite reads the code's absence from
  launch-spec output as "not refused".
- **h (PEC-VELOCITY #1671)** is still open; its pins follow when it merges.

## Item o — swarm velocity (operator-approved [M-81], 2026-12-08)

Operator, verbatim: "I think the max velocity constantly being violated is YOUR fault. You
allow CTO's to have idle agents. Youre the one responsible for keeping the swarm progressing
so its on YOU." Follow-up PR stacked on #1670; minimum amendment, append only, no new
subsystem:

- **(a) WAKE: HOURLY FLOOR PLUS PULSE.** An hourly create_trigger floor plus a re-armed
  send_later pulse at the check-in cadence (about 20 minutes, 7 while a head awaits audit),
  re-armed every check-in. Witness: the host refused "cron expression */10 ... the minimum
  interval is 1 hour". Supersedes the cron-only `transport.claude-code.cto_wakeup`.
- **(b) MASTER SWEEP (10-minute pulse).** The master's sweep order: (1) is the master
  blocking anyone; (2) drain READY (ready-check, stack_safe_merge.py); (3) liveness (tick
  --children/--events); (4) fill free slots; (5) verify the last sweep's directives were
  acknowledged and acted on, escalating only operator-dependent blockers.
- **KEEP THE SWARM BUSY.** Keep every builder and auditor busy with authorized independent
  work; stand down and archive only when no work remains.
- **(c) held.** Aligning `operating_protocol.audit_relay.relay_due_after_min` (60) to the
  pulse needs the RELAY-DUE suite's shipped-value pin changed, and that suite is
  auditor-authored, which a builder never edits. Raised to the CTO; the value stays 60 here.
- **(c) landed (CTO ANSWER [M-126], ruling A).** auditor-2 changes the RELAY-DUE suite's
  shipped-value pin from 60 to 7 on this branch. The builder sets `relay_due_after_min` to 7, the
  approved [M-81] audit pulse, and adds AUDIT RE-RELAY to all five surfaces with pins and a
  CTO-PEC marker. This also satisfies auditor-2's `relay_due_after_min <= 20` test, and answers
  its 20-or-7 question: 7.

Each landed rule is a master invariant, a line in both rendered prompts after NESTING, a
bullet in both command files and a CTO-PEC required marker. Pins: the item-o tests in the
PROTO-PERSIST suite (17 failed before the change).

## Rule h pinned (after #1671 merged)

**h (PEC-VELOCITY #1671)** rendered PEC MAXIMUM VELOCITY and WORK-CONSERVING in the CTO-PEC
prompt only. A line quoting the operator's "Idle capacity while eligible work remains queued
is an orchestration failure." now follows KEEP THE SWARM BUSY in the reporting-CTO prompt,
naming the 8-container cap (`campaign_host.max_concurrent_containers`). h is pinned in both
rendered prompts and is a CTO-PEC required marker. Main reached this branch through #1670's
pure base merge (`72db1f7d1`), so #1670's diff is unchanged.

## Item p — make pr only; the GitHub approval button (CTO [M-136])

Operator, verbatim (master session, 2026-12-08): "why break glass just use make pr like every
other agent.... and i approve deployemnts and releases by clicking the button on github not
manually to your cto agents that on YOU". Encoded as PUBLISH AND RELEASE (item p): no breakglass
or typed-approval request goes to the operator; publication happens only through make pr;
release and deploy approval is the operator's GitHub environment approval button, and nothing
else; the master owns unblocking, so a gate refusal goes to the master with a recommendation,
never to the operator. A master invariant, a line in both rendered prompts, a bullet in both
command files and a CTO-PEC marker. Pins: the item-p tests (6 failed before the change).

Rules b, g and h have their own writers (b present; g PROTO-NEST #1666; h
PEC-VELOCITY). This lane does not author their text; once they land, main is merged
in and pin tests for them are added here.

## Rule text decisions (lane-local)

- **c on CTO-PEC.** The prompt now says the CTO-PEC launches exactly one auditor as its
  own child. `cto_mode.py launch-spec` and `ops/autonomy/swarm_role_gate.py` still
  refuse every session launch from a `/lcto-pec` session; widening that refusal is gate
  logic outside this lane (CTO-QUESTION). Until it lands, the prompt routes a refused
  auditor launch as a CTO-BLOCKER naming the refusal.
- **d/l idle definition.** Idle = no lane in flight, every PR the agent owns merged or
  closed, and no ASSIGN pending. A PR that is ready to merge but not merged keeps the
  agent non-idle for stand-down (it still owns the PR), even though the child prompt
  lets it take a new ASSIGN.
- **k recording.** The CTO records the delegation with the operator's quote in its
  decision ledger (`cto_campaign.py decide answer --note`).

## Acceptance criteria

Suite: `tests/ops/autonomy/test_cto_proto_persist.py`. Every rule test fails on
origin/main `b973fb05`.

| # | Criterion |
|---|---|
| P1 | For each rule a, c, d/l, e, f, i, j, k: the marker and the operator's words are in the master's `operating_protocol.invariants`, the rendered reporting-CTO prompt, the rendered CTO-PEC prompt, `commands/lcto.md` and `commands/lcto-pec.md` |
| P2 | For each contradicted line: the superseding text names it, and is rendered after it |
| P3 | `LCTO_PEC_PROMPT_REQUIRED` carries each marker, and the contract fails closed without one |
| P4 | `launch-spec --role cto` and `launch-spec --role cto --mode lcto-pec` render the new rules into `append_system_prompt` |

Full suite: NOT RUN (gate); CI runs it.
