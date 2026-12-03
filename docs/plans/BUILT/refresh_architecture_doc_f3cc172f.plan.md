---
name: Refresh architecture doc
overview: Update only ARCHITECTURE.md so the module map, UI placement, and the logistics,
  documents, AI, and web-leads descriptions match the current addons. Leave the filetree,
  repo indexes, and the already-committed config refresh untouched.
todos:
- id: refresh-module-map
  content: Update the layer diagram and module index in ARCHITECTURE.md for the six
    missing addons and the documents/logistics roles
  status: completed
- id: refresh-placement
  content: Correct AI, web-leads, Dashboards placement, install-order pointer, and
    the Export section; leave historical diary sections
  status: completed
isProject: false
built: true
status: built
---

# Refresh ARCHITECTURE.md only

Edit [ARCHITECTURE.md](ARCHITECTURE.md) in place. It is `managed` in [ops/config/root-file-protection.json](ops/config/root-file-protection.json), so a rewrite of the living sections is allowed. Do not touch `filetree.md`, `docs/reports/repo-index/`, or `config/`. The install-order refresh is already `e44858f4` on `docs/refresh-hand-authored-config` and is not on this branch; read that commit as the placement source and do not merge or edit it.

Leave the dated 2026-02-25 stabilization diary (sections A–I) and the 2026-11-13 orphan-cleanup correction as history.

## What is wrong

The index titled "28 Odoo Modules" stops at the old roster. The tree now has 34 `plasticos_*` directories. These six are absent from the index and the layer diagram:

- `plasticos_screen_views` — auto-install; Contacts map and hierarchy, Web Leads list plus calendar, pivot, graph, map, and activity. Depends on `plasticos_web_leads`.
- `plasticos_crm_sync` — auto-install; VanillaSoft sync, after `plasticos_crm_bridge`.
- `plasticos_documents_ai` — installable, `auto_install: False`. DeepSeek Flash adapter for Enterprise Documents Auto-Sort. Depends on `plasticos_documents_native`, `ai`, and `ai_documents`. Installing it sends nothing.
- `plasticos_ops_dashboard` — auto-install Operations Workbench. Depends on documents, native documents, logistics, claims, and commission.
- `plasticos_export` — `19.0.1.3.5`, auto-install, with booking, allocation, and shipment models and menus. The closing section still says the PR #474 scaffold has no models and that models arrive in S5B.
- `plasticos_semantic_kernel` — installable, `auto_install: False`, not on the default install path.

`plasticos_website` and `plasticos_dev_tools` stay `installable: False`.

Other living claims that are no longer true:

- `plasticos_documents_native` is the Enterprise Documents bridge and `auto_install: True`. It is not the AI auto-sort addon. That is `plasticos_documents_ai`.
- `plasticos_documents` also depends on `plasticos_logistics`.
- `plasticos_logistics` also depends on `purchase`, `purchase_stock`, `base_setup`, `base_automation`, and `spreadsheet_dashboard`.
- Admin, Sales, Logistics, and Operations open under Odoo's Dashboards menu (`spreadsheet_dashboard.spreadsheet_dashboard_menu_root`). The architecture file never says that.
- The nine-step install list (base, material profile, facility, intake, matching, gate, logistics, transaction, documents) is not the roster order. `e44858f4` puts `plasticos_partner_import` before `plasticos_security_base`, `plasticos_screen_views` immediately after `plasticos_web_leads`, `plasticos_documents_ai` as an explicit install, and the two dashboards plus Export as auto-install.
- The AI section names only `plasticos_web_leads` and a Cognito-to-HOT/COLD path. Web-lead triage stays that local Phase 1 path. The commercial pursuit owner is the native `crm.lead` opportunity (`plasticos_crm_bridge`), and screen placement is `plasticos_screen_views`. Documents AI is a separate, explicit addon.

## Edits

- Layer diagram and the module index: add the six modules with layer, install posture, and one-line role. Retitle the count. Mark `documents_native` as the Enterprise bridge and `documents_ai` as the explicit Auto-Sort adapter.
- Dependency blurbs for logistics and documents: match the current `depends` lists. Do not copy entire manifests.
- AI section: keep the web-lead triage description, name the opportunity handoff and the screen-views placement, and add `plasticos_documents_ai` as a separate explicit path.
- Deployment install list: replace the nine names with a pointer to `config/odoo_module_order.yaml` and the four placement facts from `e44858f4` above. Do not paste the full YAML.
- Export section: describe the current addon (`19.0.1.3.5`, auto-install, booking, allocation, shipment, and the depends list). Delete the "no models yet / S5B" claim.
- Add one short Dashboards placement paragraph for Admin Command Center, Sales, Logistics (Control Tower and Logistics Dashboard), and Operations Workbench.
- Footer: set the document date to 2026-11-25. Leave the February diary and the 2026-11-13 correction in place.

No commit unless you ask for one.

## Build evidence (auto)

- detected_at: `2026-11-25T16:52:19Z`
- conversation_id: `bfde0371-9f68-4fdd-8a3e-b878a79cf3a1`
- generation_id: `dbe172f0-8ef5-4743-bb4d-4b9fd881ed10`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1.jsonl`
- todos at build time:
- `refresh-module-map`: completed
- `refresh-placement`: completed

