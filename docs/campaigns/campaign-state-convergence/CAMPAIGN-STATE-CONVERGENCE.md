# CAMPAIGN-STATE-CONVERGENCE — census and plan

Lane CAMPAIGN-STATE-CONVERGENCE (ledger L-1, CC-LAUNCH-CSC). Owner: master CTO
session `session_013kCcgPFxXmgaN9WRp8TBfL`. Founder mandate: "Launch one coding
agent to wire this together into state like this. Let's use what we have not
rebuild it from scratch." Rule: **Connect. Migrate. Enforce. Qualify.**

Census base: Cursor-Governance `origin/main` @ `e4b6e5cf`, l9-state default
branch @ `f4f12c3`. Every claim below cites the file it was read from. A claim
with no citation is a plan, not a fact.

## 1. Authority map

| Concern | Authority | Where it lives today |
|---|---|---|
| Campaign execution: campaign, pool, decisions | State when `L9_CTO_STATE_BACKEND=1` | scope `l9.cto.campaign/<c>`, object `campaign` (`ops/autonomy/cto_state_backend.py` `campaign_aggregate` L586) |
| Lane record | State (switch on) | object `lane.<lane>`, claim-fenced (`cto_state_backend.py` L127, L616) |
| CTO messages and acknowledgements | State (switch on) | scope `l9.cto.inbox/<session>` (`cto_state_backend.py` L493–L568) |
| **Master ledger** (`l9.cto-campaign-ledger/v1`) | **local nested git only** | `<ws>/cto-ledger/ledger.json` + `items/<L-n>.md` (`ops/autonomy/cto_campaign.py` L4516–L4555) |
| Lane ownership across campaigns | GitHub issue comment `l9-cto-registry` (advisory), State claim when switch on | `ops/autonomy/cto_claims.py` L91–L104, L661–L822 |
| Execution authority (leases, capabilities) | local SQLite runtime, not wired to CTO | `autonomy/runtime/store.py` L13, `engine.py` L94 |
| PR facts | GitHub | REST reads in `cto_campaign.py observe` L1312 |
| Session record | none (STATE-SESSION-HOOKS, CC-12, not merged) | — |

**Finding F1 (the defect the brief names).** The master ledger never reaches
State. Every `ledger` subcommand is "consequential" (`_STATE_OBSERVING`
L4302 omits it), so after a ledger git commit `write_state` re-syncs the
campaign aggregate (campaign.json + decisions.json) and nothing else
(`cto_campaign.py run` L6205–L6222). The ledger is a snapshot-free local
document; a restarted CTO without the original workspace has only
`ledger export`/`import` files (L5153–L5208).

## 2. Census of existing machinery

### 2.1 Ledger (`ops/autonomy/cto_campaign.py`)

- Schema constant `LEDGER_SCHEMA = "l9.cto-campaign-ledger/v1"`, kinds
  request/plan/approval/directive, states `recorded, dispatched, accepted,
  blocked, deferred` active and `done, canceled, superseded` terminal,
  authorization `not_required/requested/approved/declined`, dispatch kinds
  `ASSIGN/LAUNCH`, ids `^L-[1-9][0-9]*$` (L4516–L4539).
- No JSON Schema file; `_validate_ledger` checks only `schema` and
  `items: list` (L4670).
- Write path: `_mutate_ledger` (L4833) → lock (`_ledger_lock` L4602) →
  `_ensure_ledger_repo` (L4701, refuses a remote) → refuse dirty tree
  (`LEDGER_UNCOMMITTED`) → owner check (`_require_owner` L4812) → mutator →
  `_commit_ledger` (L4770): write, `git commit`, read back `HEAD:ledger.json`,
  compare canonical sha256 (`_ledger_digest` L4570), write
  `.l9/cto-mode/ledger-ref.json` (`_write_ledger_ref` L4748).
- Mutators: `ledger_add` L4869, `ledger_set` L4900, `ledger_dispatch` L4966
  (requires `_authorized` L4961 at dispatch time only), `ledger_sent` L5011,
  `ledger_stamp_acks` L5043, `ledger_reconcile` L5071, `ledger_adopt` L5094.
- Recovery: `ledger_recover` L5118 (`git checkout -- .`). Succession:
  `ledger_export` L5153 / `ledger_import` L5171 (digest-checked file payload).
- Readers: `ledger_pending` L5132, `ledger_show` L5143,
  `committed_dispatch_intent` L5209, `campaign_ledger_status` L5232,
  `ledger_recovery_block` L5267 (SessionStart hook,
  `.claude/hooks/session_start_claude_governance.sh` L1004–L1022).

### 2.2 Dispatch gate

`ledger_gate_denial` (L5703–L5728) is called only from the PreToolUse hook
`ops/autonomy/swarm_role_gate.py` `_ledger_dispatch_reason` (L805–L849), for a
root `/lcto` session: `send_message` containing `CTO ASSIGN` (kind ASSIGN,
first `L-n`, first send id) and non-auditor `create_session` (kind LAUNCH,
send `None`). It verifies only that a dispatch with matching kind (and send,
when given) and an `intent_at_utc` exists on a clean committed ledger.

Gaps against C2: it does **not** check (a) that the item's authorization is
still current — approval was checked only when `ledger dispatch` ran; a later
`superseded`/`canceled`/`declined` item still passes; (b) the recipient (`to`
is recorded but never compared with the tool's `session_id`); (c) launch
identity (LAUNCH matches any LAUNCH intent of the item, so one intent admits
any number of launches); (d) the initiating coordinator (owner session vs the
calling session); (e) that the dispatch is not already completed
(`sent_at_utc` set) or invalidated; (f) host evidence before a retry.

### 2.3 State backend (`ops/autonomy/cto_state_backend.py`)

- `CtoStateStore` L315: `read` L380 (None on `OBJECT_NOT_FOUND`), `put` L392
  (create when absent; `unchanged` when equal; else `state.transition` with
  `expected_revision` + `expected_state_digest` + schema ref/digest, optional
  claim + fencing token), receipt reconciliation in `_mutate` L336 via
  `state.operation.inspect`, content-digest operation ids for create/transition
  (`_content_op` L141), `claim/renew/release` L438–L489.
- Switch `L9_CTO_STATE_BACKEND` (L68–L102); `resolve_backend` L778;
  `BackendChoice.require` raises `STATE_REQUIRED` (L746). No fallback.
- `SCHEMAS` map L78–L86; consumer contract
  `governance/cto-mode/state/consumer-contract.yaml` record kinds L33–L58.
  `campaign-aggregate.schema.json` is `additionalProperties: false`
  (`$id l9/cto-state-campaign/v2`), so the ledger cannot be folded in without a
  new schema identity — and the brief forbids folding it in anyway.

### 2.4 l9-state primitives (read from l9-state @ f4f12c3)

- `StateClient` `src/l9_state/client.py` L37–L173: create, get, transition,
  tombstone, restore, claim, renew, release, list_states, events, ack,
  history, operation.inspect. Conditional write = `StateTransitionRequest`
  `expected_revision` + `expected_state_digest` + schema ref/digest
  (`models.py` L86–L104). Fenced claims with `fencing_token`
  (`models.py` L144–L237). Idempotency by `operation_id`; same id with a
  different digest is `IDEMPOTENCY_COLLISION` (`service.py` L213–L229).
- Catalog: `ConfiguredContractCatalog` (`catalog.py` L9–L45) keyed by
  (ref, sha256); unknown ref → `SCHEMA_NOT_ADMITTED`. Source of truth
  `docs/campaigns/state-first/DEPLOY/catalog/` (`materialize.py` L55–L95
  pins consumer digests; operator step O4 deploys). Admitted consumer
  documents: campaign `bf734e4a…`, lane `59c76f3b…`, inbox `203b2e70…`,
  retention `88f817c3…`. **No `l9.session` and no ledger schema is admitted.**
- **State core needs no change.** Every C1–C5 operation maps to an existing
  action. What is needed is catalog admission of two new consumer documents
  (ledger, session) — an l9-state repository write.

### 2.5 Claims, leases, scheduler

- `cto_claims.py`: advisory registry comment per repo (`find_registry` L425,
  `register` L536, `release` L576); State-backed fenced lane claim when the
  switch is on (`_hold_lane` L685, `_fenced_put` L715, `register_state` L740),
  mirrored to the comment (`_mirror_registry` L2192) because State has no
  cross-scope listing for that consumer. Scope conflict: `globs_overlap` L300,
  `check` L990–L1083 — reads the registry comment and open PRs, **never State**.
  No cross-campaign reservation exists.
- `autonomy/runtime/`: `Scheduler` (`scheduler.py` L45, readiness L176,
  `next_cycle` L240), `LeaseManager` (`leases.py` L82, `issue` L113,
  `heartbeat` L334), `ClaimRegistry` (`claims.py` L126,
  `claim_scopes_conflict` L100), `CapabilityGateway.authorize`
  (`capability_gateway.py` L32), `ReceiptChain` (`receipts.py` L28). Local
  SQLite (`.l9/autonomy/runtime.sqlite3`), no fencing tokens, no reference to
  `cto_campaign`/`cto_claims`/`l9_state`.
- `ops/autonomy/lane_graph.py`: advisory dependency graph from LANE_MATRIX.md
  (`parse_matrix` L124, `build` L294); a lane is `merged` when every tracked
  PR is merged (`_lane_state` L269). **No qualification state.**

### 2.6 Observation and reporting

- `swarm_pool_posttool.py` records `create_session`/archive/list results into
  `$HOME/.l9/cto/pools/<cto>.json` only — not the ledger, not State. The
  built-in Agent tool is neither gated nor observed.
- `cto_campaign.py tick` (L2872) is invoked by a CTO-owned cron
  (~20 min, MODE.yaml L824), not a server-side hourly job; it consumes saved
  host dumps (`--children`, `--events`) and syncs aggregates
  (`state_backend_report` ~L4250).
- Pool `prs` accepts bare ints (`_PR_REF` L578, `entry_pr_refs` L596); a bare
  number in a multi-repo campaign is `UNPLACED` (L1147–L1156).
- Decisions support `supersedes`/`superseded_by`
  (`decisions.schema.json` L57–L86, `decide_ask` L3993, `decide_answer`
  L4084). FO-10 remained "answered" because FO-11 was recorded without
  `--supersedes` (dogfood d82282ec): the mechanism exists; nothing requires or
  reports it.
- Command Center (`ops/command_center/`, ADR-0062) is read-only and reads the
  GitHub registry, not State.

### 2.7 Dogfood evidence (L9 memory, tag `state-dogfood`)

| Record | Finding | Plan item |
|---|---|---|
| 6b4a9828 | baseline: resolve 1.8 s, read 0.7 s | C2 gate latency budget |
| be4bc6ae | ~20 s per `decide` (resolve + full aggregate rewrite + snapshot) | C1: ledger is its own record, so a ledger change never rewrites the campaign |
| b290cf8c | tests inherited the ambient switch and wrote to live State | all new tests run with a fake port; switch cleared by the existing autouse fixture |
| d1aa6756 | in-session subagents cannot be pool lanes | C6 report; out of this lane's write scope |
| 8e74aacf | no warning when the governance clone is behind | C6 report |
| d82282ec | State drifts between commands; FO-10 not superseded; bare PR numbers | C5/C6 |
| 018e898f | fresh worktree: State client not installed | root cause in §5 |

## 3. Contracts → plan

One reviewable PR per work package, in order. Switches default off; `make pr`
and the publication path (`open_pr_after_gate.sh`, `run_pr_gate.sh`,
`ops/make/*`) are not touched by any package (FO-2).

### WP1 — this document (census + plan)

### WP2 — C1 Persistence: the ledger becomes its own State record

- New consumer document
  `governance/cto-mode/state/schemas/ledger-aggregate.schema.json`
  (`$id l9/cto-state-ledger/v1`): object `ledger` in scope
  `l9.cto.campaign/<campaign>`; payload `{kind: "cto.ledger",
  grants_permission: false, campaign, ledger: <l9.cto-campaign-ledger/v1>,
  items: {<L-n>: <markdown>}}`. The `l9.cto-campaign-ledger/v1` logical
  document is unchanged; a JSON Schema for it is added at
  `governance/cto-mode/ledger.schema.json` so `_validate_ledger` checks the
  same shape in both backends. Consumer contract gains kind `ledger`. Admitted
  schemas are not mutated.
- Authority marker: `cto-ledger/AUTHORITY` (`{"authority":"state","scope":…,
  "migrated_from_head":…,"state_revision":…}`) committed as the final git
  commit of the local ledger. From then on every git-path mutator refuses
  `LEDGER_AUTHORITY_STATE` — the git ledger is read-only history. No dual
  writes at any point.
- With authority = state, `_mutate_ledger` reads the State record, runs the
  same mutator, and writes with `CtoStateStore.put(current=…)`
  (revision + digest bound). Verification = committed receipt whose
  `state_ref` digest equals the canonical digest of the written payload
  (replaces the `HEAD:ledger.json` read-back). Conflict → `LEDGER_CONFLICT`
  re-read and refuse; unavailable → `STATE_REQUIRED`; **never** a git
  fallback (refuse-to-ship 7).
- `ledger migrate --to-state`: import local HEAD → `state.create` → read back →
  digest equal → commit `AUTHORITY` → switch. Rerunnable (idempotent create,
  content operation id). Rehearsal: a qualification test migrates a ledger
  with every kind/state/dispatch shape and proves byte-equal round trip.
- Recovery and succession from State: `ledger show/pending/export` read State
  when the marker or `--from-state <campaign>` says so; a fresh workspace
  with no `cto-ledger/` resolves the campaign scope and reads the record
  (refuse-to-ship 3). `ledger adopt` becomes a conditional State transition
  of `owner_session`.
- Gated on: State admitting the ledger schema (§6 Q1). Until admitted, the
  code ships with the switch off and fake-port qualification; the live
  rehearsal is recorded after admission.

### WP3 — C2 Dispatch: "first it goes in the ledger, then it gets delegated"

Harden `ledger_gate_denial` and `_ledger_dispatch_reason` (same callers, same
messages style), reading the ledger from whichever backend holds authority:

1. Item authorization is current: `authorization in {not_required, approved}`
   and state not in `{done, canceled, superseded}` and not `blocked` — a
   superseded approval refuses (refuse-to-ship 5).
2. Exact dispatch identity: ASSIGN needs its send id; LAUNCH now also carries
   a dispatch id (`[L-n/D-k]` token, back-compatible parse) and a launch
   consumes exactly one intent.
3. Recipient: ASSIGN `to` must equal the tool's `session_id`.
4. Coordinator: ledger `owner_session` must equal the calling session.
5. Not completed or invalidated: a dispatch with `sent_at_utc` (or
   `invalidated_at_utc`) refuses; `ledger sent` is stamped from PostToolUse
   (`swarm_pool_posttool.py`) on the observed host result.
6. Interrupted dispatch: intent without `sent_at_utc` → the gate refuses a
   second launch until `ledger reconcile` matched host evidence (saved
   `list_sessions` children) and either stamped `sent` (launch happened) or
   released the intent (refuse-to-ship 4). State idempotency is not treated as
   host idempotency.
7. State unavailable (authority = state) → deny new consequential dispatch.

### WP4 — Session hooks (FO-4, FO-5), CTO DIRECTIVE CC-12

Apply `1e6ca684` with `git am` on a fresh branch (patch sha256
`b717252b…6312` verified). Update `ops/scripts/tests/test_user_scope_settings.py`
(27→31 registrations, 21→25 observers, 25→27 names, Stop list). FO-8: if
`ops/autonomy/coding_agent_binding_gate.py` (G13) refuses edits to
auditor-authored tests while the auditor is disabled, fix it in the same PR —
no bypass flag. Session schema admission: §6 Q1.

### WP5 — C3 Ownership

- Lane execution needs both a State fenced claim (existing `_hold_lane`) and
  a runtime lease (`LeaseManager.issue`); a small adapter checks both before a
  consequential lane action and refuses on either missing (refuse-to-ship 1).
- Cross-campaign reservations: a per-repository reservation object in State
  (`l9.cto.repo/<owner>/<name>`, object `reservations`, claim-serialised
  admission) reusing `globs_overlap`/`_covers` — admission serialised at
  repository scope, execution not (refuse-to-ship 2). Needs a third consumer
  document (reservation aggregate) — same admission path as Q1.
- `cto_claims.check` reads State reservations when the switch is on; the
  Graphiti Work-Claim Protocol is superseded for campaign work (doc change in
  `environment/agents/docs/WORK_CLAIM_PROTOCOL.md`). PEC lease unchanged. A
  State claim never authorises a GitHub write (stated in the contract).

### WP6 — C4 Scheduling

`lane_graph.build` output feeds `autonomy/runtime/scheduler.refresh_readiness`
through one adapter so directed (CTO ASSIGN) and autonomous work pass the
same readiness and claim-compatibility check. No new scheduler.

### WP7 — C5 Verification

Lane state ladder `implemented → integrated → qualified → operational` in the
lane aggregate (new lane schema version; old one stays admitted). A merged PR
sets `integrated`; `qualified` needs the lane's acceptance criteria each
bound to evidence (receipt id / run url); dependents advance on `qualified`
only (refuse-to-ship 6). `lane_graph._lane_state` honours it.

### WP8 — C6 Observability

- `decide answer` refuses when an answered decision on the same subject is
  not linked by `--supersedes`, and tick reports unsuperseded duplicates.
- Pool PR refs normalised to `owner/name#n` on write; bare ints refused in
  multi-repo campaigns.
- Command Center reads State aggregates (campaign, ledger, lanes) read-only
  through `cto_state_backend.CtoStateStore.read`.
- Governance-clone-behind warning in tick.

## 4. Refuse-to-ship → proof

| # | Condition | Proof |
|---|---|---|
| 1 | two agents racing for one lane cannot both execute | WP5 test: two holders, State `CLAIM_ACTIVE` + lease refusal |
| 2 | overlapping campaigns cannot mutate overlapping scopes | WP5 test: reservation conflict across campaigns |
| 3 | restarted CTO recovers the full ledger with no workspace | WP2 test: empty tmp workspace, `ledger show --from-state` equals migrated ledger |
| 4 | interrupted dispatch reconciles without duplicate execution | WP3 test: intent, no `sent`, second launch denied; reconcile with host evidence |
| 5 | a superseded decision stops authorising work | WP3 test: approved → superseded item, gate denies |
| 6 | merged PR with unmet qualification does not close its lane | WP7 test |
| 7 | State outage never creates a competing ledger | WP2 test: authority=state, port down → `STATE_REQUIRED`, git tree unchanged |

## 5. Known open obligations (not papered over)

- Gate identity proves the Claude Code consumer (`claude-code-state-v1`), not
  each session; State `principal_ref` is the consumer, so per-session
  attribution rests on `owner_session` fields written by the client.
- State fencing does not fence external GitHub writes; a stale fence holder
  can still push. Mitigation is the runtime capability gateway, not State.
- The runtime claim registry is local SQLite and campaign-scoped; WP5 bridges
  it, it does not make it shared.
- State client in a fresh worktree (dogfood 018e898f): root cause is the
  session's GitHub gateway scoping REST to attached repositories — the
  release lookup in `ops/scripts/install_state_client.py` (L103–L119) gets
  HTTP 403 and reports it as "no readable asset". After attaching
  `Quantum-L9/l9-state`, the pinned wheel downloads and its sha256 matches.
  The installer should name the 403; that is a small fix outside this lane's
  listed packages and is reported, not taken.
- Stray test aggregates in live State (dogfood b290cf8c) remain unverified.

## 6. Decisions that cross lanes

- **Q1 — catalog admission.** The ledger (WP2), session (WP4) and reservation
  (WP5) consumer documents need State catalog admission: vendor each into
  l9-state `docs/campaigns/state-first/DEPLOY/catalog/consumers/cursor-governance/`,
  pin its sha256 in `materialize.py`, then operator step O4 deploys. That is a
  write to `Quantum-L9/l9-state`, outside this lane's repository set.
  Recommended: grant this lane push to l9-state for catalog-only PRs (no core
  change), merged by the master CTO, O4 by the operator.

Lane-local decisions recorded here: ledger stored as a separate aggregate in
the campaign scope (not a new scope) so one campaign read resolves both;
authority switch by a committed marker in the old git ledger, so the history
itself records when it stopped being authoritative.
