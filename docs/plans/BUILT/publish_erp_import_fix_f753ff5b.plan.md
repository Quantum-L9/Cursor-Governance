---
name: Publish ERP import fix
overview: Delete the unpushed commit that copied the product catalog into the phrase
  sheet and mixed that with NEED CO. Rebuild only the address-side and operator-phrase
  pieces, keep the address fold, and publish onto pull request 663. Do not stack on
  667.
todos:
- id: drop-mixed-commit
  content: Drop unpushed f6d7800c and rebase the address-fold commit 137004e3 onto
    97b65700. Do not patch the mixed CSV in place.
  status: completed
- id: rebuild-separate
  content: Rebuild two small commits on that base — five operator phrases on the phrase
    sheet, and the NEED CO side drop in the loader. Do not copy catalog rows or rewrite
    existing phrase rows.
  status: completed
- id: prove-gates
  content: Confirm catalog-only products are back, run the PR-fast suite, then make
    pr so PR 663 updates and the catalog runtime test passes.
  status: completed
isProject: false
built: true
status: built
---

# Delete the mixed commit and rebuild the two real pieces

The product catalog does not decide addresses or labels. Commit `f6d7800c` is the spaghetti, and it has not been pushed. Delete it. Do not edit its CSV in place.

Architect mode is ACTIVE. Claims below are read from the bound projections at authority main `d0d292721046`: architecture composition `sha256:ac3b440f…d4df28` (`l9.pattern/canonical-source-derived-projections@1`, `l9.pattern/fixture-backed-conformance@1`), contracts `sha256:e499a076…9a9ab1` (`l9.contract/semantic-ownership@1`), signals `sha256:a6b4d448…b611f2` (`L9-SIGNAL-002`). This does not admit or sign a release.

## What each commit actually is

Local tip of `feat/worksheet-material-profiles`, none of these four commits are on [PR 663](https://github.com/cryptoxdog/IB-Odoo_19/pull/663) (remote is `d879402a`):

- `bd6dfcae` and `97b65700` — loader identity and version only. Keep.
- `f6d7800c` — one commit that does three unrelated things. Delete.
- `137004e3` — address fold in [`plasticos_partner_import/models/erp_import_service.py`](plasticos_partner_import/models/erp_import_service.py). Keep, rebased onto `97b65700`.

`f6d7800c` copied catalog products into [`plasticos_material_profile/data/material_mapping.csv`](plasticos_material_profile/data/material_mapping.csv) (46 new catalog rows, plus polymer fills on names that were already rows), and in the same diff dropped a side whose address name is `NEED CO` inside [`plasticos_transaction/models/erp_material_profile_loader.py`](plasticos_transaction/models/erp_material_profile_loader.py). The phrase sheet has no quality-tier column, and [`classify()`](plasticos_transaction/models/erp_material_profile_loader.py) only calls the catalog when the sheet misses. After that copy, every catalog product with a polymer is a phrase key, `test_catalog_does_not_feed_the_phrase_sheet` fails, and the ten catalog tiers never apply. One copied row puts the letter `A` in the color column.

Patching that CSV would mean sorting 193 changed lines into “catalog copy” versus “real phrase.” That is how the mix happened. Dropping the commit restores the sheet and the loader in one step. The catalog fallback that already exists on `97b65700` classifies a catalog product name and keeps its tier.

[PR 667](https://github.com/cryptoxdog/IB-Odoo_19/pull/667) stays stacked on the worksheet branch. The address fold does not move onto it.

## Rebuild, as two commits

After `git rebase --onto 97b65700 f6d7800c` (local only; `f6d7800c` and `137004e3` have no upstream):

1. Address fold, replayed as it is. USPS and sample labels become company notes. The same street, city, and postal code as the remit folds onto the company. A second label at a kept street aliases to that site. Mondo’s different street stays a site. Replay moves the address marker and archives the leftover child. No catalog file in this commit.

2. Operator phrases only, on the phrase sheet. Add the five names that are not catalog products: `HDPE Frac Melt Shavings`, `Knockdown bins`, `Knockdowns`, `Santoprene`, `Unused PP water pipe shred in super sacks`. Bump `plasticos_material_profile` one patch. Do not insert catalog product rows. Do not rewrite the sixty existing rows `f6d7800c` changed. Do not bring back `phrase_note` or the sheet-note copy; those existed to carry the copied catalog rows.

3. NEED CO only, in the loader. A side whose address name is `NEED CO` is rejected as not a company. The other side of the line is still written. This is a party name, not a product and not a street label. Its own commit, its own test, version bump on `plasticos_transaction` only if this change is the one that touches that module after the rebase.

`classify()` stays phrase sheet, then catalog. A catalog-only Alternate still classifies through `normalize_erp_product`.

## Prove it, then publish

- Catalog products with a polymer that are absent from the phrase table are back, including the ten names that have `quality_tier`.
- `PLASTICOS_CI_TIER=pr_fast python3 ci/run_pr_fast_tests.py`. PR 663’s Pure Python job on `d879402a` exited 1; the retained log stops near 15% with no assertion, so this run names that failure before publication.
- `make pr` on `feat/worksheet-material-profiles` updates PR 663. The catalog runtime test must pass. Do not open a pull request against 667.

No production partner replay and no material-profile replay. Production still has the import from release `4a072264`.

## Build evidence (auto)

- detected_at: `2026-11-27T14:59:52Z`
- conversation_id: `cce104e1-38a4-4697-b7fa-e800a4d2ac6f`
- generation_id: `9270b796-d33b-48ae-98f0-1b1359a0cee5`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/cce104e1-38a4-4697-b7fa-e800a4d2ac6f/cce104e1-38a4-4697-b7fa-e800a4d2ac6f.jsonl`
- todos at build time:
- `drop-mixed-commit`: completed
- `rebuild-separate`: completed
- `prove-gates`: completed

