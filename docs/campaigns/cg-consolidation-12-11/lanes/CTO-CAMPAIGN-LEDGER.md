# Lane CTO-CAMPAIGN-LEDGER — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. This file carries the lane spec the CTO issued in the
lane brief (`.l9/cto-mode/lanes/CTO-CAMPAIGN-LEDGER.md` in the CTO workspace), so the
pull request holds the spec next to the code. It grants no permission.

## Spec

- One canonical session identity for registry ownership in `ops/autonomy/cto_campaign.py`:
  compare in the cross-session form (`session_...`), normalising local ids through
  `session_role.remote_session_id`. A test reproduces the mismatch first (an adopted CTO's
  mirror write refused), then passes.
- A governed re-claim path for an orphaned registry claim, allowed only when (a) the
  predecessor holder is provably unreachable (get_session / REST "not found" evidence,
  recorded verbatim) and (b) the claimant carries a master or operator adoption record
  (directive id plus digest). It writes an explicit re-claim record naming both sessions
  and the evidence, never a silent overwrite. Tests prove refusal without either piece of
  evidence.
- `cto_campaign.py tick` ages out UNACKED for lanes whose PR is merged/closed or whose
  builder is archived, and suppresses AWAITING_AUDIT and RELAY-DUE when the campaign
  records that no auditor runs (the master audits). Tests cover both, plus a control
  showing live items still report.
- Existing cto_campaign tests stay green, and no gate is weakened.

Context: the State CTO (session_017xwbxyyxdFBGRCfEpUi5q3) hit the keying bug in its ledger
mirror to SCE/conformance registries. The Foundation CTO is blocked by registry comment
7595595496 (Quantum-L9/.github), still claimed by the unreachable
session_01X2K62JEPCnCdPGWqxz7JPJ.

## Implementation decisions (lane-local)

1. **Where the identity lives.** Registry ownership is compared in `cto_claims.py`
   (`_require_owner`, `adopt`, `adopt_lanes`, supersession), not in `cto_campaign.py`, so
   the canonical form is defined once there as `cto_claims.canonical_session` /
   `same_session`. `cto_campaign.py` exposes it as `canonical_session_id` /
   `same_session_id` and uses it for its own comparisons (`adopt`, PROTO-NEST parentage).
   `cse_<x>` maps to `session_<x>`. A local id maps only when it is this process's own and
   the host exposes `CLAUDE_CODE_REMOTE_SESSION_ID`. Another session's local id is never
   guessed (L9-UNKNOWN-001). New writes store the canonical form. Comparisons accept
   either spelling, so records written before this change keep working.
2. **Re-claim proofs.** `cto_claims.py reclaim` needs `--unreachable-evidence FILE` (the
   verbatim not-found response, which must name the predecessor and say not found or 404,
   at most 2000 characters, never truncated) with `--evidence-source get_session|rest`,
   and `--adoption-record FILE` (`l9.cto-reclaim-adoption/v1`: `kind` master|operator,
   `directive_id`, `digest` `sha256:<hex>`, `campaign`, `from`, `to`; an optional
   `directive_text` must hash to `digest`). The claim's recorded owner must be `--from`.
   The take-over appends a `reclaims` entry (both sessions, evidence with sha256, adoption
   id and digest) and the ordinary `transfers` entry. Lanes, notices, decisions and
   verdicts are untouched. `claims.schema.json` gains the optional, append-only `reclaims`
   array (additive; v2 documents without it still validate).
3. **UNACKED age-out.** A send ages out when the PR it names, or else every PR of the
   receiving builder's pool lane, is observed `merged` or `closed`, or when the
   `--children` dump reports the builder `SESSION_STATUS_ARCHIVED`. It is marked
   `aged_out` with the reason in `sends.json` and reported once as `AGED_OUT`. An
   unobserved or unknown PR state never ages a send out.
4. **No-auditor campaigns.** `cto_campaign.py auditor none --reason TEXT` records
   `no_auditor: {audited_by: master, reason, at}` in `auditors.json` with an empty auditor
   set. With it, `tick` empties `awaiting_audit`, `relay_due` and `relay_due_entries`,
   adds one `AUDIT_BY_MASTER` liveness line, and reports `audit_by: master`.
   `pending_audit` and `stoppable` are unchanged, and the ready gate sees exactly the
   no-auditor set it already did, so no gate is weakened. `auditor set` replaces the record.
