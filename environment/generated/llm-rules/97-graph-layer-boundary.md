---
description: Keep structural code graphs, canonical episodic memory (MemoryService), repository resume state, and static law distinct; interactive write is dual (write_agent + write_governed).
---

# Graph Layer Boundary

**Updated: 2026-09-07** *(single-path write row superseded 2026-09-13)* — episodic and resume rows rebound to the canonical control plane (CANONICAL_LAW §8.2/§8.3, ADR-0030). Graphiti is a projection memory owns, not a layer this repository reads or writes.

**Updated: 2026-09-13** — ADR-0031 / CANONICAL_LAW §8.5: the interactive-write row is dual. Ordinary / cold model writes use MCP `memory.write_agent` (no `phase_lock`, no SessionStart receipt); conflict-sensitive writes remain `memory.phase_lock` → `memory.write_governed`.

| Layer | Tool | Answers |
|---|---|---|
| Structural | `code-graph-rag` MCP | Where in code? Who imports it? What is the blast radius? |
| Organization | `ops/autonomy/topology_ceg.py ask` / `dependents`; else `ops/scripts/topology_query.py find` | Who provides or uses it? Empty is not absence. |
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

## Organization reads: which read answers which question (2026-12-31)

This is the capability layer, above every skill and mode. A skill inherits it and carries no copy.

Ask before you read widely across repositories. None of these is a precondition: when a read
answers `CEG_UNAVAILABLE`, say so, use `topology_query.py find`, and go on.

| You need to know | Ask | Then |
|---|---|---|
| Who already provides it | `topology_ceg.py ask KIND` (`command`, `http-route`, `library-export`) | Open the named candidates in their source. A repository that is missing was not observed |
| What a change to a repository reaches | `topology_ceg.py dependents OWNER/NAME` | Read each cited line. It gives the place, not which workflow or version is used |
| Why several repositories fail alike | `dependents` of the component they share | One fix in that component before one fix per repository |
| Where a name occurs, cloned or not | `topology_query.py find <name>` (`--kind symbol\|import\|package\|workflow\|document`) | Cite the commit each hit names and confirm it in the source |
| What a change inside one repository reaches | `topology_query.py bundle OWNER/NAME`, then `cli impact` or `cli change-impact` on that packet | Treat `UNDETERMINED` or unresolved as unknown |
| Whether the Plan's relations are in the graph | `planner_ceg.py frontier --bundle MEMORY_READ.json` | Only a `CURRENT` answer informs an episode |

Both readers are `$HOME/.cursor-governance/.venv/bin/python` on `ops/autonomy/topology_ceg.py`,
`ops/autonomy/planner_ceg.py` and `ops/scripts/topology_query.py`.

**Limits, measured 2026-12-31 on five questions.** Every one of 69 citations checked in source was
right. Recall is the limit:

- `NOT_OBSERVED` and `UNKNOWN_REPOSITORY` are not "none". `OK` with `possibly_cut_off: false` is not
  a complete list. Nothing is complete outside `covers`.
- Absent from every answer: version pins in config files, shell clones and fetches, workflow
  templates, `.l9/bindings.yaml` pins, organization rulesets, generated artifacts, a file newer
  than the last observation, and repositories outside the organization.
- `ask http-route` names only decorator-style Python routes; other HTTP and MCP servers are missing.
- `find` recalls more than `dependents` for pins and imports; its hits are mostly prose and need triage.

So an answer narrows where to look and names consumers that are not cloned locally. It never clears
an interface change or a deletion: search the source for the absent kinds first.

<!-- generated-from: rules/97-graph-layer-boundary.mdc; do-not-edit -->
