# Front-line architectural intelligence activation (meta-topo-mem-act continuation, 2026-12-21)

[FRONT-LINE-ACTIVATION-MANDATE.md](FRONT-LINE-ACTIVATION-MANDATE.md) is the founder's mandate, committed for the agents that execute it. It is the authority; this README only records the lane split and the founder's read-only inspection findings it was based on.

## Lane map

The lanes are split by owning repository, so no two agents write the same files. Neither repository is touched by any other agent running today.

| Lane | Mandate work packages | Writes | Read-only |
|---|---|---|---|
| **META-OBSERVE** | A: continuous observation. Meta side of C: reuse before extraction, extraction-version freshness. Meta side of B: invoking Topology's production compile-and-publish from Meta's existing workflows. Meta side of F. | `Quantum-L9/l9-meta-injector` | Every other repository |
| **TOPO-ACTIVATE** | Topology side of B: the production compile-and-publish seam, reusing accepted output. Topology side of C: affected-unit recompilation. D: publication semantics, ADR-0036 and ADR-0041. E1 and E3. Topology side of F. | `Quantum-L9/l9-constellation-topology` | Every other repository |

**The cross-repository seam (work package B):**
- TOPO-ACTIVATE defines and qualifies the callable production entry point in Topology. Its contract covers inputs, accepted-output reuse, digest binding and readback.
- META-OBSERVE wires the call to it from Meta's existing workflows.
- Each agent raises any contract question as a CTO-QUESTION; the master CTO relays it. Neither edits the other's repository.

**E2 (agent consumption through Cursor-Governance)** touches paths other running agents own. Both lanes produce the integration evidence and route the wiring to the master CTO; they do not edit Cursor-Governance.

**Preserved:**
- Topology PR #179, the MTP v2 sealed question set, is untouched.
- Meta PR #255, a Dependabot PR, is left to its owner.

## Inspection findings (founder, 2026-12-21, read-only)

**Meta Injector** at `34d09ee9`, package 4.9.0:
- Extraction, Repository Model Packets, immutable GHCR publication, Topology acceptance in release and PR, and a Core-managed Topology pin are all wired.
- `release.yml` triggers on Meta's own `package.json` changes only.
- `publish-packets.yml` has `workflow_call` and `workflow_dispatch` entry points and no schedule. Its dispatch path does not run acceptance or production compilation.
- Packets are built before the publisher's reuse check.
- A packet reused for a source commit may come from an earlier Meta version.
- `.l9/packet-subjects.json` names three subjects: Meta, Topology and State.

**Constellation Topology** at `449e0ac9`, package 5.0.0:
- The compiler, dependency, impact, change-impact, claims, maturity and risk analyses, and publication planning are implemented.
- `accept-fed-packets.yml` verifies Meta's packets.
- `compile.yml` compiles and optionally publishes. Its only caller, the PR workflow, passes `publish: false` against a fixed historical packet.
- CU-HARVEST-12-17 finding L3-066 and notice CU-N-L3 record `compile.yml` as exposed but unconsumed.
- ADR-0036 policy activation is pending an owner decision.
- ADR-0041 says accepted while the ADR index says proposed.
- `.l9/metadata-index.jsonl` is not refreshed by CI.

**The seam:** Meta's release publishes packets and acceptance verdicts, but nothing invokes production Topology publication. So acceptance runs, yet no Topology Packet is published.
