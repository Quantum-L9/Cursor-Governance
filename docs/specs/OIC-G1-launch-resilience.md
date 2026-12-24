# OIC-G1: a short Infisical lockout no longer blocks CTO agent launches

Campaign: ORG-ISSUE-CONVERGENCE-01, lane OIC-G1, ledger item L-3, dispatch [OIC-S11]. Base `main`
`e704be40`. Founder decision, 2026-12-24: "Both, safe version".

Brief-SHA256: 637d3fd739faddf24257e661a754c5442aa0e77539f001f08bf1c466431eb05c

The digest is the one the campaign's State record holds for this lane's assignment
(2026-12-24T22:02:31Z), read with `cto_campaign.py state-restore`.

## Problem

Commands and hooks are separate processes, and each logged in to Infisical again. At 21:28Z on
2026-12-24 Infisical refused a login ("This identity auth method is temporarily locked"), State's
keys could not be bound, and the launch gate answered `STATE_REQUIRED` for a dispatch State had
committed a minute earlier.

## Part A: one login, reused

`ops/secrets/infisical_token_cache.py` keeps the access token in the Linux kernel keyring.
`capability_bind._ua_token` looks in this process, then the keyring, then logs in.

- Kept: the access token and its expiry. Never a secret value, never the client secret, never a file.
- The key's name is a digest of host, client id and client secret, so a rotated secret finds nothing.
- Kept for the lifetime Infisical returned less 120 s, at most 1 hour. The kernel expires the key,
  and the expiry is checked again on read. An unknown lifetime keeps nothing.
- A reused token Infisical rejects is dropped and replaced by one login. "Rejected" is a 401, or a
  403 whose error is `TokenError`: Infisical answers an expired JWT that way
  (`backend/src/server/plugins/error-handler.ts`). Any other 403 is a missing permission and causes
  no login.
- No keyring (macOS, another architecture, the syscall refused): every process logs in, as before.

## Part B: a launch State already recorded

`cto_campaign._offline_launch` judges one `create_session` launch from a copy of State's own last
ledger answer (`.l9/cto-mode/ledger-copy.json`).

| Limit | Enforced by | Test in `test_cto_offline_launch.py` |
|---|---|---|
| State gave no answer, or its keys cannot be bound | `StateUnavailable.unreachable`, set only in `_observe` and `gate_client_overrides` | `test_only_a_missing_answer_counts_as_unreachable`, `test_keys_that_cannot_be_bound_count_as_state_being_down` |
| Any answer from State denies | the copy is removed on any other failure | `test_limit_any_answer_from_state_denies` |
| Under 1 hour old | `load_ledger_copy` | `test_limit_the_copy_is_under_an_hour_old` |
| Digest matches | `load_ledger_copy` | `test_limit_the_copy_matches_its_digest` |
| Item approved | `_offline_launch` | `test_limit_the_item_is_approved`, `test_limit_the_item_still_authorises_work` |
| Exactly this launch recorded, not attempted | `_dispatch_denial` over the copy | `test_limit_exactly_this_launch_was_recorded`, `test_limit_the_launch_was_not_attempted_yet` |
| By this same CTO session | `_offline_launch` | `test_limit_the_launch_was_recorded_by_this_session` |
| Lane claim is ours | `_offline_lane_denial` | `test_limit_the_copy_shows_our_lane_claim`, `test_limit_the_lane_claim_is_live_and_ours`, `test_limit_a_released_claim_is_not_ours`, `test_limit_the_item_is_bound_to_a_lane` |
| Launches only | `_offline_launch`, and every other write still needs State | `test_limit_launches_only` |
| Once | the journal, written under a lock before the host call | `test_a_recorded_launch_goes_out_once_while_state_is_down`, `test_a_launch_that_cannot_be_journaled_is_not_made`, `test_a_send_id_used_again_is_its_own_launch` |
| Written back; a conflict is reported, never forced, and blocks more | `_sync_offline_launches` | `test_the_next_state_contact_records_the_attempt_and_the_result`, `test_a_changed_revision_is_reported_never_overwritten_and_blocks_more` |
| Says it was offline, and the revision | `notify`, shown by the hook | `test_the_hook_says_the_launch_was_offline_without_deciding_the_permission` |

## Lane decisions

1. **"Approved" is read strictly.** An item whose authorization is `not_required` can be launched
   online but not offline.
2. **No lane, no offline launch.** An item bound to no lane has no claim the copy could show. To use
   this, bind the item (`ledger bind-lane`) and register the lane (`cto_claims.py register`) before
   the outage; the next ledger command puts the claim in the copy.
3. **A Gate HTTP error is an answer.** A 502 or 503 from Gate denies, even though State itself may be
   down behind it.
4. **A write with an unknown outcome removes the copy.** State may have taken a cancellation that
   this workspace never saw confirmed.
5. **The claim records its session.** `remember_claim` now keeps the session State granted the claim
   to; a claim cached before this change counts as nobody's until it is next renewed or registered.
6. **A conflict is settled with the existing command**, `ledger reconcile-dispatch`, from host
   evidence. There is no separate override.
7. **A damaged journal denies launches**, online too: it may hide a launch State does not know about.

## Limits that remain

- The copy's digest detects damage, not forgery by a process of the same user.
- A Gate or Infisical connection that hangs, rather than failing, still ends at the launch gate's
  11 s deadline, and the launch is denied.
- Infisical's documentation says a lockout blocks login attempts and does not say whether a token
  issued earlier keeps working. That is **unproven**.
- `SessionStart` checks the identity with a login of its own (`infisical_cli_login.py`, outside this
  lane), so each new session still makes that one.

## Live measurement

Three separate `cto_campaign.py state-restore` processes (read-only) into a scratch workspace,
2026-12-24: 3 logins on `main`, 1 on this branch.
