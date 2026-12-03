---
name: Profile limit and product fallback
overview: Blank worksheet Alternates will classify from the ERP product name (Grade.Description),
  and `make import-erp-material-profiles` will accept `LIMIT` so a clone can run the
  newest worksheets only.
todos:
- id: product-fallback
  content: Project Grade.Description and classify it when Alternate is blank
  status: completed
- id: limit-flag
  content: Add LIMIT to the material-profile make target, driver, and loader; refuse
    it on production
  status: completed
- id: tests-docs
  content: Update D3 and source-column tests, add limit tests, bump both module versions,
    and record the contract
  status: completed
isProject: false
built: true
status: built
---

# Product fallback and a worksheet LIMIT

`make import-erp-material-profiles` already classifies Alternate (`InvoiceDesc`) through the phrase sheet, then the ERP product catalog. A blank Alternate is rejected in [`line_material`](plasticos_transaction/models/erp_material_profile_loader.py) before `GradeID` is read. That is what [`test_d3_a_blank_alternate_is_rejected_and_the_product_is_not_a_fallback`](tests/test_erp_worksheet_material_profiles.py) locks in. An Alternate that is present and does not classify stays rejected; this change does not use the product as a second guess for those lines.

`GradeID` is a code (`10032`), not catalog text. The product name is `Grade.Description` (`HDPE Pallets` for that code). The catalog and phrase sheet already key on that name.

## Product fallback

In [`16_wksdetail.sql`](plasticos_partner_import/erp_extracted_data/16_wksdetail.sql), `LEFT JOIN dbo.Grade` on `GradeID` and project `RTRIM(Grade.Description) AS GradeDescription` beside `GradeID`. A missing grade keeps the line. The loader still reads only `BuySell`, `WKSDetail`, and `Address`. A frozen-grid row with no `GradeDescription` key is a blank product.

In `line_material`:

- Alternate text present: classify it exactly as today.
- Alternate blank and `GradeDescription` present: run that text through the same path (not-a-material check, phrase sheet, then `normalize_erp_product`). The profile note is that product text.
- Both blank: still `blank alternate`.
- Product text with no polymer: `material not classified`, and the product text is listed.

Update the D3 test so a blank Alternate with `GradeDescription` "HDPE Pallets" classifies, and a blank Alternate with no product text still rejects. Update the column-order assertion in [`tests/test_erp_source_layer.py`](tests/test_erp_source_layer.py).

## LIMIT

Same contract as [`erp/limits.py`](plasticos_partner_import/erp/limits.py): `LIMIT=50` is the newest 50 in-scope worksheets; `LIMIT=25%` is the newest quarter; anything else is refused before a read or a write. Unset `LIMIT` stays the full in-scope set (order date on or after 2023-01-01, status not `X`). No pinned worksheet.

[`scoped_lines`](plasticos_transaction/models/erp_material_profile_loader.py) keeps the newest slice, then walks it oldest-first so folding is unchanged. The report keeps `worksheets_in_scope` as the full in-scope count and adds `worksheets_selected`.

Makefile ([`import-erp-material-profiles`](Makefile)): `ERP_PROFILE_LIMIT ?= $(LIMIT)`, forwarded as `ERP_PROFILE_LIMIT` on the Docker clone and the local runtime. The Odoo.sh production path exits 2 when `LIMIT` is set, and the shell driver refuses it again before the production permit is opened, so a partial run cannot consume a permit. `DRY=1` still rolls back, and only on a verified clone.

Test command on that clone:

```bash
make import-erp-material-profiles DRY=1 LIMIT=50 ERP_SQL_SERVER=host ERP_SQL_DATABASE=db
```

## Versions and the written contract

Bump [`plasticos_partner_import`](plasticos_partner_import/__manifest__.py) and [`plasticos_transaction`](plasticos_transaction/__manifest__.py). The projection change changes the permit source fingerprint; a permit written against the old script will not match.

Append a dated correction to [`AGENTS.md`](AGENTS.md). Update the command comment, the loader and shell docstrings, the transaction README, [`docs/erp_import_mapping.md`](docs/erp_import_mapping.md) section 11, and the D3 note in the campaign README. Do not rewrite the historical D3 decision row.

## Build evidence (auto)

- detected_at: `2026-11-25T16:25:27Z`
- conversation_id: `2a534ab0-1b89-40e5-9662-f3b4f01fdc5d`
- generation_id: `4b7dfc82-4019-47d7-8968-f2e5d3dae397`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/2a534ab0-1b89-40e5-9662-f3b4f01fdc5d/2a534ab0-1b89-40e5-9662-f3b4f01fdc5d.jsonl`
- todos at build time:
- `product-fallback`: completed
- `limit-flag`: completed
- `tests-docs`: completed

