# LCTO-D9 — planned assignments at launch; a CTO steers every child it launched

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Issue #1446, decision CL8 = A-modified, plus a
finding from the conformance-auditor CTO. Both have the same root cause.

## Problem

- `cto_campaign.py pool set` refused any lane without a published pack spec
  (G27). Under SPEC-IN-PR the spec rides the lane's own PR, which does not
  exist at launch, so the pool could not be recorded when the protocol
  requires it.
- The G13 pool record `~/.l9/cto/pools/<cto>.json` held only some of a CTO's
  launched sessions; the auditor CTO had 2 of 5. G13 then denied the CTO (and
  its master) steering its own children, and an unarchive was refused.

## Change

1. **Planned assignment at launch.** `pool set --lane L --brief-sha256 <hex>`
   records `assignment: {brief_sha256, assigned_at, spec_state: unpublished}`
   and state `assigned`, with no `spec`. G27 waives the spec only for an entry
   carrying such an assignment, and only in the open-work states (`assigned`,
   `working`, `question`, `blocked`). Without a brief, the refusal is
   unchanged. A malformed digest is refused; an uppercase one is normalized to
   lowercase.
2. **Binding the published spec.** `pool set --spec <path | owner/repo:path@sha>`
   binds the spec exactly as before. For an assignment it also sets
   `spec_state: published` and records the spec's content `spec_sha256`. It
   records the brief the spec declares on its `Brief-SHA256: <hex>` line as
   `spec_brief_sha256`. A spec that cannot be read is recorded with
   `spec_digest: unreadable`.
3. **An unpublished spec is never published or qualified.** `ready-check`
   (CLI) adds a lane finding for any pool entry holding the PR:
   - `LANE_SPEC_UNPUBLISHED` when no spec is bound.
   - `LANE_SPEC_UNREADABLE` when its digest could not be read.
   - `LANE_SPEC_DIVERGES` when the declared brief differs from the launch
     brief or is missing.

   An entry with no assignment keeps today's ready-check unchanged.
4. **Divergence is reconciled before ready-to-merge.**
   `pool set --reconcile-brief <reason>` records the reason against the bound
   spec's `spec_sha256`. Binding a new spec commit drops the reconciliation,
   because it covered the old bytes only. `pool show` prints the spec state,
   the brief and any divergence.
5. **G13 recognises the CTO's own children from the host.** The PostToolUse
   observer `swarm_pool_posttool.py` now also runs on `list_sessions` and
   `get_session`. It records, as `swarm_child`, every session whose
   host-reported `parent_session_id` is the caller; a recorded member keeps
   its role. A child the record missed is recovered this way, including an
   archived one before unarchive. The parent comes from the host's response,
   and `pool set` never writes the G13 record, so a session the CTO did not
   launch is still refused. Archive still removes the member, so the
   one-auditor rule is unchanged. The `swarm_role_gate.py` denial text names
   the recovery.
   Audit on #1644 (b8f581cc) added two criteria:
   - Only the host's own structure is parsed: the response itself and MCP
     `text` content items. JSON inside a string field the CTO wrote, such as a
     title, is never read as a parent.
   - The one-auditor rule survives recovery. `archive_session` records the
     archived member's role in a hook-written sidecar,
     `<pool>.archived.json` (`ops/autonomy/pool_archive.py`). The gate refuses
     to unarchive an archived auditor while another auditor is live, and fails
     closed on an unreadable sidecar. A successful `unarchive_session` (now on
     the observer's matcher) restores the role.
6. **Ordering text (held).** The `commands/lcto.md` (Start) and
   `governance/cto-mode/MODE.yaml` (`campaign_start`) hunks giving the launch
   order are held by CTO ANSWER (sequencing). MODE.yaml has one writer at a
   time, and PROTO-FIXFIRST, stacked on PROTO-READ #1636, holds it now. They
   are added to this PR after those lanes merge and main is merged in.

Fence kept: `cto_mode.py`, `session_role.py`, `first_publication_gate.py` and
`coding_agent_binding_gate.py` are not edited; only `session_role`'s public pool
API is called. The `MODE.yaml` hunk is in `campaign_start`, disjoint from the
`operating_protocol` read-only rule (lane PROTO-READ). The
`settings.template.json` hunk is the PostToolUse matcher only.

## Acceptance (tests in `tests/ops/autonomy/test_cto_planned_assignment.py`)

- `pool set` at launch with `--brief-sha256` records state `assigned` with no
  spec; without a brief, G27 still refuses.
- Binding a published spec advances the assignment to `published`, and
  `ready-check` refuses an assigned-only lane.
- A diverging (or undeclared) spec brief is reported and blocks ready until
  reconciled, and a new spec commit re-blocks it. An unreadable spec is
  unresolved.
- A CTO with 5 launched children, 3 of them spec-less, has all 5 in its pool
  record and in the campaign pool, and steering any of them (unarchive
  included) is admitted. Children missed by the record are recovered from the
  host's `parent_session_id`.
- A session the CTO did not launch is still refused, even when the CTO lists
  it in the campaign pool.
