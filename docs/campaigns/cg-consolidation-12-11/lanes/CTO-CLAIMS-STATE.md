# Lane CTO-CLAIMS-STATE — campaign cg-consolidation-12-11

CTO session_017xwbxvJ7QdzetnFhzKPGCJ; master M-BLK-CG-267; follow-on to #2041
(CTO-STATE-BACKEND, master M-ASN-CG-36 / M-NOT-CG-41).

## Spec (as assigned)

Integration only: nothing new. Wire `ops/autonomy/cto_claims.py` onto the State consumer #2041
shipped (`ops/autonomy/cto_state_backend.py`), behind the same `L9_CTO_STATE_BACKEND` switch,
which stays default off.

- Lane claims become claim, renew and release through State, fenced: `fencing_token` is
  monotonic per StateKey, and a stale holder is refused with `CLAIM_STALE_FENCE`.
- With the switch on, these replace the GitHub-comment claims. With the switch off,
  behaviour is exactly today's.
- The fallback order and backend reporting are the same as #2041's.
- No new State semantics, format or client: reuse #2041's adapter and contract fixtures
  (`tests/ops/autonomy/fixtures/l9_state_contract/**`).

Acceptance: tests against the same contract harness cover claim, renew, release,
`CLAIM_STALE_FENCE`, switch-off parity and backend reporting; existing `cto_claims` tests stay
green.

## Decisions (lane-local, recorded here)

1. **Where the claim lives.** On the lane aggregate #2041 already defines
   (`lane.<lane>` in `l9.cto.campaign/<campaign>`), as an optional `claim` object holding the
   same row the registry comment holds per lane (paths, pr, state, stood_down) plus
   `cto_session`, `repo` and `updated_at`. That is the only schema change: an optional property
   on Cursor-Governance's own lane payload. No new record kind, State action or client.
2. **Holding a claim across commands.** State is the authority. The workspace caches the
   `claim_id` and `fencing_token` it holds in `.l9/cto-mode/state-claims.json`
   (`l9.cto-state-claims/v1`) so a later renew, release or fenced transition can present them.
   Losing the cache loses no claim: after expiry the next `state.claim` takes a higher fence.
3. **Renew.** `state.renew` is an existing l9-state v1.0 action; the consumer adds it to the
   store and to the live port's action map. Its request schema `StateRenewRequest` is pinned
   from the same l9-state commit (`2637c112`) as the rest of the harness, with its digest in
   `SOURCE.json`. The contract double implements `claim_holder_guard` as published
   (`CLAIM_NOT_FOUND`, `CLAIM_STALE_FENCE`, `CLAIM_EXPIRED`).
4. **The tick and the claim.** `cto_campaign.py tick` writes the lane aggregate too. It now
   carries the `claim` object over unchanged and, for a lane this workspace holds, writes
   fenced with that claim. Without it, State refuses the tick's write with `CLAIM_REQUIRED`
   and the tick reports it, never forces.
5. **Fallback for claims.** State, then the GitHub registry comment. Memory holds no claim, so
   the order after State is the store claims have always used. The report is #2041's
   `BackendChoice` line: `STATE_BACKEND state` or
   `STATE_BACKEND github (skipped state: ...)`, added as `backend` to the JSON of `register`,
   `release` and `renew` only when the switch is on. Off, the output is byte-for-byte today's.
6. **Scope kept on the registry.** `release --superseded-by` (a cross-campaign supersession)
   and `check` (overlap with other campaigns' lanes) stay on the registry comment: State's
   consumer has no cross-scope listing, and the registry remains the cross-campaign index.
   With the switch on, `release --superseded-by` is refused with that reason. So that `check`
   still sees a State-held claim (Codex review on #2057), a committed State `register` or
   `release` is mirrored onto the registry comment as the index. State holds the fenced
   claim; the comment is its projection. A registry failure does not undo the State write and
   is reported as `registry_error`.
8. **Fenced on the read.** A claim write is fenced on the read it was derived from (`put`
   with `current=`), so a tick that wrote the lane in between gets the claim command a
   `REVISION_CONFLICT`, never an overwrite of the tick's fields (Codex review on #2057).
7. **New CLI.** `cto_claims.py renew --repo R --campaign C --cto-session S --lane L` renews the
   held claim. With the switch off it is refused.
