# Lane AUTO-CTO — Universal Bounded Autonomy Activation, CTO-protocol surfaces

Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Authority: `docs/campaigns/12-10-26/autonomy/05-pr-scope-universal-bounded-autonomy-activation.md`
and `03-activation-initiative-not-autonomy-development.md` at
`2b7e557b18f729cf93e906a24d08011f56a5ff9e` (operator P0 amendment "UNIVERSAL AUTONOMY
ACTIVATION", 2026-12-10, relayed by the master).

Items handled: **F** (done in this head), **B** (staged, see below), **A** and **C**
(not started: they wait on the admitted `.github` successor coordinates, which are not
anticipated here).

Coding-agent mode: ACTIVE, `l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`,
authority `Quantum-L9/.github@55eb7aadb9b0` (non-shallow, HEAD == origin/main). Sources
read: invariants (L9-AUTH-001/002, L9-MONOTONIC-001), contracts
(`l9.contract/authority-boundary@1`, `l9.contract/monotonic-subordination@1`), authority
model (`agent_must_not_self_expand_authority`).

## Item F — redundant approval friction removed

Each change edits the owning instruction only. Nothing below removes or weakens a merge,
deploy, secrets, Quantum-L9/.github, admission or C1 boundary: every changed line keeps
the authority-reserved question going to the operator, and only stops it from stalling
work that does not depend on it.

| # | File | Before | After | Doc 05 §E pattern |
|---|---|---|---|---|
| F1 | `governance/cto-mode/MODE.yaml` `operating_protocol.pre_launch[1]` | "Put every authority-reserved question to the operator in ONE batched question set before any dispatch." | "Put every authority-reserved question that no recorded operator decision or ledger entry already answers to the operator in ONE batched question set before dispatching any lane that depends on an answer; a lane that depends on none dispatches without waiting (L9-AUTONOMY-002, L9-AUTONOMY-003)." | Stop all work for one blocked dependency → continue unaffected work; Ask again for recorded authorization → reuse |
| F2 | `governance/cto-mode/MODE.yaml` `campaign_tooling.check_in[3]` | "billing, infra, gate_config, stale_baseline and scope_unknown go upstream or to the operator; code goes to the owning lane as CTO REMEDIATE;" | "billing, infra, gate_config and scope_unknown go upstream or to the operator; code and stale_baseline go to the owning lane as CTO REMEDIATE (invariants.fix_first: a red check, even one red at base, is fixed first, never put to the operator);" | Ask before fixing in-scope failures → resolve and verify. Also removes a contradiction with `invariants.fix_first` (a stale baseline entry is an in-repository fix, ci_triage.py:10) |
| F3 | `governance/cto-mode/MODE.yaml` `decisions.settled_downstream` | "… A question that meets none of the three conditions is resolved downstream." | "… is resolved downstream (L9-AUTONOMY-001: investigate and resolve; L9-AUTONOMY-002: escalate only the smallest unresolved material decision)." | Escalation conditions aligned with L9-AUTONOMY-001..002 by reference (no restated semantics) |
| F4 | `governance/cto-mode/MODE.yaml` `child_launch_rules[0]` | "Launch the whole pool in the bootstrap sitting, at most five agents, and none after it except one reported replacement for a dead or wedged pool agent." | "… except one reported replacement for a dead or wedged pool agent, or fresh agents for new ready work under invariants.idle_stand_down_then_fresh_relaunch, within the pool cap and without asking." | Ask before delegating authorized work → delegate within existing limits (the line contradicted the operator's 2026-12-08 stand-down/relaunch rule, which already superseded it; the pool cap is unchanged) |
| F5 | `commands/lcto.md` step 5 Check-in | "(code to the lane owner, everything else upstream or to the operator)" | "(code and `stale_baseline` to the lane owner as fix-first work, everything else upstream or to the operator)" | Same as F2 |
| F6 | `commands/lcto.md` "Decide; do not ask." | "Resolve ambiguity before the campaign starts, in the plan's pre-start decision register (`cto_campaign.py decide ask`, batched with the pre-launch questions)." | adds: "Ask only what no recorded operator decision or ledger entry already answers, and dispatch every lane that depends on no open answer without waiting." | Same as F1 |
| F7 | `ops/autonomy/cto_mode.py` strategic-value reporting boundary | literal `"bounded_replanning (L9-AUTONOMY-002) is unavailable"` | `f"bounded_replanning ({BOUNDED_REPLANNING_INVARIANT}) is unavailable"` | Bounded-replanning reference reads the one constant, so item B changes one place; no behavior change at this head |

Inspected and left unchanged (already aligned or a legitimate boundary):
`minimal_operator_pings`, `operator_approves_merges_only`, `continue_independent_lanes`,
`decisions.escalate_only_when` (contract/gate/scope/protected path, merge/admission,
credentials, production stay escalations), `operator_reporting.escalation`,
`child_system_prompt` DECISIONS, `reporting_cto_system_prompt`, `auditor_system_prompt`.
The protocol `version` stays 8 (pinned by tests; no new key or invariant was added).
`ops/autonomy/cto_campaign.py` is not modified: no defect in it blocks applying the
admitted semantics.

## Item B — staged, not applied at this head

`ops/autonomy/cto_mode.py:978` declares `BOUNDED_REPLANNING_INVARIANT = "L9-AUTONOMY-002"`
and `BOUNDED_REPLANNING_PROJECTION = "l9.projection/technical-coordination@1"`. The governing
invariant is L9-AUTONOMY-003. The bound `technical-coordination@1` composed view carries
only L9-AUTONOMY-001 and -002, so flipping the constant before item A would make
`bounded_replanning()` return absent on main. The correction (constant, projection
coordinate @2, the comments at :974 and :986, and the expectations in
`tests/ops/autonomy/test_cto_mode_bounded_replanning.py` and `test_cto_sv_appraisal.py`)
lands in the same commit as item A. Until then main's lookup is unchanged.

## Items A and C — waiting on admission

Admission status: **not admitted** as far as this lane knows. No successor coordinate,
digest or schema is written here. When the master relays the admitted
`l9.projection/technical-coordination@2`, `l9.compose/technical-coordination@2` and
`l9.projection/cursor-governance-operating-plane@3` coordinates, this PR adds the rebind,
the regenerated bundles (existing compiler) and the trusted replay.

## Acceptance (what this head can and cannot claim)

- Canonical projection coverage: NOT CLAIMED. It is the `.github` successor's, not this PR's.
- Verified consumer binding: NOT CLAIMED until A/C bind the admitted successors and the
  existing verifier reports ADMITTED_AND_CURRENT.
- Actual agent consumption: NOT CLAIMED. Instruction text alone does not prove that an
  agent read or applied the semantics.
- Claimed at this head: the F1–F7 instruction corrections, no boundary text weakened, the
  existing guard tests green, no new module, schema, gate, telemetry or orchestration.

## Overlap

PR #1681 (`agent/claude-code/PROTO-PERSIST-VELOCITY`) edits the same three files. Its hunks
are after `audit_helpers` and after the reporting-CTO NESTING line in MODE.yaml, at
`audit_relay.relay_due_after_min`, after the AUDIT HELPERS block of `commands/lcto.md`, and
the guard tuple near `cto_mode.py:680`. This lane's hunks are disjoint from those; the
`git merge-tree --write-tree` probe against #1681's head is recorded in the PR body.
