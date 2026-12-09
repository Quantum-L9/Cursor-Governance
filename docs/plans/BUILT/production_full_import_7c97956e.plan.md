---
name: Production Full Import
overview: Run the authorized Production import through the existing Makefile targets,
  in order, with fresh one-use permits and no code changes. Completion is the image-attachment
  phase’s own result, with counts taken from the drivers’ summaries.
todos:
- id: preflight
  content: Resolve SQL login without printing it, confirm cie-sql-proof databases,
    and confirm the Production checkout is clean and matches the local drivers.
  status: completed
- id: install
  content: Run make install-modules IMPORT_TARGET=production and accept only exit
    0.
  status: completed
- id: partners
  content: Probe erp_partners, write a fresh one-use permit, run PARTNERS_ONLY=1,
    and require a committed witness before continuing.
  status: completed
- id: commercial
  content: Probe erp_commercial, write a fresh permit, run the full commercial import,
    and record transaction, sale, and purchase counts.
  status: cancelled
- id: crm
  content: Run the repository VanillaSoft cohort with confirm and no session cap,
    then the 2019 rolling window only if call history is still short.
  status: cancelled
- id: profiles
  content: Probe and import the full material-profile population and keep the receipt
    plus its commit witness.
  status: cancelled
- id: images
  content: Probe the receipt, classify with DeepSeek, attach qualifying pictures,
    and report counts only after this phase exits.
  status: cancelled
isProject: false
built: true
status: built
---

# Production full data import

This is the live Production import. It is not a rehearsal, a dry run, a limited slice, or a code change. `/gmp` authorized the work; it does not publish it. There is no source edit, so execution does not run `gmp` finalize, `make pr`, merge, or deploy.

Authority for the sequence is the current Makefile (`IMPORT_TARGET`, 2026-11-30) and the drivers it already calls. [INVARIANTS.md](INVARIANTS.md) `POS-INV-04` and `POS-INV-20` apply: replay must not duplicate, and a phase is complete only when that phase’s own witness or summary says so. `POS-INV-14` stays in the commercial driver: GL `50300` and `50600` are already excluded in [plasticos_partner_import/erp/native_orders.py](plasticos_partner_import/erp/native_orders.py) and in [scripts/install_modules_shell.py](scripts/install_modules_shell.py). No extra flag is set.

## What is already resolved

- Production SSH is `ODOO_SH_PRODUCTION_SSH` in `.env.local`. The Makefile derives the database as `cryptoxdog-ib-odoo-19-production-<build id>` and refuses a staging host. The build id is read at runtime and is not hardcoded.
- `TEST_ENV_VERIFIED_CLONE` is unset, so the hosted path is eligible.
- DeepSeek is `DEEPSEEK_API_KEY` in `.env`. `make` exports it. It is never printed. The image driver also accepts the Odoo parameter `ai.deepseek_key`.
- Contact export: [plasticos_crm_sync/Vanillasoft-Scrap-Management.csv](plasticos_crm_sync/Vanillasoft-Scrap-Management.csv). Crosswalk: [plasticos_crm_sync/data/approved_contact_crosswalk.csv](plasticos_crm_sync/data/approved_contact_crosswalk.csv), loaded by the driver.
- SQL evidence: container `cie-sql-proof` is listening on `127.0.0.1:14330`. The hosted recipe opens its own bridge to that loopback (`ERP_SQL_BRIDGE_PORT` 24330). Prior imports use database `erp_SM`, user `erp_reader`, driver `pymssql`. Document bytes use database `erp_Documents` and `DBName` `ERP_SM`, which are the image driver’s defaults.
- `ERP_SQL_*` and `VANILLASOFT_API_KEY` are not in `.env`, `.env.local`, or this shell. The SQL password is never written into the repo. VanillaSoft production may already hold the key in `plasticos_crm_sync.vanillasoft_api_key`.

## Preflight, before any write

1. Load `ERP_SQL_SERVER=127.0.0.1`, `ERP_SQL_PORT=14330`, `ERP_SQL_DATABASE=erp_SM`, `ERP_SQL_USER=erp_reader`, `ERP_SQL_DRIVER=pymssql`, and the existing password into the `make` process only. Confirm `erp_SM` and `erp_Documents` are on that server. If the password cannot be resolved from the operator environment already used for this container, stop. Do not invent a login and do not print the password.
2. Read-only SSH to the Production host from `.env.local`. Record `HEAD` and that the addon checkout is clean. A dirty checkout makes every permit refuse (`release_clean`). Stop if it is dirty. Do not commit or push to clean it.
3. The Makefile copies local driver scripts. Those scripts must match the Production checkout. If they differ, stop. Do not upload a newer driver by hand.
4. Read existing phase witnesses from the first partners probe. A committed `success` or `partial` witness for this database is that phase’s resume point. A consumed permit with no witness is a stop, not a second permit.

## Phase 0 — prepare Production

`make install-modules IMPORT_TARGET=production`

The target installs the host roster, then verifies. Exit 10 reapplies only the accounting seed, and only when that company has no journal entries. Exit 0 is the gate. GL `50300` and `50600` stay out of the seed.

## Phase 1 — partners

Probe, then one fresh permit, then the applied run:

```bash
make import-erp IMPORT_TARGET=production ERP_PROBE=erp_partners
make import-erp IMPORT_TARGET=production PARTNERS_ONLY=1 ERP_PRODUCTION_PERMIT="$PARTNERS_PERMIT"
```

The probe writes `.l9/pr/import-erp-probe-partners-summary.json` and prints `permit_template`. The permit file is written under `.l9/pr/` with a new id, `odoo_stage=production`, the probe’s `database_name`, `database_uuid`, `release_sha`, and `source_fingerprint`, and `expires_at` inside 24 hours. `approved_by` is this operator authorization.

The partners mode keeps the empty-target guard. `ERP_REQUIRE_EMPTY=0` is refused for this permit. If Production already has business partners and no committed partners witness, stop. Do not cleanse or rebuild.

Committed means the partners summary `final_status` is `success` or `partial`, the phase-1 witness exists, and the process exits 0. Open exceptions are reported. They are not accepted: a later commercial permit will not carry `accept_phase1_exceptions_digest` unless that digest is already the committed witness and this run is only resuming an already-accepted phase. A new partial partners result stops before commercial.

## Phase 2 — commercial

```bash
make import-erp IMPORT_TARGET=production ERP_PROBE=erp_commercial
make import-erp IMPORT_TARGET=production ERP_PRODUCTION_PERMIT="$COMMERCIAL_PERMIT"
```

The hosted `commercial` mode sets `ERP_REQUIRE_EMPTY=0` itself and requires the partners witness. No `LIMIT`, `DRY`, `LAYER`, or payload root. The summary’s transaction, sale, and purchase buckets are the counts. Rejected rows and unresolved references stay in that summary.

## Phase 3 — VanillaSoft

Repository cohort, no session cap. This is the historical cohort the current driver builds from the export plus the packaged crosswalk. It is not the frozen 4,876-id census, and the driver refuses combining the two.

```bash
make import-vanillasoft IMPORT_TARGET=production \
  VANILLASOFT_CONTACT_EXPORT=plasticos_crm_sync/Vanillasoft-Scrap-Management.csv \
  VANILLASOFT_HISTORY_CHECKPOINT=.l9/pr/vanillasoft-production-ledger.jsonl \
  VANILLASOFT_PRODUCTION_CONFIRM=1
```

`VANILLASOFT_PRODUCTION_CONFIRM=1` mints and consumes the one-use `crm_history` permit. Do not also pass a permit file. `VANILLASOFT_HISTORY_MAX_IDS` stays unset. An existing production ledger is resumed; a staging ledger is not opened. The cohort requires the partners witness and imported ERP contacts.

Admitted non-crosswalk contacts pull their call history inside `upsert_contact_external_id`. Crosswalk `YES` rows bind to the ERP person and do not create calls. If the cohort summary shows that call history is still short of the export, run one separate rolling-window import. Do not combine it with the export or a census:

```bash
make import-vanillasoft IMPORT_TARGET=production \
  VANILLASOFT_CALL_FLOOR=2019-01-01T00:00:00Z
```

`2019-01-01T00:00:00Z` is the floor the driver itself names. No `MAX_IDS`, no confirm, no permit. If the API key parameter is empty and `VANILLASOFT_API_KEY` is not in the process environment, stop. Do not print the key.

## Phase 4 — material profiles

```bash
make import-erp IMPORT_TARGET=production ERP_PROBE=erp_material_profiles
make import-erp-material-profiles IMPORT_TARGET=production \
  ERP_PRODUCTION_PERMIT="$PROFILES_PERMIT"
```

Unset `LIMIT` and `DRY` (both are refused on Production). The recipe copies the contribution receipt to `.l9/pr/import-erp-material-profiles-receipt.json` and the commit witness to `.l9/pr/import-erp-material-profiles-receipt-commit.json`. Both files must be present before pictures. The permit is for phase `erp_material_profiles` only.

## Phase 5 — classify and attach pictures

This phase is required before any completion claim. It is the paid DeepSeek run.

```bash
make import-erp IMPORT_TARGET=production \
  ERP_PROBE=erp_material_profile_images \
  ERP_PROFILE_RECEIPT_PATH=.l9/pr/import-erp-material-profiles-receipt.json

make import-erp-material-profile-images IMPORT_TARGET=production \
  ERP_PRODUCTION_PERMIT="$IMAGES_PERMIT" \
  ERP_PROFILE_RECEIPT_PATH=.l9/pr/import-erp-material-profiles-receipt.json \
  ERP_DOCUMENTS_DATABASE=erp_Documents \
  ERP_DOCUMENTS_SOURCE_NAME=ERP_SM
```

The images permit binds the receipt SHA-256 from the probe, not a table fingerprint. The probe must say the committed profile run names that receipt. Bytes are read from `erp_Documents.dbo.DocumentImage` through the same SQL bridge. An existing classification cache at `.l9/pr/import-erp-material-profile-images-summary-classifications.json` is reused. Caps stay at 2 pictures per worksheet and 5 per profile. If the receipt’s `DBName` is not `ERP_SM`, the driver stops and lists the values present. That list is the evidence; the name is not guessed a second time.

Attached means `attachments_created` in `.l9/pr/import-erp-material-profile-images-summary.json` and the process exit 0. Zero attachments with a non-zero exit is a reported failure, not completion.

## Stop and resume

Stop on a non-zero exit, a permit refusal, a dirty Production checkout, a missing SQL login, an empty-target refusal, a new partners exception that commercial will not accept, or a document-database mismatch. Do not retry an applied phase with a second permit when the first was consumed and no witness was committed.

Each `make` stays in one attached shell. SSH keepalive is the recipe’s own (`ServerAliveInterval=30`, `ServerAliveCountMax=720`). A killed shell is not success. The next step re-reads the witness before doing anything else.

## Report

After phase 5 only, report the summary counts for partners, contacts, transactions, sales orders, purchase orders, CRM leads, historical activities, material profiles, and attached images, plus rejected rows and outstanding exceptions. Name the Production database, the release SHA the permits bound, each summary path, and any phase that did not run. Do not call the import complete from an earlier phase.

## Build evidence (auto)

- detected_at: `2026-12-03T20:25:00Z`
- conversation_id: `71d9d63a-e554-4c12-a4c4-78353194cc47`
- generation_id: `2151a68f-88b0-443d-8f34-daa4bf11307a`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/71d9d63a-e554-4c12-a4c4-78353194cc47/71d9d63a-e554-4c12-a4c4-78353194cc47.jsonl`
- todos at build time:
- `preflight`: completed
- `install`: completed
- `partners`: completed
- `commercial`: cancelled
- `crm`: cancelled
- `profiles`: cancelled
- `images`: cancelled
