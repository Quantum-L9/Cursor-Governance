# STATE-MEMORY-INTEGRATION — M0 census and plan

Lane: STATE-MEMORY-INTEGRATION (ledger L-3, campaign campaign-state-convergence).
Authority: the founder's mandate, committed beside this file as
[STATE-MEMORY-INTEGRATION-MANDATE.md](STATE-MEMORY-INTEGRATION-MANDATE.md)
(retyped copy from CTO DIRECTIVE CC-16; its sha256 matches the stated source
`6037fe5930f19d5650f667d383448a72ab1962d2a6865583171b5c22a5a8a896`). Where this
file and the mandate differ, the mandate wins.

Inspection anchors: the mandate §0 table. Cursor-Governance (CG) `e4b6e5cf`,
l9-state `f4f12c3`, l9-graphiti-memory `eba6a7a` with the bound release v3.4.10
(`e290e8c`). `git diff v3.4.10 eba6a7a` touches none of `maintenance/`,
`curation/`, `admission/`, `extraction/`, `retrieval/`, `contracts/evidence.py`,
`mcp_tools.py`, `services/memory_service.py`, `services/generated_data.py` or
`nightly-maintenance.yml`, so every Memory citation below holds for the bound
release. Memory paths are relative to `src/l9_graphite_memory/`.

Evidence class: everything below is **source inspection**. Nothing here is a live
or deployed observation unless it says so. A finding is a source risk until a
witness reproduces it.

## M0 census

### 1. Bindings and switches

| Item | Fact | Source |
|---|---|---|
| Memory binding | `l9-graphite-memory` 3.4.10, contract memory-control-plane/v1 | `ops/config/memory-binding.json` |
| State binding | v0.1.0 (code rc.4 `1fa6e350`), "deployed to C2 and qualified through Gate", residuals G5 STATE-BUDGET-002 and G8 accepted by the operator | `ops/config/state-binding.json:10` |
| State repository's own verdict | "State 0.1.0 is not qualified" (document predates the deploy notes) | l9-state `OPQ/STATE-0.1.0-QUALIFICATION.md:12` |
| State switch | `L9_CTO_STATE_BACKEND`, code default off; set to 1 only in the Claude settings template | `ops/autonomy/cto_state_backend.py:66-72`; `environment/agents/adapters/claude-code/settings.template.json:577` |
| State surfaces | Gate identity for `claude-code` only; any other surface gets `StateUnavailable` | `ops/config/state-binding.json:28-38`; `cto_state_backend.py:206-213` |
| State outage | switch on and State unreachable → `STATE_REQUIRED`, no fallback to Memory, local ledger or GitHub comment | `cto_state_backend.py:40-46,786-789`; `governance/cto-mode/state/consumer-contract.yaml:111-117` |
| State client in this container | not installed: release v0.1.0 has no readable wheel asset | `agent_worktree_start.sh` output, 2026-12-21 |

The two qualification claims conflict. This lane does not resolve the conflict.
M4 activation waits for the CTO's statement that State continuity and claims are
qualified (brief; founder decision recorded in Memory).

### 2. Memory surfaces in CG (all exist today; none references State)

| Surface | Trigger and frequency | Memory I/O | Degradation outcomes |
|---|---|---|---|
| `memory_prefetch.py` (Claude) | SessionStart, once | health, then one hydrate (40 records / 2000 tokens) | UNBOUND, degraded (non-OK health), `empty`, `error:<T>`; **PARTIAL_PROJECTION_DEGRADED health counts as degraded and skips hydrate** (`control_plane_client.py:256-257`) |
| `session_start_memory_orchestrator.sh` (Cursor) | sessionStart, once | health, then `canonical_hydrate` | ENVIRONMENT_FAULT, DEGRADED, TIMEOUT, failed, raw hydrate status |
| `ops/memory/hydration.py` `canonical_hydrate` | called by the Cursor path | hydrate, continuation search, 24h agent-lane search | NAMESPACE_UNRESOLVED, BINDING_FAILED, early return on outage, PARTIAL continues with a warning, NO_HITS |
| `plan_memory_prefetch.py` | every prompt, Memory I/O only on planning prompts | hydrate, search, conflicts; receipt reused 900 s | HIT, NO_HIT, DEGRADED, ENVIRONMENT_FAULT, timeout 124 |
| `agent_write.py` (`l9.agent_memory_write.v3`) | builder only, no I/O | — | — |
| `pr_publish_memory_write.py` | last step of `make pr` | one `pickup_context` (episodic, `session_continuation`) | OK, RELAYED, WARN, SKIP; **unbound and outage both collapse to WARN** |
| `memory_writeback.py` | every Stop; close only after a publication | relay drain, `close_session` | `no_publication`, close statuses |
| `governance_handoff_writeback.py` | Stop after a publication | one observation in `cursor-governance` | WRITTEN, PARTIAL, FAILED, NOT CAPTURED, NOTHING TO REPORT |
| `session_end_close.py` | SessionEnd, once | preserve, then `close_session` | `writes_off`, `identity_unresolved`, `runtime_failure`, `deferred_budget` |
| `cto_memory_snapshot.py` | CTO ledger commands | per-topic agent-lane records | **skipped when `L9_CTO_STATE_BACKEND` is on** (`cto_campaign.py:4479-4480`) |

No hydrate or write runs unconditionally on every message. The per-prompt hook
does I/O only for planning prompts. Every Stop may drain relay records owed by the
hosted carrier.

### 3. Dual-use operational records (Memory holds what State holds, or could)

| # | Memory record | Overlap with State | Today with State on |
|---|---|---|---|
| O1 | `cto-state` snapshots (lane, pool, PR, decision, blocker, send) | campaign, lane and inbox aggregates | suppressed by switch (MEM-COMPLEMENTS-STATE) |
| O2 | `pr-publish` `pickup_context` (PR, head, next action) | lane aggregate PRs and heads | **still written** |
| O3 | ContinuationCapsuleV2 via `close_session` (objective, next_action, blockers, decisions, unfinished_work, full `l9.session_handoff.v1`) | lane and campaign blockers and decisions | **still written** |
| O4 | `session_debt.py handoff` end-session records (`not_completed`, `blocked`, `decisions`, `human_actions`) | lane blockers, decisions | **still produced for the agent to write** |
| O5 | governance handoff observation (friction) | none: knowledge, stays in Memory | kept |
| O6 | claims | none: State or GitHub registry only (`cto_claims.py`) | no overlap |
| O7 | CTO launch prompt "resume comes from memory" (`governance/cto-mode/MODE.yaml:421-441`) | resume source runs beside `state-restore` | both |

O2–O4 and O7 are the M4 cutover set. The cutover changes them only in qualified
State scope and only after the CTO's go-ahead.

### 4. Evidence link seam (M3)

- StateRef (l9-state `models.py:56-64`): `object_id`, `scope_ref`, `revision`,
  `state_digest` (64 hex), `schema_ref`, `schema_digest` (64 hex), `lifecycle`,
  `contract_version`. `state_digest` is sha256 over JCS
  `{schema_ref, schema_digest, lifecycle, payload}` (`digests.py:9-27`), so
  `(scope_ref, object_id, revision, state_digest)` already binds schema and
  lifecycle.
- CG v3 builder: `source_id` ≤ 300 characters is the only free evidence field;
  `references` and `supersedes` take Memory UUIDs only (`agent_write.py:141-149`).
  Memory `Provenance.source_id` allows 500 (`contracts/evidence.py:192`).
- No State schema has a Memory-reference field (`additionalProperties: false`), and
  schemas are fixed per object. State→Memory citation therefore stays in existing
  evidence or decision text "only when necessary"; no State schema change is proposed.

Plan: a compact, lossless StateRef locator in the existing `source_id`, rendered
and parsed by the existing builder. An overlong locator is refused, never
truncated. Resolution is a `StateClient.get` at the stated revision plus a digest
comparison; it never broadens the caller's authority.

### 5. Memory owner findings (source risks; each becomes a failing witness first)

| ID | Finding | Source | Mandate obligation |
|---|---|---|---|
| D1 | Maintenance dedupe groups by `(memory_class, normalized_digest)`; `provenance.repository` is not a partition. The derived record's provenance has no repository. Identical words from two repositories merge, and the active record loses both scopes | `maintenance/planner.py:200-204`; `maintenance/service.py:185-223`; digest context `services/memory_service.py:576-587` | §2 M4 probes; §4 cross-repository dedupe |
| D2 | Supersede groups by `(subject, predicate)` across repositories; repo A's fact is retired by repo B's later different object | `maintenance/planner.py:449-511` | §4 cross-repository supersede |
| D2r | Refine groups by casefolded `(subject, predicate, object)` across repositories | `maintenance/planner.py:342-353` | §4 refine |
| D3 | Distill idempotency key omits repository | `extraction/distiller.py:41-52` | §2 M4 (admission without repository) |
| D4 | Promotion counts raw `len(supporting_record_ids)`; `[x, x, x]`, the promoted record itself, or superseded supporters qualify | `curation/promotion.py:50`; `services/memory_service.py:1908-1916` | §4 repeated supporter ids |
| D5 | `test_success_count >= 3` → PROCEDURAL is a caller integer nothing verifies | `curation/promotion.py:47` | §4 unverified evidence |
| D9 | Apply reports APPLIED and `applied=True` when every real action failed, if any held, deferred or consent-refused action is present | `maintenance/service.py:491-541` | §4 PLANNED vs APPLIED |
| D10 | The workflow's backup check is presence-only (`[ -z "$BACKUP" ]`), may come from a static variable, and the backup id is only in `--reason`; dry runs are not persisted | `.github/workflows/nightly-maintenance.yml:103,125-135`; `maintenance/service.py:452-470` | §4 scheduled maintenance |
| D8 | Two reuse events for one record and outcome deduplicate into one; event metadata is lost | `services/generated_data.py:279-340`; `maintenance/service.py:212-218` | M5 reuse measurement |
| D11 | Token-budget truncation keeps status COMPLETE (warning and `dropped_record_ids` only) | `retrieval/budget.py:96-151` | §4 partial vs complete |
| D15 | `repository` selector applies after the store window, so COMPLETE can hide in-scope records | `retrieval/planner.py:67-71,243,434` | §4 repository filter |
| D13 | `caller_asserted_explicit` slices descriptions to 2000 characters | `admission/policy.py:36` | M3 never truncate |

Out of this lane (recorded, not changed): D6 `governance_approval` is a caller
boolean under a PROMOTE grant, and D7 the agent lane may write CONSTRAINT or
DECISION directly. Both are existing owner contracts (CG `AGENT_WRITE_CONTRACT.md`
admits every class but identity), so changing them would be a contract decision
for the owner, raised as a CTO-QUESTION, not fixed here. D12 (MCP evidence drops
`source_digest`) is not needed if the StateRef locator fits `source_id`. D14
(procedural key overflow) is unrelated to this mandate.

### 6. CG consumer findings

| ID | Finding | Source |
|---|---|---|
| C1 | Claude SessionStart treats a partial-projection health as degraded and skips hydrate; the Cursor path continues with a warning. The same condition yields two different outcomes | `memory_prefetch.py`; `control_plane_client.py:256-257`; `hydration.py:495-496` |
| C2 | `pr_publish_memory_write.py` collapses unbound and outage into WARN | `pr_publish_memory_write.py:417-431` |
| C3 | No consumer surfaces a truncated hydrate (D11) as anything but COMPLETE | `memory_prefetch.py:359-365` |

### 7. Concurrency boundary

The CAMPAIGN-STATE-CONVERGENCE agent owns the CTO ledger, dispatch, claims,
scheduler, Command Center and the session-state hooks
(`ops/autonomy/session_state.py`, `session_state_hook.py`, `session_state_start.py`,
not yet on main at `e4b6e5cf`). This lane does not edit them. M1 needs the current
campaign, lane and action context from those hooks; the interface is a
CTO-QUESTION.

## Plan (mandate §3 order)

| Step | Lane | Repository | Change | Activation |
|---|---|---|---|---|
| P1 | M0 | CG | this file and the mandate | — |
| P2 | M3 | Memory | failing witnesses for D1, D2, D2r, D3, D4, D5, D9; then minimal owner fixes: repository partition in dedupe, refine and supersede; derived provenance keeps a shared repository; distill key includes repository when set; promotion counts distinct, eligible supporters other than the promoted record; apply status and `applied` reflect real outcomes | Memory release through existing machinery; release needs the founder's approval |
| P3 | M3 | Memory | D10: witness for presence-only backup; fix limited to passing the backup id to the receipt and verifying it through the existing `verify_backup_restore` if that tool fits; otherwise a CTO-QUESTION | no production apply |
| P4 | M2/M3 | CG | `agent_write.py`: StateRef locator render, parse and refusal of overlong refs; witnesses for replay vs distinct evidence | builder only |
| P5 | M7 | CG | C1–C3: distinct outcomes for partial, unbound, outage and truncation | existing hooks |
| P6 | M1 | CG | State-informed task query reusing the plan-prefetch receipt path; default off; only when the State switch is on and a context is supplied | behind switch |
| P7 | M4 | CG | O2–O4, O7 suppression in qualified State scope, isolated and switched off | waits on the CTO |
| P8 | M5/M6 | — | cross-campaign witness, read model | after P7 |

No change to `make pr`, `ops/scripts/open_pr_after_gate.sh` or the publication path
in any step.

## Progress

### P2 — Memory owner curation fixes: [l9-graphiti-memory#396](https://github.com/Quantum-L9/l9-graphiti-memory/pull/396)

- Witnesses `tests/regression/test_l2_smi_curation_integrity.py` were committed
  red (`6982e62`). On unfixed code 20 of 28 failed, each on its named defect.
  They are green after the fix (`11eabe4`).
- Fixed: D1, D2, D2r and D3 (repository partition; derived records keep their
  repository; distill key), D4 and D5 (counted, independent, test-backed
  support), D9 (FAILED when nothing applied). ADR-075 and ADR-009 are amended.
- Contract change: a caller's bare `test_success_count` no longer promotes a
  procedure; it needs that many TEST-evidence supporters.
- Scoped runs: `tests/unit tests/regression tests/security` 3350 passed, 209
  skipped (no Postgres DSN); `tests/integration` 504 passed, 168 skipped.
  Full suite NOT RUN locally; CI owns it.
- Not changed: D6, D7 (CTO-QUESTION), D8, D10–D15 (below).

### P4 — StateRef citation (this PR, `884fb2ba`)

[`ops/memory/state_ref.py`](../../../ops/memory/state_ref.py) adds the citation
locator `state:<scope_ref>|<object_id>@<revision>#<state_digest>`:

- It fits the existing v3 `source_id`, with no new field and no store.
- It is lossless: State's digest binds the schema and lifecycle.
- An overlong locator is refused, never truncated.

The builder takes `state_ref=` / `--state-ref`, which cannot be combined with
`--source-id`.

Resolution reads exactly the cited revision through the caller's own State port.
It reports each outcome distinctly: `resolved`, `erased`, `digest_mismatch`,
`not_found`, `forbidden`, `unavailable` and `unknown`. An unavailable State is
reported and never answered from Memory.

Evidence: `tests/ops/memory/test_state_ref.py`; `tests/ops/memory` 2308 passed.
Live resolution is NOT_RUN: no State client is installed on this surface at the
start of the lane.

### P5 — honest SessionStart outcomes (this PR, `5e9b9b57`)

- **C1 fixed.** A `PARTIAL_PROJECTION_DEGRADED` health now hydrates and reports
  PARTIAL, not DEGRADED.
- **C3 fixed.** The resume now states how many matching records were not served,
  or that coverage is unknown.
- **C2 deferred to P7.** It lives in the `make pr` publication adapter, which the
  mandate routes through the M4 cutover.

Evidence: `environment/agents/adapters/claude-code/tests` (517 passed); three
witnesses were red before the fix.

### P6 — State-informed hydrate request (this PR, `0026b7d5`)

[`ops/memory/state_task.py`](../../../ops/memory/state_task.py) reads the
assigned lane once through the existing `cto_state_backend` read path. It builds
one bounded `memory_hydrate` request for the agent's direct lane.

- The request carries only bounded query fields: campaign, lane, lane state,
  `prefer_repository`, the agent's objective and the blocker's description.
- It never carries builder sessions, claims or PRs.
- It returns the lane revision as a `state_ref` citation.
- With the switch off it reports `STATE_NOT_ENABLED`. With State unreachable it
  reports `STATE_UNAVAILABLE`, with no fallback.
- An unchanged `context_digest` reports `REUSE`. No hook was added.

Live run 2026-12-21 from this Claude Code surface, with the switch on and the
State client installed by `make pr`: State answered OBJECT_NOT_FOUND for this
lane under the ids `STATE-MEMORY-INTEGRATION`, `L-3`, `CC-LAUNCH-SMI` and
`state-memory-integration`. The live M1 witness therefore waits for this lane to
exist as a State lane aggregate (convergence agent / CTO).

### P7 — continuation cutover, isolated (CG #2272; CTO ANSWER CC-22)

- **Q6(a), CC-44:** session close in qualified State scope is State's.
  `close_session` honours that only when `L9_CTO_STATE_BACKEND`,
  `L9_SESSION_STATE` and `L9_MEMORY_STATE_SESSION_CLOSE=1` are all set. The last,
  the cutover switch, is off by default. In that case it admits no continuation
  capsule and calls no `memory.close`.
- **Where the close is recorded:** the session record's `ended_at`. The record as
  first merged (CG #2275) had no such field; CG #2282 adds it. `close_session`
  reads the record itself (`ops/memory/state_session.py`), so both hooks that call
  it are covered without a hook change:

  | State shows | Result |
  |---|---|
  | the session ended | `state_owned`, naming the exact revision; no CLOSE_GAP |
  | a record that has not ended | `close_incomplete` / `state_session_not_ended` |
  | no record | `close_incomplete` / `state_session_unrecorded` |
  | nothing: State cannot be read | `close_incomplete` / `state_unavailable` |

  The State write and `close_session` run in parallel SessionEnd hooks, so the
  read is repeated for up to 8 seconds before it reports incomplete. No case
  falls back to a capsule or claims a close State does not show. With any switch
  off the legacy close is unchanged.
- **Still open before the cutover switch may be turned on:** the record has
  `next_action`, `unfinished_work` and `decisions`, but no hook fills them; they
  are only carried forward. The capsule does carry that content today, so
  turning the switch on now would lose it. State parity (mandate §2 M6) is not
  met until something writes those fields.
- **A close after a publication** (`memory_writeback.py`, on Stop) runs while the
  session is still open, so in State scope it reports `state_session_not_ended`
  until SessionEnd settles it.
- **Q5(a):** `pr_publish_memory_write.py` and `make pr` are untouched (FO-2).
  With `L9_CTO_STATE_BACKEND` on, the Claude SessionStart resume labels `episodic`
  and `meta` sections historical. Pickups and continuations stay as evidence and
  are never presented as current work.
- **Residual C2:** unbound and outage still collapse into WARN in the publication
  adapter. It is a known residual, left in place by CC-22.
- **Overlap disposition:**

  | Record | Disposition |
  |---|---|
  | O1 | already suppressed |
  | O2 (pickup) | kept, labelled historical |
  | O3 (capsule) | suppressed in State scope once the cutover switch is on |
  | O4 (end-session records) | NOT_RUN: still produced by `session_debt.py`, a CTO-mode file outside this lane |
  | O7 (resume prompt) | NOT_RUN: `MODE.yaml` text, owned by the CTO |

### Live maintenance evidence (read 2026-12-21, GitHub Actions REST)

- The receipt of nightly run `50748096987` reads `maintenance_status: planned`,
  `applied: false`, `namespace: l9-graphiti-memory`, tenant `quantum-l9`, 96
  records considered and 3 planned actions.
- Dispatch runs `47237059532`, `47234362963` and `47233949214` are also planned
  on `l9-graphiti-memory`.
- **No production maintenance has been applied, and the ADR-111 organization
  namespace `quantum-l9` is never planned.** Scope comes from
  `vars.L9_MEMORY_MAINTENANCE_NAMESPACES`, falling back to
  `l9-graphiti-memory`, with tenant fallback `'l9'`
  (`nightly-maintenance.yml:97-124`).
- Planning `quantum-l9` is an owner decision. It should follow #396: before #396,
  an apply there would merge facts across repositories.

### Disposition of the remaining Memory findings

- **D8:** a reuse-event collapse under dedupe. It matters only once maintenance
  applies to the namespace that holds reuse events. It is deferred to M5's reuse
  measurement, where it is reproduced or dismissed.
- **D10:** the backup check is presence-only. Apply is never run today; tightening
  it is an owner change to the release workflow, raised with the namespace
  decision.
- **D11:** token-budget truncation keeps COMPLETE but reports `dropped_record_ids`
  and a warning. The consumer side surfaces it (P5, C3).
- **D15:** the window limit is documented and reported through
  `candidate_window_truncated` (ADR-111 b). Already satisfied; not a defect.
- **D12, D13 and D14:** outside this mandate's path once the StateRef locator fits
  `source_id` (P4).

## Qualification witnesses (status at M0)

| Witness | Status | Owner / next proof |
|---|---|---|
| State-backed fresh session and lane assignment | IMPLEMENTATION PASS (P6, fake port: one read, bounded query, no private fields, reuse); live BLOCKED: no lane aggregate for this lane in State | convergence agent / CTO records the lane; then rerun `python -m ops.memory.state_task` |
| Unassigned session and planning prefetch | NOT_RUN | P6 regression tests |
| Cross-repo relevant retrieval | NOT_RUN | D15 witness, P2 |
| Direct agent write | NOT_RUN | live readback through the connector |
| Replay vs new evidence | NOT_RUN | P2 (D4) and P4 |
| Evidence link | IMPLEMENTATION PASS (locator round trip, refusal of overlong/unfaithful refs, seven resolution outcomes; P4); live NOT_RUN | live resolution once a State client runs on a qualified surface |
| Hooks and publication | IMPLEMENTATION PASS for close (no capsule, no memory.close, `state_owned`) and resume labelling (#2272); `make pr` unchanged by design; live NOT_RUN | WP4 wiring, then live cutover after qualification |
| Parent/subagent and no-PR session | NOT_RUN | after WP4 wiring |
| State-disabled and noncampaign scope | IMPLEMENTATION PASS: legacy close unchanged with either switch off (3 cases), resume unchanged with State off (#2272) | — |
| State outage after cutover | IMPLEMENTATION PASS: no State session record → `close_incomplete`, no Memory fallback (#2272); `state_task` STATE_UNAVAILABLE (P6) | live NOT_RUN |
| Memory outage/unbound/partial/no-hit | IMPLEMENTATION PASS at SessionStart (partial vs down, dropped vs unknown coverage; P5); `make pr` adapter collapse (C2) open | P7 for C2; live NOT_RUN |
| Temporal and contradictory records | NOT_RUN | P2 (D2) |
| Cross-repository dedupe/refine/supersede | IMPLEMENTATION PASS (fixtures, memory + sqlite stores, #396); live NOT_RUN | Memory release and a planned run on `quantum-l9` (owner) |
| Promotion and maintenance authorization | IMPLEMENTATION PASS for repeated, self, copied, superseded and unverified support (#396); MAINTAIN-only principal unchanged (existing test); live NOT_RUN | Memory release |
| Scheduled maintenance | OBSERVED: planned-only on `l9-graphiti-memory`, never applied, org namespace never planned | owner decision on scope; apply needs founder approval |
| Privacy and malicious remembered text | NOT_RUN | existing Memory suites; not changed by this lane |
| End-to-end organizational learning | NOT_RUN | P8 |
| Performance/regression | NOT_RUN | P5–P7 receipts |

A witness passes only on its own evidence. A fixture pass is not a live claim.

## Operational closure (2026-12-26)

Until now `ops/memory/state_task.py` could turn a CTO lane aggregate into a Memory query and
nothing ran it. A session bound to a campaign now gets its knowledge without asking, in any
agent mode. The binding is the one `ops/autonomy/session_state.py` verifies (#2374); this lane
adds no binding, hook registration, store or schema.

| When | What happens | Where |
|---|---|---|
| The first prompt after the campaign is bound | one State read, two bounded Memory reads | `hooks/plan_memory_prefetch_wrap.py`, `state_task.participate` |
| Objective, next step or blockers changed | the reads are repeated | same |
| Nothing changed | no network call for 15 minutes, then one State read and no Memory call | same |
| Resume or compaction | the last reads are repeated in place of the generic resume | `hooks/memory_prefetch.py`, `state_task.resume` |
| No campaign, or State switched off | one local file read; output as before | same |

The two reads are lessons (procedural, insight) and rulings (constraint, decision), each at
most 12 records and 1000 tokens. They are separate because Memory's allocator fills a budget in
class order. Asked together, decisions used it up and the M5 seed lesson was matched and dropped.
The local receipt holds record ids, State locators and the agent's own objective, never State
payload or Memory content.

### Live evidence

State server v0.1.3 (commit `884c0750`, deployed 2026-12-25, Command Center snapshot
`sha256:c59177ea…`), State client 0.1.3, Memory 3.4.13 with #396 and #397. The real hook scripts
of tree `45a5886` were run side by side by `state-memory-live-witness.sh`, run
`20261226T043940Z`, campaigns `STATE-MEMORY-WITNESS-A` and `-B`. **The host did not run them**:
sessions run hooks from `main`.

| Case | Observed | Seconds |
|---|---|---|
| No campaign | nothing added | 0.1 |
| Participant joins | 16 records, 1864 tokens | 16.3 |
| Same context | nothing added, no network call | 0.1 |
| Objective changed | 15 records, 1897 tokens | 10.5 |
| Blocker recorded in State | 15 records, 1964 tokens | 11.1 |
| New participant, brief states no objective | retrieves on the next step its predecessor recorded; seed lesson served | 16.3 |
| Another campaign, M5's task | 14 records, 1900 tokens; seed lesson served | 16.8 |
| Resume of that participant | same knowledge, seed lesson served | 7.0 |
| State unreachable | `NOT RETRIEVED: State UNAVAILABLE`; nothing stands in | — |
| Memory unreachable | `UNAVAILABLE`, each read named | — |
| Namespace not granted | refused by Memory; with a granted one beside it, 3 records and the refusal named | — |
| Campaign State does not hold | State refuses it; nothing retrieved | 16.3 |
| Cold start | nothing at the first prompt; retrieved at the next, on the first brief's objective | 10.5 |

A join takes 16 to 17 seconds because the hook waits for the State hook's binding, which runs
beside it.

### Limits measured

- **Relevance is mixed.** For M5's task and for a publishing task the lessons fit. For "repair the
  hydration token budget" the rulings fit and the lessons were mostly generic Cursor-Governance
  items. Removing filler words from the query did not help. Ranking is Memory's and is unchanged.
- **A blocker refresh needs a blocker in State.** The witness wrote one through `checkpoint`.
  `session_state.py note` has no way to record one, so a non-CTO participant cannot.
- **State's work objective holds labels only** for a standard brief ("Lane … | Campaign: …"), so a
  successor whose brief states no objective depends on a recorded next step.
- **A corrected lesson is still served**, and its correction can be dropped for budget, leaving only a
  warning. Memory defect, reproduced; see the M5 witness record.

### Status changes to the table above

| Witness | Status |
|---|---|
| State-backed fresh session and assignment | LIVE PASS, run by the host for one new session after merge (session C, M5 witness record) |
| State outage, Memory outage, partial and refused scope | LIVE PASS for the hook scripts |
| State-disabled and noncampaign scope | noncampaign LIVE PASS; State-disabled IMPLEMENTATION PASS |
| End-to-end organizational learning | OPEN on the negative witness only. A later session in another campaign received the seed lesson from the host, applied it and recorded the reuse; a corrected lesson can still be served without its correction. See `STATE-MEMORY-M5-WITNESS.md` |

### Open items and owners

| Item | Owner |
|---|---|
| A spawned container without a State client binds late (seam S5; #2376 addresses it) | continuity lane |
| A usable objective in the work record; a way for `note` to record a blocker | continuity lane |
| Records reading only "Continue work in <repo>" (hook-lane session closes, tag `session_continuation`, stored as `semantic` and `meta`) crowd generic hydrates. #2376 filters them at SessionStart; the participant reads never ask for those classes | session close writer (`ops/graphiti/hydration/close_session.py`) and Memory |
| Retiring a corrected record needs a MAINTAIN grant no agent principal holds | Memory |
| Relevance of lessons for topical queries | Memory |
