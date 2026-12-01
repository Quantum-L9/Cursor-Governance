# Design pack — campaign state in memory (MEM-STATE-01), hand-off edition

Status: FINAL DRAFT FOR HAND-OFF, 2026-12-01. Author: master CTO session_013kCcgLQDJ5e32dDYgTPMLB.
This edition replaces the earlier text of this file (sections 1–12 of 2026-12-01) in full. Nothing is built or
released; every slice needs its owner's spec and GATE. All operator decisions the audit re-opened are answered (section 9).

Evidence: `Quantum-L9/l9-graphiti-memory` `origin/main` @ `1c18d4f` (paths prefixed `mem:`, package root
`src/l9_graphite_memory/`); `Quantum-L9/Cursor-Governance` main @ `0c3eea1`. Two independent read-only audits
checked the first draft against both repositories on 2026-12-01; references below come from them. The master
re-checked only the items listed in section 11.

## 1. Objective

Between sessions, agents, hosts and models, the swarm recovers what was decided, why, what was proven, what failed
and what is open, without re-reading documents and without a pull request per event. End-session briefs are retired
(operator S7). SessionStart on Cursor and Claude Code delivers a bounded memory brief (operator S8).

Non-goals: memory as merge, edit or rule-delivery authority; memory as a copy of chat; replacing lane specs,
contracts or ADRs.

## 2. Three stores, one job each

| Store | Holds | Why |
|---|---|---|
| Git | lane specs, frozen contracts, ADRs, law, one closing summary per campaign | audited against at an exact head |
| GitHub | audit verdicts, merges, operator authorizations | carries authority; the merge gate reads only GitHub and receipts |
| Memory | decisions with reasons, rulings, findings, traps, proof recipes, open questions, lane events, hand-off | must be found again, by anyone |

Memory never gates a repository or GitHub write (CANONICAL_LAW §8.9 item 3). An audit verdict stays a head-bound
GitHub record; memory mirrors it.

## 3. Hard facts the plan must fit

These overturned parts of the first draft.

| # | Fact | Evidence | Consequence |
|---|---|---|---|
| F1 | The hosted service is OAuth-only; the OAuth grant has no maintain right and admin is refused | `mem:.l9/deployment.yaml:42-44`; `mem:authz/oauth.py:555-561,596-598` | no agent on the hosted door can supersede, archive or invalidate today |
| F2 | Author-scoped supersession was rejected under an operator decision of 2026-11-22: "retirement by authority, not authorship" | `mem:docs/adr/ADR-007-admission-and-quarantine.md:143-145` | first-draft M1 and decision S3 contradict it (section 9, R3) |
| F3 | A hook principal can never supersede; hook-written capsules accumulate | `mem:ADR-007:147-154` | "closed by supersession" cannot be hook-written |
| F4 | Cursor-Governance may hold no scorer, promotion rule or distill queue; a test keeps the old resume scorer deleted | CANONICAL_LAW §8.6 item 5; `tests/ops/memory/test_no_local_memory_cognition.py:116` | selecting, ranking and budgeting records must happen in the memory service |
| F5 | On a Claude cloud session the hosted hook transport carries only write, ingest_candidate and close | `ops/memory/hosted_hook_transport.py:81-85`; ADR-0054 | a SessionStart hook cannot read shared memory there until a read lane exists |
| F6 | A namespace is repository identity; the write builder refuses `/` | `rules/96…mdc:55`; `ops/memory/agent_write.py:80` | a `campaign/{id}` namespace needs a law and contract amendment (R2) |
| F7 | Hosted projection, graph and active (presence) backends are pinned `none`; store is Postgres | `mem:.l9/deployment.yaml:53,60-63` | graph edges and the presence SDK are not buildable without a deployment change |
| F8 | A dedicated continuation tool was rejected: "a second admission path" | `mem:docs/adr/ADR-082:103-104,117-119` | new reads are selectors on search and hydrate, not new tools |
| F9 | `source_trust` exists, is caller-set with default 1.0 and ranked at weight 0.10 | `mem:contracts/evidence.py:202`; `mem:mcp_tools.py:157-162,993`; `mem:retrieval/ranking.py:63` | an agent's claim already ranks at maximum trust |
| F10 | Nightly maintenance already runs dedupe, refine, supersede, archive, reconcile and quarantine review as principal `nightly-maintenance` | `mem:.github/workflows/nightly-maintenance.yml:22,96-134` | curation is an extension, not new machinery |
| F11 | Server-side redaction of key and bearer patterns and three injection patterns already run on every door | `mem:admission/normalization.py:76-112` | extend, do not build |
| F12 | A `preference` cannot be written from the agent lane: the contract forbids evidence fields and memory quarantines a caller-asserted one | `ops/memory/AGENT_WRITE_CONTRACT.md:49`; `mem:admission/engine.py:33-47` | operator words are stored as `decision` or `constraint` with a GitHub pointer |
| F13 | SessionStart is health-only by law on both hosts, but the Cursor envelope already admits hydrate, search and conflicts; the Claude envelope does not | CANONICAL_LAW §8.9; `ops/config/memory-hook-envelopes.json:33,44` | the two hosts are not symmetric today |
| F14 | Cursor desktop's default carrier is `local`; a local store never shares a chain with the hosted one | CANONICAL_LAW §8.12 (`:2113-2115`) | cross-host parity needs Cursor on the hosted store first |
| F15 | The package version on memory main is already 3.1.0; the latest tag is v3.0.1; Cursor-Governance pins 3.0.1 | `mem:version.py:13`; `ops/config/memory-binding.json:7` | every memory slice ships in a release after 3.1.0 and reaches agents only by a consumer pin bump |

## 4. What to remember

Existing classes only. Operator words are `decision` or `constraint` records carrying the decision id and a pointer
to the GitHub record that holds the authority (S4).

| Kind | Class | Example |
|---|---|---|
| Decision with reason and rejected options | `decision` | "narrow the SDK rules first; waivers rejected for now" |
| Hold, fence, standing rule | `constraint` | "infra/k8s lanes held; tags cut last"; "Makefile is Core-generated" |
| Verified failure cause; negative knowledge | `insight` | "A→B→A reuses the obligation key"; "Codex 'failed' = review never ran" |
| Proof recipe | `procedural` | how to run the live seam: variables, ports, order, teardown |
| Open question, finding, human action | `observation` + `kind:` tag | owner, since, what unblocks it |
| Lane event | `episodic`, hook-written | published, audited, merged, with head and merge sha |
| Hand-off pointer | `session_continuation` candidate | objective, next action, repository state digest |

Decay still lowers a decision's rank over time (120-day default half-life, `mem:curation/retention.py:30,46-52`);
slice M-D must exempt or re-weight `decision` and `constraint`.

## 5. Memory repository: build slices (owner: memory CTO, operator S6)

Dependency-ordered; each slice ships alone. Slices M-C to M-G all touch `mem:cli.py`; land them after memory PR #201.
First-draft ids in brackets.

| Slice | Contents | Notes and constraints | Size |
|---|---|---|---|
| M-A Decisions | record R3 = authority-based retirement (ADR-007 unchanged); choose trust semantics | no ADR amendment; no code | — |
| M-B Config | grant patterns for agent principals and for `nightly-maintenance` on any new namespace; confirm the backup schedule | grants live in runtime env on the protected host; `*` matches across `/` (`mem:authz/policy.py:55-58`) | S |
| M-C Reads [M2, M6, M11] | selectors `recorded_after`, author, state, exact idempotency key; an enumerating read with a cursor | bump `SEARCH_SELECTOR_CANONICALIZATION` (`mem:contracts/requests.py:133-135`); three stores; `created_by` needs an index; CLI and MCP parity; continuation and hand-off reads are these selectors, not tools (F8) | M |
| M-D Provenance and trust [M3, A2, A4] | server-stamped surface; declared model in existing `provenance.model`; `source_trust` derived or capped per door instead of caller-set; decision/constraint decay exemption; extended secret and imperative patterns; hydrate output attributed with author, time and trust | a new provenance field bumps `MEMORY_SCHEMA_VERSION` with an upcaster; pattern changes bump `ADMISSION_POLICY_VERSION`; ADR-044 keeps trust and confidence separate | M |
| M-E Correction [M1, M4] | correction records that reference what they correct; maintenance retires the referenced record; reads rank a correction above a superseded-pending record; then a current-view read (head of a chain for a stable key) | `supersedes` is stored on the successor only (`mem:postgres_store.py:294`): needs a reverse index; hooks stay excluded (F3) | L |
| M-F Export [M7] | digest-bound bundle of a selection, as of a time; excludes quarantined and consent-bound records | audit bundle only; never the backup | M |
| M-G Hydrate extension [M12] | since-time, section selectors and a deadline on `HydrationRequest`; sections returned separately with what was dropped | replaces the first draft's `memory.brief`; the service does the selecting (F4) | M |
| M-H Shapes and hints [M8, M9, A3] | typed payloads for decision and lane-state through the governed-candidate ingress; advisory same-digest hint on write; LLM merge and contradiction proposals through the existing provider-port pattern, as proposal records applied by deterministic maintenance | contradiction detection at write is excluded by ADR-071; maintenance records may carry no content field (ADR-075:51-54) | M |
| Deferred | graph edges [M10]; presence SDK [M13]; restore test that proves counts and digests [A5] | blocked on a deployment-profile change (F7) and protected deploy files | L |

Acceptance, in the repository's existing test layout: store-contract conformance returns identical sets on all
three stores for author plus `recorded_after`; a caller-supplied surface is refused and the stored one equals the
binding; a caller cannot raise trust above its door's cap; after A→B→C the current view returns C and an as-of read
before C returns B; a seeded secret is stored redacted on OAuth and hook doors; the restore test fails on an empty
`memory_records`.

## 6. Cursor-Governance: build slices (owner: Governance CTO)

Cursor-Governance calls and prints; it never selects or ranks (F4).

| Slice | Contents | Needs | Constraints |
|---|---|---|---|
| G-A Vocabulary [C1] | reserved tags `campaign:`, `lane:`, `decision:`, `pr:<repo>/<n>`, `head:`, `kind:`, `role:`; builder flags | — | 12-tag limit and 80 characters (`agent_write.py:95`); `agent:` and `surface:` already used |
| G-B Campaign mirror [C2] | `cto_campaign.py` writes decisions, lanes and pool as agent-lane facts and restores `campaign.json` from them; decision schema gains reason, lane, PR, head | G-A | collides with governance lanes G04a/G04b; registry mirror stays the GitHub authority copy (S4) |
| G-C Event writers [C3] | hook-lane facts after a merge, a CI triage and an integration receipt; verdict mirror once lane G20 exists | new envelope surfaces with class and record caps | fail-open; on the relay carrier the result is RELAYED, so the timeline may have holes |
| G-D Hook read lane [new] | the hosted hook transport gains read operations for SessionStart surfaces | memory hook principal already maps hydrate and search (`mem:authz/hook_principal.py:65-66`) | F5; envelope tests |
| G-E Law [C17] | a dated CANONICAL_LAW section superseding §8.9 item 1 in full, item 2's "retrieval is on demand" for the brief, item 4 and item 5's receipt wording; covers the SessionStart read and write; restates item 3 unchanged | operator; protected-root procedure (`AGENTS.md:554-588`, PR stamp) | also INV-03b text, ADR-0034, rules 03, 87, 98, the skill; find and record why §8.9 removed hydration on 2026-10-13 first (R5) |
| G-F Brief [C15, C16, C18, C20, C21] | both hosts call the extended hydrate once with role, campaign, lane, changed paths and a deadline, and print the returned sections; `DEFERRED` line on expiry; parity fixture across both adapters | M-C, M-D, M-G, G-D, G-E | both hosts must read the same store (F14); `ops/memory/hydration.py` is extended, not reinvented |
| G-G Hand-off retirement [C10–C14] | hand-off items written as facts when they happen; the capsule keeps objective, next action and state digest and drops the rest; friction per occurrence keeps its existing GitHub issue intake and gains a memory fact; the Stop-hook hand-off duty, `session_debt.py handoff` and the two schemas retired last | M-C, M-E, G-F proven | hand-off has eleven sections (`ops/memory/session_handoff.py:36-51`), only Claude has the Stop duty; amends rule 42, `MODE.yaml:372,431`, skill `l9-end-session`; undoes lane G08; removes 25 tracked brief files here and 39 across EIE, CEG, Gate_SDK, l9-ci-core via each repository's CTO |
| G-H Seeding [A1] | a seeding session writes atomic facts through `memory.write_agent` with idempotent keys from pack decisions, the master ledger, the lesson corpora and repository standing facts | G-A, M-D | agent-lane only: the hook lane and the operator CLI are closed routes; seed text matching injection patterns or long digit runs is quarantined, so it is cleaned first |
| G-I Benchmark [A8, C9] | fixed ten-question cold-resume suite per pilot repository with expected answers bound to git and GitHub, pass threshold and token cost | G-F | `memory.record_reuse` is hook-forbidden and writes a record per event; hit accounting needs a different signal |
| G-J Just-in-time rules [A7] | rules are selected from the local governance clone by the paths and actions in play (the existing glob-scoped mechanism, extended), not from memory; the always-loaded set is reduced to the authority chain, safety rules and an index of what loads when; start-up tokens measured before and after | — (independent of memory) | operator decision R4: kept as an improvement. No rule text or summary is stored in memory, so a memory outage removes no rule (§8.9 item 3) and no summary plane is created (rule 01); changing which rules are `alwaysApply` is a rule change per file |

## 7. Cross-repository contracts

| Interface | Schema owner | Consumer | Carried by |
|---|---|---|---|
| Search and list selectors | memory (`contracts/requests.py`) | `ops/memory/control_plane_client.py`, hooks, `cto_campaign.py` | package release, then `memory-binding.json` `expected_package_version` and `required_cli_operations`, `pyproject.toml`, `uv.lock`, a dated §8.x pin section |
| Extended hydrate request and sectioned response | memory | `ops/memory/hydration.py`, both SessionStart hooks | same |
| Tag vocabulary | Cursor-Governance (`AGENT_WRITE_CONTRACT.md`) | memory treats tags as opaque | contract version bump |
| Trust derivation per door | memory | brief printing, write builder | package release |
| Typed payload schemas (decision, lane state) | Cursor-Governance defines; memory stores uninterpreted | `cto_campaign.py` | governed-candidate ingress |
| Grants for new principals or namespaces | memory decides (INV-07); operator edits runtime env on the host | all | operator act |

Hosted deployment and the consumer pin move separately (CANONICAL_LAW §8.13): a slice is usable by agents only when
both have moved.

## 8. Phases and exit criteria

| Phase | Slices | Exit criterion |
|---|---|---|
| P0 | none; memory reachable from both hosts on the hosted store (the memory campaign's current work) | one fact written from Claude Code is read from Cursor and the reverse |
| P1 | M-A, M-B, M-C, M-D; G-A, G-B, G-C, G-H, G-J | after a forced container reclaim a CTO restores its campaign record from memory; 100% of merges in the pilot have a lane event; seeded facts answer 7 of 10 benchmark questions by search |
| P2 | M-E, M-F, M-G; G-D, G-E, G-F, G-I | both hosts print the same brief for the same repository and role; a forced outage and a forced slow response each start the session inside the hook budget; benchmark 9 of 10 from the brief alone |
| P3 | M-H; G-G | a pilot campaign runs with no status-row or pack-update PR and no hand-off file; docs PRs are specs plus one closing summary |
| Later | deferred items | deployment change approved |

Rollback: every G slice is behind a switch defaulting off; G-G's retirements happen only after P2's exit criterion has
held for one full campaign, and seeded facts carry a `seeded` tag so maintenance can retire them as a set.

## 9. Operator decisions

Stand as answered on 2026-12-01: S4 (GitHub stays the authority copy of operator decisions), S5 (model recorded as
a declared field), S6 (memory CTO builds the memory slices after v3.1.0), S7 (end-session briefs retired), S8
(SessionStart rebuilt), S9 for backfill, trust, curation, injection and secrets, recovery, operator view and benchmark.

Re-opened by the audit and answered the same day:

| Id | Was | Problem | Options (recommended first) |
|---|---|---|---|
| R1 (S1) | state may live in memory once export exists | ANSWERED 2026-12-01: org invariants bind from `Quantum-L9/.github`. Read at authority main `d0d2927`: L9-PROV-001 requires a derived artifact to preserve provenance to its authoritative inputs; L9-COORD-001 ties a derived result to its governing coordinates; L9-ORG-004 requires one canonical source for org invariants (`semantics/invariants.yaml:107-120`, `policies/ORG_INVARIANTS.yaml:564`). None requires campaign state to be in git. Master's reading, not a `.github` ruling | S1 stands on one condition: every memory record that carries campaign state names its source and commit, and the export (M-F) preserves them |
| R2 (S2) | `campaign/{id}` namespace for cross-repository facts | ANSWERED 2026-12-01: TAGS. No campaign namespace and no law change | each cross-repository fact is written once per affected repository namespace with the same `campaign:` tag and the same idempotency key in every namespace, so a correction is applied to all copies mechanically; reads span namespaces and filter by the tag. Slice M-B needs no new namespace grants |
| R3 (S3) | an author may supersede its own record | ANSWERED 2026-12-01: AUTHORITY. The 2026-11-22 decision in ADR-007 stands | an agent writes a correction record that references the record it corrects; deterministic maintenance, which already holds the retirement right, retires the referenced record. Until maintenance runs, reads treat a referenced record as superseded-pending and rank the correction above it. No retirement right is granted to any agent door; a narrow curator grant stays a later option |
| R4 (A7) | shrink always-loaded rules through the brief | ANSWERED 2026-12-01: "Just in time is an improvement". Kept, redesigned so memory is not involved | slice G-J: selection from the local governance clone |

R5, why hydration was removed from SessionStart on 2026-10-13: operator, 2026-12-01, "It was removed because it wasn't
working". G-E and G-F therefore start with a root-cause step: reproduce what failed (the Claude hook has a 25 s ceiling
and loses all output on timeout; the hosted transport has no read lane) and prove the new path against it.

Open, not blocking P1: who the curator principal is beyond `nightly-maintenance`; where the operator view is shown; whether
scheduled backups of the hosted database run (defined in l9-deploy, not in the memory repository).

## 10. Collisions and security review

- Memory repository open work: PRs #199–#202 and branch `agent/lm-1/cursor-http` (campaign memory-last-mile-v1)
  touch `cli.py`, `contracts/identity.py` and the OAuth integration tests; slices M-C to M-G follow them.
- Cursor-Governance lanes: G04a (#1238), G04b (#1228), G08 (#1211) and G10 (#1234) are merged, so G-B, G-C and G-G
  build on shipped code (only G04a's design-first part D3 is open); G13 (roles), G20 (verdict record) and G27 (pack
  publication) are designed and unbuilt, and G-C's verdict mirror and R1 depend on them.
- The memory campaign named as its own in Cursor-Governance: `ops/memory/auth0_native_oauth.py`,
  `ops/memory/mcp_instantiation.py`, `ops/memory/agent_identity.py`, the adapter directories. M-D and G-F touch that ground.
- Security review points: caller-set trust until M-D; glob grants reaching every campaign; export bundles carrying
  quarantined or personal records; the brief as an injection carrier; who attests an operator quote; read grants for
  hook principals; volume, since phase-lock and conflicts read every active record in a namespace
  (`mem:services/memory_service.py:1359-1368`) and lane events will grow that set.

## 11. Evidence status and traceability

Checked by the master: binding pin 3.0.1; tag grammar; `campaign_local` template; no `recorded_after` in
`requests.py`; `supersedes` write argument; `maintain` grants exist on non-OAuth doors; credential pattern in the
write builder; both registry refusal messages; §8.9 text; projected rule corpus about 209–234 KB; lesson corpora 62 KB.
Everything else is from the two audits and carries their references; none is re-checked.

First-draft ids map as: M2, M6, M11 → M-C; M3 → M-D; M1, M4 → M-E; M7 → M-F; M12 → M-G; M8, M9 → M-H; M5 → M-B
and R2; M10, M13 → deferred; C1 → G-A; C2 → G-B; C3 → G-C; C4, C10–C14 → G-G; C5 unchanged (briefs embed operator
decisions verbatim); C6 → R1; C7 folded into G-E; C8 → after G-F (the same printed brief for hosts without a binding);
C9, A8 → G-I; C15–C21 → G-D, G-E, G-F; C19 as durable session-open and close facts in G-C; A1 → G-H; A2, A4 → M-D;
A3 → M-B and M-H; A5 → M-B and deferred; A6 → after M-C and M-E; A7 → G-J.

UNKNOWN: whether the hosted hook transport's read gap also exists server-side; whether an org-level change is needed
for R1; whether hosted backups are scheduled; Gemini's memory binding state.

## 12. Corrections from the memory campaign's audit (2026-12-01)

The memory campaign audited this pack and published the executable build plan for its repository:
`Quantum-L9/l9-graphiti-memory` PR #206, `docs/campaigns/MEM_STATE_01_Memory_2026-12-01/EXECUTABLE_SPEC.md`
(head `d1ab7a1` when notified). That document replaces section 5 as the build plan for the memory repository; this pack
stays the design of record. Its section 7 lists corrections for the Cursor-Governance slices. As relayed by the memory
master, not re-checked here:

| Slice | Correction | Consequence |
|---|---|---|
| G-D, G-E, G-F | A SessionStart read on the hook lane costs at least one machine-to-machine token per start, resume, clear and compact per agent; the month's quota is exhausted and CANONICAL_LAW §8.12 item 3 forbids cross-process caching. A hook read would also need an operator edit of `L9_MEMORY_HOOK_PRINCIPALS_JSON` | route the brief through the user-delegated OAuth agent lane instead (Claude account connector, or `l9-memory --remote-url` with a host token after memory #205; Cursor native PKCE after memory #201); G-E must permit that path; G-D as written is not built |
| G-A (R2) | memory stores idempotency per (tenant, namespace, key), so one key in every namespace works, but the write builder's default key embeds the namespace (`AGENT_WRITE_CONTRACT.md:40`, `agent_write.py:291`) | G-A passes an explicit `campaign:<id>:<digest>` key for cross-repository facts |
| section 7 | deploy and pin cannot move independently: older pinned clients reject new response fields (`mem:remote_client.py:797-805`) | every memory release reaches agents only after a compatibility release (M-0) is pinned, then through one atomic pin PR |
| M-E (R3), F10 | nightly maintenance has never completed and cannot reach the hosted store from a GitHub runner | authority-based retirement and capsule curation do not run until a deployment track lands; reads stay correct through the R3 ranking rule, which therefore carries the correction on its own until then |
| G-C, G-I, G-G | "100% of merges have a lane event" contradicts fail-open; G-I belongs in P1; CANONICAL_LAW §8.12 item 6 versus memory ADR-007:147-154 must be resolved before G-G | P1 exit criterion for G-C becomes "every merge either has a lane event or a recorded write failure"; G-I moves to P1 |

Earliest releases, per the memory master: read selectors (first part of M-C) in 3.2.0, after M-0 is released and pinned
(M-0 may fold into 3.1.0, an operator decision on the memory side); the enumerating list read in 3.3.0.
