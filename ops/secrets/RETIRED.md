# Capability broker — RETIRED (never shipped)

**Retired:** 2026-08-29
**Why:** `broker.quantumaipartners.com` has no DNS. Hosted surfaces issue no
broker-verifiable identity. Every brokered capability (`sonar.read_issues`,
`semgrep.appsec_scan`, `graphiti.query`) reported DEGRADED. The experiment
scored Cursor sessions with Claude cloud probes.

## What to use instead

| Need | Path |
|---|---|
| Graphiti (Cursor) | Canonical memory control plane over stdio (`ops/memory`, `python -m ops.memory.cli`); the provider client is a C11 tombstone |
| Graphiti (adapters) | `${GRAPHITI_MCP_URL}` in MCP templates |
| Sonar on a model surface | `sonar_fetch.py` uses `SONAR_TOKEN` when the operator environment already carries it (never exported by ops/secrets); public read otherwise |
| Sonar as a human | `DirectTransport` + operator `SONAR_TOKEN` |
| Infisical | Agents bind a name in-process with `capability_bind.py` (skill `l9-secrets`); raw export stays operator-only (`hydrate_infisical.py`) |

## Nothing remains in-tree

The broker implementation, its client, identity handler, probe, archived
deployment configurations, tests and make targets were removed on 2026-12-22
(CG-LEGACY-RETIREMENT-01). There is no flag that brings the plane back.
Receipt: `reports/legacy-retirement/retirement-receipt.json`. The removed files
are recoverable from the Git revision recorded there.

What stays is the active secret plane: Infisical binding
(`capability_bind.py`, `capability_exec.py`), the host registry
(`capabilities.yaml`), surface trust (`surface_trust.py`) and the raw-export
gate (`bootstrap_agent_env.sh`).

Do not paste `SONAR_TOKEN`, `SEMGREP_APP_TOKEN`, `INFISICAL_CLIENT_SECRET`,
or `GRAPHITI_MCP_TOKEN` onto a model-controlled surface.
