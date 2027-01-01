Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: OWN-NAME
Brief-Kind: builder
Brief-SHA256: 4373825464a0a31a548da6c20537fbc84a88bce40e3ade96720240d7ee79b800
Repository: Quantum-L9/Cursor-Governance

# OWN-NAME: a session signs its State requests with the name of its surface

## CONTEXT
A session reaches State through `GateStatePort` in `ops/autonomy/cto_state_backend.py`. The port sends the organization as the tenant, and the same value as the caller. `ops/config/state-binding.json` already gives each surface a node name, such as `claude-code`. With this lane the port can send that name as the caller. A committed switch decides it, and the switch is off.

## WRITE PATHS
- `ops/autonomy/cto_state_backend.py`, `ops/autonomy/session_succession.py`
- `ops/autonomy/cto_campaign.py`: only `inbox read` and the new read-only count
- `environment/agents/adapters/claude-code/hooks/cto_wakeup_state.py`: only how it shows the inbox
- `tests/ops/autonomy/test_cto_own_name.py` (new) and the existing tests of these files
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/OWN-NAME.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/OWN-NAME.md`.

1. One committed constant switches the own name on. It is `False`. While it is off, every request is the same as before, field by field.
2. When it is on, the port sends the organization `quantum-l9` and, as actor, `on_behalf_of` and originator, the node name that the binding gives the caller it signs for. `principal` is that name too, so every reader follows it.
3. The name comes only from the binding. A caller without a node name there gets an error that says so, and no request is sent.
4. Inbox under a new name: the first read starts at the beginning. It shows the messages of the last 24 hours and says in one line how many older ones there are and how to read them. Nothing is acknowledged by that. The limit of three State calls for a page stays.
5. A read-only command counts the writes in State since a given time, per caller name, from the caller and time that `state.events` gives for each event. Its output says that it counts writes only, which records it covered, and when an answer was not complete.

Acceptance criteria:
- A test fails when the switch is not off.
- Off: the packet arguments for every State action equal those before the change.
- On: the three caller fields and the organization are as in 2, checked on the packet that the Gate SDK builds.
- On: a first read with 50 messages, five of them from the last 24 hours, shows five, names 45 older ones, and leaves the checkpoint where it was.
- The count works on a record with both names, and on an answer that State cuts off.
- Everything runs on test doubles and in-process handlers.

## Result

- The switch is the constant `OWN_NAME` in `ops/autonomy/cto_state_backend.py`, and it is `False`. Off, the requests and the inbox are as before.
- On, the port sends the organization and, as the three caller fields, the node name that the binding gives the signing surface. A caller without one stops with an error before any request. This is also so when a platform supplies its own `GATE_URL`, because the binding is not used then.
- On, a page that starts at the inbox's beginning shows the messages of the last 24 hours. The same holds after a resync. One line gives the number of older messages and the command that reads them (`inbox read --all`). The line with the `inbox ack` command says that it also acknowledges that number of older messages.
- On, such a page takes a second page of events when the first is not complete, so it covers up to 400 events in three calls. Beyond that it says that it is not complete.
- `cto_campaign.py state-writers --since TIME [--campaign ID]` counts the writes per caller name. It covers the daily session indexes since that day, the sessions they name, the given campaigns and the inboxes of those campaigns' sessions. It lists every record it saw, and names every gap. A record of which it saw nothing is only a gap. It says that reads are not counted, that claims, renewals, releases and acknowledgements are not counted because State keeps no event for them, and that sessions started earlier are not covered. A time in the future is refused.
