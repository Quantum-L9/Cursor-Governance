---
name: Refresh hand-authored config
overview: Bring the hand-authored config files in line with the current addon tree,
  filetree.md, and the repo index. Leave the Docker server config and the pinned test-fixture
  name unchanged.
todos:
- id: fix-install-order
  content: Move plasticos_partner_import before plasticos_security_base in odoo_module_order.yaml
    and mirror the full list in CUSTOM_DEFAULT
  status: completed
- id: refresh-readme-overlay
  content: Drop deleted modules from readme_config.yaml, add the 13 missing addons,
    and rewrite stale purpose and summary lines from current manifests
  status: completed
- id: prove-census
  content: Run the dashboard and export order tests plus a census check that overlay
    keys, CUSTOM_DEFAULT, and dependency order match the tree
  status: completed
isProject: false
built: true
status: built
---

# Refresh hand-authored config

Census authority is the live addon tree, [filetree.md](filetree.md), and [docs/reports/repo-index/odoo_module_dependencies.txt](docs/reports/repo-index/odoo_module_dependencies.txt). Those inventories were just regenerated. Do not edit them. Do not re-query Odoo.sh for `docker_enterprise_modules`: that list is still the 2026-03-27 production snapshot, and every Enterprise module named by a current PlasticOS `depends` (`documents`, `documents_account`, `account_invoice_extract`, `ai`, `ai_documents`, `web_map`, `contacts_enterprise`, `spreadsheet_dashboard`, `crm_enterprise`) is already on it. `web_hierarchy` is community and stays off that list.

## Leave unchanged

- [config/odoo.conf](config/odoo.conf) matches Compose for database, port, user, addons path, `without_demo`, and `list_db`. Worker and memory limits live on the Compose command, not in this file.
- [config/test_env_fixture.conf](config/test_env_fixture.conf) still names `odoo_test_tpl_ee_c9e8a81f52f23680`, the pin in `scripts/test_env.sh` and the nightly workflow.

## Install order

[config/odoo_module_order.yaml](config/odoo_module_order.yaml) `default_install_order` already names the 30 installable roster modules. Exclusions for `plasticos_dev_tools`, `plasticos_website`, `plasticos_odoo_standard_apps`, `plasticos_semantic_kernel`, and the three deleted engines match the tree. Confirm `plasticos_website` `installable` from its manifest before touching that exclusion (the file is present in the index; a direct read was denied here).

One sequence is not topological. [plasticos_security_base/__manifest__.py](plasticos_security_base/__manifest__.py) depends on `plasticos_partner_import`, but the yaml lists security base first and the comment says partner import comes after CRM bridge. Move `plasticos_partner_import` to immediately before `plasticos_security_base`. Its own dependencies (`plasticos_base`, `plasticos_facility_profile`, `plasticos_intake`) are already earlier. Update the two comments. Copy that same list into `CUSTOM_DEFAULT` in [scripts/get_odoo_module_order.py](scripts/get_odoo_module_order.py), which is missing `plasticos_screen_views` and `plasticos_documents_ai` and repeats the old partner-import position. That list is the fallback [tests/test_dashboard_modules_auto_install.py](tests/test_dashboard_modules_auto_install.py) executes.

This reorder is not an append. `scripts/test_env.sh` refuses a non-append change to an already admitted fixture. Do not run `make test-env-rebuild`. The next smoke that needs the fixture stops until an operator rebuilds it.

## README overlay

[config/subsystems/readme_config.yaml](config/subsystems/readme_config.yaml) is the stale file. Replace the `Generated: 2026-02-20` stamp with a short hand-authored header: this file is an overlay the README generator reads, not a projection.

Remove deleted keys `plasticos_buyer_match_engine` and `plasticos_inference_engine`.

Add the thirteen modules present in the index and absent here, using each manifest `summary` as `summary` and a one-line `purpose` taken from that summary (no new claims): `plasticos_admin_dashboard`, `plasticos_commission`, `plasticos_crm_bridge`, `plasticos_crm_sync`, `plasticos_documents_ai`, `plasticos_export`, `plasticos_gate`, `plasticos_odoo_standard_apps`, `plasticos_ops_dashboard`, `plasticos_order_lines`, `plasticos_screen_views`, `plasticos_semantic_kernel`, `plasticos_website`. Keep the existing tier words (`core`, `foundation`, `domain`, `analytics`, `automation`, `compliance`, `integration`, `dev`).

Rewrite purpose and summary that still describe retired behavior:

- `plasticos_matching` — Gate-mediated match runs, not a local buyer-intake engine
- `plasticos_enrichment` — Gate-mediated partner enrichment; local crawl is retired
- `plasticos_partner_import` — deterministic SQL import; the CSV import UI is retired
- `plasticos_geolocalize` — geocode partners on create and write, plus the nightly backfill
- `plasticos_intake_normalizer` — schema-driven L9 packet assembly
- `plasticos_web_leads` — AI triage of inbound web leads
- `plasticos_offer` — offer lifecycle from match to deal
- `plasticos_documents_native` — Enterprise Documents bridge

Do not regenerate module READMEs. Handwritten pages (`auto_generated: false`) stay as they are. Do not edit `AGENTS.md`. No module version bump: nothing under `plasticos_*` runtime changes.

## Proof

- `pytest tests/test_dashboard_modules_auto_install.py tests/test_export_auto_install.py`
- A direct comparison: README overlay keys equal `plasticos_*/__manifest__.py` directories; `CUSTOM_DEFAULT` equals `default_install_order`; every PlasticOS `depends` of a roster module appears earlier in that list.
- `ruff check` and `ruff format` on the order script.

Publication, only after that proof: one scoped commit, then `PR_STACK=auto PR_REMEDIATE=0 make pr`, and the PR URL.

## Build evidence (auto)

- detected_at: `2026-11-25T16:47:52Z`
- conversation_id: `2a534ab0-1b89-40e5-9662-f3b4f01fdc5d`
- generation_id: `36d9571e-0d16-4771-a742-73cdf48a1594`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/2a534ab0-1b89-40e5-9662-f3b4f01fdc5d/2a534ab0-1b89-40e5-9662-f3b4f01fdc5d.jsonl`
- todos at build time:
- `fix-install-order`: completed
- `refresh-readme-overlay`: completed
- `prove-census`: completed

