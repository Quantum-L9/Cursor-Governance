# Real uses of the L9 graph

The graph is CEG's tenant `l9-ops`. It answers which repositories provide a capability and what refers to a
repository. This page keeps score: each real question, what the graph did for it, and what a search of the source
found. Add a line when a question came from real work, also when the graph was no help.

## Uses

| Date | Question | Environment | Outcome | Time by graph | Time by source search |
|---|---|---|---|---|---|
| 2027-01-01 | Who reads the packet format that Topology and Meta are about to change? | staging | **missed** | 8 s per repository | about 40 s, plus reading |
| 2027-01-01 | Who depends on `l9-ci-sdk`? | production | **missed** (3 of 6 found among the published repositories) | 10 s | about 40 s, plus reading |
| 2027-01-01 | Who depends on `Gate_SDK`? | production | **missed** (3 of 9 found among the published repositories; at least 2 more outside them) | 9 s | 7 s with the packets already downloaded, plus reading |

**Outcome:** `changed` when the answer changed what was done, `confirmed` when it agreed with what was known, `missed`
when it lacked something that mattered.

**The 8 s are mostly not the graph.** They are one `topology_ceg.py dependents` command. Measured the same day in
staging, the graph itself answers such a question in 0.7 to 1.0 s through Gate. The rest is the command fetching the
index of published packets, which tells it which repositories its answer covers.

## The first two production questions

Every place the graph named was opened at the source, and all 30 published repositories were searched for places it did
not name. Counted is a repository that installs or runs the SDK. Names in documents, test data and version-update
settings are not counted. A published repository is one that publishes a Topology packet. At least two other private
repositories also install `Gate_SDK`, so the lists below are not the whole answer.

| Question | Right | Test data only | Missed |
|---|---|---|---|
| `l9-ci-sdk` | l9-assurance, l9-ci-debt-intelligence, l9-ci-debt-lsp | none | l9-ci-core, l9-deploy, Cognitive.Engine.Graphs |
| `Gate_SDK` | Cognitive.Engine.Graphs, Constellation.Gate, Enrichment.Inference.Engine | l9-conformance | Cursor-Governance, l9-state, L9-Ops-MCP, l9-command-center, l9-feedback-gateway, l9-graphiti-memory |

Every place the graph named exists; one of them is only test data. What it left out has six causes:

| Cause | Missed because of it | Is it in the published packets? |
|---|---|---|
| The package is pinned by name and version (`constellation-node-sdk==1.4.1`), and nothing connects that name to the repository that publishes it | Cursor-Governance, l9-state, L9-Ops-MCP, l9-command-center, l9-feedback-gateway | the package name, yes; the repository, no |
| The package is an optional extra, and its repository stands in a separate table of the same file | l9-deploy | the package name, yes; the repository, no |
| The package stands in a dependency group | l9-graphiti-memory | yes, with the repository; the graph's loader does not read this kind of fact (`DEPENDENCY_CLAIMS` in Cognitive.Engine.Graphs, `tools/lower_topology_packets.py`) |
| The repository is an input of an action that installs it | l9-ci-core | yes, as an input; the loader does not read it |
| A script clones it | Cognitive.Engine.Graphs, `tools/packet_envelope_gate.py` | no |
| The repository publishes no packet, so neither the graph nor `topology_query.py` can know it | at least two private repositories that install `Gate_SDK` | no |

**What to do until this is solved:** for a package, also search the packets for the package's own name.
`topology_query.py find constellation-node-sdk` named the six missed published repositories in 7 s. The repository's
name alone is not enough. This search covers only published repositories too. For a complete list, also search the source
of all the others.

## The fixed case: who reads Topology's packets

Use this question again after each change to what Topology reads or what the graph stores. **It is solved when all four
readers below appear in the answer.**

| Reader | How it depends on the format | Why it is easy to miss |
|---|---|---|
| Cursor-Governance, `ops/scripts/topology_query.py` | installs Topology's latest release and reads packets with it | the release is chosen at run time; no file states a version |
| Cognitive.Engine.Graphs, `tools/lower_topology_packets.py` | its own reader, with a copied decoder in `tools/vendor/l9_constellation_topology/compact_payload.py` | a copied file is no reference to another repository |
| L9-Ops-MCP, the topology feed (started by hand; its daily schedule is off) | runs the two readers above, each checked out at a pinned commit | it names those two repositories, never Topology |
| l9-graphiti-memory, `src/l9_graphite_memory/ingestion/topology_publication.py` | its own models of the publication and of the packet it names | it gets the files handed over and names no source |

**What the graph gave on 2027-01-01:** for Topology's own repository only l9-meta-injector, with two calls of a
reusable workflow and one plain checkout. None of the four readers was in it.

**What a second step gives.** Asking what refers to Cursor-Governance names three repositories. L9-Ops-MCP
is there because of the feed. The other two have nothing to do with the packets: in l9-graphiti-memory a nightly test
checks Cursor-Governance out, and in `Quantum-L9/.github` five workflow steps do. So l9-graphiti-memory does not count
as found.

**What that shows.** The graph holds references that a file states: packages, workflows, actions and checkouts. It does
not hold who reads a format. Until the case is solved, an answer from the graph is no proof that nobody else reads a
format: search the source as well.

**What changed since.** When the question was asked, Topology 5.2.0 and Meta 4.11.0 were not released; both came out
later the same day. Topology 5.2.0 reads the next packet version (1.4.0) and writes it only when asked. By
default it now writes version 1.3.0, which holds the same records in a compact form that a reader with its own parser
must decode.

The miss led to an open change to Meta's extraction rules: a packet would name the repository that code downloads from
or copies. It cites two of the four readers.
