# Practical utilization — integration and development recommendations

Date: 2026-12-09 · Scope: the active constellation (admitted registry v3.48.0,
lifecycle `current`, minus operator-retired L9_Original_Repo) — 59 repositories.
Source: the registry-scoped Topology snapshot (`first-light-ii/artifacts/snapshot-registry-scoped/`),
compiled by Topology v4.1.0 bound to Meta v4.6.0, revisions frozen 2026-12-09T21:45:22Z.

These are actions for product and platform owners. None of them is a Meta or
Topology feature, a new service, or an organization-wide CI rollout. Each names
the evidence it rests on and what it cannot claim.

## What the active ecosystem actually is

| Fact | Value |
|---|---|
| Repositories in scope | 59 (56 observed; Deckhouse and IB-Founderos-Runtime empty; odoo-enterprise over the packet bound) |
| Capabilities observed | 137 (66 http-route, 38 command, 31 library-export, 2 service-action) |
| Capabilities with an observed production implementation | 0 |
| Capabilities exposed but with no observed consumer | 122 |
| Suspected overlaps (name or shape, not proven equivalence) | 49 |
| Maturity bands | 16 mature, 24 emerging, 16 nascent (56 observed) |
| Observed repositories with a declared owner | 0 (56 of 56 carry an ownership gap) |

The two repositories outside scope (L9_Original_Repo by operator decision,
golden-repo by admitted lifecycle) carried 239 of the 376 capabilities the
org-enumerated run reported, including both observed production
implementations. The capability picture below is therefore
smaller and more honest than First Light II's headline.

Capability is concentrated: Enrichment.Inference.Engine carries 28; Constellation.Gate,
l9-goose and l9-constellation-topology 9 each; l9-meta-injector and Website-Bot 8;
SEO-Bot 7; l9-graphiti-memory and Cognitive.Engine.Graphs 6.

## Recommendations, highest leverage first

### R1 — Converge every Gate_SDK consumer on one released tag

Gate_SDK is the most-consumed library in the active ecosystem: seven consumers,
four pinning styles.

| Consumer | Pin | State |
|---|---|---|
| Constellation.Gate, l9-conformance, l9-state | `v1` (moving major tag, `5c1cfc2`) | 4 commits behind HEAD; latest release v1.3.4 |
| IdeaOS | `e20f6c4` | 38 commits behind |
| Mack-5.0 | `e9f829f` | 37 commits behind |
| Enrichment.Inference.Engine, Cognitive.Engine.Graphs | none | unpinned |

Action: pin all seven to `v1.3.4` (commit-qualified), in one coordinated pass,
owner Gate_SDK. Why first: it is the only producer with a fan-out above two, so
it is where a breaking change hurts most, and two consumers would pick up any
change unreviewed. Topology can then report every edge as `MATCHES_OBSERVED`.

Cannot claim: the snapshot does not show runtime compatibility between the old
pins and v1.3.4 — each consumer's test suite is the check.

### R2 — Release llm-router 1.3.1 and replace the vendored copies

SEO-Bot and Website-Bot each vendor an unreleased llm-router 1.3.1 (built from
LLM-Router #129 at `b2dc76e`, which is not on main, and #128 at `b2ded2a`).
LLM-Router's latest tag is v1.3.0. The three repositories expose the same
`.`, `./vision`, `./openrouter` and `./perplexity` exports — the overlap is the
vendoring, not independent implementations.

Action: land #128/#129 in LLM-Router, tag v1.3.1, and make SEO-Bot and
Website-Bot depend on the tag instead of a vendored tree. Owner LLM-Router.
This removes the largest suspected-overlap cluster and two drifting forks.

### R3 — Move L9-Ops-MCP and l9-state onto Meta v4.6.0

| Consumer | Pin | Behind Meta HEAD (live, 2026-12-09) |
|---|---|---|
| L9-Ops-MCP (meta-authority writer) | `983654d` | 206 commits |
| l9-state | `66aeecf` = v4.4.0 | 97 commits (two releases) |

Action: bump both to `v4.6.0` (`d2aa9e6`), the release Topology is already
qualified against. Owners: the two consumers. Topology is the only consumer
already on v4.6.0, so change impact from Meta is fully modelled there and nowhere
else.

### R4 — Make the shared `POST /v1/execute` contract one declared contract

Five repositories implement `POST /v1/execute` (Constellation.Gate, Gate_SDK,
Cognitive.Engine.Graphs, l9-ci-sdk, l9-constellation-topology), and three share
`GET /v1/health` / `GET /v1/ready` / `GET /metrics`. This is the node protocol
Gate_SDK exists to standardise, but none of the implementations declares a
contract, so Topology can only report a *suspected* overlap.

Action: have each implementer declare the Gate_SDK node contract it serves
(Meta's existing contract declaration, no new mechanism). Owner Gate_SDK for the
contract id; each node for its declaration. Result: these become `RESOLVED`
contract edges instead of overlaps, and a change to the SDK shows its blast radius.

Cannot claim: the snapshot does not prove the five handlers are behaviourally
equivalent; only that they share a route.

### R5 — Standardise health endpoints through l9-node-template

Health is spelled four ways: `/health` (Mack-5.0, l9-node-chain-of-search,
Topology), `/healthz` + `/readyz` (l9-graphiti-memory, l9-node-template),
`/v1/health` + `/v1/ready` (Gate family), `/readyz` alone (Mack-5.0).
l9-node-template already ships `/healthz` + `/readyz`.

Action: adopt the template's pair in new nodes; add it alongside existing paths
in live nodes when they are next touched. No migration campaign.

### R6 — Declare owners

No observed repository declares a product owner, so every capability is
`OWNER_NOT_DECLARED` and the `OWNERSHIP` decision is blocked in every partition.
A CODEOWNERS file does not close this: Meta records it as review
responsibility, not ownership (Meta #206).
Action: set the product owner in each repository's existing L9 identity
metadata (the `product.owner` field Meta already reads), starting with
Gate_SDK, its seven consumers and the five `/v1/execute` implementers (R1, R4),
because those are where ownership questions will arise first.

### R7 — Decide the fate of the empty and nascent tail

Sixteen repositories are `nascent` (score ≤ 40), most with no CI and no governance
(`l9-cto`, `l9-wip`, `l9-devpack-compiler`, `platform-state-service`,
`Governance-Active`, `IB-IdentityOS`, `Quantum-Website-Cursor`,
`venture-forge-toolbox`, `quantum-dashboard`, `safehavenrr-site`, `openclaw`,
`clawdbot`, `SustainabilitySolutions1`, `emma_v1.0`, `l9-codegen`,
`l9-node-chain-of-search`). Deckhouse and IB-Founderos-Runtime have no content.

Action: for each, the owner decides `current` or `retired` in the registry — the
same lifecycle change just made for L9_Original_Repo. Retiring what is not
active shrinks every analysis and its noise; it is not a reason to add CI.

## Uncertainty that changes decisions

- **CI gaps are partly false.** IdeaOS, Mack-5.0 and l9-state are reported
  `missing-ci` but run under the organization-level required workflow, which
  Meta does not yet observe. Treat their `ci_gap` as unverified, not absent.
- **Core ↔ SDK direction is UNKNOWN.** A workflow checkout couples l9-ci-core
  and l9-ci-sdk, and l9-assurance and l9-ci-sdk, but nothing declares which
  consumes which. Change impact across CI is therefore unresolved; a declared
  dependency in either repository fixes it.
- **No production evidence anywhere.** No active capability has an observed
  production implementation. "Unconsumed" means no consumer was *observed*,
  not that none exists.

## What not to do

- Do not merge implementations because they share a route or export name;
  R4 asks for a declaration first.
- Do not build a dashboard, registry or rollout around these findings. Each
  item above is a pin bump, a tag, a declaration or a lifecycle decision in the
  owning repository.
