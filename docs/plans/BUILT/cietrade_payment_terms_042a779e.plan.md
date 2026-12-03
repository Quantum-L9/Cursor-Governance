---
name: cieTrade payment terms
overview: Add Net 10 and Wire Against Docs, rename Prepaid to Prepayment, and map
  the other cieTrade spellings onto those records without a second copy.
todos:
- id: seed-terms
  content: Add Net 10 and Wire Against Docs, and rename Prepaid to Prepayment in payment_terms.xml,
    keeping the existing xml id.
  status: completed
- id: rename-migrate
  content: Add a plasticos_accounting post-migrate that renames the installed Prepaid
    row to Prepayment, and bump that module to 19.0.1.6.4.
  status: completed
- id: update-map
  content: Update PAYMENT_TERM_NAME_BY_ERP and the native-orders test, then bump plasticos_partner_import
    one PATCH.
  status: completed
isProject: false
built: true
status: built
---

# cieTrade payment terms

The partner import looks up `account.payment.term` by exact name and never creates one. The census lines `named 'Net 10'` and `named 'Prepayment'` are the cieTrade words. Those names are not in [plasticos_accounting/data/payment_terms.xml](plasticos_accounting/data/payment_terms.xml). The current map in [plasticos_partner_import/erp/mapping.py](plasticos_partner_import/erp/mapping.py) sends them to different records (`Net 10` → `15 Days`, `Prepayment` → `Prepaid`).

The importer reads `CounterParty.TermsCode` only. Distinct codes in the frozen extract, and what happens to each:

- Already seeded, leave them: `Net 15`, `Net 30`, `Net 45`, `Net 60`, `COD`. Blank and `NULL` are not terms.
- Rename, do not add a second record: `Prepaid` becomes `Prepayment`. Keep xml id `plasticos_payment_term_prepaid`.
- Add only these two, copying the existing line shape (100 percent, `delay_type` `days_after`): `Net 10` (10 days) and `Wire Against Docs` (0 days).
- Do not add these. Map them in `PAYMENT_TERM_NAME_BY_ERP`: `Net 14` → `Net 15`, `Net 20` → `Net 30`, `N 25` → `Net 30`, `Due on receipt` → `COD`, `Wire On Documents` → `Wire Against Docs`.
- Keep the aliases that are the same term already seeded: `N45` → `Net 45`, `50% Prepayment` → `50% Down / 50% Net 30`, `1% 10 Net 30` and `1% Net10` → `1/10 Net 30`.
- Drop the aliases whose target name will now exist: `Prepayment`, `Net 10`, `Wire Against Docs`. A name absent from the map is looked up as written. `Due on receipt` moves from `Immediate Payment` to `COD`.

After the update, [plasticos_accounting/data/payment_terms.xml](plasticos_accounting/data/payment_terms.xml) holds these 12 names:

- Net 10
- Net 15
- Net 30
- Net 45
- Net 60
- 2/10 Net 30
- 1/10 Net 30
- 1/15 Net 45
- COD
- Prepayment
- Wire Against Docs
- 50% Down / 50% Net 30

`Terms` has five phrases the importer does not read (`50% Prepay/50% Against Docs`, `Cash Against Docs`, `1% Net 10`, `Wire Transfer`, `2% N10`). They stay out of this change.

The payment-term file is `noupdate="1"`, so editing the `Prepaid` name does not change a database that already has that xml id. New xml ids are inserted on upgrade. A `plasticos_accounting` post-migrate renames the existing `Prepaid` row to `Prepayment` on `plasticos_payment_term_prepaid` and does not insert a second term.

Bump `plasticos_accounting` from `19.0.1.6.3` to `19.0.1.6.4` and `plasticos_partner_import` one PATCH from the version on the branch being edited (`19.0.2.10.47` on `fix/erp-imports-on-production`). Update each README `module_version`. Update `test_erp_payment_term_names_alias_onto_installed_terms` in [tests/test_erp_native_orders.py](tests/test_erp_native_orders.py) to the new map. Do not touch the unrelated `prepaid` selection on `plasticos.offer`.

Do not re-run the Production import and do not upgrade Production in this change. The records are what the next partner replay will match.

## Build evidence (auto)

- detected_at: `2026-11-23T21:04:48Z`
- conversation_id: `56d64e5c-ace1-4224-bf45-6d4d5cd849d7`
- generation_id: `2ca5ba97-0d53-43be-a50f-75b161ea5711`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/56d64e5c-ace1-4224-bf45-6d4d5cd849d7/56d64e5c-ace1-4224-bf45-6d4d5cd849d7.jsonl`
- todos at build time:
- `seed-terms`: completed
- `rename-migrate`: completed
- `update-map`: completed

