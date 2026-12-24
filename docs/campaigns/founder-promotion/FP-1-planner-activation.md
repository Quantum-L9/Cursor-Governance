# FP-1 — Planner activation: smallest lawful path

Campaign MASTER-CONT-2026-12-14, lane FP-1 (Master CTO MC-A330, Founder directive "PROMOTION
ACTIVATION", 2026-12-15). Plan only: this file claims no admission, grant or authority
(L9-AUTH-001, L9-ADMISSION-001). It recovers the settled architecture; it does not redesign it.

## Coordinates

| Source | Revision | Status |
|---|---|---|
| Cursor-Governance `main` | `6067eef51476` | implementation evidence |
| `Quantum-L9/.github` | `56e0bb2570e3` (authority checkout HEAD = origin/main) | canonical semantics |
| Founder-promotion docs 10–17 | `f3c0d05c` (#2130, branch `docs/campaigns-founder-promotion-12-14`) | intent, non-normative |

Founder-promotion 05, 06 and 07 state on line 1 that they are "Non-normative; not a governing
source". They fix intent below; they never decide a contract. Two named sources were not found
on any Cursor-Governance branch, by org code search or in `.github`:
`docs/roadmap/planner/PLANNER_META_PLANNER_SOURCE_INDEX.md` and
`docs/roadmap/planner/01-strategic-plan-persistence-and-ceg-projection.md` (UNKNOWN; raised to
the CTO). The Planner successor file map used is
`docs/campaigns/12-10-26/successor-prep/planner-file-map.md@6067eef5`.

## Settled constraints (recovered, not redesigned)

- One Planner, one authoritative Plan, one governed mutation path; Plan Keeper is the Planner's
  semantic role, not another agent (`founder-promotion/07:3,13@f3c0d05c`; `.github`
  `semantics/strategic_cognition_model.yaml:134-149@56e0bb25`, `actor_identity_binding: none`).
- No new Node, repository or runtime (`05:96`, `07:93`). CEG, COG Rebirth, Emma and the full
  Meta-Planner are not prerequisites (`16:140`; MC-A330).
- Strategic Authority grants are explicit and are never inferred from reasoning capability or
  projection consumption (`.github` `semantics/authority_model.yaml:214-221@56e0bb25`).
- Revision candidates are `none_until_admitted` and never self-admit; planning episodes are
  immutable with `authority_effect: none` (`strategic_cognition_model.yaml:97-118@56e0bb25`).
- Downstream Plan access is read-only and scoped; evidence flows up, authority does not
  (`07:49,83,87`).

## Admission state that unblocks outcome 1

`.github` `docs/semantic-foundation/v3.60.0/admission-decision.json@56e0bb25` records
`"decision": "admit"` for candidate commit `e52ede43`, authority issue comment `7663304861`.
v3.60.0 carries `l9.domain-consumer-binding/strategic-planner@2`
(`semantics/domain_consumer_bindings.yaml:315-343@56e0bb25`): entrypoint
`skills/l9-strategic-plan/SKILL.md` version `1.0.0`, six required domain profiles, two
conditional ones, `binding_grants_permissions: false`, `unresolved: []`. ADR-052:78 leaves "the
Cursor-Governance apply (planner mode re-bind …)" downstream.

Conflict kept explicit (L9-UNKNOWN-001): ADR-052:3, `docs/adr/README.md:75` and v3.60.0
`MANIFEST.md:3` still read "Proposed … Not accepted" while the decision record reads `admit`.
This plan treats the decision record as the admission record and the narrative files as stale,
pending CTO confirmation; it does not reconcile them.

## The six outcomes

Owner classes: **CG-local** (this lane implements, Cursor-Governance PR), **Foundation**
(candidate branch + PR to `.github`, Foundation auditor, never merged by this lane),
**Founder-reserved** (decision or grant only the Founder makes).

### 1. Canonical Planner binding convergence

- **Current state.** `/planner` binds seven profiles and is live: `planner_mode.py on` reported
  `ACTIVE`, 7/7 `ADMITTED_AND_CURRENT`, no blockers (run 2026-12-15 on this worktree @6067eef5).
  It binds no consumer binding: `governance/planner-mode/MODE.yaml:57-60@6067eef5` still says the
  canonical binding's `repository_ref` and entrypoint "are unresolved upstream", and
  `skills/l9-strategic-plan/SKILL.md@6067eef5` has no version (frontmatter `name` at :2 only).
  The re-bind is pre-staged, unapplied:
  `docs/campaigns/convergence-12-10/lanes/PLANNER-SUCC-PRESTAGE.md@6067eef5` (patches staged at
  `ff91fa7d`). At `6067eef5`, `git apply --check` passes for `od1-skill-version.patch` and
  `dcb.patch`; `sv2.patch` (two workflow hunks) and `g28-repin.patch` no longer apply.
- **Smallest next change.** Apply `od1-skill-version` (SKILL.md `version: 1.0.0`) and `dcb`
  (MODE.yaml, `commands/planner.md`, `planner_mode.py`, SKILL.md,
  `produce_projection_bundle.py`: bind `strategic-planner@2`). Re-derive `sv2` and `g28-repin`
  against current main only if F-PLN-SV2's trigger holds. Produce no bundle by hand.
- **Owner.** CG-local. `test_sv_binding.founder.patch` is **Founder-reserved** (auditor-authored
  file; the lane doc says "founder applies").
- **Acceptance evidence.** `planner_mode.py on` reports `ACTIVE` citing
  `l9.domain-consumer-binding/strategic-planner@2` against the admitted bundle
  (`.github` `docs/candidates/founder-decisions/FND-L9-gar-planner.md:118-121@56e0bb25`);
  `tests/ops/autonomy/test_planner_mode.py` passes; MODE.yaml no longer states the binding is
  unresolved.
- **Dependency.** CTO confirmation that the v3.60.0 decision record governs despite the stale
  ADR-052 status, and the FND-A131 / DOWNSTREAM_USABLE assignment the founder packet names
  (`FND-L9-gar-planner.md:118-121`). F-PLN-SV2 status for `sv2`: UNKNOWN.

### 2. Actual projection consumption, with a receipt

- **Current state.** `on` returns `load[]` (`composed_view` path + provenance) only when ACTIVE
  (`ops/autonomy/projection_mode.py:819-918@6067eef5`, `:912`) and stamps `session.json`
  (`:920-973`). The agent is told to read each `load[].composed_view`
  (`commands/planner.md:40@6067eef5`). Nothing records that it did: the only persisted outputs
  are the verifier verdict cache (`ops/scripts/projection_verdict_reuse.py:265-280`) and the
  session stamp.
- **Smallest next change.** A `consume` subcommand on `planner_mode.py`: refuses unless the
  current session is `ACTIVE`; hashes each `load[].composed_view` the agent read; checks each
  against the composition digest the binding pinned; writes
  `<workspace>/.l9/planner-mode/consumption.json` (`l9.planner-mode-consumption/v1`) naming the
  contract digest, profile refs, composition digests and time. The receipt attests only that the
  bytes were read and matched (L9-EVIDENCE-001); it grants nothing. `commands/planner.md` step
  ACTIVE names the call.
- **Owner.** CG-local. No Foundation change: a local consumption receipt adds no semantics.
- **Acceptance evidence.** Unit tests: receipt written only when ACTIVE; refusal when a composed
  view's digest differs or the session is OFF/BLOCKED/STALE; no receipt fields beyond the
  schema. Live: `on` then `consume` on a worktree produces the receipt.
- **Dependency.** None. Ships first.

### 3. Persistent Strategic Plan retrieval

- **Current state.** The Plan's source is "retrieved through the authorized L9 Memory connector
  (memory.search, memory.hydrate, memory.get)" (`MODE.yaml:105-108@6067eef5`;
  `commands/planner.md:56`). No Plan revision, namespace convention, reader or schema check
  exists in the repository (`docs/campaigns/12-10-26/successor-prep/README.md:123@6067eef5`,
  G-P10). The graph schema exists only as projected semantics
  (`generated/governance/strategic_planning_context/composed.json`, sources
  `strategic-plan-model@1`, `strategic-plan-graph-schema@1`). Where the Plan is stored is not
  settled anywhere in the founder docs.
- **Smallest next change.** (a) CG-local: name one retrieval key for a Plan revision in MODE.yaml
  `plan_access` (organization namespace `quantum-l9`, a single topic tag, `provenance.repository`
  `Quantum-L9/Cursor-Governance`) and add `planner_mode.py plan-check`, which validates a
  retrieved revision against `strategic_plan_graph_schema` from the bound projection and refuses
  a candidate presented as the Plan. (b) The first Plan revision's content is
  **Founder-reserved**; its admission is outcome 4.
- **Owner.** CG-local (key + validator); Founder-reserved (Plan content).
- **Acceptance evidence.** `plan-check` passes on a schema-valid fixture and refuses a
  schema-invalid one and a revision candidate; once a revision exists, a fresh session retrieves
  it through the Memory connector with no manual rehydration (`founder-promotion/06:59-65`).
- **Dependency.** Outcome 4 (an admitted revision). The Memory connector is absent from this
  agent session (UNKNOWN on other hosts).

### 4. Governed Plan Keeper admission and mutation

- **Current state.** Contract text only: a revision "is admitted only by the Plan Keeper under
  explicitly granted Strategic Authority, through the governed Memory admission path"
  (`MODE.yaml:117-120@6067eef5`). No Plan Keeper code, CLI, store or test (G-P10, `README.md:123`).
  `.github` requires the grant to be explicit (`authority_model.yaml:214-221@56e0bb25`); the
  founder docs require it to be "durable, machine-readable and enforceable independently of
  Memory" (`founder-promotion/10:72@f3c0d05c`). No such grant record exists.
- **Smallest next change.** CG-local: `planner_mode.py candidate` builds and validates a
  `strategic_plan_revision_candidate` against the projected schema (never admits), and an
  `admit` path that refuses unless a Strategic Authority grant record naming the Plan Keeper
  scope is present, then emits the `memory.phase_lock` → `memory.write_governed` arguments for
  the agent to send (CG never holds the write; `03-graphiti-memory`, ADR-0031).
- **Owner.** CG-local (candidate + refusing admit). **Founder-reserved:** the Strategic Authority
  grant itself, and where it lives.
- **Acceptance evidence.** Tests: a candidate never self-admits; `admit` refuses without a grant,
  with a grant for another scope, and with a candidate whose base revision is not current; with a
  grant fixture it emits governed-write arguments and nothing else.
- **Dependency.** Founder decision on the grant record's location and form. Until then only the
  refusing half ships.

### 5. Scoped downstream execution projections

- **Current state.** Coding agents get "bounded handoff only (goal, scope, acceptance criteria,
  authority ceiling)" (`MODE.yaml:116@6067eef5`), with no code consumer of that shape. MODE.yaml
  `full_plan_graph_readers` (`:111-115`) lists `cto_mode` as a full-graph reader, which
  `founder-promotion/07:79-83` flags as wider than a "dependency-complete, purpose-specific Plan
  projection". CTO lanes read campaign files, not the Plan (`ops/autonomy/cto_campaign.py`).
- **Smallest next change.** CG-local: `planner_mode.py handoff` renders the bounded handoff
  (goal, scope, acceptance criteria, authority ceiling, plus causal context per `07:91`) for one
  Plan node from an admitted revision. Narrowing `cto_mode` from a full-graph reader to a scoped
  projection changes a mode contract: **raised to the CTO before any edit**.
- **Owner.** CG-local (handoff); contract narrowing pending CTO answer.
- **Acceptance evidence.** Tests: handoff carries exactly the four fields plus causal context and
  no other node; it refuses a candidate or an unadmitted revision.
- **Dependency.** Outcome 3 (a retrievable admitted revision) for live use; fixtures for tests.
- **Entry point (FP1-S5a, #2170, F-2170-3).** The handoff ships as
  `ops/autonomy/strategic_handoff.py handoff`, not as a `planner_mode.py handoff` subcommand.
  `planner_mode.py` and `governance/planner-mode/MODE.yaml` are the FP1-S1 re-bind's files,
  and keeping the handoff in its own module leaves that change independent of S1. The public
  `build_handoff` and the CLI both refuse with `REVISION_ADMISSION_UNVERIFIABLE` until outcome 4
  can verify admission, and they also name every structural reason. Wiring a `planner_mode.py`
  delegate, or naming this module in `MODE.yaml` `plan_access.coding_agents`, belongs to the S1
  re-bind and is not done here.

### 6. Evidence-driven Plan reconciliation

- **Current state.** Nothing updates a Plan from evidence. `cto_campaign.py tick` diffs PR state
  into campaign state only and is advisory (`ops/autonomy/cto_campaign.py:38@6067eef5`).
- **Smallest next change.** CG-local: from verified outcomes (merged PR, head, receipts), emit a
  `strategic_planning_episode` (immutable, `authority_effect: none`) and, when readiness or a
  dependency changes, a revision candidate that goes through outcome 4. Never admits; never
  changes priorities or strategy (`06:46-53`, `07:63`).
- **Owner.** CG-local.
- **Acceptance evidence.** Tests: one merged-PR fixture yields one episode and at most one
  candidate; no write path bypasses outcome 4; the episode cites the PR, head and evidence.
- **Dependency.** Outcomes 3 and 4.
- **Narrowing (MC-A359, recorded under CTO ASSIGN CG2157-B, 2026-12-17).** Until then only the
  intake half ships (FP1-S6, #2150), as with outcome 4. `strategic_reconcile.py trigger`
  turns one merged PR into a digest-bound `trigger_sources` item, and `episode` counts only
  valid trigger outputs. `episode` refuses, naming each missing input, and writes nothing:
  - `PLAN_REVISION_ABSENT`: MC-A359 (b). The first Plan revision is Founder-reserved, so its
    slot stays empty.
  - `META_VIEW_SOURCE_UNDECLARED` and `EPISODE_DIGEST_RULE_UNDECLARED`: the projection does not
    declare these.

  The acceptance evidence above (one episode per merged-PR fixture) is met once outcomes 3 and 4
  land and Foundation declares those two sources.

## Order and classes

| Step | Outcome | Class | Can start |
|---|---|---|---|
| FP1-S2 consumption receipt | 2 | CG-local | now |
| FP1-S3a retrieval key + `plan-check` | 3 | CG-local | now |
| FP1-S4a candidate + refusing `admit` | 4 | CG-local | now |
| FP1-S5a `strategic_handoff.py handoff` | 5 | CG-local | now (fixtures) |
| FP1-S6 reconciliation episodes | 6 | CG-local | after S3a, S4a |
| FP1-S1 binding re-bind (`od1` + `dcb`, re-derived `sv2`/`g28`) | 1 | CG-local | after CTO confirms admission record and FND-A131 |
| `test_sv_binding.founder.patch` | 1 | Founder-reserved | Founder |
| Strategic Authority grant + location | 4 | Founder-reserved | Founder |
| First Plan revision content | 3 | Founder-reserved | Founder |
| `cto_mode` scoped-reader narrowing | 5 | CG-local contract change | after CTO answer |
| ADR-052 / index / MANIFEST status reconcile | 1 | Foundation (owner records) | not opened: no CG step requires it |

**Foundation PRs required: none.** Every outcome is realisable with the semantics already in
`.github` at `56e0bb25`. The stale ADR-052 status is the owner's record to reconcile; this lane
opens no `.github` candidate for it.

## Status addendum, 2026-12-24 (STRATEGIC-PLANNER-ACTIVATION-01)

Additive; nothing above is rewritten. Recovered at Cursor-Governance `8e2f1a04`.

- **Outdated above.** Lines 17-19 report two roadmap sources as not found; both are now under
  `docs/roadmap/planner/`. The proposed `planner_mode.py plan-check` and `candidate` shipped in
  `ops/autonomy/strategic_plan.py` (`check`, `candidate`, `admit`).
- **"Foundation PRs required: none" no longer holds.** A first Plan revision is not expressible:
  the revision-candidate schema requires a predecessor, and the episode schema requires a Plan
  revision, a Current Meta View and an episode digest whose sources are undeclared. On
  2026-12-24 the founder directed one `Quantum-L9/.github` candidate PR for the initialization
  contract, the digest coverage rule and the Current Meta View source.
- **Strategic Authority grant and location: decided 2026-12-24.** The founder's words: "Like
  architect and cto". Implemented reading, which the founder approved in the campaign plan: the
  mode contract grants nothing, and authority is the operator's own typed instruction for the
  exact subject in a session where planner mode is ACTIVE.
- **`test_sv_binding.founder.patch`.** The 2026-12-21 founder rule that auditor-authored tests
  are ordinary tests applies; the builder applies its intent with the Strategic Value v2 migration.
- **`cto_mode` scoped-reader narrowing.** Still waiting on the recorded CTO answer; unchanged.

The live state of every outcome is in
`docs/campaigns/12-24-26/strategic-planner-activation-01/OBLIGATION-MATRIX.md`.
