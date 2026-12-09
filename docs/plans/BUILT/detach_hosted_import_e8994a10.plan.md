---
name: Detach hosted import
overview: Keep the cohort writer as it is. Applied `make import-erp` runs will survive
  an Odoo.sh SSH close by detaching `odoo-bin shell` on the host, and a later start
  will rejoin that job or clear a dead SQL bridge before opening another one.
todos:
- id: detach-shell
  content: Detach partners and commercial odoo-bin shell with setsid, a pid file,
    and a waiter that dies on SIGHUP without killing the child
  status: completed
- id: single-writer
  content: Rejoin a live import pid, and clear a dead 24330 bridge only when no import
    is running
  status: completed
- id: tests
  content: Cover detach vs foreground probe, and the live-pid / stale-bridge start
    rules
  status: completed
- id: witness-gate
  content: Read the phase2 witness and checkpoint before any new Production commercial
    permit
  status: completed
isProject: false
built: true
status: built
---

# Detach the hosted ERP import from SSH

The 200-worksheet commits already work. From 01:57Z to 02:24Z, [`.l9/pr/commercial-make.log`](.l9/pr/commercial-make.log) recorded a cohort about every two minutes, ending at 2,589 committed and 1,628 queued. The next line is `Connection closed by remote host` and `ERP import exit 255`. Odoo.sh closed the SSH session that *is* the import. This machine’s public address changed during the hour-long IP allow, which keepalive (`ServerAliveCountMax=720` in the [`Makefile`](Makefile) recipe) cannot survive.

```mermaid
flowchart LR
  localMake[local make import-erp]
  sshSession[SSH session]
  odooShell[odoo-bin shell]
  cohorts[cohort commits]
  localMake --> sshSession --> odooShell --> cohorts
  sshDrop[IP allow ends] -.->|kills today| sshSession
  sshDrop -.->|must not kill| odooShell
```

## Scope

Change only the applied `partners` and `commercial` modes of [`plasticos_partner_import/scripts/odoosh_import_erp.sh`](plasticos_partner_import/scripts/odoosh_import_erp.sh) and the `import-erp` recipe in [`Makefile`](Makefile). Probes stay foreground and still roll back. Material-profile and image recipes stay as they are. Do not change cohort size, credit deferral, or the checkpoint format in [`plasticos_transaction/models/native_document_import.py`](plasticos_transaction/models/native_document_import.py).

No manifest bump: this is the hosted launcher and the Makefile, not module runtime Python.

## 1. Detach the applied shell

In `odoosh_import_erp.sh`, for `partners` and `commercial` only:

- Start `odoo-bin shell` in a new session (`setsid`), stdin from `import_erp_shell.py`, stdout and stderr to the existing run log.
- Write the pid under `ERP_RUN_DIR`.
- The SSH script then waits on that pid so a connection that stays up still returns the import’s exit code.
- On SIGHUP, the waiter dies and the detached child keeps committing cohorts. Do not kill that pid from the Makefile `EXIT` trap.

A drop during the initial SQL load still fails that attempt, before or at permit consume. A drop after the payload is loaded leaves the cohort loop running. The local bridge ([`erp_hosted_sql_prepare`](Makefile), port 24330) is only required through that load; stopping it when the local recipe exits is acceptable after the floor line has been logged.

## 2. Do not start a second writer

Before `erp_hosted_sql_prepare` opens 24330:

- If a recorded import pid is alive, do not launch another shell and do not consume a permit. Tail the existing run log and hold the bridge only until that log shows the payload was loaded (`ERP worksheet floor` or `ERP partners already committed`).
- If no import is alive, remove a leftover `erp_sql_bridge.py remote` listener, then start the bridge. That is the `Address already in use` failure that blocked the restart after the probe’s listener survived its SSH session.

The existing advisory lock (`354721903`) remains the database-side guard.

## 3. Tests

Update the hosted-import fakes only where the launch contract changes. [`tests/test_import_targets.py`](tests/test_import_targets.py) can keep asserting `exec bash … odoosh_import_erp.sh`, because the detach happens inside that script.

Add a focused check that:

- `commercial` and `partners` start `odoo-bin shell` under `setsid` and record a pid.
- `probe-commercial` stays a foreground shell and does not write a pid.
- The Makefile bridge setup removes a dead remote listener and refuses to start when an import pid is alive.

## 4. Before the next Production resume

Read `plasticos_partner_import.production_phase2_witness` and the commercial checkpoint. The local watcher saw a non-empty phase2 value at 03:16Z and then stopped. `finish()` in [`import_erp_shell.py`](plasticos_partner_import/scripts/import_erp_shell.py) writes that key only after the run returns, so a later attempt may already have finished. Do not mint another commercial permit until that witness’s `final_status` and the checkpoint completed count are known.

The `.l9` supervisor stays out of the publication. Its exact session test (`=plasticos-commercial`) is already required; a prefix match on `plasticos-commercial-supervisor` is what left the 02:24Z drop unrestarted.

## Build evidence (auto)

- detected_at: `2026-12-04T11:36:51Z`
- conversation_id: `71d9d63a-e554-4c12-a4c4-78353194cc47`
- generation_id: `88a8e1f5-5f19-47fb-8ba9-4b9094528c5f`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/71d9d63a-e554-4c12-a4c4-78353194cc47/71d9d63a-e554-4c12-a4c4-78353194cc47.jsonl`
- todos at build time:
- `detach-shell`: completed
- `single-writer`: completed
- `tests`: completed
- `witness-gate`: completed
