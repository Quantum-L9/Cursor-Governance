---
name: Profile picture import
overview: "The extracted originals are on this Mac in Google Drive, complete and checksum-verified, but they have no Pictures At Loading names. Approving this plan authorizes one explicit substitution: keep every existing selection rule, and let the vision gate choose among verified worksheet images because DocName is empty in the source. Originals stay outside Odoo; only small JPEGs are attached, through the existing importer."
todos:
  - id: file-source
    content: Add a checksum-bound file source and sips derivative step to the existing picture shell and Make target, leaving SQL as the fallback.
    status: pending
  - id: resume
    content: Flush the classification cache per image, commit attachments in batches, and allow the same images permit to resume until the phase witness is written.
    status: pending
  - id: tests-bump
    content: Update the file-source contract tests and bump plasticos_transaction.
    status: pending
  - id: publish
    content: Run the local tests, publish with make pr, remediate, and merge into Staging. Do not run the production import.
    status: pending
isProject: false
---

# Material profile pictures — discovery and the smallest change

Approving this plan approves one eligibility substitution: `DocName` PAL matching cannot be applied, because the source does not contain those names. Every other existing rule stays. If that substitution is not accepted, stop. Do not invent PAL names, and do not import.

## 1. Confirmed image source

The usable originals are the decoded extract at:

`/Users/ib-mac/Library/CloudStorage/GoogleDrive-ib@scrapmanagement.com/My Drive/ERP Blobs Restored/decoded`

- 111,009 files, extension counts identical to [`/Users/ib-mac/Odoo-ERP-Files/journal.csv`](/Users/ib-mac/Odoo-ERP-Files/journal.csv) (111,010 rows: 111,009 `ok`, 1 `not_gzip`).
- A 223-file sample had allocated disk blocks and was not a cloud placeholder. Eight receipt images were hashed in full: size and SHA-256 matched `DecodedBytes` / `DecodedSha256`. They are decoded originals (sample edges 320×240 through 2016×1512), not thumbnails.
- Journal SHA-256: `df855e95ea4878834e411907e45a497f3740bc606a8491051e77969b2c0d0988`.
- Identity: ImageID, RefID, RefType, FileExt, CreatedDT, checksums, status. No `DBName` column. The receipt’s `document_source_name` is `ERP_SM`, which is the dataset this journal was extracted from.

`/Users/ib-mac/Odoo-ERP-Files/decoded` is a partial local copy: 28,086 files, 10.48 GiB, and **0 of the 7,273** receipt-worksheet images. Do not use it.

`/Users/ib-mac/Dropbox/Material Pics` is a different library. Sampled files are 0-byte placeholders and are not named by ImageID.

The October 3 `.bak` in `Odoo-ERP-Files` is the ERP database, not the document images.

## 2. Metadata completeness

[`journal.csv`](/Users/ib-mac/Odoo-ERP-Files/journal.csv) has no `DocName` or `DocType`. Filenames are `{ImageID}.{ext}` only.

The live `erp_Documents` census recorded in [docs/campaigns/_Document Blob Imports/ERP-DOCUMENT-RECOVERY-001/10_MANIFEST_RECONCILIATION.md](docs/campaigns/_Document%20Blob%20Imports/ERP-DOCUMENT-RECOVERY-001/10_MANIFEST_RECONCILIATION.md) found **18 rows with DocName**, all RefType `#`, name `Container`. No `~PAL_<n>` names. The raw `3.rpt` is not on disk. `.env.local` has no ERP SQL target, so this discovery did not re-query cieTrade.

Missing, and not recoverable from the extract: DocName, DocType, and any PAL token. Worksheet association is present and exact (`RefID` + RefType `W`/`#`).

## 3. Pictures At Loading

[plasticos_transaction/scripts/attach_erp_profile_images_shell.py](plasticos_transaction/scripts/attach_erp_profile_images_shell.py) keeps a picture only when `pal_number(DocName)` matches (`~PAL_2.JPG`; `PALLET` and `~PL_` do not). With blank DocName, that function rejects every worksheet image. Running the importer as it stands would attach nothing.

Approved substitution, and the only eligibility change:

- Candidate: journal `ok`, RefType `W` or `#`, extension jpg/jpeg/png/gif/webp, worksheet on the committed receipt, file present, SHA-256 equals `DecodedSha256`.
- HEIC (132) and TIFF (5) on single-material worksheets stay out. The importer already rejects them. No new decoder.
- Unchanged after that: DeepSeek `deepseek-flash` / `pal-stage-v2`; eligible only for `full_doors_open` or `three_quarter`, material visible, clarity at least 3; rank unchanged; 2 per worksheet; 5 per profile; multi-material worksheets excluded; partner and material identity checks; `erp-document-image:<DBName>:<ImageID>` marker; duplicate skip.

Provenance stays the original ImageID and `ERP_SM`, even though the stored bytes are a derivative.

## 4. Coverage against the committed receipt

Receipt [`.l9/pr/import-erp-material-profiles-receipt.json`](.l9/pr/import-erp-material-profiles-receipt.json) canonical SHA-256 is `0a2fe8d9e061d5ec403dde8ad69ca18caac7aad93e42471f5265c1893a36dc29`. Witness matches. `document_source_name` is `ERP_SM`. Counts match the committed run (3,834 worksheets in scope, 4,684 lines, 7,088 created, 1,171 updated, 11 unchanged, 1,098 rejected). Do not edit this file.

- 3,794 distinct worksheets and 1,868 profiles are named by contributions.
- 1,338 of those worksheets have at least one image in the journal: **7,273 images, 6.56 GiB, all 7,273 files present on the Drive extract**.
- 349 worksheets are multi-material and stay excluded.
- 1,216 single-material worksheets have images, touching **875 profiles**.
- On those single-material worksheets: 6,430 jpg/jpeg/png/gif/webp images (5.86 GiB) can be classified; 132 HEIC and 5 TIFF cannot.
- Cap ceiling if every visited worksheet yields two eligible pictures: **2,482 attachment rows** across those 875 profiles (101 profiles can reach 1, 436 reach 2, 34 reach 3, 113 reach 4, 191 reach 5). Real attachments will be lower after the vision gate. This is not “five pictures on every profile.”

## 5. What the importer already does, and the gaps

Already in [attach_erp_profile_images_shell.py](plasticos_transaction/scripts/attach_erp_profile_images_shell.py) and the `import-erp-material-profile-images` recipe:

- Receipt binding, partner/material checks, caps, ranking, classification cache key `DBName:ImageID:model:prompt`, advisory lock, production permit for phase `erp_material_profile_images`, marker duplicate prevention.
- Bytes come from SQL `Blob_Image`. Gzip is decoded in memory. `image_no_postprocess` stores those exact bytes. Tests in [tests/test_erp_profile_images.py](tests/test_erp_profile_images.py) forbid reading `Odoo-ERP-Files` and forbid image bytes touching a file.

Gaps relative to this phase:

- No file source. SQL is mandatory (`ERP_SQL_SERVER` / `ERP_SQL_DATABASE`, then `erp_Documents`).
- No resize. Originals would be stored in full.
- Classification cache is written once, at process end, on the Odoo.sh work directory, and copied back only if the SSH session survives.
- All attachments are created in one transaction and committed once, after classification of everything the planner examined.
- The permit is consumed and committed before any attachment. A drop after that and before `finish` spends the permit and keeps zero pictures.
- `sheets.decoded` retains every examined image until the end. Examining the 5.86 GiB set that way would exhaust memory. The production home volume is only 6.2 GiB, so uploading the originals would also fill the disk.

## 6. Smallest code change

Keep `make import-erp-material-profile-images` and the same shell script. No second importer.

- Add a file source selected only when `ERP_PROFILE_IMAGES_ROOT` and `ERP_PROFILE_IMAGES_JOURNAL` are set. Bind the journal by the SHA-256 above and require `ERP_SM`. Metadata (`ImageID`, `RefID`, `RefType`, `CreatedDT`) comes from the journal. Bytes come from `{ImageID}.{ext}` after the checksum check. SQL remains the path when those variables are unset, so existing unit tests keep their injected fetch.
- Optimize on the Mac, before upload, with `sips` (already on this Mac). Do not add a package. Write derivatives outside the original folder and outside the repo. Never modify an original.
- Derivative contract: JPEG, longest side at most 1,600, no upscale, aspect ratio kept, orientation applied, metadata stripped, target 100–200 KB, hard maximum 300 KB. An image already smaller than 1,600 stays at its size. If a frame cannot stay visually usable at 300 KB, skip it and record it. Do not attach the original to meet the cap.
- Upload only derivatives into the existing Odoo.sh work directory. The shell classifies and attaches those bytes. `image_no_postprocess` stays on, so Odoo does not resize them again. Marker and description still use the original ImageID.
- Update the one test that currently forbids reading extracted files, so it enforces the new contract: no hardcoded path, originals unchanged, filestore written only by `ir.attachment.create`.
- Bump `plasticos_transaction` because its runtime script changes.

## 7. Storage

Measured on production `cryptoxdog-ib-odoo-19-production-43247336` over SSH, read-only:

- PostgreSQL database: **275 MB** (remote `PGHOST`, not the filestore disk).
- Filestore: **15 MB** on `/home/odoo` (6.2 GiB volume, **5.8 GiB free**). 599 attachments, **16 MB**, none on `plasticos.material.profile`.
- `backup.daily` is a different mount (1.4 TB, 773 GB free). A filestore addition is what later backups copy. No separate backup quota was visible.

Estimates, persistent disk, not RAM:

- Originals for the classifiable set: **5.86 GiB**. They do not fit on the 6.2 GiB home volume and must not be uploaded.
- Worst case under the caps and the 300 KB hard limit: **2,482 rows × 300 KB ≈ 727 MiB** of attachment rows. Odoo stores one filestore object per checksum, so an in-profile and out-profile copy of the same derivative share one file. Unique bytes are at most about **2 × 1,216 × 300 KB ≈ 711 MiB**.
- Free after that worst case: about **5.1 GiB** on the home volume, and backup space is not the constraint. The import fits. It does not fit if originals are stored.

Target 100–200 KB would land nearer 240–480 MiB if every cap slot fills. Vision will fill fewer slots.

## 8. Interruption and resume

Odoo.sh SSH is not a place to hold hours of unpaid-back classification.

- Flush the classification cache with an atomic replace after each new verdict, and copy it back to the Mac on a schedule during the run, not only at exit. A rerun passes the same cache in, as the recipe already can.
- Commit attachment batches (one profile, or about 20 rows) so a drop keeps committed `ir.attachment` rows. Resume reads those markers and does not attach or classify them again.
- Consume the permit in the same transaction as the first committed batch. A drop before that leaves the permit unused. A later invocation of the same permit, same receipt fingerprint, with no completed images witness, continues. A second permit is not required. A finished witness still refuses a replay that would duplicate.
- Hold only the current derivative in memory. Do not retain the worksheet’s original bytes.
- Success is `attachments_created` in the copied-back summary, exit 0, and the images-phase witness. A launched process is not success.

## 9. Production commands (after Staging is promoted; not part of discovery)

Permit binding print, no writes:

```bash
make import-erp ERP_PROBE=erp_material_profile_images IMPORT_TARGET=production \
  ERP_PROFILE_RECEIPT_PATH=.l9/pr/import-erp-material-profiles-receipt.json
```

Import, after the operator writes the one-use images permit:

```bash
make import-erp-material-profile-images IMPORT_TARGET=production \
  ERP_PROFILE_IMAGES_ROOT="/Users/ib-mac/Library/CloudStorage/GoogleDrive-ib@scrapmanagement.com/My Drive/ERP Blobs Restored/decoded" \
  ERP_PROFILE_IMAGES_JOURNAL="/Users/ib-mac/Odoo-ERP-Files/journal.csv" \
  ERP_PROFILE_RECEIPT_PATH=.l9/pr/import-erp-material-profiles-receipt.json \
  ERP_PRODUCTION_PERMIT=<permit-file>
```

No `DRY`, no `LIMIT`. The operator runs the production import. Implementation work stops at merge into `Staging`.

## 10. Blocker

The only blocker is the missing PAL metadata. Approval of this plan is the approval to select by the vision gate instead of `DocName`. Nothing else blocks a storage-safe import: files, checksums, worksheet keys, receipt, and free disk are sufficient.

## Implementation order once approved

1. File source + checksum bind in the existing shell script; optimizer via `sips`; batch commit, incremental cache, permit resume.
2. Adjust the file-source tests and bump `plasticos_transaction`.
3. `make test` for the touched tests. No ad hoc Odoo runtime test.
4. Publish with `make pr`, remediate, merge into `Staging`.
5. Stop. Production promotion and the permit stay with the operator.
