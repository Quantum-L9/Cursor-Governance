<!--
--- SKILL_META ---
skill_schema: 1
origin: l9-code-analysis
layer: reference
role: analysis_kernel
tags: [analysis, dependency, graph, circular, impact]
owner: igor_beylin
status: active
version: 1.0.0
updated: 2026-06-06
sources:
  - harvested: analysis-dependency-map (Suite-5 legacy, adapted from n8n workflows to code/modules)
--- /SKILL_META ---

Purpose:
Structured dependency analysis for codebases, modules, and services — not n8n workflows.
-->

# Dependency Analysis

Load when mapping module wiring, import graphs, blast radius, or architecture before refactors.

## Workflow

```text
1. Enumerate targets (modules, packages, services, entrypoints)
2. Extract outgoing deps (imports, manifest depends, API calls, shared models)
3. Extract incoming deps (who imports / depends on this target)
4. Build graph → run four analyses below
5. Output map + ranked recommendations
```

## Required Analyses

| Analysis | Question | Action if found |
|----------|----------|-----------------|
| **Circular deps** | Any A→B→…→A cycle? | MUST report; propose break point |
| **Critical path** | Nodes with high fan-in or fan-out? | Flag single points of failure |
| **Orphans** | Unreferenced modules/files? | Mark deprecated or document intent |
| **Bottlenecks** | Sync chains blocking many callers? | Rank latency / coupling risk |

## Evidence Rules

- Across repositories, the always-loaded rule `97-graph-layer-boundary` ("Organization reads") is the guide to which
  read answers which question and what each leaves out. It is the authority; add nothing on that here.
- Cite `__manifest__.py` depends, import statements, or wiring scripts — do not invent edges.
- For PlasticOS: run `python3 scripts/check_module_wiring.py` and `python3 ci/check_circular_deps.py` when available.
- For cross-repo graphs: prefer `l9-code-graph-rag-mcp` importers/impact tools when indexed.
- Across repositories, cloned or not: `python3 "$HOME/.cursor-governance/ops/scripts/topology_query.py" find <name>`
  (`--kind symbol|import|package|workflow|document`) searches the published Topology Packets. For impact, get
  the packet with `bundle <owner/name>` and run `cli impact` or `cli change-impact` on it. Cite the commit each
  answer names, confirm the hit in the source, and treat `UNDETERMINED` or unresolved as unknown.
  No hit means none in the repositories it lists as searched, never that the thing does not exist.
- What refers to a repository of the organization, before you change it: `find <repository name>`, as above. Once CEG
  serves the `l9-ops` domain, use
  `$HOME/.cursor-governance/.venv/bin/python "$HOME/.cursor-governance/ops/autonomy/topology_ceg.py" dependents OWNER/NAME`.
  It names each dependent, the kind, the file and line, and the revision. `checked_out` lists checkouts whose use is
  not established: read those lines. Each row has a `fact_status`. `confirmed`: the newest packet applied states it.
  `unconfirmed`, listed apart: only an earlier packet did, which does not show that it ended, so check the line.
  `retired`, listed apart: withdrawn on the evidence it names, so not a dependent. `not_known`: the graph sent no
  status, so do not take it for confirmed. `ask KIND` gives its providers the same statuses. `NOT_OBSERVED` is not "none". The list is complete for no repository outside
  `covers`, and it holds no shell clone, template or organization ruleset: search GitHub for those before a breaking
  change.

## Output Skeleton

```markdown
## Dependency Map: {target}

### Graph Summary
- Nodes: N · Edges: N · Cycles: N

### Critical Path
| Node | Fan-in | Fan-out | Risk |
|------|--------|---------|------|

### Circular Dependencies
| Cycle | Suggested break |

### Orphans
| Path | Notes |

### Recommendations
| # | Finding | Priority | Fix |
|---|---------|----------|-----|
```

## Mermaid (optional)

Use when stakeholders need a visual; keep node labels short.

```mermaid
graph TD
    A[module_a] --> B[module_b]
    B --> C[shared_model]
    C --> A
```
