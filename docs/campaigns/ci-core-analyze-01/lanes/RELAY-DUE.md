# RELAY-DUE: name the head an idle auditor has not picked up (P2)

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Coordinator: CTO session `session_01X2K62HQm161oxvQHXctmSb`.

## Defect (re-verified on `origin/main` @ `c393268`)

`cto_campaign.py tick` reports every open campaign head with no AUDIT verdict at that head
(`AWAITING_AUDIT`, `pending_audit`, with a first-seen time kept across ticks). Nothing says
when such a head has waited long enough that the CTO should re-send `CTO AUDIT <pr> <head>`
to an idle auditor. A head an idle auditor never picked up therefore waited silently (MODE.yaml
`transport.claude-code.audit_relay` asks for the level-triggered re-relay, but no tool
surfaced it).

## Spec (CTO ASSIGN RELAY-DUE, binding)

On each check-in, for every lane PR head with no AUDIT verdict at that head, emit
`RELAY-DUE <pr> head <sha> auditor <session>` when the head has waited past a threshold and
the auditor is idle. The threshold comes from MODE.yaml and defaults to one check-in
interval. Detection only: the tick sends no cross-session message, because the CTO
relays. Fence: the check-in / ready-check module, its MODE.yaml key, and their tests.

## Lane decisions

- **D1: home.** The check-in path is `ops/autonomy/cto_campaign.py` `tick`, the module LCTO-D9
  (#1644) extended and where `pending_audit` already lives. `cto_mode.py` is not touched.
- **D2: wait.** It is measured from the head's first-seen-awaiting time (`awaiting_since`
  in the tick snapshot). A head that moves starts again. Re-sending does not reset it: the
  tool cannot see a send. The line therefore repeats on every check-in while the head is
  unaudited and the auditor idle, which is the level-triggered re-relay MODE.yaml asks for.
- **D3: threshold.** `operating_protocol.audit_relay.relay_due_after_min` in
  `governance/cto-mode/MODE.yaml` (`relay_due_threshold_min`) when it is a positive
  integer. Otherwise it is the campaign's check-in cadence (`checkin.cadence_min`). A missing
  file, a missing key or an invalid value all mean one cadence. MODE.yaml declares the key
  at 60 (one check-in interval), per the CTO ANSWER of 2026-12-08, in a new
  `operating_protocol.audit_relay` map placed before `check_in`. No other MODE.yaml line
  changes.
- **D4: which session is the auditor.** `tick --auditor <session>` (repeatable), else every
  session tagged `role:auditor` in the `--children` `list_sessions` dump. The tag is the one
  `launch-spec --role auditor` sets. The campaign pool has no role field.
- **D5: when the auditor is idle.** Its row has `status: idle` or bucket
  `completed`/`review_ready`. A failed or disconnected auditor is not idle (`stalled_children`
  already reports it as STALLED). A working or blocked auditor yields nothing.
- **D6: fail visible.** When a head is past the threshold but the auditor's state cannot be
  read (no `--children` dump, or no auditor named or tagged), the tick prints
  `RELAY-DUE-UNKNOWN …` naming why, never silence. Auditor round 1 (at `67bf300`) added a
  further case. An auditor named with `--auditor` but missing from the dump (a mistyped
  id, or a page the listing did not return) has no readable state. When no other auditor is
  idle, the tick prints `RELAY-DUE-UNKNOWN …` naming it. Criterion:
  `test_audit_a_named_auditor_missing_from_the_dump_is_said_not_silenced`.
- **D7: output.** `tick` returns `relay_due` (lines) and `relay_due_entries` (`pr`, `head`,
  `auditor`, `since`, `threshold_min`) outside the delta digest, and the CLI prints the lines
  after `AWAITING_AUDIT`.

## Acceptance tests (`tests/ops/autonomy/test_cto_relay_due.py`)

Every test fails on `main` and passes with this change.

| Criterion | Test |
|---|---|
| unaudited head past the threshold, auditor idle → RELAY-DUE | `test_an_unaudited_head_past_the_threshold_with_an_idle_auditor_is_relay_due` |
| an audited head yields nothing | `test_an_audited_head_is_never_relay_due[PASS,FAIL]` |
| a head under the threshold yields nothing | `test_a_head_under_the_threshold_is_not_relay_due` |
| a busy auditor yields nothing | `test_a_busy_auditor_yields_nothing[*]`, `test_a_failed_auditor_is_not_idle[*]` |
| auditor found by tag; unreadable state said | `test_the_auditor_is_found_by_its_role_tag`, `test_an_unreadable_auditor_state_is_said_not_silenced` |
| threshold from MODE.yaml, default one cadence | `test_the_threshold_comes_from_mode_yaml`, `test_a_missing_or_invalid_threshold_is_one_cadence[*]`, `test_the_shipped_mode_yaml_gives_a_positive_threshold`, `test_mode_yaml_declares_the_relay_due_threshold` |
| CLI `--auditor` | `test_the_cli_takes_auditor_sessions` |
