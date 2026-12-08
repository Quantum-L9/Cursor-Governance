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
