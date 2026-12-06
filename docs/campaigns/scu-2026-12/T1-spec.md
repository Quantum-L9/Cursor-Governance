# T1 — claim tooling: adopt from a master-held claim; release a superseded duplicate

Campaign `scu-2026-12-governance` (parent `scu-2026-12`). Lane T1, builder spec. It closes
two gaps seen on registry issue #1198 and builds on the existing adopt path (24f23279,
GV2-05) rather than duplicating it. Both are advisory-registry operations:
`grants_permission: false`, `advisory: true`.

## 1. `cto_claims.py adopt-lanes`

**Gap.** A reporting CTO that already runs its own campaign could not take lanes of its
master's claim. `adopt` needs `cto_campaign.py adopt`, which refuses a CTO that already runs
a campaign.

    cto_claims.py adopt-lanes --repo R --campaign C --cto-session S \
      --from-campaign CM --lanes L1 [L2 ...] [--workspace W]

**Authority.** The caller's own role record (`session_role.py register-cto --reports-to M`)
must say three things:
- `role: cto`;
- `session_id == S`;
- `cto_session == M`, where M is not S.

The claim of `CM` must be held by M. The caller's `campaign.json` must name C run by S. The
named lanes must exist on CM's claim, none may be released, and none may already be on C.

**Effect.** The lanes leave CM's claim and join C's claim unchanged: paths, PR and state.
C's record is created, owned by S, if it is absent. Both claims gain the transfers entry
`{from: M, to: S, time}`, so both sessions are recorded. No stood-down line is involved or
fabricated. The receiving claim is written first, so a failure between the two writes leaves
a lane claimed twice, where `check` shows it, never claimed by no one.

**Refusals (nothing written):**
- `ADOPT_NOT_A_REPORTING_CTO`: no CTO role record for S, the wrong role or session, or a
  self-report;
- `ADOPT_NOT_REPORTING_TO_HOLDER`: CM is held by a session other than S's master;
- a campaign record that does not name C run by S;
- an absent, released, duplicated or clashing lane;
- `--from-campaign` equal to C.

## 2. `cto_claims.py release --superseded-by C2 --reason TEXT`

**Gap.** A claim record superseded by a renamed campaign of the same CTO session (here
`scu-2026-12-gov` replaced by `scu-2026-12-governance`) could not be released, because
`release` demands each child's `CTO-STATUS: stood-down` line.

**Allowed only when all of these hold:**
- `C2` is a different campaign whose claim on the repo is held by the same session;
- C2's live lanes (`planned`, `active`, `published`) cover every path of every lane being
  released, using conservative glob coverage: an exact match, a concrete path matched by
  a glob, or a `dir/**` root that encloses the path's static prefix;
- a non-empty `--reason` is given;
- no `--stood-down` line is given.

The released lanes carry no `stood_down`. The result carries
`superseded_by: {campaign, cto_session, reason, lanes, comment_id}`.

**Refusals (nothing written):**
- `SUPERSEDING_CAMPAIGN_NOT_THIS_SESSION`
- `SUPERSEDING_CAMPAIGN_DOES_NOT_COVER`, naming the uncovered paths per lane
- a missing reason
- a self-reference or an absent C2
- a stood-down line passed alongside it

Plain `release` is unchanged: each child's stood-down line is still required for every lane
it releases. `--reason` without `--superseded-by` is refused.

## Lane decisions

- **`cto_campaign.py` is not changed.** The new path runs from the reporting CTO's existing
  campaign record, so no campaign-level handoff is needed. The existing `adopt` /
  `cto_campaign.py adopt` path is untouched.
- **Open CTO-QUESTION: the claim schema.** `governance/cto-mode/schemas/claims.schema.json`
  (`additionalProperties: false`) is outside this lane. It has no field for which lanes a
  transfer moved, and none for a supersession reason. A lane's `stood_down` accepts only a
  real stood-down line, so no reason may be written there. Until the schema gains
  `transfers[].lanes` and `lanes[].superseded_by`, the lane list and the reason are carried
  in the command's result. The claim itself records both sessions (`transfers`) and the
  released state.

## Acceptance

- [`tests/ops/autonomy/test_cto_claims_adopt_supersede.py`](../../../tests/ops/autonomy/test_cto_claims_adopt_supersede.py):
  29 tests using the in-memory REST fake, with no network. All 29 fail on `origin/main`
  `4c5c57f` and pass on this branch.
- `test_cto_claims.py`, `test_cto_registry_adopt.py` and the other claims, campaign,
  registry and session-role tests stay green (237 passed).
