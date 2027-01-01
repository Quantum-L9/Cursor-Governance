---
description: Keep structural code graphs, canonical episodic memory (MemoryService), repository resume state, and static law distinct; interactive write is dual (write_agent + write_governed).
---

# Graph Layer Boundary

| Layer | Tool | Answers |
|---|---|---|
| Structural | `code-graph-rag` MCP | Where in code? Who imports it? What is the blast radius? |
| Organization | Below | Who provides or uses it? Empty is not absence. |
| Episodic | Canonical memory: `l9-graphite-memory` `MemoryService` (**one authority**; `python -m ops.memory.cli` and the `l9-graphite-memory` MCP server are adapters — ADR-0005/ADR-0030; Graphiti is its downstream projection) | What was decided? Which ADR or operating lesson applies? |
| Session resume | Canonical continuation record (`ContinuationCapsuleV2`, `python -m ops.memory.cli hydrate`) | Where did the repository session stop? |
| Interactive write | MCP `l9-graphite-memory`: ordinary / cold `memory.write_agent` (no `phase_lock`); conflict-sensitive `memory.phase_lock` → `memory.write_governed` (ADR-0031) | How does a model record a durable fact mid-session? |
| Static law | Rules and `AGENTS.md` | Which constraints are non-negotiable? |

`memory-bank/` is deprecated/archival and is not a resume layer. A Graphiti
`inject` / PICKUP read is not a resume layer either: the provider client is a
tombstone and no surface holds a provider URL or bearer.

The memory phase-lock in the interactive-write row (taken only by the
`write_governed` path; `write_agent` takes none) governs memory-write
consistency only. It is not repository-write authority: a source edit, a
commit, a push or a publication is authorized by worktree / branch /
publication governance (`96-multi-agent-main-bound-execution` E7/E8/E10),
never by a memory lock.

Repository overlays may add domain-specific structural-graph procedures without changing these global boundaries.

## Must not

- Use episodic memory as a substitute for symbol or import discovery.
- Use a structural code graph as a substitute for decisions, provenance, or temporal history.
- Collapse distinct MCP servers into one authority model.
- Treat local `memory-bank/` or other resume files as canonical global memory.

## Agent memory vs product memory (ADR-0005, ADR-0030)

- **Agent episodic memory** — the canonical `MemoryService` only, reached through `ops/memory` (INV-03). CLI and MCP are adapters to it, not competing products; the provider is never called directly.
- **Product / domain memory** — application runtime stores (e.g. consumer product Neo4j matching, Odoo state, Gate intelligence) are **not** agent resume SSOT and must not be written or read as Cursor session memory.
- Do not invent a second agent-memory stack when one adapter (CLI or MCP) is unhealthy — fix the binding (`make memory-binding`).
- Do not route a model-authored fact through generic `memory.ingest` or the operator CLI `write` to avoid `memory.write_agent` / `memory.write_governed`.

## Organization reads (skills inherit; no copies)

Ask before reading widely; not a precondition. On `CEG_UNAVAILABLE` use `find`.

| Need | Ask |
|---|---|
| Who provides it | `topology_ceg.py ask KIND` (command, http-route, library-export) |
| What a change reaches; a shared failure | `topology_ceg.py dependents OWNER/NAME` |
| Where a name occurs | `topology_query.py find <name>` |

69/69 citations right (2026-12-31); recall is the limit. No answer means "none" or "all" or
clears an interface change. Only `fact_status: confirmed` is current. Absent: config pins, run-time
fetches, vendored copies, templates, rulesets, most HTTP/MCP.

<!-- generated-from: rules/97-graph-layer-boundary.mdc; do-not-edit -->
