---
name: Fold AR/AP clerks
overview: During the ERP partner import, AR/AP-only clerks and every carrier person
  fold into the commercial partner for their address. A carrier's extra postal address
  is its own partner, not a person child. No child is created for a folded contact.
todos:
- id: fold-arap-groups
  content: Fold AR/AP-only groups and every carrier person into the matching company
    or office partner; fill blank phone and email, keep differences in notes, and
    retire a stale child on replay. Extra carrier postal addresses stay separate partners.
  status: completed
- id: tests-and-docs
  content: Update contact-identity tests and the ERP mapping paragraph; bump plasticos_partner_import
    to 19.0.2.10.58.
  status: completed
isProject: false
built: true
status: built
---

# Fold AR/AP clerks into the company

Current Staging still creates a child `res.partner` for a full name such as `Paige Blevins; Jason Richards`. The AR/AP tag is applied later and does not remove that child. Only a weak title that is an accounting mailbox (`BILLING`, `ap@`) skips the child.

## Rule

Decide before `_import_person` in [`plasticos_partner_import/models/erp_import_service.py`](plasticos_partner_import/models/erp_import_service.py), using roles already on the source index (`_contact_roles`).

A grouped person is an AR/AP clerk when at least one role maps to `AR/AP` (`Collections`, `AR/AP`, `Billing`) and every other role is either that same tag or `RR`. `RR` does not keep the child. In the frozen extract, three contacts are `Collections` or `Billing` plus `RR`; those three fold. Then:

- Fill a blank company email from the clerk. Fill a blank company phone from the clerk's business phone. Do not skip these rows in `_fill_company_from_contact`. Never replace a phone or email the company already has, and do not change the company name.
- When the company phone or email is already filled and the clerk's value is different, append that clerk phone or email to the company notes (`res.partner.comment`) through the existing `_append_comment_evidence`. A paragraph already present is not written again, so a replay adds nothing. An address already in the company email, or the same phone, is not copied into the notes.
- Do not create a child, do not write `location_partner_ids`, and do not put the `ERP Contact Role / AR/AP` tag on the company.
- Add the `CT_ID`s to `omitted_contact_ids` so `_import_roles` skips those role rows (a counted skip, not an unresolved contact and not a NEEDS REVIEW anomaly).
- On replay, `_retire_stale_contact` removes the old `legacy_erp_contact_<CT_ID>` marker and archives the child after references move. Nothing is deleted.

Keep a child when any row of the group has no role, an unmapped role other than `RR`, or a role that maps to anything other than `AR/AP`. Dana Sky (Primary plus Collections) stays a person and keeps both tags. Lee Rivers (no role) stays a person. A contact whose only role is `RR` stays a person. The existing `BILLING` mailbox path is unchanged.

## Carriers

Role `D` is a carrier company. The contact person and the child are the same record, and that child is folded. Of 160 carriers, 146 have at least one person child (267 contact rows) and 14 have only the company. Folding those 267 rows removes the person children and writes their phone and email onto the partner for that address.

16 carriers have more than one postal address. Each of those addresses is its own `res.partner` (the company remit, or the other office the address import already stores). A carrier contact folds into the partner whose postal address matches its `Location`. A blank `Location` folds into the commercial company. No carrier person stays a child. The company name stays the company name. The phone, email, and notes rules are the same as for an AR/AP clerk.

```mermaid
flowchart TD
  row[Contact row grouped by name]
  roles{At least one AR/AP role and nothing else except RR}
  company[Fill blanks, keep differences in notes, omit the child]
  person[Create the child as today]
  row --> roles
  roles -->|yes| company
  roles -->|no| person
```

## Files

- [`plasticos_partner_import/models/erp_import_service.py`](plasticos_partner_import/models/erp_import_service.py) — fold AR/AP-only groups, and fold every Role `D` person into the company or the office partner that matches the contact address, before the `_import_person` loop.
- [`docs/erp_import_mapping.md`](docs/erp_import_mapping.md) — one paragraph in section 5 for the AR/AP clerk, and one for the carrier office split.
- [`plasticos_partner_import/__manifest__.py`](plasticos_partner_import/__manifest__.py) — bump `19.0.2.10.57` to `19.0.2.10.58`.
- [`tests/test_erp_contact_identity.py`](tests/test_erp_contact_identity.py) — a full-name AR/AP clerk produces no person, including `Collections` or `Billing` plus `RR`. A blank company phone or email is filled from the clerk. A company phone or email that is already set and differs is left in place, and the clerk value is appended once to `comment`. A replay archives a child created by an earlier shape and does not duplicate the note. A carrier person folds into the company, or into the separate office partner when the contact address is a different postal address. No carrier person child remains. The mailbox-holder case uses a mixed-role person as the single holder so an AR/AP-only name is no longer that holder. `test_sky_shape_folds_weak_rows_into_one_person_with_all_roles_and_sites` stays green because Dana has Primary plus Collections.

VanillaSoft address linking is out of scope. No new model and no new field.

## Build evidence (auto)

- detected_at: `2026-12-02T14:19:08Z`
- conversation_id: `fe951c21-4e02-46d0-9f74-b51a1ae49209`
- generation_id: `64cec7f1-6e13-4720-9b2d-537f1bdd703d`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/fe951c21-4e02-46d0-9f74-b51a1ae49209/fe951c21-4e02-46d0-9f74-b51a1ae49209.jsonl`
- todos at build time:
- `fold-arap-groups`: completed
- `tests-and-docs`: completed

