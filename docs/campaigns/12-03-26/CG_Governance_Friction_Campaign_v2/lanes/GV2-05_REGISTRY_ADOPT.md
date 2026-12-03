# Lane GV2-05: The campaign registry mirror works for a new and for a successor CTO

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-05`, priority P1.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: fetched `origin/main`.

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
2. `cto_claims.py adopt --repo <r> --campaign <c> --from <old session>` transfers a claim to the
   calling CTO session only when the campaign's local `campaign.json` records that handoff
   (`cto_campaign.py` gains the field, e.g. `adopted_from: <old session>`, set by a command such as
   `cto_campaign.py adopt --from <session>`), and the `--from` value equals the claim's current
   `cto_session`. The claim keeps an append-only transfer history (from, to, time).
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
- A claim owned by session A, a campaign.json recording `adopted_from: A`, and CTO session B: `adopt --from A` succeeds, the comment's `cto_session` becomes B, its transfer history gains one entry, and B's next mirror succeeds.
- `adopt --from A` when campaign.json records no adoption, or records a different session, or the claim is owned by C, is refused and the comment is unchanged.
- A non-owner write without adoption is refused with the existing message.
- `claims.schema.json` validates a record carrying the transfer history and rejects a history entry missing from, to or time.
- Existing `tests/ops/autonomy/test_cto_claims.py` and `tests/ops/autonomy/test_cto_campaign.py` pass unchanged.

## NON-GOALS

- No GitHub permission, ruleset or credential change. No change to the ledger's local-first rule (a mirror failure never loses a decision).

## PUBLISH

`PR_REMEDIATE=0 make pr`; one PR; own it to ready-to-merge.
