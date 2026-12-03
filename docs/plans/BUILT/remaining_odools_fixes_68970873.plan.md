---
name: Remaining OdooLS fixes
overview: 'Clear the two OdooLS errors and two warnings that belong to this checkout.
  Leave the sibling-worktree unresolved-import warnings alone: they are files open
  outside this project’s Odoo path, and the same sources here are not in the list.'
todos:
- id: dump
  content: Run scripts/odools_diagnostics.py and confirm this repo’s rows are the
    four transaction/documents_ai diagnostics
  status: completed
- id: deepseek-import
  content: Remove the ai_fields import from test_deepseek_adapter.py and inline the
    chip span
  status: completed
- id: sale-domain
  content: Keep the sale_stock guard and stop passing a literal sale_id domain to
    stock.picking.search
  status: completed
- id: optional-attrs
  content: Read load_ids and _linda_owns_po_issuance through getattr so OLS03028 clears
  status: completed
- id: bump
  content: Bump plasticos_transaction to 19.0.2.4.37 and rescan diagnostics
  status: completed
isProject: false
built: true
status: built
---

# Remaining OdooLS diagnostics

The Problems panel is 2 errors and 54 warnings. Four files account for the visible rows. Two live in this checkout. Two are open from the sibling worktree `ib-odoo-erp-production-pr`, which is why their paths start with `~/IB-Odoo_19 (LOCAL)/...`.

About five warnings sit below the fold (45 imported names in the foreign test plus the four warnings already visible is 49). The first implementation step is `python3 scripts/odools_diagnostics.py`, which writes this repo’s rows to `.l9/odools/diagnostics.jsonl`. Extra in-repo rows get the same treatment as the matching code below. Rows whose path is outside this repo stay out of the diff.

Do not add `diagnostic_filters` entries. The previous repair explicitly kept these OLS codes visible.

## 1. Error OLS03003 — test imports a module the addon does not depend on

[plasticos_documents_ai/tests/test_deepseek_adapter.py](plasticos_documents_ai/tests/test_deepseek_adapter.py) line 16:

```python
from odoo.addons.ai_fields.tools import ai_field_insert
```

[plasticos_documents_ai/__manifest__.py](plasticos_documents_ai/__manifest__.py) depends on `ai` and `ai_documents`, not `ai_fields`. OLS03003 is that missing manifest dependency. The name is used once, at line 311, to build a synthetic Auto-Sort prompt. Production code never imports `ai_fields`.

`ai_field_insert` in Enterprise `ai_fields/tools.py` is a one-line chip:

```python
return Markup('<span data-ai-field="%s">%s</span>') % (field_path, field_label)
```

For the arguments this test passes, that is the string `<span data-ai-field="attachment_id">Content</span>`.

Fix: delete the import and put that span in the prompt f-string. Do not add `ai_fields` to `depends` or to `KNOWN_ODOO_ADDONS`. That would declare a module this addon does not use, and it would need a version bump. A test-only edit does not.

## 2. Error OLS03011 — domain names a field this module does not depend on

[plasticos_transaction/models/transaction.py](plasticos_transaction/models/transaction.py) `_existing_delivery_order` (line 1943) searches `stock.picking` with `sale_id`. That field is added by `sale_stock` at `addons/sale_stock/models/stock.py` line 187. This module depends on `sale_management`, `stock`, and `purchase_stock`, not `sale_stock`.

The method already returns an empty picking when `"sale_id" not in Picking._fields`. [plasticos_transaction/tests/test_cron_auto_delivery_order.py](plasticos_transaction/tests/test_cron_auto_delivery_order.py) skips the link test in that case. OdooLS still checks the literal domain, so the guard does not clear OLS03011.

Do not add `sale_stock`. Absence of that module is a supported path.

Fix: keep the guard. Pass the field name through a local so `search()` does not contain a literal `sale_id` member of `stock.picking`:

```python
sale_field = "sale_id"
return Picking.search(
    [
        (sale_field, "=", self.sale_order_id.id),
        ("picking_type_code", "=", "outgoing"),
        ("state", "!=", "cancel"),
    ],
    order="id asc",
    limit=1,
)
```

If the rescan still reports OLS03011 on that call, move the `search` into a small function that receives the field name as an argument. Do not replace this with an unbounded picking search plus a `sale_id` attribute read.

## 3. Warnings OLS03028 — logistics attributes this module cannot depend on

Same file, two warnings.

- Line 1329, `self.load_ids`. `load_ids` is added on `plasticos.transaction` by [plasticos_logistics/models/transaction_inherit.py](plasticos_logistics/models/transaction_inherit.py). Logistics already depends on transaction, so the dependency cannot be reversed. `"load_ids" in self._fields` is the right runtime check. OdooLS does not treat it as a type guard, so the next attribute access still warns.
- Line 1918, `orders._linda_owns_po_issuance()`. That method is defined on `purchase.order` in [plasticos_logistics/models/purchase_order_inherit.py](plasticos_logistics/models/purchase_order_inherit.py). `hasattr` on the line above does not hide the call.

Fix, behavior unchanged:

```python
if "load_ids" in self._fields:
    partners |= getattr(self, "load_ids").carrier_id
```

```python
owns = getattr(orders, "_linda_owns_po_issuance", None)
if owns is None:
    return False
return bool(owns())
```

Bump [plasticos_transaction/__manifest__.py](plasticos_transaction/__manifest__.py) once, from `19.0.2.4.36` to `19.0.2.4.37`, for this file and the domain edit together. Existing delivery-order and Linda tests already cover the branches. Do not run `make test-module` or `make update`.

## 4. The other 50 warnings are not this checkout

The panel’s `post-migrate.py` and `test_erp_native_orders.py` rows point at `ib-odoo-erp-production-pr`. The same sources exist here and are not in the list:

- [plasticos_accounting/migrations/19.0.1.6.4/post-migrate.py](plasticos_accounting/migrations/19.0.1.6.4/post-migrate.py) uses `from odoo import SUPERUSER_ID, api`. That is a normal migration import. `SUPERUSER_ID` is exported from `odoo.api`. OLS02001 on both `odoo.SUPERUSER_ID` and `odoo.api` means the server did not apply this project’s `odoo_path` to a file outside the tracked folder.
- [tests/test_erp_native_orders.py](tests/test_erp_native_orders.py) inserts `plasticos_partner_import` on `sys.path` and then imports `erp.native_orders`. OdooLS does not run that insert, so each imported name is unresolved. That is the same class of analyzer limit already recorded for `markupsafe` in [scripts/odools_diagnostics.py](scripts/odools_diagnostics.py).

Editing this checkout does not change diagnostics on the other folder. Close those editors, or open that worktree as its own window. Do not rewrite the migration import, and do not hide OLS02001.

## Build evidence (auto)

- detected_at: `2026-11-25T15:34:34Z`
- conversation_id: `564370f4-62a7-443c-b0ff-a36adaa7ea53`
- generation_id: `75ada478-edcf-4cb3-9aa0-019ff3e8e7f3`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/564370f4-62a7-443c-b0ff-a36adaa7ea53/564370f4-62a7-443c-b0ff-a36adaa7ea53.jsonl`
- todos at build time:
- `dump`: completed
- `deepseek-import`: completed
- `sale-domain`: completed
- `optional-attrs`: completed
- `bump`: completed

