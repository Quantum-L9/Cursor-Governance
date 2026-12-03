---
name: Worksheet profile pictures
overview: Add a worksheet-to-profile receipt to the ERP material-profile import, then
  a second Production process that attaches at most five worksheet images to each
  profile those worksheets created.
todos:
- id: receipt
  content: Return profile-linked contribution rows from the loader and copy that receipt
    back on the Production import path
  status: completed
- id: picture-pass
  content: Add a separate command that gunzips DocumentImage blobs and attaches at
    most 5 images per receipt profile, newest worksheet first
  status: completed
- id: prove
  content: Prove the cap, gzip-to-image filter, ImageID idempotence, and that a second
    import matches existing profiles and still writes the receipt
  status: completed
- id: checklist
  content: Close the work only when the file whitelist, the new-file tree, and the
    completion checklist all hold
  status: completed
isProject: false
built: true
status: built
---

# Worksheet pictures on ERP material profiles

The profiles already on Production have no worksheet number and no pictures. A second process can attach pictures only from a receipt written when the profiles are created or matched. Odoo shows a picture only as an `ir.attachment` on `plasticos.material.profile` with an `image/*` type. The ERP gzip blobs are the bytes; they are not themselves viewable.

```mermaid
flowchart LR
  worksheets[ERP worksheets] --> loader[Material profile loader]
  loader --> profiles[Material profiles]
  loader --> receipt[Contribution receipt]
  documents[erp_Documents DocumentImage] --> pictures[Picture pass]
  receipt --> pictures
  pictures --> attachments[ir.attachment on the profile]
  attachments --> opportunity[Opportunity material copy]
  opportunity --> offer[Draft offer]
```

## Receipt

[`plasticos_transaction/models/erp_material_profile_loader.py`](plasticos_transaction/models/erp_material_profile_loader.py) already keeps each contribution as `worksheet/line/side` on the fold, then discards it. `run()` will also return one row per side that resolved to a profile:

- worksheet number, detail id, side (`in` or `out`)
- partner xmlid and profile id
- Alternate text
- worksheet order date

Rejected sides stay out of this list. [`load_erp_material_profiles_shell.py`](plasticos_transaction/scripts/load_erp_material_profiles_shell.py) writes that list when `ERP_PROFILE_RECEIPT_PATH` is set. The Production path in the Makefile copies the file back, the same way it copies the summary. The current line receipt (site names and product text, no profile id) stays as it is.

A receipt is true only for the loader that wrote it. Production is still on release `4a072264`, which does not return these rows. After this code is what Odoo.sh loads, one more `make import-erp-material-profiles` matches the profiles already stored and writes the receipt. It does not create a second profile for the same identity.

## Pictures

A separate command reads that receipt and `erp_Documents.dbo.DocumentImage`. Eligible rows are `RefType` `W` and `#` whose `RefID` is a worksheet in the receipt. `P`, `E`, and `B` are not attached. `Blob_Image` is gzip (`0x1F8B08`); the command decompresses it and keeps the file only when the bytes are an image.

Cap, per profile, at 5:

- Walk that profile's worksheets newest order date first.
- From each worksheet, take images newest `CreatedDT` first.
- Take at most one image from a worksheet until the profile has 5, so one busy worksheet does not fill the cap.
- A profile fed by only one worksheet takes the 5 newest images of that worksheet.

The same `ImageID` is not attached twice to one profile. The attachment description stores the `ImageID`. Partners, transactions, and existing opportunity materials are not changed. An opportunity material copies profile images only when it is created, so pictures added later do not appear on an opportunity material that already exists.

The local worksheet database (`cieTrade_SM`) does not contain `erp_Documents`. The picture command reads `Blob_Image` from a SQL server the operator names. If that database is not reachable, the command stops before creating any attachment. It does not read `/Users/ib-mac/Odoo-ERP-Files` and it does not write into the Odoo filestore by hand.

## Out of scope

- VanillaSoft pictures
- Putting images on `plasticos.transaction` or Enterprise Documents
- Copying new pictures onto opportunity materials and offers that already exist
- Raising the cap above 5
- Publishing or running the Production import from this plan
- The uncommitted phrase-sheet rows, the `plasticos_material_profile` `19.0.5.14.11` bump, and the driver signature-compatibility edit already on this branch

## File whitelist

A path not in this list is outside the plan. Stop and revise the plan before editing it.

Edit:

- [`plasticos_transaction/models/erp_material_profile_loader.py`](plasticos_transaction/models/erp_material_profile_loader.py) — return one contribution row per resolved side, including the profile id
- [`plasticos_transaction/scripts/load_erp_material_profiles_shell.py`](plasticos_transaction/scripts/load_erp_material_profiles_shell.py) — write that list when `ERP_PROFILE_RECEIPT_PATH` is set; leave the existing line receipt in place
- [`Makefile`](Makefile) — copy the contribution receipt back on the Production path, and add `import-erp-material-profile-images`
- [`plasticos_transaction/__manifest__.py`](plasticos_transaction/__manifest__.py) — bump the patch above `19.0.2.4.39` because the loader is runtime code
- [`plasticos_transaction/README.md`](plasticos_transaction/README.md) — set `module_version` to that same version
- [`tests/test_erp_worksheet_material_profiles.py`](tests/test_erp_worksheet_material_profiles.py) — receipt rows, driver write, and a second load that matches the stored profile
- [`tests/production-rehearsal/test_rehearsal_scripts.py`](tests/production-rehearsal/test_rehearsal_scripts.py) — only if the new copy-back or the new Make target breaks an existing recipe assertion

## New files

```text
plasticos_transaction/scripts/attach_erp_profile_images_shell.py
tests/test_erp_profile_images.py
```

`attach_erp_profile_images_shell.py` is the picture pass. It holds the worksheet order, the five-image cap, the gzip decompress, and the image check, and it creates the `ir.attachment` rows when run under `odoo-bin shell`. `tests/test_erp_profile_images.py` loads that file the same way the worksheet tests load the profile driver, with no Odoo runtime. No other new file.

## Completion checklist

- [ ] `git diff --name-only` and every untracked path for this work are inside the whitelist or the new-file tree
- [ ] `run()` returns worksheet number, detail id, side, partner xmlid, profile id, Alternate, and order date for each resolved side
- [ ] Rejected sides are absent from that list, and `line_receipt()` still returns site names and product text with no profile id
- [ ] The driver writes the contribution receipt only when `ERP_PROFILE_RECEIPT_PATH` is set
- [ ] The Production Make path copies that receipt back beside the summary
- [ ] A second load of the same identity updates or leaves the profile and still names its existing id; it does not create a second profile
- [ ] Eligible images are `RefType` `W` and `#` whose `RefID` is a worksheet on the receipt; `P`, `E`, and `B` are skipped
- [ ] A blob starting `0x1F8B08` is decompressed, and a result that is not an image is not attached
- [ ] Many worksheets for one profile contribute at most one image each, newest order date first, until 5
- [ ] One worksheet for one profile contributes its 5 newest images by `CreatedDT`
- [ ] The same `ImageID` is not attached twice; the attachment description stores that `ImageID`
- [ ] An unreachable `erp_Documents` creates zero attachments; the command does not read `/Users/ib-mac/Odoo-ERP-Files` and does not write the filestore by hand
- [ ] Partners, transactions, and existing opportunity materials are unchanged
- [ ] `plasticos_transaction` manifest `version` and README `module_version` are the same value and are above `19.0.2.4.39`
- [ ] `python3 -m pytest tests/test_erp_worksheet_material_profiles.py tests/test_erp_profile_images.py tests/production-rehearsal/test_rehearsal_scripts.py -q` passes
- [ ] `ruff check` and `ruff format --check` pass on the whitelist Python files

## Build evidence (auto)

- detected_at: `2026-11-26T17:53:32Z`
- conversation_id: `a17223ae-d5cb-4483-99da-f3a50d1a6412`
- generation_id: `1562b5c3-a8ea-409b-9327-9d8c8b8fcf02`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/a17223ae-d5cb-4483-99da-f3a50d1a6412/a17223ae-d5cb-4483-99da-f3a50d1a6412.jsonl`
- todos at build time:
- `receipt`: completed
- `picture-pass`: completed
- `prove`: completed
- `checklist`: completed

