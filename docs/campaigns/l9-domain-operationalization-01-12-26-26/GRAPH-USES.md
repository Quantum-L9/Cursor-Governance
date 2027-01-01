# Real uses of the L9 graph

The graph is CEG's tenant `l9-ops`. It answers which repositories provide a capability and what refers to a
repository. This page keeps score: each real question, what the graph did for it, and what a search of the source
found. Add a line when a question came from real work, also when the graph was no help.

## Uses

| Date | Question | Environment | Outcome | Time by graph | Time by source search |
|---|---|---|---|---|---|
| 2027-01-01 | Who reads the packet format that Topology 5.2.0 and Meta 4.11.0 change? | staging | **missed** | 8 s per repository | about 40 s, plus reading |

**Outcome:** `changed` when the answer changed what was done, `confirmed` when it agreed with what was known, `missed`
when it lacked something that mattered.

**The 8 s are mostly not the graph.** They are one `topology_ceg.py dependents` command. Measured the same day in
staging, the graph itself answers such a question in 0.7 to 1.0 s through Gate. The rest is the command fetching the
index of published packets, which tells it which repositories its answer covers.

## The fixed case: who reads Topology's packets

Use this question again after each change to what Topology reads or what the graph stores. **It is solved when all four
readers below appear in the answer.**

| Reader | How it depends on the format | Why it is easy to miss |
|---|---|---|
| Cursor-Governance, `ops/scripts/topology_query.py` | installs Topology's latest release and reads packets with it | the release is chosen at run time; no file states a version |
| Cognitive.Engine.Graphs, `tools/lower_topology_packets.py` | its own reader, with a copied decoder in `tools/vendor/l9_constellation_topology/compact_payload.py` | a copied file is no reference to another repository |
| L9-Ops-MCP, the daily topology feed | runs the two readers above, each checked out at a pinned commit | it names those two repositories, never Topology |
| l9-graphiti-memory, `src/l9_graphite_memory/ingestion/topology_publication.py` | its own models of the publication and of the packet it names | it gets the files handed over and names no source |

**What the graph gave on 2027-01-01:** for Topology's own repository only l9-meta-injector, with two calls of a
reusable workflow and one plain checkout. None of the four readers was in it.

**What that shows.** The graph holds references that a file states: packages, workflows, actions and checkouts. It does
not hold who reads a format. The feed can be reached in a second step, by asking what refers to the first two readers;
the other three cannot. Until the case is solved, an answer from the graph is no proof that nobody else reads a format:
search the source as well.
