---
name: Material profile import
overview: Probe Production, mint one fresh erp_material_profiles permit bound to the accepted partner exceptions digest, then run the canonical material-profile import and verify its end-of-run commit and contribution receipt before calling the phase done.
todos:
  - id: probe
    content: Probe Production erp_material_profiles with the existing SQL bridge and confirm identity, release, and the accepted partner exceptions digest
    status: pending
  - id: permit
    content: Write one fresh erp_material_profiles permit from the probe fingerprint and that digest
    status: pending
  - id: import
    content: Run make import-erp-material-profiles on Production with no DRY or LIMIT, streamed in Terminal.app
    status: pending
  - id: verify
    content: Verify the database witness, receipt, and commit witness agree, then copy them to docs/evidence
    status: pending
isProject: false
---

# Material profile import

Run the existing Production recipes. Do not change the loader, reopen ERP or CRM, import documents, or start pictures.

The profile loader commits once at the end. An SSH drop before that commit rolls the profiles back. The permit is consumed and committed earlier, inside `_consume` in [plasticos_partner_import/scripts/import_erp_shell.py](plasticos_partner_import/scripts/import_erp_shell.py), before any profile write. That is why completion is the database witness plus the copied receipt, not the process still being alive. No detach change: a code change would need publication and a Production promotion before this run, and this order excludes new development.

```mermaid
sequenceDiagram
    participant Make
    participant Gate
    participant Loader
    Make->>Gate: bind source fingerprint
    Gate->>Gate: consume permit and commit
    Make->>Loader: load every in-scope worksheet
    Loader->>Gate: finish witness with profiles
    Gate->>Gate: one commit of profiles and witness
    Make->>Make: write receipt and receipt-commit.json
```

## Scope before any write

The authorized population is already in the loader, not `ERP_WORKSHEET_FLOOR`. [plasticos_transaction/models/erp_material_profile_loader.py](plasticos_transaction/models/erp_material_profile_loader.py) keeps a worksheet when `OrderDt` is on or after `2023-01-01` and `status` is not `X`, then reads every line of those worksheets. Unset `LIMIT` is that full set. Production refuses `DRY` and `LIMIT`. Do not pass `ERP_WORKSHEET_FLOOR`: the profile recipe does not read it, and the probe fingerprints the full `BuySell`, `WKSDetail`, and `Address` tables. The permit must bind that same unfiltered fingerprint.

Before the permit is written, the probe must show:

- phase `erp_material_profiles`
- database `cryptoxdog-ib-odoo-19-production-43247336`, uuid `1a1f736e-ef22-11f1-82b4-3ad1bc229393`
- release `b6f84038961e50b0f5317706ee0dcd2b97df2954`, checkout clean
- phase-1 witness `partial`, exceptions digest `5d008cf9468d6df1e4552f73ca423c1f120b37689f21d80bdb304c16e3c34d9b`

Stop if any of those differ. Do not read or change the commercial witness.

## 1. Probe

Same SQL settings as the commercial finalization: `ERP_SQL_SERVER=127.0.0.1`, port `14330`, database `cieTrade_SM`, user `erp_reader`, driver `pymssql`, password from `~/.l9/erp-proof/reader.pw`. Unset `TEST_ENV_VERIFIED_CLONE`, `DRY`, `LIMIT`, and `ERP_WORKSHEET_FLOOR`. The Makefile bridges loopback to the host.

Stream it in Terminal.app with `caffeinate -ims`, tee to `.l9/pr/material-profiles-production.log`:

```bash
make import-erp IMPORT_TARGET=production ERP_PROBE=erp_material_profiles
```

The recipe writes `.l9/pr/import-erp-probe-material-profiles-summary.json`. If SSH times out, stop and report the public IPv4 from `curl -4`. Do not retry against a filtered address.

## 2. Permit

Write one new file, `.l9/pr/permit-erp-material-profiles-b6f84038-<utc>.json`, from the probe template. Phase `erp_material_profiles`. `source_fingerprint` is the probe aggregate, not the commercial fingerprint. `accept_phase1_exceptions_digest` is the digest above. `approved_by` is `ib@scrapmanagement.com`. `expires_at` is 23 hours ahead. Do not reuse a consumed commercial permit.

## 3. Import

Same SQL environment, still no `DRY` or `LIMIT`:

```bash
make import-erp-material-profiles IMPORT_TARGET=production \
  ERP_PRODUCTION_PERMIT="$PERMIT_PATH"
```

Leave the report and receipt on the recipe defaults the picture phase reads:

- `.l9/pr/import-erp-material-profiles-summary.json`
- `.l9/pr/import-erp-material-profiles-receipt.json`
- `.l9/pr/import-erp-material-profiles-receipt-commit.json`

The log line `worksheets in scope` is the population actually loaded. It must be the full in-scope set, with no `selected of` cap.

## 4. Verify the commit before calling it done

Exit 0 is not enough. All three must agree:

- the local commit witness `receipt_sha256` matches the fingerprint of the local receipt
- Production `ir.config_parameter` key `plasticos_partner_import.production_material_profiles_witness` names this permit, this database uuid, `final_status` `success` or `partial`, and the same `receipt_sha256`
- the summary counts are the committed run (`records_created`, `records_updated`, `records_unchanged`, `records_rejected`)

Copy the probe, permit, summary, receipt, and commit witness into `docs/evidence/`. Leave the `.l9/pr` receipt and witness in place. Do not commit them.

Before the import writes the receipt, `ERP_DOCUMENTS_SOURCE_NAME` must be the worksheet dataset `DBName`. The repository constant is `ERP_SM`. Confirm it from the document table when that database is already attached. Do not restore or import documents. Set the confirmed name in the import environment so the receipt records it.

Receipt identity is `receipt_fingerprint` in [plasticos_partner_import/erp/production_permit.py](plasticos_partner_import/erp/production_permit.py), not a hand-rolled digest.

If the Terminal session dies, reconnect and confirm the previous loader has terminated before concluding rollback or issuing another permit. A live `odoo-bin shell` holding `plasticos_transaction.erp_material_profile_load` is still the same run.

- Witness present and receipt files present: verify with `receipt_fingerprint`. Do not rerun.
- Witness present and receipt files missing: recover `receipt.json` and `receipt-commit.json` from the remote `erp-profiles-*` directory. Do not rerun.
- Loader terminated, witness absent, and the permit key consumed: the profiles rolled back. Re-probe, mint a new permit, and rerun the full population.
- Do not declare the phase complete until the witness, the receipt, and `receipt_fingerprint` agree.

Pictures stay the next phase. They need this receipt and this witness. Do not start them in this run.
