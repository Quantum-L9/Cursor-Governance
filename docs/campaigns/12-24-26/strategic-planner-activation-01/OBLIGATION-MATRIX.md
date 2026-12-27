# STRATEGIC-PLANNER-ACTIVATION-01 — obligation matrix

Obligation → implementation → evidence, for the existing Strategic Planner mode (`/planner`,
`skills/l9-strategic-plan`). Recovered 2026-12-24 at Cursor-Governance `8e2f1a04`,
`Quantum-L9/.github` main `a30754a6` (admitted release v3.62.0, admitted head `218057b0`).

Every design source below says of itself that it is non-normative. The enforceable contract is
`governance/planner-mode/MODE.yaml` plus the `.github` semantics. This file claims no admission,
grant or authority, and it is updated by each slice of the campaign.

**Status words.** `complete`: implemented and evidenced. `partial`: some of it exists; the gap is
named. `missing`: nothing implements it yet; the slice that will is named. `blocked`: needs an
owner outside this repository; the owner is named. `superseded` / `obsolete`: by what.
A row is never `complete` on the strength of a mock, a fixture or a green unit test alone when
the obligation is about a live system: those rows say `NOT_RUN` until a live witness exists.

Line numbers for MODE and CMD are as of `8e2f1a04`; this campaign's slices move them, so later rows cite keys.

**Source keys.** FP1 = `docs/campaigns/founder-promotion/FP-1-planner-activation.md`;
F05–F16 = `docs/campaigns/founder-promotion/NN-*.md`; R01, R02 = `docs/roadmap/planner/0N-*.md`;
IDX = `docs/roadmap/planner/PLANNER_META_PLANNER_SOURCE_INDEX.md`;
COM = `docs/roadmap/planner/L9 STRATEGIC PLANNER — INAUGURAL COMMISSIONING PROMPT.md`;
E20 = `docs/roadmap/l9/20-distributed-intelligence-execution-engine.md`;
P01–P05 = `docs/campaigns/12-10-25/planner-agent/`; MODE = `governance/planner-mode/MODE.yaml`;
CMD = `commands/planner.md`.

**Slices.** PR-F = Foundation candidate in `Quantum-L9/.github`. PR-1 = convergence (this
slice). PR-B = bundles and Strategic Value v2. PR-2 = Memory persistence and admission.
PR-3 = State and reconciliation. PR-4 = views and handoffs. PR-5 = commissioning and qualification.

## Founder decisions that shape the rows (2026-12-24)

1. Strategic Authority grant: "Like architect and cto". Implemented reading: the mode contract
   grants nothing; authority is the operator's own typed instruction, for the exact subject, in a
   session where planner mode is ACTIVE. No GitHub-comment grant, no standing grant file.
2. The three Foundation gaps go in one `.github` candidate PR; the founder admits and merges.
3. Per-slice `agent/claude-code/spa01-<slice>` branches.

## Obligations outside this repository's write scope

| # | Obligation | Owner | Evidence | Route |
|---|---|---|---|---|
| F-1 | Initialization contract: the revision-candidate schema requires `predecessor`; the episode schema requires `plan_revision_ref` and `plan_graph_digest`. A first revision and an inaugural episode are not expressible. | Foundation | `generated/governance/strategic_planning_context/projections/strategic_plan_revision_candidate_schema.projection.json`, `strategic_planning_episode_schema.projection.json` | PR-F |
| F-2 | Digest coverage rule for `graph_digest`, `candidate_digest`, `episode_digest`, `closure_digest`. | Foundation | `.github` `semantics/projection_engine_contract.yaml:45-64` defines `canonical_json` and `semantic_digest`, not what each of these covers | PR-F |
| F-3 | Current Meta View source: `current_meta_view {ref, digest}` is required by the episode schema and nothing declares its source. | Foundation | episode schema projection | PR-F |
| F-4 | Strategic Authority grant form and location. | Founder | FP1:141-142 | decided 2026-12-24; PR-2 |
| F-5 | First authoritative Plan content and its exact-subject admission. | Founder | FP1:119-120 | PR-5 presents one decision |
| E-1 | Gate identity for State on the hosted Claude Code surface: the Infisical machine identity is refused (`http 401 … temporarily locked`), so the State signing key does not bind. The `l9_state` client itself installs once `Quantum-L9/l9-state` is attached to the session. | Environment | `ops/secrets/capability_bind.py --check L9_STATE_SIGNING_PRIVATE_KEY_CLAUDE_CODE` | reported |
| E-2 | The account Memory connector failed to connect (HTTP 502) in the commissioning session. | Memory / connector | session MCP status | reported |
| M-1 | `supersedes` needs MAINTAIN, which no agent-reachable door holds. | Memory | `l9-graphiti-memory` `services/memory_service.py:259-262` | designed around: head = the one admitted manifest no admitted manifest names as predecessor |
| M-2 | `state.list` and `state.history` exist in State and its client but are not wired or admitted for the Cursor-Governance consumer; no campaign index exists. | State / Gate | `ops/autonomy/cto_state_backend.py:179-189`, `governance/cto-mode/state/consumer-contract.yaml` | designed around: discovery walks from named roots and reports partial coverage |

## Activation and projections

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-1 | Opt-in, default off, session-bound | MODE:33-44 | `ops/autonomy/projection_mode.py` `evaluate`, `request` | complete |
| O-2 | ACTIVE only when every required projection is `ADMITTED_AND_CURRENT` | MODE role_activation | `projection_mode.py` `evaluate`; all seven verified against v3.62.0 on 2026-12-24 | complete |
| O-3 | A blocked projection stays blocked; no reconstruction | COM:53 | `evaluate` returns `load: []` when BLOCKED; CMD | complete |
| O-4 | Bind `strategic-planner@2` | FP1:69-79 | MODE `selection.basis` (#2245) | complete |
| O-5 | Six required domains plus `strategic-planning-context@2` | FP1:39-43 | MODE `selection.projections` | complete |
| O-6 | Conditional and specialised contexts load per task, verified first | P05:334-357 | MODE `conditional_projections`; `planner_mode.py load-conditional`; `tests/ops/autonomy/test_planner_conditional.py` | complete for the two conditional domains; `strategic-planner-value@2` reports `BINDING_ABSENT` until PR-B; `strategic-planner-interaction@1` has no binding (missing, no slice: no task needs it yet) |
| O-7 | Binding bundle from the existing producer, never by hand | FP1:72 | `tools/authority/produce_projection_bundle.py` `BINDINGS` | missing → PR-B (or `UPSTREAM_BLOCKED`, owner `.github` / compiler) |
| O-8 | Skill reuses the shared consumer verifier | P05:474-500 | bindings declare `verify_architecture_intelligence.py` over `verify_canonical_binding.py` | complete |
| O-9 | Bundle integrity, admission, consumer binding, host activation and Strategic Authority stay distinct | P05:520-527 | `skills/l9-strategic-plan/SKILL.md` binding section (ACTIVE is not the bundle); MODE | complete |
| O-10 | Consumption receipt only when ACTIVE with matching digests | FP1:92-102 | `planner_mode.py consume` | complete |
| O-11 | An active mode is not proof the skill ran | P05:625-629 | receipt claim text; README status table | complete (as a stated limit) |
| O-12 | 14 predecessor migration selections each get a proven disposition | P01:242-256 | `references/l9-consumer-binding.md` | partial → PR-B (survival table) |
| O-13 | V1 numerical Strategic Value retired as current law only after its protections are proven | P05:848-881 | `scripts/verify_sv_binding.py` still V1 | missing → PR-B |
| O-14 | Fresh Cursor and Claude Code sessions activate the same skill | P05:677-695 | Claude Code: installed command and skill byte-identical to the repo. Cursor: not verifiable on the commissioning host | partial; Cursor `NOT_RUN` → PR-5 runbook |
| O-15 | ChatGPT distribution published, pinned, verified | P05:1333-1456 | none | missing; outside this campaign's hosts (MODE lists `claude-code`, `cursor`); reported |

## Plan persistence (Memory)

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-16 | The authoritative Plan persists through Memory | R01:39-54 | none yet | missing → PR-2 |
| O-17 | Retrieve before create; never a competitor | COM:141-158 | CMD; `retrieve-verify` | missing → PR-2 |
| O-18 | Proven absence distinct from failed retrieval, unavailable Memory, missing permission | COM:160 | MODE `retrieval_key.absence`; CMD | partial (declared) → PR-2 (enforced) |
| O-19 | One retrieval key in MODE `plan_access` | FP1:115-117 | MODE `plan_access.retrieval_key` (`namespace`, `repository`, `tag`); `tags` lists the companion record kinds | complete as a declaration; no code reads it until PR-2 |
| O-20 | Plan check validates a retrieved revision; refuses a candidate presented as the Plan | FP1:117-124 | `ops/autonomy/strategic_plan.py check` | complete (structure); digest binding `UNVERIFIED` until F-2 |
| O-21 | A fresh session retrieves the revision with no manual rehydration | FP1:122-124 | none yet | missing → PR-2; live witness PR-5 |
| O-22 | Revisions immutable; the current one unambiguous | COM:432 | Memory records are content-immutable; head rule | missing → PR-2 |
| O-23 | Four node kinds, five relations only | COM:204-229 | `strategic_plan.py check` reads the projected schema | complete |
| O-24 | Every material `enables` traces to a Strategic Hypothesis | COM:221 | `strategic_plan.py check` checks `hypothesis_ref` on an `enables` relation; MODE constraints | complete for a revision under check → PR-4 also flags an untraced `enables` in the views |
| O-25 | Missing graph intelligence never blocks | COM:428-430 | MODE `graph_intelligence`; CMD | complete |
| O-26 | Storing something in Memory does not make it Strategy | P05:1203-1218 | MODE `retrieval_key` comment; SKILL | complete (declared) → PR-2 (enforced: only an admitted manifest is the Plan) |

## Plan Keeper admission and mutation

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-27 | One Planner, one Plan, one governed mutation path | F07:3-13 | MODE `plan_access.mutation` | partial → PR-2 |
| O-28 | Exploration never mutates strategy | F07:9-11 | episodes are non-authoritative by schema | complete |
| O-29 | A candidate never self-admits | FP1:32-33 | `strategic_plan.py candidate`, `admit` | complete |
| O-30 | Candidate binds predecessor revision and digest, episode, authority, proposed graph digest | COM:400-402 | `strategic_plan.py candidate` | complete (structure); digests `UNVERIFIED` until F-2 |
| O-31 | Initial establishment uses the admitted initialization contract | COM:156-164 | none | blocked: F-1 (Foundation) |
| O-32 | `admit` refuses on no grant, another scope's grant, stale base | FP1:136-145 | refuses always today | missing → PR-2 |
| O-33 | With a valid grant `admit` emits `phase_lock` → `write_governed` arguments and nothing else | FP1:138-145 | none | missing → PR-2 |
| O-34 | The grant is explicit, durable, machine-readable, enforceable independently of Memory | F10 | founder decision 1 | missing → PR-2 (operator-instruction record) |
| O-35 | Admission presented as one consolidated decision | COM:414 | none | missing → PR-5 |
| O-36 | Affected closure computed; unrelated content preserved | COM:251 | schema projected; no code | missing → PR-3 |
| O-37 | Not every conversation creates a revision | P05:1124-1135 | at most one candidate per episode | missing → PR-3 |

## State integration

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-38 | State owns execution mechanics; the Planner is never a second execution authority | R01:54 | MODE `intended_consumer.not` | complete (declared) → PR-3 (read-only guard) |
| O-39 | The first real Master CTO continuity witness takes priority | COM:294 | not a Planner mechanism; a commissioning priority | carried into PR-5 dispositions |
| O-40 | Answer from current evidence of what happened, is underway and changed | F06:57-63 | none | missing → PR-3 |
| — | The design specifies no State read contract for the Planner | recovery finding | `ops/autonomy/planner_state.py` on the existing CTO State consumer | missing → PR-3 |

## Reconciliation and evidence

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-41 | A merged-PR outcome yields one immutable episode and at most one candidate | FP1:177-184 | `strategic_reconcile.py trigger` works; `episode` refuses | partial → PR-3 |
| O-42 | Reconciliation never admits or changes priorities | FP1:178-184 | module writes nothing | complete |
| O-43 | `episode` refuses naming each missing input | FP1:185-195 | `strategic_reconcile.py episode_refusal` | complete; becomes conditional per input → PR-3 |
| O-44 | Realized, qualified, deployed, consumed, valuable stay distinct | COM:253-277 | prose only | missing → PR-3 |
| O-45 | Agent-reported progress never stands in for target evidence | COM:275 | MODE `must_not` | missing as a check → PR-3 |
| O-46 | Readiness ordinal, tied to a deliverable and revision | P05:993-1035 | `references/priority.md` | partial → PR-3 |
| O-47 | An evidence change never mutates the Plan directly | COM:281 | nothing writes the Plan | complete |
| O-48 | The daily intelligence brief is consumed, not regenerated | P05:1234-1242 | `ops/scripts/intelligence_index.py` now reads the committed index | complete (was broken: wrong path) |
| O-49 | No claim of continuous operation until qualified | COM:522 | README status table | complete (as a stated limit) |

## Seven views

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-50 | Seven views from one Plan, no store per view | MODE views | CMD names all seven; no computation | missing → PR-4 |
| O-51 | Opening screen content | CMD | CMD default screen | partial (prose) → PR-4 |
| O-52 | A stale view refreshes without changing Strategy | P05:1874 | none | missing → PR-4 |

## Handoffs

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-53 | Downstream Plan access read-only and scoped | F07:49-63 | `strategic_handoff.py` | partial → PR-4 |
| O-54 | Handoff carries goal, scope, acceptance criteria, authority ceiling, causal context | FP1:156-162 | private assembler exists | partial → PR-4 |
| O-55 | Refuses a candidate or unadmitted revision | FP1:161-171 | refuses everything today | partial → PR-4 |
| O-56 | CTO access narrows from full reader to scoped projection | F07:77-83 | MODE still lists `cto_mode` and `architect_mode` as full readers | not changed: FP-1 makes this wait on a recorded CTO answer; reported, no slice |
| O-57 | A recommendation is never a command | P05:1503-1517 | `authority_effect: none` | complete |
| O-58 | Coding agents get no Plan graph access | MODE `plan_access.coding_agents` | MODE `coding_agents` | complete (declared) |

## Meta-Planner continuity

| O | Obligation | Source | Implementation | Status |
|---|---|---|---|---|
| O-59 | Meta-Planner advisory, never mutating | F16:48-50 | `governance/meta-planner-mode/MODE.yaml` | complete |
| O-60 | Exact episodes, hypotheses and expected outcomes captured from the first session | F16:136 | none | missing → PR-3, PR-4 |
| O-61 | Meta-Planner realization is not a prerequisite | F16:140 | F-3 asks Foundation for the no-Meta-View value | blocked on F-3 for a schema-valid episode |
| O-62 | Qualification is a real Planner → Meta-Planner → Planner loop | R02:58 | none | `NOT_RUN`; after first admitted Plan |

## Commissioning

| O | Obligation | Source | Status |
|---|---|---|---|
| O-63 | Recursive source census | COM:75-129 | missing → PR-5 |
| O-64 | Every material intention gets one of nine dispositions | COM:233-245 | missing → PR-5 |
| O-65 | All 35 targets each get a disposition | COM:112 | missing → PR-5 |
| O-66 | Protected frontier preserved (State, Compiler, Cursor-Governance continuity, Memory) | COM:283-302 | missing → PR-5 |
| O-67 | Each new initiative names six things | COM:371-378 | MODE `promotion_rule` (three of six) → PR-3 classifier, PR-5 |
| O-68 | Commercial trunk `OP-0 → RV-DOMAIN → SALE-0` not silently replaced | P01:105-113 | missing → PR-5 |
| O-69 | Inaugural episode records inputs, alternatives, hypotheses, Unknowns, decision | COM:384-398 | blocked on F-1, F-3 for a schema-valid episode; draft → PR-5 |

## Qualification

| O | Obligation | Source | Status |
|---|---|---|---|
| O-70 | Witness A: exact readback of identity, revision, digest, contents, authority | COM:465-469 | `NOT_RUN` |
| O-71 | Witness B: recovery in a fresh session | COM:471-483 | `NOT_RUN` |
| O-72 | Witness C: a later episode retains the Plan or proposes a bound successor | COM:485-493 | `NOT_RUN` |
| O-73 | Witness D: no second authoritative Plan | COM:495-497 | `NOT_RUN` |
| O-74 | Witness E: intent coverage incl. the full target register | COM:499-503 | `NOT_RUN` |
| O-75 | Reports distinguish PREPARED, VALIDATED, ADMITTED, PERSISTED, RECOVERED, OPERATIONAL | COM:567-569 | → PR-5 |
| O-76 | Behavioural cases run on real sessions with independent review | P05:1955-2005 | `NOT_RUN` (README) |
| O-77 | Final acceptance question answered in a new session with no supplied roadmap | COM:571-579 | `NOT_RUN`; depends on F-1…F-5 |

## Boundaries

| O | Obligation | Source | Status |
|---|---|---|---|
| O-78 | No new Node, repository, runtime, graph service, Plan store or second Plan Keeper | FP1:28-29 | kept |
| O-79 | CEG projection is not a commissioning prerequisite | R01:112-125 | kept |
| O-80 | Commissioning performs no implementation, deployment, Foundation change, CTO campaign or Emma activation | COM:530-547 | kept for the commissioning step; the one Foundation candidate is a separate, founder-authorised slice |
| O-81 | The Strategic Value screen carries no number | MODE `strategic_value_appraisal.numeric_score` | complete (`planner_mode.py check_appraisal`) |
| O-82 | Manual plan maintenance eliminated | F06:67-69 | `NOT_RUN`; depends on O-77 |

## Findings from recovery, with dispositions

| # | Finding | Disposition |
|---|---|---|
| D1 | The mode "drives" a skill the model cannot invoke, by a relative path | fixed in PR-1: the command reads the skill by its governance-clone path |
| D2 | The skill's tier was `UNTRIAGED` | fixed in PR-1: `explicit_only` with its reason |
| D3 | Conditional projections had no load route | fixed in PR-1 (O-6) |
| D4 | The skill told readers to preserve `contracts-conformance@1` | fixed in PR-1 |
| D5 | ACTIVE mode vs `L9_DOMAIN_BINDING_BLOCKED` | fixed in PR-1 (SKILL says what ACTIVE proves); the bundle itself → PR-B |
| D6 | Required bundles come from three `.github` revisions | no change: each verifies `ADMITTED_AND_CURRENT` against v3.62.0; whether COMPOSE-001 requires one revision is a Foundation reading, reported |
| D7 | Strategic Value v1 vs v2 inside the skill | → PR-B |
| D8 | Stale skill README | fixed in PR-1 |
| D9 | `.github` narrative files say "Proposed" where the decision record says `admit` | owner's record; reported, not changed |
| D10 | `commands/architect.md`, architect MODE and the Cursor host binding cite `strategic-planner@1` | no change: `@1` is still admitted with the same six domains and is architect mode's own basis; rebasing it is that mode's change |
| D11 | MODE names CTO and architect modes as full Plan readers | no change (O-56) |
| D12 | A docs filing (#2241, 2026-12-20) moved the intelligence index out of `docs/progress-reports/`; the reader kept the old path and printed `INTEL UNKNOWN` | fixed in PR-1 (O-48): the reader follows the committed file and a test pins the path. The publisher's task prompt (`docs/progress-reports/12-06-26/03-morning-executive-intelligence-task-prompt.md:684-686`) still names the old path: reported, not rewritten (historical prompt) |
| D13 | FP-1 says two roadmap sources were not found and proposes `plan-check` in `planner_mode.py` | addendum in FP-1 (append-only) |
| D14 | The pre-staged Strategic Value patches no longer apply | → PR-B re-derives them on current main |
| D15 | `l9-strategic-plan` scripts accept only files under the current directory | reported; no slice changes it |
| D16 | `architect_mode.py` loads the planner contract for its Strategic Value appraisal, so a malformed `conditional_projections` also rejects that appraisal | accepted: one contract, one validator; reported |
| D17 | `load-conditional` echoes the task requirement and records it nowhere; `consume` does not cover conditional views | accepted and stated in the docstring: a read gate, not an audit trail |

## Status after the slices were published (2026-12-24)

This section supersedes the Status column above for the rows it names. Rows it does not name
are unchanged. A row citing a pull request is in effect on `main` only once that pull request
is merged.

**Slices.** PR-1 is #2341 (merged, `2058716`). PR-B is #2345 (merged, `a94894b`). PR-2 is #2349 (merged, `e97a921`).
PR-3 is #2347 (merged, `78fe5fc`). PR-4 is #2348 (merged, `fbd63d2`). PR-F is `Quantum-L9/.github#457`. The commissioning pack is
`Quantum-L9/l9-wip#55` (merged, private; see `COMMISSIONING-PACK-POINTER.md`).

**Words used here.** `implemented`: code and owning tests exist. `fail-closed`: implemented, and
refuses on the projection bound today until the named Foundation rule is admitted and rebound.
`NOT_RUN`: no live witness exists. An `implemented` row is not a live qualification.

### Outside this repository

| # | Now |
|---|---|
| F-1, F-2, F-3 | Proposed as one candidate, v3.68.0, in `Quantum-L9/.github#457`. Green; held behind the releases ahead of it. Not admitted. |
| F-4 | Implemented in #2349 as the operator's typed line (`admit strategic plan <plan_ref> candidate <sha256> graph <sha256>`, whole prompt, planner mode ACTIVE). Residual trust is stated in ADR-0064. |
| F-5 | Candidate prepared in `Quantum-L9/l9-wip#55` (merged; filing it admits nothing). Not admitted; `admit` refuses until F-1 and F-2 are admitted. |
| F-6 (new) | Nothing admitted says what `strategic_authority_ref` resolves to. `admit` refuses with `STRATEGIC_AUTHORITY_REF_UNRESOLVED`. Owner: Foundation. Not in #457. |
| E-1 | Cleared on 2026-12-24: the State signing key binds, and a live `state.get` through Gate returned this session's record at revision 7. |
| E-2 | Cleared on 2026-12-24 21:31 UTC. A complete live listing by the retrieval key returned no record, and `retrieve-verify` on it answered `PROVEN_ABSENT` (exit 4): no Strategic Plan exists in Memory. The listing covers active, superseded and archived records; quarantined ones need administrator authority and were not read. Memory's graph projection was unhealthy at the time; the Plan does not use it. |
| M-1 | Unchanged. Additional consequence found in review: one junk manifest-tagged record blocks a first admission until a Memory maintainer removes it (ADR-0064). |
| M-2 | Unchanged. Discovery walks from named roots; no campaign index. |

### Activation and projections

| O | Now |
|---|---|
| O-6 | complete: `strategic-planner-value@2` loads on a task requirement (`LOADED` on main `a94894b`). `strategic-planner-interaction@1` still has no binding. |
| O-7 | partial: the binding bundle is produced by the real producer and committed (#2345). Its activation is `blocked` on `cross_domain_composition: not_produced` upstream, and no CI job replays it. |
| O-12 | partial: the two authority coordinates are carried by `strategic-planner-value@2` (#2345), stated in `references/l9-consumer-binding.md` as a candidate disposition, not proof. The twelve game-theory selectors are not migrated: `strategic-planner-interaction@1` has no successor and no committed bundle. `PREDECESSOR_MIGRATION_UNRESOLVED` stands. Owner of a successor: Foundation. |
| O-13 | complete: v2 is the current generation; v1 verifies only as historical (#2345). The Foundation downstream-usable rung for this subject is not on record (UNKNOWN). |

### Plan persistence and admission (#2349)

| O | Now |
|---|---|
| O-16, O-17 | implemented, fail-closed: `ops/memory/plan_write.py`, `strategic_plan.py retrieve-verify`. Live: the keyed read is witnessed (E-2), and a dry-run part write was admitted with the digest the builder computed; nothing was stored. A stored round-trip is `NOT_RUN`. |
| O-18 | implemented: `PROVEN_ABSENT` (4) is distinct from a failed or denied read (3), `ADMISSION_UNVERIFIED` (5), `HEAD_UNCERTAIN` (6) and `ADMISSION_REVOKED` (7). Only `VERIFIED` exits 0. |
| O-19 | complete: the builder and the reader load the key from the mode contract; MODE 1.4.0 declares the revocation tag. |
| O-20, O-30 | unchanged: digest binding is `UNVERIFIED` until F-2. |
| O-21 | implemented, `NOT_RUN` live. |
| O-22 | implemented: the head is the verified, non-withdrawn manifest with no verified, non-withdrawn descendant; two such leaves are `PLAN_HEAD_AMBIGUOUS`. |
| O-26, O-27 | implemented: only a manifest whose admission verifies is the Plan; one builder, one reader, one admit path. |
| O-31 | blocked: F-1. `admit` refuses `INITIALIZATION_UNDECLARED`. |
| O-32, O-33, O-34 | implemented, fail-closed: grant grammar, refusals and the emitted `phase_lock` → `write_governed` arguments are tested; nothing writes. |
| O-35 | prepared in `l9-wip#55` (`07-FOUNDER-DECISION.md`). |

### State and reconciliation (#2347)

| O | Now |
|---|---|
| O-38 | implemented: `planner_state.py` sends only `state.get` and `state.events`; a guard refuses every other action. Live read witnessed on 2026-12-24 (status `OK`). |
| O-36, O-37 | implemented: closure from in-process evidence only; a material change yields at most one revision candidate. |
| O-40 | implemented; needs a verified revision to answer against a Plan. |
| O-41, O-43 | implemented: the episode assembler names each missing input; it still refuses on the bound projection (F-2, F-3). |
| O-44, O-45, O-46 | implemented: a ranking rung comes only from evidence fetched in-process. Reachable: implemented, deployed, qualified. Operational, consumed and demonstrated value are unreachable and stay UNKNOWN. File-supplied or agent-asserted input never ranks. |
| O-60 | implemented as record shapes (episode, outcome evidence); no live episode exists. |
| O-67 | implemented: ADVANCE / PARK / ESCALATE records hypothesis and wake condition. |

### Views and handoffs (#2348)

| O | Now |
|---|---|
| O-50, O-51, O-52 | implemented, refusing: seven views from one revision, no store per view. They render only from a revision the in-process verifier (`strategic_plan.retrieve_verify_file`, from #2349) reports `VERIFIED`; on the projection bound today that never happens, so they refuse. |
| O-24 | implemented in the views as well. |
| O-53, O-54, O-55 | implemented, refusing: one node, read-only, `authority_effect: none`; the ceiling is carried as the issuer's statement with `UNVERIFIED_NO_DECLARED_VOCABULARY`. |
| O-59 | unchanged; `strategic_views.py episodes` reads only and labels a document's words as stated. |

### Commissioning and qualification

| O | Now |
|---|---|
| O-63 to O-66, O-68 | prepared in `l9-wip#55`: source census, dispositions for every recovered intention and all targets, protected frontier, commercial trunk. A candidate source, not an admission. |
| O-69 | draft in `l9-wip#55`; a schema-valid episode is blocked on F-1 and F-3. |
| O-39 | E-1 cleared; no Master CTO continuity witness was run by this campaign. |
| O-70 to O-77, O-82 | `NOT_RUN`. They need an admitted Plan (F-1, F-2, F-5, F-6). |

### What remains, by owner

- **Founder:** admit `.github#457` in its place in the release order; decide F-6; decide the
  commissioning questions and type the admit line for the first Plan; judge whether a typed
  line in a session is a strong enough anchor for Strategic Authority (ADR-0064).
- **This campaign:** rebind `strategic-planning-context` after #457 is admitted; run the live
  witnesses. The views, the handoff and the reconciler read the Plan only through the
  in-process verifier, and `commands/planner.md` names every tool (#2347, #2348).
- **Authority-ceiling vocabulary** for handoffs: a contract decision; none is admitted.
- **Command Center client owner:** a named snapshot reader; the reconciler uses the generic fetch.

## Operational closure slice (2026-12-26)

This section supersedes the rows it names. `implemented` still means code and owning tests, never
a live qualification.

| # | Now |
|---|---|
| F-1, F-2, F-3, F-6 | closed. Foundation v3.64.0 (`Quantum-L9/.github#469`, merged at `bd9cf664`, containing #457) admits the initialization, digest and Meta View rules. Every bundle that release made stale is produced from that commit; all sixteen read as admitted and current on 2026-12-26. F-6: `strategic_plan.py` requires the candidate and its graph to name `l9.authority/strategic`, on admit and on read. |
| O-79 | Kept: no witness of the first Plan waits on CEG. The projection below is a separate obligation of the operational closure brief. |
| P-1 (new) Planner to CEG | implemented: `ops/autonomy/planner_ceg.py project`, over the `l9-ops` pack in `Quantum-L9/Cognitive.Engine.Graphs#888`. Only the head verified in-process is sent. Live: `NOT_RUN`; `l9-ops` is served by no deployed CEG and the Gate key holds no CEG action. |
| P-2 (new) CEG to Planner | implemented: `planner_ceg.py frontier` checks what CEG returned against the verified Plan; `strategic_reconcile.py evidence --ceg` admits only a `CURRENT` reading, as claims with no readiness rung. Live: `NOT_RUN`. |
| P-3 (new) Plan to campaign | implemented with no State schema change: `strategic_handoff.py --campaign` prints one decision line, the commissioned session records it, `planner_state.py` reads it back as `plan_refs`. Live: `NOT_RUN`. |
| P-4 (new) repositories CEG does not hold | A target's repository link is refused by name until that repository has a published Topology Packet. Owner: `Quantum-L9/l9-constellation-topology` and each repository. |
| O-2 | Restored: v3.63.0 had made architecture, capabilities-dependencies and evidence-provenance stale, so planner mode was BLOCKED on `main`. All thirteen bindings read `ADMITTED_AND_CURRENT` at `.github@1a98aa83` on 2026-12-26. `architecture-intelligence@1` was stale too and is rebound with them. CI resolves admission from evidence recorded on `.github` main; v3.63.0's arrived with `.github#470`; v3.64.0's is captured after its merge, so the verify jobs may read STALE until it is delivered. |
