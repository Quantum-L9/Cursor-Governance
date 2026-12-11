# Lane AUD-SUCC-COMMISSION — verified transitive commission chain

Campaign: convergence-12-10. Authority: master CTO relay "FOUNDATION ADMISSION COMPLETE:
REACTIVATION" (operator, binding), 2026-12-10. Inputs:
[auditor-file-map.md §3](../../12-10-26/successor-prep/auditor-file-map.md) (the
`session_role.py` commission row) and
[CTO-protocol 01 §5](../../12-10-26/cto-protocol/01-cto-protocol-vnext-technical-control-plane.md)
(lines 164-200, 477). No PEC. This lane commissions no auditor; the legacy auditor stays
suspended.

## Defect (CNV-2)

The auditor commission check (`commission_reasons` /
`commission_event_reason` in [`ops/autonomy/session_role.py`](../../../../ops/autonomy/session_role.py))
accepts only an operator-typed `/lcto` event in the auditor's parent session. A sub-CTO a
master launched with `create_session` has no such event: its commissioning event is the
master's seed. So every MCP-seeded sub-CTO could not commission an auditor.

## Change

The chain operator → Master CTO → sub-CTO → Auditor is verified hop by hop from records
that already exist. No identity registry, no record family and no schema is added
(CTO-protocol 01:477): the chain rides in the existing `l9.cto-launch-record/v1`
`commission` object as an optional `delegation` list.

| Hop | Evidence the auditor reads itself (host transcript) | Refused when |
|---|---|---|
| issuer → recipient (each `delegation` entry) | `get_event(recipient, event)`: an `mcp_create_session` seed, no tool result, whose `register-cto --reports-to` names the issuer and only the issuer | not a seed, a tool result, no reports-to line, or another master named |
| same hop | `get_session(recipient)`: the server's `parent_session_id` | the server parent is not the claimed issuer (forged reports-to), or the read is absent |
| root | `get_event(root, event)`: the operator-typed `/lcto` (`commission_event_reason`, unchanged) | missing, read from another session, or itself a seed |
| shape | `delegation` list | empty, not a list, a hop without session or event, a session revisited (cycle), more than `DELEGATION_MAX_HOPS` (4) |

The first broken hop is named: `delegation hop <n> (<issuer> -> <recipient>): <reason>`
or `delegation root (<session>): <reason>`. Every unverifiable hop fails closed
(L9-UNKNOWN-001; L9-AUTH-001: no hop expands authority by assertion).

The sub-CTO states its claim with `launch_delegation(<master commission event>)`, which
reads its own registered role: it must be `cto` with a `--reports-to` master. The claim is
never trusted; the auditor re-verifies it from server records.

Without `delegation` the launch record is byte-identical to before and the operator-typed
`/lcto` path runs unchanged (`commission_chain_reasons` dispatches to `commission_reasons`).

## Acceptance

- A sub-CTO launched by a master commissioned by an operator `/lcto` passes:
  `test_an_auditor_under_a_master_launched_sub_cto_is_accepted` (seed rendered from the
  real `/lcto-pec` sub-CTO contract).
- Broken, forged and missing hops are refused with named reasons: the
  `AUD-SUCC-COMMISSION` section of
  [`test_auditor_commission_protocol.py`](../../../../tests/ops/autonomy/test_auditor_commission_protocol.py).
- The operator-typed `/lcto` path is unchanged: `test_session_role.py`,
  `test_w1_commissioning.py`, `test_auditor_commission_protocol.py` (pre-existing tests)
  and `test_auditor_launch_record.py` pass unmodified.
- Against `origin/main` @ b564473, 21 of the 22 new tests fail; the 22nd pins
  `host_attestation` as unchanged.

## Open gaps

1. **`host_attestation` (session_role.py, CA-Q7) is unaddressed by every scope document
   and left unchanged.** It still returns `HOST_ATTESTATION_UNAVAILABLE`, so a fully
   verified chain is still refused at contribution admission outside tests that patch it.
   Recorded here; not changed (README §5 G-A4).
2. **Producer wiring.** Closed by the stacked follow-up AUD-SUCC-COMMISSION-WIRE (CTO
   ANSWER, 2026-12-10): `cto_mode.py launch-spec --commission-event <own seed>
   --delegation-event <master's /lcto>` writes `commission.delegation` from the caller's
   own `register-cto --reports-to` record (refusals `LAUNCH_RECORD_DELEGATION_*`), and the
   auditor prompt's COMMISSION CHECK and the `auditor_commission_event` rule in
   `governance/cto-mode/MODE.yaml` name the per-hop `get_session` / `get_event` reads.
   Without `--delegation-event` the spec is unchanged and a reporting CTO's auditor is
   refused as before.
3. `/lcto-pec` is not accepted as a root command: the root stays `COMMISSION_COMMAND`
   (`/lcto`) exactly, so no new root is admitted by this lane.
