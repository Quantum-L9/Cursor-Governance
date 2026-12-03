---
name: Import cieTrade vendor bills
overview: Run make import-erp with no PARTNERS_ONLY so the commercial phase reads
  dbo.PO from cieTrade_SM, writes the draft orders and bills, and save that run's
  summary and census under docs/evidence. Do not patch the partners phase.
todos:
- id: preflight-commercial
  content: From the production worktree, confirm make import-erp selects commercial,
    the SQL relay reaches cieTrade_SM, and a new commercial permit accepts the committed
    partners witness.
  status: completed
- id: run-import-erp
  content: Run make import-erp with no PARTNERS_ONLY, attached, and do not reuse a
    consumed permit.
  status: completed
- id: read-evidence
  content: Copy this run's summary and census into docs/evidence and read those files.
    Ignore the 5 November census.
  status: completed
isProject: false
built: true
status: built
---

# Run make import-erp

`PARTNERS_ONLY=1` already committed the partners on Production. Do not patch that phase and do not run it again. The next command is bare `make import-erp`, which on the production Makefile selects `commercial`.

Run it from the worktree [ib-odoo-erp-production-pr](/Users/ib-mac/IB-Odoo_19%20(LOCAL)/ib-odoo-erp-production-pr). The main checkout Makefile still targets a local database.

## What the command writes

[odoosh_import_erp.sh](plasticos_partner_import/scripts/odoosh_import_erp.sh) unsets `ERP_PARTNERS_ONLY` and sets `ERP_REQUIRE_EMPTY=0`. The reader then loads `dbo.PO` through [22_po.sql](plasticos_partner_import/erp_extracted_data/22_po.sql), plus `PODetail`, `BuySell`, `Payables`, and `PayablesBatch`. [native_document_import.py](plasticos_transaction/models/native_document_import.py) writes draft sale orders and purchase orders, then draft customer invoices and vendor bills, and compiles a transaction when a sale order is confirmed.

Unchanged by design: no payments, no posted balances, no files. Material profiles and VanillaSoft stay later, separate commands.

## Before the run

- The SQL relay must be up. Production reaches the restored `cieTrade_SM` database through it. The last relay exited.
- A new unused permit, phase `commercial`. The partners witness is partial, so the permit must carry `accept_phase1_exceptions_digest` matching that witness. Do not reuse `erp-partners-20261123`, `erp-partners-20261123-2`, or the commercial permit file that was written and never consumed.
- No `PARTNERS_ONLY`, `ERP_PROBE`, `LIMIT`, `DRY`, or `PAYLOAD_ROOT`.

## Evidence

The Makefile copies the remote `summary.json` to `.l9/pr/import-erp-summary.json`. The payable census is the sibling `summary-census.json` and is not copied today; copy that sibling back before the remote work directory is removed.

Save both files under [docs/evidence](docs/evidence), dated for this run:

- `docs/evidence/2026-11-23-import-erp-summary.json`
- `docs/evidence/2026-11-23-import-erp-summary-census.json`

`.l9/pr/` stays the importer's scratch copy. The 5 November census already in that folder is not this result. Read the two files in `docs/evidence`.

A bill whose order link, prepay batch, or GL account still fails stays in that new census with its own reason. `source carries no order headers` in the new file means `dbo.PO` came back empty.

## Build evidence (auto)

- detected_at: `2026-11-23T21:32:30Z`
- conversation_id: `6d9ff6ca-08d0-44c7-87ed-f26718900801`
- generation_id: `2c646369-5e49-42b0-b1de-cdb7cee3b51b`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/6d9ff6ca-08d0-44c7-87ed-f26718900801/6d9ff6ca-08d0-44c7-87ed-f26718900801.jsonl`
- todos at build time:
- `preflight-commercial`: completed
- `run-import-erp`: completed
- `read-evidence`: completed

