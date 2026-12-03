# Lane GV2-05: The campaign registry mirror works for a new and for a successor CTO

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-05`, priority P1.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` (V2-BASE; not `origin/main`).

## OBJECTIVE

`cto_campaign.py decide` writes the local ledger and mirrors it into the campaign's registry record
on every repository. In two consecutive campaigns the mirror failed in every repository, so the
decisions survived only as local files copied into handoff docs. Two causes are recorded: no claim
existed yet when the first decision was mirrored, and the claim was owned by an archived CTO session
the successor could not edit. Make both cases work without loosening who may edit a claim.

## EVIDENCE (origin/main `62b1a635`)

- `ops/autonomy/cto_campaign.py:395-430` `push_ledger` raises `MirrorError` per failing repository.
- `ops/autonomy/cto_claims.py:391-398` `_require_owner`: only the `cto_session` named in the comment
  may edit it; `:493-509` the decisions write refuses "campaign X has no claim on <repo>".
- `docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/EVIDENCE.md:42-43`: "registry mirror FAILED for
  every repository (no claim to write to, or a claim owned by an archived CTO session)".
- `docs/campaigns/12-02-26/MASTER_CTO/LEDGER.md:3`: "The registry mirror refused every write
  (archived CTO sessions still own the claims)".
- Protocol: `governance/cto-mode/MODE.yaml` `handoff` ("the next CTO adopts the pool; nothing is relaunched").

## CHANGE

1. A decisions mirror for a campaign with no claim on a repository creates the campaign's record
   there (owned by the calling CTO session, empty path set), then writes the decisions.
2. Ownership stays with the session named on the remote claim. Successor B becomes owner only with
   evidence A authorized. A field B writes locally is not that evidence.
   - Owner A records the successor with `cto_claims.py handoff --repo <r> --campaign <c> --to <B>`.
     That command goes through `_require_owner` (A must be the claim's `cto_session`) and sets
     `handoff_to: B` on the remote comment. B cannot call `handoff` for A's claim.
   - B's `cto_claims.py adopt --repo <r> --campaign <c> --from <A>` transfers the claim only when the
     remote comment's `cto_session` is A, its `handoff_to` is B, and `--from` is A. The comment's
     `cto_session` becomes B and its transfer history gains one entry (`from`, `to`, `time`,
     `evidence: remote-handoff`).
   - Archived A, who can no longer call `handoff`: `adopt` also succeeds when a handoff line naming
     this campaign, this repo, A, and B is already in a file on the fetched base branch (the campaign
     `DECISIONS.md`, or another file at that base blob) and `--from` equals the claim's `cto_session`.
     The check reads that base blob, not the worktree and not gitignored state. The transfer entry's
     evidence is `base-record`.
   - `campaign.json` (gitignored) is never authorization. `cto_campaign.py` may mirror a completed
     transfer after `adopt` succeeds. A local `adopted_from` value, including one the successor just
     wrote, does not transfer a claim.
3. Edits by any other non-owner stay refused, unchanged.

## WRITE PATHS

- `ops/autonomy/cto_claims.py`
- `ops/autonomy/cto_campaign.py`
- `governance/cto-mode/schemas/claims.schema.json`
- `governance/cto-mode/schemas/campaign.schema.json`
- `tests/ops/autonomy/test_cto_registry_adopt.py` (new)
- `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/GV2-05_REGISTRY_ADOPT.md` (this spec)

## ACCEPTANCE

- With a fake REST client and no existing claim, `decide ask` followed by the mirror creates the record and `push_ledger` returns every repository, raising nothing.
- A claim owned by session A whose remote comment already has `handoff_to: B` (written by A's `handoff --to B`): B's `adopt --from A` succeeds, `cto_session` becomes B, transfer history gains one `remote-handoff` entry, and B's next mirror succeeds.
- The same claim with no `handoff_to`, plus a base-branch file that already records the A-to-B handoff for that campaign and repo: B's `adopt --from A` succeeds with evidence `base-record`.
- B's local `campaign.json` recording `adopted_from: A`, with no remote `handoff_to` and no base-branch handoff record, is refused and the comment is unchanged. A handoff line that exists only in B's uncommitted worktree is refused.
- `adopt --from A` when the claim is owned by C, when `handoff_to` names a session other than B, or when the base record names a different successor, is refused and the comment is unchanged.
- A non-owner write without adoption is refused with the existing message.
- `handoff --to B` called as session B against A's claim is refused by `_require_owner` and the comment is unchanged.
- `claims.schema.json` validates a record carrying `handoff_to` and the transfer history, and rejects a history entry missing `from`, `to`, `time`, or `evidence`.
- Existing `tests/ops/autonomy/test_cto_claims.py` and `tests/ops/autonomy/test_cto_campaign.py` pass unchanged.

## NON-GOALS

- No GitHub permission, ruleset or credential change. No change to the ledger's local-first rule (a mirror failure never loses a decision).
- No adoption authorized by a gitignored `campaign.json` field.

## PUBLISH

`PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2 PR_STACK= PR_REMEDIATE=0 make pr`; one PR against the campaign integration branch, not `main`; own it to ready-to-merge.
