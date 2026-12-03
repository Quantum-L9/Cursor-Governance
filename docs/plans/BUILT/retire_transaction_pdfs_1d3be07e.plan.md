---
name: Retire transaction PDFs
overview: Retire the ERP-DOCUMENT-RECOVERY-001 instruction that attached recovered
  worksheet files to plasticos.transaction. Keep the historical record and the approved
  picture importer. Do not add a replacement.
todos:
- id: supersede-docs
  content: Mark every still-active transaction-attachment instruction historical,
    including plan-graph sections 3 and 4 and the dry-run and test-evidence chapters,
    without changing counts or Documents AI and manager-review requirements.
  status: completed
- id: remove-extractors
  content: Delete both EXTRACT_BLOBS.ps1 files and note the removal in the extraction
    reconciliation.
  status: completed
- id: fence
  content: Add a small guard and regression tests for absent extractors, ERP Make
    targets, and material-profile-only image attachment. Do not scan the repo for
    three abandoned names.
  status: completed
isProject: false
built: true
status: built
---

# Retire worksheet PDFs on transactions

Reviewed against Staging `18707339`. The transaction writer was never added. Nothing in `plasticos_documents_native` matches a worksheet `RefID` to `plasticos.transaction`. The failed experiment still lives as instructions and two bulk extractors. The approved picture path is already [plasticos_transaction/scripts/attach_erp_profile_images_shell.py](plasticos_transaction/scripts/attach_erp_profile_images_shell.py), reached by `make import-erp-material-profile-images`. It reads `erp_Documents` directly and writes `ir.attachment` with `res_model` `plasticos.material.profile`. It does not use the PowerShell extractors. It rejects PDFs. That script, [plasticos_transaction/models/native_document_import.py](plasticos_transaction/models/native_document_import.py), and the ordinary Documents, BOL, invoice, and compliance flows stay as they are. No `plasticos_*` module changes and no version bump.

## Supersede the instructions

Add a short superseded banner, dated 2026-12-02, above the existing text. Do not edit historical counts, tables, or evidence.

- [docs/campaigns/_Document Blob Imports/ERP-DOCUMENT-RECOVERY-001/11_IMPORT_SCOPE.md](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/11_IMPORT_SCOPE.md) — the locked objective is retired. Recovered worksheet PDFs are not associated with `plasticos.transaction`. There is no replacement importer, migration, cron, or flag. Pictures At Loading go to the material profile through `make import-erp-material-profile-images`.
- [docs/campaigns/_Document Blob Imports/ERP-DOCUMENT-RECOVERY-001/09_OPERATOR_HANDOFF.md](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/09_OPERATOR_HANDOFF.md) and [docs/reports/evidence/blob-matching-to-transactions/BRIEF.md](docs/reports/evidence/blob-matching-to-transactions/BRIEF.md) — the same banner, so the handoff and the match census are not current orders.
- [docs/campaigns/_Document Blob Imports/ERP-DOCUMENT-RECOVERY-001/06_IMPORT_DRY_RUN.md](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/06_IMPORT_DRY_RUN.md) and [07_TEST_EVIDENCE.md](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/07_TEST_EVIDENCE.md) — mark the chapters historical. Their "current reading" lines still say every `W` and `#` image is eligible and that the target is one `plasticos.transaction`. The banner states that those sentences describe the abandoned objective. Leave the gate tables and counts unchanged.
- [docs/PlasticOS_Plan_Graph_11-09-26/31_POST_IMPORT_BLOBS_AND_DOCUMENT_AI.md](docs/PlasticOS_Plan_Graph_11-09-26/31_POST_IMPORT_BLOBS_AND_DOCUMENT_AI.md):
  - Section 2 — the steps that implement an importer onto the transaction are superseded. Census numbers stay.
  - Section 3 — "newly imported worksheet originals" is not an input. The Documents AI pilot stays, and it runs on documents that already exist: uploaded PDFs, BOLs, invoices, and compliance evidence.
  - Section 4 — the manager-review requirements stay. The acceptance witness is an existing flagged document, not a document imported by the retired recovery.
  - The closing Independent lanes paragraph — blob import is not an active lane. Accountant validation and a Documents AI pilot on existing originals do not wait on it.
- [docs/campaigns/_Document Blob Imports/ERP-DOCUMENT-RECOVERY-001/12_GO_LIVE_SOURCE_CHAIN.md](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/12_GO_LIVE_SOURCE_CHAIN.md) — keep the restore chain. `make import-erp` still reads the restored `erp_SM` database and does not open the `.bak`. Add one sentence that the document-image extractor is no longer part of go-live and that those files are not attached to transactions.

The inventory, crosswalk, census SQL, and the rest of the campaign markdown stay. Their counts are not recomputed.

## Remove the extractors

Delete these two bulk extractors. Git history keeps them. The image importer does not call them.

- [docs/campaigns/_Document Blob Imports/ERP-DOCUMENT-RECOVERY-001/EXTRACT_BLOBS.ps1](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/EXTRACT_BLOBS.ps1)
- [docs/campaigns/_Document Blob Imports/SQL 10-28-26/EXTRACT_BLOBS.ps1](docs/campaigns/_Document%20Blob%20Imports/SQL%2010-28-26/EXTRACT_BLOBS.ps1)

Leave `CENSUS_METADATA.sql`, `MANIFEST_METADATA.sql`, and `MANIFEST_RECOUNT.sql`. They query counts. They do not write files. Note in `05_EXTRACTION_RECONCILIATION.md` that the PowerShell extractor was removed from the tree on 2026-12-02.

## Fence

Do not scan tracked Python for `plasticos.erp.worksheet.image`, `erp_worksheet_image`, or `erp_worksheet_match`. That scan fails on the guard and on any test that quotes those names, and a renamed function walks past it.

Add `ci/check_worksheet_transaction_pdf_guard.py`, wired beside the pipeline_v2 guard in [Makefile](Makefile), [.pre-commit-config.yaml](.pre-commit-config.yaml), and [.github/workflows/ci.yml](.github/workflows/ci.yml). The checker looks at paths and Make recipes, not at every Python identifier:

- No tracked file is named `EXTRACT_BLOBS.ps1`. The guard file is not that name, so it cannot fail itself.
- The active ERP recipes `import-erp`, `import-erp-material-profiles`, `import-erp-material-profile-images`, and `import-vanillasoft` do not invoke `EXTRACT_BLOBS` or any other bulk recovered-PDF-to-transaction importer. `import-erp-material-profile-images` still calls only `attach_erp_profile_images_shell.py`.
- In that shell, the attachment write uses `res_model` `plasticos.material.profile`. The check reads that one script. It does not forbid `plasticos.document`, native orders, invoices, bills, BOLs, or any other legitimate attachment whose subject is `plasticos.transaction`.

The regression test calls those checker functions. A negative case passes an in-memory recipe string into the function. It does not write a forbidden snippet into a tracked Python file. The guard source and the test are excluded from any path walk by the rules above, not by a comment that hopes a substring scan will skip them.

Also run the existing [tests/test_erp_profile_images.py](tests/test_erp_profile_images.py). That file already proves PDF rejection, profile identity, and replay. Those tests must stay green. No Odoo module migration and no database cleanup.

## Build evidence (auto)

- detected_at: `2026-12-02T14:35:50Z`
- conversation_id: `fe951c21-4e02-46d0-9f74-b51a1ae49209`
- generation_id: `e27851a2-5224-41ae-b750-4cbb458081ae`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/fe951c21-4e02-46d0-9f74-b51a1ae49209/fe951c21-4e02-46d0-9f74-b51a1ae49209.jsonl`
- todos at build time:
- `supersede-docs`: completed
- `remove-extractors`: completed
- `fence`: completed

