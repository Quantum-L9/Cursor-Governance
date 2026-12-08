# Lane AUDITOR-ATTEST ([M-156]): "parent is a registered CTO" proven, not inferred (CG#1623)

Repository: Quantum-L9/Cursor-Governance. Closes the parent-role half of #1623. The CA-Q7
extension in the same issue (observer and transcript integrity) is not closed here (see
Residual risk below).

## Diagnosis

Classification (rules/95): **product defect**.

The auditor attestation (`ops/autonomy/session_role.py` `observe_assignment` and
`assignment_reasons`, lane A3) accepted the auditor when the server-reported
`parent_session_id` equalled the `cto_session` in the auditor's own role record. The
auditor writes that record itself (`register-auditor --cto-session`), so the check only
compares a server fact with a value the child chose. Three facts make the gap wider than the
issue states:

- `cto_mode.py launch-spec` refused only `LAUNCH_PARENT_NOT_CALLER`. It never asked whether
  the caller was a CTO at all.
- `register_cto` needs no evidence for a first registration. A role record `cto` is
  self-declared too, and a CTO-signed record anchored on that record would prove nothing more.
- Nothing a child can read is non-model-writable except **server data**. `get_session` gives
  `origin` (`desktop_app` vs `claude_code_mcp_seed`) and `parent_session_id`. `get_event`
  gives `inbound_origin`, `text_not_typed` and the content of any event in any of the
  account's sessions, including the parent's.

Reproduction on origin/main `50310a75`: an auditor registered under an unregistered
session, launched by it with a hand-written `Brief-Kind: auditor` seed, got
`assignment_decision(...) == []` with `host_attestation` patched as A3's own tests do. The
same script on this branch gets `['seed carries no L9-Launch-Record (CG#1623)']`. The
committed form is `test_an_unregistered_sessions_self_launched_auditor_is_refused`.

## Design: commission-bound launch record

A model cannot type an operator message into its own session. The anchor is therefore the
operator's own commissioning of the parent as CTO: the human-typed `/lcto` event in the
parent session, which the server returns with no `inbound_origin` and no `text_not_typed`.
A signature would need a key the child could trust, and no such key exists on this host, so
none is used.

1. **Launch side** (`cto_mode.py launch-spec --role auditor --commission-event <uuid>
   [--launch-lane <id>]`). Refused `LAUNCH_RECORD_CALLER_NOT_CTO` unless
   `session_role.cto_session_mode` says the caller is a CTO (role record `cto`, or this
   session's /lcto marker in the workspace). It also refuses `LAUNCH_RECORD_LANE_PR_MISSING`,
   `LAUNCH_RECORD_COMMISSION_EVENT_MALFORMED`, `LAUNCH_RECORD_LANE_MALFORMED` and
   `LAUNCH_RECORD_NEEDS_AUDITOR_BRIEF`. On success it renders the complete seed as
   `create_session.prompt`: `CTO ASSIGN <lane>`, then the brief and the audit-verdict
   instruction, and last one `L9-Launch-Record:` line (`l9.cto-launch-record/v1`: role,
   cto_session, lane, lane_pr, body_sha256, commission {session, event_uuid}, nonce;
   canonical JSON, base64url). Without the flag the spec is unchanged: A1's launch shape and
   its tests are untouched.
2. **Child side** (`assignment_reasons`, after the existing parent-equality check):
   - the record is the seed's single last line, and it decodes to the schema;
   - `cto_session` equals the **server** parent, so a record replayed under another parent is
     refused;
   - `body_sha256` equals the digest of the seed without the record line, so an edited body
     is refused;
   - lane and Lane-PR equal the seed's, so a record moved to another seed is refused;
   - the commission names the parent's own event;
   - the host transcript holds a non-error `get_event` call of exactly
     (parent, commission uuid), and the server answer is that event. It must be operator-typed
     (no machine `inbound_origin`, no `text_not_typed`) and must invoke `/lcto` (leading
     `/lcto` or `<command-name>/lcto</command-name>`).
   An unregistered or solo session has no such event to point at.
3. The observer is unchanged. The decision re-derives everything from the host transcript, as
   A3 already does.

Operational change for the CTO: before launching an auditor, read your own `/lcto`
commissioning event's uuid (`list_events` on your session) and pass it as
`--commission-event`. In the auditor, read that event once with
`get_event(session_id=<parent>, event_uuid=<uuid>)` (the uuid is in the seed's record).

## Acceptance (tests/ops/autonomy/test_auditor_launch_record.py)

- An unregistered session's self-launched auditor is refused. Fails on origin/main.
- A registered CTO's launched auditor is accepted, end to end from `launch-spec` output.
- Forged or replayed records are refused: wrong seed, wrong parent, edited body, text after
  the record, undecodable, other schema.
- Provenance needs more than parent-id equality. Equality plus a valid record, with no server
  commission, is refused. So is a commission that is machine-made, not `/lcto`, read from
  another session or event, errored, or only relayed in text.
- launch-spec refuses a record from a session not in CTO mode. Without the flag its output is
  unchanged.
- A3/A3b/W1/A1/swarm_role_gate suites still pass. Their harnesses now launch through the
  fixture (`tests/ops/autonomy/launch_record_fixture.py`). Assertions are unchanged.

## Residual risk (L9-UNKNOWN-001; each fails closed)

1. **A3b stays INERT.** The CA-Q7 extension of #1623 remains: the observer is callable
   in-process and the host transcript is model-writable, so `host_attestation` still
   returns `HOST_ATTESTATION_UNAVAILABLE`. This lane proves that with
   `test_a3b_stays_inert_on_a_valid_launch_record`. Closing it needs host-attested
   provenance for the observer run and the transcript.
2. **Human-event shape is inferred.** A live operator-typed event was not observed in this
   lane. The predicate fails closed: any `inbound_origin` or `text_not_typed` is refused. If
   real operator events carry an origin value, launches will be refused until the predicate
   admits that exact value.
3. **Sub-CTOs.** An mcp-seeded sub-CTO has no operator-typed `/lcto` in its own session, so
   its auditor launches are refused (chain verification is not built).
4. **An operator-commissioned CTO is trusted as such.** Any session whose operator typed
   `/lcto` can launch an auditor. That is the intended authority.
