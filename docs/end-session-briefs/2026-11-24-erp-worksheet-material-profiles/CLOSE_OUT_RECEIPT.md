# Session handoff — PR #1193

## Still to do

```text
publication: 1193
objective: Close campaign erp-worksheet-material-profiles-2026-11-24 on cryptoxdog/IB-Odoo_19: worksheet-sourced ERP material-profile loader, command centers in the Dashboards tile, one attachment viewer, Pipeline and Web Leads tiles.
status: Twelve pull requests are on Staging (eleven merged by the CTO on the operator's instruction, #647 by the operator); combined tree passed the Odoo 19 Enterprise fixture; three pool agents archived with nothing unpushed.
published: none
completed: none
not completed: none
blocked: none
decisions: none
conflicts: none
human actions: none
next actions:
  - Operator: install Admin dashboard, Operations dashboard and Export once on the existing database.
  - Operator: browser check of tiles, command centers, attachment viewer and reasoning panel on the Odoo.sh staging build.
  - Operator: run the ERP import and the material-profile loader against the restored ERP database (dry run on the verified test clone, then applied, then replay).
  - IB-Odoo_19: make runtime-bootstrap provide pgvector as the nightly Enterprise job does.
  - IB-Odoo_19 issues #650 (matching on company profiles) and #661 (relocate the loader).
open questions: none
risks: none
verification: none
```

## Environment friction (Cursor-Governance)

```text
environment friction: none
blockers: none
degraded bootstrap: none
workarounds: none
governance actions: none
```
