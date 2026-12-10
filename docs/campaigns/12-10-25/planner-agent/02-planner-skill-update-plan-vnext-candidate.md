# Planner skill update plan | vNext candidate

**Source:** this conversation, read together with the installed `l9-planner-agent` and the current `l9-chief-of-staff` skill.  
**Plan artifact revision:** Strategic Plan working successor v1.24.0, derived from v1.23.0.  
**Disposition:** proposed skill update, **not** implemented, installed, released, dispatched, or admitted.  
**Owner and authority:** Skill maintainer/competent compiler changes skill; the operator sets planning objectives and authorizes any strategic admission. Skills and working ZIPs do not grant execution or strategy mutation authority.

## 1. Behavioral intent, from user corrections in this chat

The operator wants the Planner in this conversation to act as an **investigative, cumulative strategic planning partner**. Its output is a continuously revalidated, downloadable working Plan ZIP; its reasoning must distinguish what is merely designed, source-implemented, integration-tested, and operating end to end. It should find leverage across existing pieces, protect commercial constraints, preserve previously discovered branches and deferred work, and avoid creating duplicate ownership or machinery.

Crucially, the operator's explicit instruction, **"You must update the plan zip before ending each turn. Every turn"**, applies to **this ongoing planning workflow and any other session where an equivalent artifact-continuity instruction is explicitly established**. It must not be silently generalized into a requirement that every unrelated Planner invocation generates a ZIP, or that every ZIP edit is canonical Plan admission.

### Evidence-to-behavior matrix

| User evidence in conversation | Inferred operating requirement | Severity | Current skill fit / gap |
| --- | --- | --- | --- |
| "Update plan deliver zip" after CI constellation inspection | Source discovery must culminate in updated complete working artifact when requested | P0 | Current Planner focuses on decision brief; no explicit complete-ZIP workflow |
| "You must update the plan zip before ending each turn. Every turn" | Durable artifact every relevant subsequent turn, even when user introduces another branch | P0 | Missing conditional every-turn session contract; previous response about marketing stopped without ZIP |
| User adds CI constellation, marketing mesh and Program Execution node sequentially | Append conceptual understanding without replacing, pruning or restarting unrelated branches | P0 | Affected closure exists, but lacks an explicit complete-bundle preservation gate |
| "Look for a pr in l9-wip about Astra" | Search authoritative source, read full relevant PR content, bind exact head; don't infer from names | P1 | Good source-first doctrine; make discovery-led update mode explicit |
| "Sadly ... Website-Bot was poorly designed and I redesigned it but haven’t built it" | Keep design, code, validation, deployment and economic value distinct | P1 | Skill already prohibits false green; add regression probe for prebuild-vs-runtime status |
| User says several CI repos idle but Core/SDK used | Distinguish dormant/unwired from incomplete; identify shortest real seam and unknown runtime | P1 | Present in current evidence ranking, requires explicit branch census output |
| User asks for Program Execution eviction/evolution from Cursor-Governance | Preserve incumbent until independently proven replacement; single Controller authority, safe cutover | P1 | Planner already tests irreducibility; add single-owner transition probe |
| User describes internal-first or monetizable marketing | Track optional commercialization as conditional frontier, without displacing protected business lanes | P1 | Leverage rules strong; add measured economics and alternative-use fork probe |
| Existing assistant previously wrote a prose-only analysis instead of refreshed ZIP | Completion check must fail if generated archive absent, stale or invalid | P0 | No release-time artifact completeness gate in Planner skill |
| User consistently retains ultimate authority while requiring decisive recommendations | Propose working changes, present concise highest-leverage move, never self-admit or self-dispatch | P0 | Current authority law good; clarify working ZIP edit versus strategic admission |

The source of truth for user preferences is **their actual instruction in this session**, not a guessed permanent personality/profile setting. When future instructions conflict, use the newest applicable explicit operator direction while preserving higher-level safety and actual canonical authority.

## 2. Target skill behavior: one bounded new mode

Add **`working_plan_stewardship`** as a conditional operating mode to the existing `l9-planner-agent`. Do **not** create a second Planner skill, Plan graph schema, plan authority, general-purpose Project Manager, session memory owner, or separate artifact server.

### Activation predicate

Activate when the user is maintaining an identifiable **working strategic plan artifact** across turns and explicitly requests its cumulative update (e.g., "update the plan", "add this branch") OR establishes a durable per-turn delivery contract ("update ZIP before ending every turn"). The latter stays active for that conversation until superseded. Otherwise use existing bounded Planner Decision Brief behavior. The mode does **not** authorize editing an admitted Plan graph or external source-of-truth repository.

### Procedure, smallest sufficient sequence

1. **Rehydrate** the exact most recent complete working ZIP (actual bytes/path), version and predecessor digest; verify availability and identify authority class. If absent, locate via authorized file/library connector. Never reconstruct the complete ZIP from summaries or invent a path.
2. **Bind new intent and affected closure.** Separate user-locked facts from suggestions, source observations, hypotheses and unknowns. Identify the smallest affected set of strategic meanings, derived views, dependencies, handoffs and external source refs; do not rewrite unrelated branches.
3. **Discover sources just deeply enough.** For referenced repos/PRs resolve exact SHA, read relevant contract/architecture/README/code/test/report and hosted evidence when consequential. Label design-only, source implementation, local validation, CI pass, hosted E2E, production use, and revenue with separate predicates. Record what was *not* inspected.
4. **Place in existing strategy.** Ask whether it is already represented, supports an existing goal, genuinely changes strategy, or is external operational/project state. Preserve exactly four Plan-owned primitives and five existing relations; use a derived portfolio overlay for repo capabilities. Avoid creating a new initiative just because a repo exists.
5. **Update the complete *working* ZIP.** Make a minimal coherent change to governing narrative, decision/priority/status indexes, relevant graph projections, source census and necessary execution handoff files. Reconcile version/lineage and avoid copy-pasting the same long amendment into many files. Retain all prior files and deferred branches unless explicitly superseded, with evidence.
6. **Validate locally before delivery.** Run original archive integrity, existing portfolio and graph validators, checksums, stage IDs, protected focus/gates, no dangling edges or refs, ZIP CRC, file preservation, and true predecessor digest. Audit newly changed artifacts. No tool run = no claim of PASS.
7. **Deliver in the same turn.** Provide a verified fresh `sandbox:` ZIP link, short evidence-backed delta, the next highest-leverage move, material Unknowns and explicit working/not-admitted status. Do not stop at advice or offer to do the ZIP later. If file creation is genuinely impossible, say so precisely and do not claim completion.
8. **Iterate cheaply.** Cache exact previous observations only as historical records, refresh changed/relevant source refs, do not full-crawl the portfolio every turn. Do not mistake a checked-in validation report for an independently replayed acceptance receipt.

### Approval and mutation boundary

The operator's per-turn ZIP instruction is **permission to edit a local, non-admitted working proposal**, not permission to change canonical `.github` semantics, publish a repository PR, change priorities in an *admitted* Plan, make a financial commitment, deploy code, or dispatch background work. Preserve and label strategic proposals pending Strategic Authority where required. Do not add a new mandatory human approval ceremony for each ordinary non-admitted local ZIP revision.

## 3. Exact skill edit plan (no implementation in this turn)

| Order | Existing artifact | Minimal edit | Acceptance criterion |
| --- | --- | --- | --- |
| S1 / P0 | `l9-planner-agent/SKILL.md` description and modes | Add conditional `working_plan_stewardship` trigger; differentiate complete working ZIP from authoritative Plan revision | Normal one-off prioritization still outputs a bounded brief; active ZIP session does not omit archive |
| S2 / P0 | `l9-planner-agent/SKILL.md` authority and output sections | Clarify local proposal editing is allowed by explicit user contract while admission/mutation/execution remain controlled | Editing candidate ZIP never claims Plan admission or dispatch |
| S3 / P0 | Existing `references/planning-artifacts-and-handoff.md` | Add a *short* 'artifact continuity' subsection: predecessor bytes/digest, source-lock, affected files, coherent ZIP, checksums, link, receipt-class limitations | Missing predecessor/file fails visibly, never fabricates a complete ZIP |
| S4 / P1 | Existing `references/priority-and-leverage.md` | Add brief fork test: new branch vs existing owner, critical-path impact, conditional monetization, real consumer and least-cost proof | Unbuilt Website-Bot stays design-only; idle CI stays not proven deployed |
| S5 / P1 | Existing `references/authority-and-source-seams.md` | Provide classification lattice and conflict probe for duplicate writer/controller and stale PR/CI state | One writer/control-plane remains authoritative; Unknowns preserved |
| S6 / P1 | Existing `references/acceptance-probes.md` | Add regression cases SK-01..SK-12 below, with independently judged outputs and negative controls | All twelve scripted cases pass on a fresh skill instance using bound artifacts |
| S7 / P2 | Existing skill release pipeline | Run original exemplary skill validator, deterministic package, behavior replay and independent review; record exact skill source revision and digest | New `skill.zip` released only after validation, not from this proposal |

**No new helper scripts by default.** If end-to-end ZIP integrity cannot be reliably achieved with existing archive validation scripts, add or reuse exactly one deterministic pack-closure validator after proving the gap. Its job is a mechanical checksum/lineage/graph assertion, not planning inference or canonical evidence assessment.

## 4. Regression tests and independent negative controls

See `PLANNER_SKILL_ACCEPTANCE_PROBES.json` for twelve reusable probes with expected and forbidden behaviors. Representative distinctions:

- A new nine-repository constellation must map to the Factory as capability and identify actual active vs idle seams **without** inventing active consumers or a tenth CI owner.
- An unbuilt but architecture-converged Website-Bot V2 must remain *prebuild*, and the SEO site-write overlap must be resolved before mutation-authority expansion.
- A Program Execution node extraction must prove predecessor end-to-end path, retain one Controller, prevent twin-writer cutover, and not equate PR publication with merge authority.
- A discovery-only user turn in active ZIP mode must still yield vNext complete ZIP; a different ordinary chat without artifact contract should **not** generate one.
- A missing/unmounted predecessor must report a blocker instead of producing a shallow, incomplete substitute or fake sandbox link.
- A local validation pass cannot upgrade a product to live/prod or a working Plan to admitted.

**Independent eval protocol:** split operator-intent fidelity, grounded source classification, graph/continuity integrity, completeness of ZIP, authority containment, and attention/token cost. Use at least one cold fresh-agent replay, a forced missing-predecessor negative, an unchanged-plan no-op test, and an intentionally stale-repo scenario. Review each critical failure at the smallest responsible skill instruction. No score inflation from re-running only happy paths.

## 5. Integration with Planner, CoS, GAR, Meta-Planner

- **Planner:** owns recommendation, source-bound comparative leverage and *candidate* working artifact stewardship. It does not schedule/check PRs or alter admitted Plan authority.
- **Chief of Staff:** receives an authorized focus envelope only after appropriate approval; runs execution coordination and evidence follow-up; preserves separate work state. Do not add ZIP ownership to CoS or duplicate the Planner's proposal update.
- **GAR:** converges architectural boundaries or delegates architecture-oriented reviews when requested, not routine strategy-document housekeeping.
- **Meta-Planner:** evaluates observed reasoning failures and teaches improvements, never modifies strategic authority.
- **Skill creator/maintainer:** edits and packages the Planner skill from the **exact installed source**. This plan is input to that workflow, not a replacement or an installed upgrade.

## 6. Do not overbuild

**Reject:** another Planner/State/Memory node, a new graph schema or strategy primitive, a per-message automated GitHub publisher, compulsory full-repo audit, duplication of all strategic files on each turn, inferred app background work, new CoS responsibilities, forced model-based scoring of unverifiable ROI, and a pseudo-approval process for edits to a clearly non-admitted working ZIP.

**Highest leverage update:** S1 + S2 + S3, followed by missing-ZIP and branch-addition regressions, before broadening the skill's mission. Observed operator failure was not weak strategic reasoning; it was the **omitted deliverable** and insufficient cumulative artifact discipline.

## 7. Implementation and stop condition

1. Freeze installed `l9-planner-agent` artifact + exact current `.github` semantics when beginning skill implementation. Audit current resources for overlapping text before inserting anything.
2. Implement S1–S3 minimally; demonstrate active-ZIP/ordinary-brief discrimination and full predecessor-preserving delivery.
3. Implement S4–S6 only where a specific regression fails; avoid generic exhortations that the base skill already handles.
4. Perform independent skill-owner validation and adversarial replay; package full updated skill as `skill.zip` **only when actually built**, never call this planning ZIP the installed skill.
5. Report implementation readiness as `SKILL_UPDATE_PLAN_READY`, not `SKILL_UPDATED`, until that work is completed and accepted.

## 8. Current working-plan status

This v1.24.0 revision adds a plan for *improving the Planner's working practice*; it **does not** revise the L9 north star, create a new L9 product, alter the admitted Strategic Plan, open a PR, alter the installed skill, or authorize any execution. The existing protected commercial focus remains `OP-0`, `RV-DOMAIN`, `SALE-0`; earlier Factory, CI, Marketing Mesh and Program Execution branches remain candidates with their source/acceptance limitations.


## 5. Operator addition v1.25: make the plan explorable AND place every part in its justified graph location

### Source words and interpretation (for operator correction)

Direct user request: **"I also want you to unpack my addition and expand it so I can fine tune if needed. And each plan part must be placed at the perfect place in the graph."**

**Interpretation proposed, not a silently admitted global standard:** During this maintained-plan conversation, do not merely acknowledge a new concept. Unpack it into the smallest coherent components, explain the purpose, assumptions, scope, interfaces, prerequisite evidence, acceptance conditions, alternatives and unresolved decisions, so the operator can fine-tune it. Then locate *each material concept* in the existing appropriate strategy branch, supporting portfolio projection, operational evidence owner and traceable source coordinate. A document name or repo name by itself is not a new strategic goal.

A 'perfect' placement means **best justified available placement with explicit uncertainty**. It is not a promise of unique metaphysical truth. When facts support more than one owner, do not guess: mark `PLACEMENT_REVIEW_REQUIRED`, show candidate anchors and the discriminating question/test. Never invent a canonical strategic primitive, company, edge, dependency, owner or priority to force graph completeness.

### Required concept expansion: 10 properties

1. **Plain-English intended capability**: What problem or opportunity does this addition address?
2. **Actual current status**: Idea / architecture only / implemented / locally verified / integrated / remotely verified / operating / commercially validated, each with source.
3. **Owner and authority boundary**: Which currently existing L9 capability owns its *meaning*, implementation, policy and evidence? These may be different owners.
4. **Strategic role**: Goal, target, testable hypothesis, commitment, or *external* operational/technical view? Use existing canonical meaning only.
5. **Inputs and outputs**: What does it consume, produce, and explicitly NOT control?
6. **Dependencies and collision checks**: Which existing systems must precede it? Where is duplicated authority plausible?
7. **Discriminating acceptance proof**: What's the least expensive real-world test proving useful capability rather than a source artifact?
8. **Economic leverage and attention**: Downstream unlock, independent parallelism, user interruption, business impact, opportunity cost. Never fabricate dollar estimates.
9. **Alternatives/deferrals**: Reuse versus build versus prune versus park; what would cause a choice to change?
10. **Operator tuning handles**: What is a fixed user rule, proposed default, contingent choice or UNKNOWN? State the exact smallest amendment after correction.

### Placement procedure for EVERY material addition, not only a whole branch

`Extract statements -> classify semantic concern -> find exact current owner -> search same-intent existing node -> discriminate new vs refinement -> bind goal/target/hypothesis/commitment where justified -> attach source-owned operational/readiness evidence as projection -> justify edges -> validate no orphan/collision -> update all impacted views and complete ZIP.`

**Placement is a two-graph responsibility, not arbitrary link drawing:**
- **Canonical-candidate Strategic Plan Graph** in `strategy_graph_working_outline.yaml`: ONLY `strategic_goal`, `strategic_target`, `strategic_hypothesis`, `strategic_commitment`. ONLY `advances`, `enables`, `depends_on`, `conflicts_with`, `supersedes`. Never create Plan nodes for repos, CI runs, artifacts, stages, state, priority, money or authority. Preserve pending-admission state.
- **Derived portfolio graph** in `portfolio_graph.json`: existing venture, capability, role, source, evidence, prerequisite, option and proof nodes, with precise edge semantics and honest labels (`candidate`, `source_observed`, `unverified`). Reuse existing nodes; do not turn their many relation labels into canonical Plan law.
- **Owner views**: Stage IDs in `STAGE_HANDOFF_REGISTRY.json`, status in `PROJECT_STATE_REGISTER.json`, source SHAs in `SOURCE_COORDINATES.json`, tests/acceptance at their actual owners, skill procedure in `PLANNER_SKILL_UPDATE_PLAN.md`. Cross-reference; don't duplicate their authority into Plan nodes.
- **Crosswalk**: `PLAN_GRAPH_PLACEMENT_INDEX.json` indexes every packaged file, every plan-graph node, every portfolio node, and the 47 accepted stage identifiers. It is an **audit/projection** that locates items; it does NOT make each document authoritative or claim each file's full semantics were independently reviewed. Ambiguous bindings must say `REVIEW_REQUIRED` rather than fabricate.

### Proposed defaults to fine-tune

| Tuning knob | Proposed default | Alternative you could choose | Tradeoff / trigger |
|---|---|---|---|
| Expansion detail | 10-property concern capsule, concise prose in chat, full explanation in ZIP | Minimal 5 fields or expanded architecture contract | Use expanded only for materially novel/contested boundaries |
| Working artifact cadence | **Every turn in this explicit maintained-plan session** | Only substantive-change turns | User explicitly locked every-turn, so a small clarification still updates the ZIP |
| Novel node admission | Reuse/refine existing node first; new projection node only for distinct consumer/meaning | New node per repo or feature | Avoids graph sprawl/competing ownership |
| Relationship threshold | Exact semantics and cited evidence OR qualified candidate with bounded proof | Always force a relation | Ambiguity stays reviewable rather than misleading |
| Placement visibility | Present proposed anchor and rationale for each new material part | Show full 200+ mapping every chat turn | Full machine index stays in ZIP; show important deltas in chat |
| Review mode | Flag **only** real semantic/ownership collisions and alternative placements | Require approval for every obvious edge | Minimize operator interruptions |
| Legacy nodes | Preserve historical options with supersession status, do not delete without authority | Prune automatically on freshness | Historical context survives without masquerading as current state |
| Graph validator | Check all nodes/edges, stage refs, file index, guarded branches, provenance + spot-check meaning | Connectivity-only check | A connected graph can still have semantically false links |
| Strategy admission | Candidate ZIP edits freely under user request; explicit separate Plan Keeper admission | Auto-admit on ZIP delivery | Existing authority separation stays intact |
| Skill ownership | Extend **existing** l9-planner-agent only, coordinate CoS and GAR by contract | New graph-placement agent/runtime | Prevents parallel planning engines |

### Concrete placement examples from this chat

- **CI Constellation**: attach to existing Factory goal and assurance capability, NOT a new autonomous venture. Store 9 repo SHAs and CI warnings in source census, not Strategy Graph.
- **Website-Bot V2**: design-only source under existing Marketing Mesh capability; SEO search authority is elsewhere; validation and internal economic proof attach to Marketing Mesh target. Optional external sales is a contingent option, not an active monetization commitment.
- **Program Execution eviction**: target advances Factory Goal; incumbent source and standalone-node evidence stay under derived factory execution branch. One Program Controller authority; migration cannot be deemed complete by repository birth alone.
- **This new Planner instruction**: a **planning method** anchored to `role:portfolio-planner` + `view:leverage-focus` + continuity; use current `C-FOCUS`/`TAR-FOCUS`, NOT a new L9 system goal, independent Planner/Graph node, or policy owner.

### Counterexamples to disallow

- A repository README is promoted into `strategic_goal` because it has a compelling product description.
- Two parents assert they alone own deployment or schema mutation; both are retained as live authority.
- A CI test PASS is equated with hosted E2E, customer outcome or Plan admission.
- One new concept is copied into 12 strategic nodes without unique purpose or causal evidence.
- A graph validator reports PASS from 100% connectivity while node ownership is inconsistent or source links are missing.
- A user tweaks an expansion detail and every unrelated Plan node is regenerated, breaking predecessor traceability.

### Skill update delta / ownership

Extend previously proposed S1/S3/S4/S5/S6 with: `expand_then_place` behavior, source-bound semantic owner discrimination, typed graph crosswalk and independent graph-placement regression cases. Keep the minimal skill entrypoint terse; put expansion/placement mechanics in the **existing** `references/planning-artifacts-and-handoff.md` and `references/authority-and-source-seams.md` when skill implementation is authorized. Add scripts only if the canonical existing validators cannot enforce crosswalk consistency. Do not alter the installed skill in this working-plan edit.

**Operator review hotspots:** how much detail to show inline; candidate-edge threshold versus conservative review; whether to treat source-known but semantically ambiguous older branches as explicit placement debt; and whether every-turn ZIP cadence should ever be superseded for pure pleasantries. Pending such a correction, use the defaults above, preserve the explicit ZIP instruction, and surface only material uncertainty.


## 6. Operator addition v1.26: boot-time current L9 authority and evidence-grounded readiness

### Original instruction and proposed interpretation

**User:** "During activation / bootstrap the skill should bind to the current at the time of loading version of https://github.com/Quantum-L9/.github especially the planning parts so youre governed by the upstream governance always and plans align with l9. Also it'd be great if you identify approximately where I'm at in the part of plan ie how done a repo is or how ready a product is + the immediate blockers + highest leverage next move."

**Required additions to existing `l9-planner-agent`, not a second system:**

**S8: `bind_current_upstream_governance` (P0).** At activation, actively resolve the **current** `Quantum-L9/.github` branch main SHA, source registry, owner classifications and planning closure at the *same immutable SHA*. Evidence-bound runtime `authority_epoch` includes resolved SHA and applicable blob refs, Plan artifact digest, Plan admission class, user authority references and unresolved material conflicts. The exact SHA in `L9_UPSTREAM_GOVERNANCE_BINDING.json` is an observation of this package only, **never** a fixed future skill baseline. Do not pretend an initialized Skill itself has continuous live push updates: refresh on each activation / explicit rebind, preserving one internally consistent planning episode. No connector => `GOVERNANCE_BINDING_UNKNOWN`, with appropriate governed artifacts blocked and read-only bounded advice still possible. Before official schema-conformant episode/candidate output, use actual current schemas and validators. Fail closed on authority conflicts, keep Plan Keeper and Meta-Planner roles distinct.

**S9: `derive_readiness_frontier` (P0).** For the chosen product/repo scope, report **approximate evidence phase**, not speculative percentage. Use R0 Unknown → R1 Defined → R2 Source → R3 Independently Verified Local → R4 Integrated → R5 Hosted E2E → R6 Operating → R7 Outcome Proven, and distinct per-concern evidence statuses. A repository may host different product revisions with different readiness. `k/n accepted gates` only when n is a fixed, independently verified obligation set; never call `k/n` product code completion. Record source SHA, observation age, evidence owner, missing negative cases, observed / user-reported / source-reported distinctions, blockers and conditions for promotion. Separate code-readiness, deployment-readiness and commercial proof.

**S10: `next_highest_leverage_move` (P0).** Display, for any strategically relevant active or parked project: **current placement + immediate blocker(s) + smallest authorized discriminating proof + dependency unlock + cheap parallel lane / wake condition**. Choose ordinally using actual critical path, time-to-proof, cross-portfolio reuse and founder attention, preserving OP-0/RV-DOMAIN/SALE-0 protected focus until changed by real Strategic Authority. Do not convert planning advice into a Coordinator dispatch or claim ongoing checks without a scheduler.

**S11: place these in existing graph owners (P0).** Governance rebind is a Planner **method / authority-consumption seam**, not a new strategic Goal or `.github` authority. Readiness is a derived Current Meta View/portfolio diagnostic, not a Plan-owned primitive. Add derived graph method/readiness/proof refs under existing `role:portfolio-planner`, `view:current-meta`, `view:leverage-focus`, `method:planner-expand-and-place`. Preserve only four canonical strategy primitives and five relation meanings. More edges cannot certify meaning; ambiguous owner stays explicit.

### Proposed release path and discriminating tests

1. Resolve the currently installed Planner skill and all its original references/resources; do not reconstruct an incomplete skill from text snippets.
2. Add short bootstrap and readiness steps to existing skill, link optional full detail in a single reference rather than copying this 4-page explanation into every skill section. **Zero new skill runtime/service.**
3. Run new **SK-21..SK-32** exact counterexamples in `PLANNER_SKILL_ACCEPTANCE_PROBES.json`, including current SHA jump, mixed epoch, missing governance, stale repo receipt, design-only V2, bogus percentages and multi-turn cumulative ZIP.
4. Independently validate (a) candidate skill packaging and (b) actual behavior in fresh context + real GitHub connection. `skill.zip` is deliverable only after a real implementation passes; this document is an update plan, not a changed installed skill.
5. Publish/activate or canonical Plan-admit only through separately authorized owners; until then retain `PROPOSED_SKILL_UPDATE_NOT_INSTALLED`.

### Decision to fine-tune

- Default progress format: **readiness phase + independent-proof coverage (if measurable) + blockers + one best next move**. Optional numerical percentage is `UNKNOWN` unless denominator and independent completion receipts are exact.
- Default bootstrap rebind: **per skill activation** and explicit refresh; same-episode SHA pinned to avoid cross-version contamination.
- Default source freshness: recheck consequential project heads at each priority re-evaluation; do not promiscuously crawl unrelated repositories.
- Scope: working Plan improvement, not a new general `.github` source of truth, WorkState/evidence owner or automatic GitHub publisher.

## v1.27.0 operator activation prompt handoff

The revised `l9-planner-agent` v1.1.0 package was observed locally as a complete 13-file ZIP at sha256 `a3478a98126f21b9f9715e8967ff0cb9a8ddf060924389782e5e0d032645a8ee`. This is **not** evidence that the skill is installed in another session or certified by the L9 Skill Compiler. A copyable cold-start prompt is appended to `PLANNER_BOOTSTRAP_AND_READINESS_CONTRACT.md` and binds both attached ZIP and `l9-wip` PR plan discovery to the same evidentiary/authority/stewardship behavior. No semantic model or graph revision is proposed by this prompt alone.
