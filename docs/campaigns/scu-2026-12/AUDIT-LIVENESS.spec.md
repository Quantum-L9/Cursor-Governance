# AUDIT-LIVENESS — an auditor is never idle while a campaign head lacks a verdict

Campaign `scu-2026-12-governance` (parent `scu-2026-12`). Lane AUDIT-LIVENESS, builder spec,
operator priority. Stacked on #1568 (PR-P2, base head `aff1f61b`).

## Incident

On 2026-12-06 the auditor sat idle from 18:50 to 20:58 EST while campaign heads that could have
been relayed had no verdict. Four gaps lined up:

- `cto_wakeup` stopped after three check-ins with no activity, even with audit work pending.
- `audit_relay` was pull-only, run from the check-in, with no rule for re-relaying.
- `tick` reports changes only, so an unchanged head waiting for audit printed nothing.
- The `check_in` list had no step that checked the auditor's liveness.

## Invariant

An auditor is never idle while a campaign head that was relayed, or could be relayed, lacks a
verdict at its live head.

## Changes

| Surface | Change |
|---|---|
| [`ops/autonomy/cto_campaign.py`](../../../ops/autonomy/cto_campaign.py) | `audit_state(repo, pr, head)` reads `audit_verdict.verify(require_pass=False)` and returns PASS, FAIL, PRESENT, MISSING or UNREADABLE. A verdict for an older head never counts. `pending_audit()` and `tick(audit_reader=…)` re-read every open head on every tick, outside the delta digest. For each head with no verdict, they emit `AWAITING_AUDIT <repo>#<pr> head <sha7> since <age>`, with the first-seen time kept in the snapshot's `awaiting_since`. The result carries `awaiting_audit`, `pending_audit`, `audit_liveness` and `stoppable` (`pending_audit == []`). The CLI `tick` always evaluates and prints `CHECK-IN NOT STOPPABLE: …`. Without a reader, the library reports `NOT_EVALUATED` and `stoppable: false`. |
| [`governance/cto-mode/MODE.yaml`](../../../governance/cto-mode/MODE.yaml) `transport.claude-code.cto_wakeup` | The no-activity stop never applies while any campaign head lacks a verdict at its live head, or while any lane is open. The 7-minute cadence holds. |
| `transport.claude-code.audit_relay` | Event-driven and level-triggered, as described below. |
| `check_in` | A new "Auditor liveness, every check-in" step, which includes the master-protocol read, as described below. |
| `invariants.audit_runs_alongside_ci` | Names the re-relay. |
| [`commands/lcto.md`](../../../commands/lcto.md) | The check-in bullet that restates the wakeup rule now states that the stop is blocked and the re-relay applies. `commands/lcto-pec.md` does not restate the wakeup rule, so it is unchanged. |

`audit_relay` relays in two ways:

- **On an event.** `CTO AUDIT <pr> <head>` is sent immediately when a campaign PR is published, reported ready for audit, or moves to a new head.
- **On every check-in.** A head in `pending_audit` is re-relayed one cadence after its relay, when the auditor is idle (`list_sessions` / `get_session`).

A failed or archived auditor is reported as CTO-BLOCKER to the master in the same turn. The auditor never schedules itself.

The new `check_in` step does three things:

- reads tick's `AWAITING_AUDIT` / `pending_audit` and the auditor's status;
- re-relays to an idle auditor;
- treats a failed or archived auditor as CTO-BLOCKER.

A non-empty `pending_audit` makes the check-in non-stoppable. Under the master protocol, the master's check-in reads each CTO's `pending_audit` and auditor status, and wakes a CTO whose auditor is idle with a backlog.

## Lane decisions

- **Repo.mk is unchanged.** `REPO_TEST_FAST_PATHS` already lists `tests/ops/autonomy` as a literal directory, so the new test file is collected in the required check. Listing the file as well would collect it twice.
- **Unreadable is awaiting.** A head whose verdict cannot be read is listed as awaiting with `(verdict unreadable: treated as awaiting)`. It is never treated as audited (L9-UNKNOWN-001).
- **`stoppable` reflects `pending_audit` only.** The rule that open lanes also block the stop is stated in the contract and enforced at the check-in. The tick does not read the lane state machine.
- **Fixture defect fix.** In [`tests/ops/autonomy/test_cto_campaign.py`](../../../tests/ops/autonomy/test_cto_campaign.py), the `gh` fixture stubs `audit_state` to PASS, matching its other REST stubs. Otherwise the CLI tick tests would have read live GitHub. No assertion changed.

## Acceptance

[`tests/ops/autonomy/test_cto_audit_liveness.py`](../../../tests/ops/autonomy/test_cto_audit_liveness.py) has 15 tests. All 15 fail on base `aff1f61b` and pass on this branch. They cover these behaviours:

- An unchanged head with no verdict emits `AWAITING_AUDIT` on every tick, appears in `pending_audit`, and makes the result `stoppable: false`. The delta stays silent.
- A PASS or FAIL at the live head emits nothing, and the result is `stoppable: true`.
- A verdict for an older head does not count for the live head. This is shown through `tick`, and through `audit_state` running the real `audit_verdict.verify`.
- An unreadable verdict is awaiting. With no reader, the result is `NOT_EVALUATED` and not stoppable.
- The `since` age persists across ticks and restarts when the head moves.
- The CLI prints the awaiting line and `CHECK-IN NOT STOPPABLE` on every tick.

A further conformance test pins the new `cto_wakeup`, `audit_relay` and `check_in` text in MODE.yaml, including the master-protocol read.

No existing test was skipped, weakened or deleted. The following suites stay green:

- the cto_campaign, cto_mode, lcto-pec, lane_graph, audit_verdict and merge_policy suites (548 passed);
- the other readers of MODE.yaml and lcto.md (432 passed).

Verified at 2026-12-06 21:11 EST.
