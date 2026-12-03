---
name: Fold matching addresses
overview: Add a second gate in the ERP partner address import. The existing name and
  exact-street checks stay. The new gate makes one partner per distinct postal address,
  skips a USPS or sample address into the company notes, and a replay moves the old
  address marker and archives the leftover child.
todos:
- id: postal-fold
  content: Add a postal-match gate in front of site creation so one distinct address
    is one partner. Leave the existing name and exact-street checks unchanged.
  status: completed
- id: usps-notes
  content: Skip a Type that contains USPS, sample, or samples, and append its label
    and address to the company comment once
  status: completed
- id: replay-archive
  content: On replay, move the address marker to the company, move non-colliding material
    profiles (including direction), and archive the leftover child
  status: completed
- id: tests-version
  content: Cover one partner per address, a site only when the street differs, USPS
    and sample notes, and replay in test_c1_importer_sites.py and bump plasticos_partner_import
    to 19.0.2.10.50
  status: completed
isProject: false
built: true
status: built
---

# Fold matching ERP addresses

KW Plastics stays one company. Mondo Polymer keeps one site for the plant. Two labels at the same street are one partner. A USPS or sample address is not a partner; its text is appended to the company notes.

The change is an added check in [plasticos_partner_import/models/erp_import_service.py](plasticos_partner_import/models/erp_import_service.py) `_import_addresses`, immediately before a child partner is created. The checks that already decide a fold or a site stay. No new model and no new module.

## Keep the current gate

`_same_party_name` and `_is_other_street` stay as they are ([plasticos_partner_import/models/erp_import_service.py](plasticos_partner_import/models/erp_import_service.py) lines 366–410). A row the current checks already fold onto the company still folds. A row they already keep as a site, such as the F12 plant at a different street, still becomes a site. Those tests in [tests/test_c1_importer_sites.py](tests/test_c1_importer_sites.py) are not rewritten.

## Added gate, only before a child is created

The new check runs only on the path that is about to call `_create_location`. It does not replace the name check or the exact street check.

1. A `Type` that contains `USPS`, `sample`, or `samples`, ignoring case, does not become a partner. Append its label and street, city, and postal code to the company notes. `samples` is covered by `sample`.
2. Otherwise, compare the normalized street, city, and postal code. Comparison ignores case and punctuation and treats `Rd`/`Road` and `P.O. Box`/`PO Box` as the same. The label is not the signal.
   - The same address as the canonical remit (`_canonical_billing_id`) folds onto the company.
   - The same address as a site already kept for this company aliases to that one site. A second label does not create a second partner.
   - When every remaining address is that same postal address, the only partner is the company. A site is created only for an address that differs.
3. A postal address that matches neither the remit nor a site already kept calls `_create_location` exactly as it does today.

KW invoice and `DELIVERY ADDRESS` are both 279 Pike County Lake Rd, Troy, AL 36079, so they are one company and there is no site. The two USPS labels are notes, not partners. Mondo’s remit is PO Box 250 and its delivery is 27620 State Route 7, so the delivery is one site. A second label at 27620 State Route 7 aliases to that same site.

## USPS and sample mail

A `Type` that contains `USPS` or `sample` never creates a partner, even when the street differs. KW’s `USPS Priority Envelope` (PO Box 707) and `USPS shipping address` (1 Sanders Road) are this case, as is a label such as `Send Samples`. A PO Box that is the remit, such as Mondo’s invoice, is unchanged because its Type is `INVOICE`.

Append the label and the street, city, and postal code to the company `comment` with the existing `_append_comment_evidence` / `_comment_with_paragraph`. That appends one paragraph and does not write it again on replay. It does not replace notes already on the company.

## Replay of a partner an earlier run created

`_ensure_identity_marker` refuses to move a live `legacy_erp_address_<AddressID>`. A label that now shares the company's address, or a USPS or sample label, points its marker at the company. A label that shares a different address points its marker at that one site. Use the move already in `_alias_xmlid`, then archive the leftover child.

`_retire_superseded_partner` returns immediately unless the partner is a person, so it does not archive a site. The address fold needs the same retire for a child address: move what names it, then set `active` False. Do not delete it.

Material profiles follow the marker. Move `plasticos.material.profile` rows from the retired child onto the company before archiving, only when the model is installed. The duplicate check must include `direction`, because the real identity is partner + polymer + form + grade + direction ([plasticos_material_profile/models/material_profile.py](plasticos_material_profile/models/material_profile.py) lines 442–446). The current search in `_repoint_records` omits `direction`. A profile that would collide stays on the child, and the child stays visible.

## Tests and version

Leave the existing F12 tests as they are. Add cases in [tests/test_c1_importer_sites.py](tests/test_c1_importer_sites.py) for the new gate only:

- Two labels at the same street, city, and postal code, including `Rd` versus `Road`, are one company when no other street exists.
- Mondo's PO Box versus 27620 State Route 7 is one company and one site. A second label at 27620 State Route 7 is that same site.
- A `USPS` label and a label containing `sample` create no child and each append one notes paragraph; a second run does not append either again.
- An existing address marker on a leftover child moves to the one partner, the child is archived, and a non-colliding material profile moves with it.

Bump [plasticos_partner_import/__manifest__.py](plasticos_partner_import/__manifest__.py) from `19.0.2.10.49` by one patch. The README version hook rewrites `module_version` when that file is staged.

This change does not re-run the production partner import. A later production replay is a separate permit.

## Build evidence (auto)

- detected_at: `2026-11-27T03:05:39Z`
- conversation_id: `3faaf71a-aaf6-4a5b-b73e-6454eb3ad4f9`
- generation_id: `72288c19-fb87-4349-8098-7c85886ee6a2`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/3faaf71a-aaf6-4a5b-b73e-6454eb3ad4f9/3faaf71a-aaf6-4a5b-b73e-6454eb3ad4f9.jsonl`
- todos at build time:
- `postal-fold`: completed
- `usps-notes`: completed
- `replay-archive`: completed
- `tests-version`: completed

