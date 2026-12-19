# L9 Command Center — development plan (hourly evidence snapshot)

**Status:** Plan. It authorizes no deployment, schedule or merge. The four P0
corrections in section 1 are implemented on #2160 (regressions:
`tests/ops/command_center/test_cc_p0_plan.py`); every later section is still plan only.
**Parent:** Quantum-L9/Cursor-Governance#2160, head `d024e853`
(`claude-code-web/beautiful-pascal-8mwv36`), base `main@6067eef5`. Each
`path:line` below is at `d024e853` unless stated otherwise.
**Decision record:** `docs/decisions/ADR-0062-founder-command-center-read-model.md`.
This plan stays inside ADR-0062. Where it needs a change of authority, it names
that change as a separate decision.
**Architecture evaluated in `/architect` mode** (ACTIVE, 7 bound projections):
`domain_architecture` composition
`sha256:4ad2bdb935454cda3175cc6afd16ca2ef61d720af46ed99a9f10c8ab3623979e`. That is
the digest ADR-0062 cites, so the patterns it selected still resolve. They are:
- `l9.pattern/read-model-non-authority@1`
- `l9.pattern/facts-plus-lineage-compiled-views@1`
- `l9.pattern/session-projection-cache@1`
- `l9.pattern/control-plane-execution-plane-separation@1`

Governance composition: `sha256:43c73398…49e15a`. Evidence-provenance composition:
`sha256:eb129a5e…bfd830`.

## 0. Purpose

**What it is.** The dashboard is an **hourly operational evidence snapshot**, not
a live monitor. Two consumers read **one** digest-verified snapshot.

| Consumer | Uses the snapshot to | Authority |
|---|---|---|
| Founder | See reserved decisions, blockers, progress and strategic value in under 60 s | Unchanged: reserved decisions stay the Founder's |
| CTO check-in (`cto_campaign.py tick`, `governance/cto-mode/MODE.yaml` `check_in`) | Reconcile execution against campaign objectives, then nudge, unblock, redirect, launch, consolidate, prune or archive lanes | Unchanged: the CTO's existing decision authority |

**What it never does.** It launches, terminates, redirects and merges nothing. It
writes no CTO state.

**Continuity rule.** An hourly sweep is not a reason to reshuffle the swarm.
- A lane allocation changes only when a delta row names a steering trigger
  (section 4.3). Otherwise the sweep records `continue`.
- The goal is realized strategic value, not swarm activity.

**What is preserved from #2160:**
- the six views;
- GET-only collection;
- source links on every value;
- immutable digest- and integrity-verified snapshots;
- last-good retention;
- the brief export;
- the direction of dependency (the dashboard reads CI evidence; CI never depends
  on the dashboard; `test_no_ci_dependency`).

**What this plan adds:** no second collector, campaign ledger, dependency graph
or intelligence engine. Every new source below is an existing authoritative
output, read through its owner's existing reader.

## 1. P0 — correctness at `d024e853`

Already landed on #2160 and not reopened:
- CC-01 … CC-06 (`012da92b`);
- CodeQL `py/path-injection` (`d024e853`).

Their regressions are listed in `docs/command-center/acceptance-2026-12-16.md`
(addendum).

### P0-1 Foundation release classification — **confirmed defect**

| | |
|---|---|
| Owner, path | `ops/command_center/receipts_source.py:136-145` `foundation_releases` |
| Evidence | The function classifies `candidate` if the string `CANDIDATE` appears **anywhere in the first 40 lines**, before it looks for `ADMITTED`. At `.github@56e0bb2`, `docs/semantic-foundation/v3.56.0/RELEASE_VALIDATION.md:2` reads `Status: **ADMITTED ADDITIVE SUCCESSOR** (ADR-047, 2026-12-11)`, but the body names "candidate" 4 times (the candidate history). v3.56.0 is therefore shown as a candidate. v3.57.0–v3.60.0 (`ADDITIVE SUCCESSOR CANDIDATE (not admitted)`) happen to be classified correctly. |
| Smallest correction | Classify from the matched `Status:` line only: `NOT ADMITTED` or `CANDIDATE` → `candidate`, then `ADMITTED` → `admitted`. Fall back to the heading text only when no status line exists, and mark such a row `classification_source: heading`. The limitation still names the ADR as the admission decision. |
| Regression | `test_release_status_line_wins_over_history_prose`. Fixture A: a v3.56.0-shaped record (admitted status, "candidate" in its body) → `admitted`. Fixture B: a v3.57.0-shaped record → `candidate`. Fixture A must fail at `d024e853`. |

### P0-2 Partial PR collection drops known records — **confirmed defect**

| | |
|---|---|
| Owner, path | `ops/command_center/derive_executive.py:21-28` `_items`; `ops/command_center/derive_ci.py:123-146` `ci_coverage` |
| Evidence | `ci_coverage` counts a section that was cut short (rate limit, budget, error) as **observed** when `pages_fetched > 0`. The comment says "pages already read are evidence". `_items` then accepts only `outcome == ok`, so those records are dropped. The resulting tile is `partial` with coverage `observed == declared`, while its count silently omits the repository's PRs. The same `_items` feeds releases and security alerts. |
| Smallest correction | `_items` uses the same admission rule as `ci_coverage`: `ok`, `truncated`, or any outcome with `pages_fetched > 0`. Each counted observation's `detail` gains `uncovered_repositories`: those not visited, denied, or partial, each with its outcome. The UI then shows "count ≥ N; not covered: …" instead of a bare number. |
| Regression | `test_partial_pulls_section_keeps_read_records`: a pulls section with outcome `rate_limited` and `pages_fetched=1` keeps its records. The metric is `partial`, and `uncovered_repositories` names the repository. It fails at `d024e853`. |

### P0-3 Reporting-window expiry and last-good readability — **confirmed gap**

| | |
|---|---|
| Owner, path | `ops/command_center/snapshot.py:34` (`STALE_AFTER`), `:203-231` (`freshness`); `ops/command_center/web/app.js:131-147` (provenance header); `ops/command_center/server.py` `windows_payload` |
| Evidence | Freshness is judged by age alone (`today` = 26 h). A `today` snapshot generated at 04:59 ET reports the window that closed the previous 05:00. At 05:00 ET a newer window closes, yet the snapshot stays `current` for another ~25 h. The header shows `generated_at` in UTC only. `age_hours`, coverage and `comparison` are never rendered. `windows_payload()` (which windows have a snapshot) exists but the UI never calls it. |
| Smallest correction | In `freshness()`, add the reason `window superseded: reports <start → end>; current window ends <end'>` when the snapshot's `window.end_utc` is earlier than `make_window(kind, now).end`. In the header, show the actual age, the coverage `observed/declared`, and the times in ET (UTC on hover). When a newer refresh fails, the last-good snapshot keeps rendering with `STALE`, its age and its coverage. |
| Regression | `test_window_superseded_at_cutoff_boundary`: 04:59 ET → current; 05:00 and 05:01 ET → stale with the superseded reason, at every DST offset that `make_window` handles. `test_last_good_shows_age_and_coverage`, at the API level: the payload carries `age_hours` and coverage. |

### P0-4 Campaign source is a historical ledger, not current assignments — **confirmed**

| | |
|---|---|
| Owner, path | `ops/command_center/receipts_source.py:318-348` `campaign_ledger`; `derive_executive.py:255-275` `_campaigns` |
| Evidence | `environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml` is stamped `updated: '2026-08-28T19:26:19Z'` and has 7 entries (4 complete, 1 cancelled, 1 in_progress, 1 planned). Its last commit is `fe40ee09` (#1917, 2026-12-11). Current CTO campaigns are not in it. They live in the **CTO lane registry**: per repository, one open issue labelled `l9-cto-registry`, holding one comment per campaign with a fenced `l9.cto-claims/v2` block (`governance/cto-mode/schemas/claims.schema.json`). It is live as of 2026-12-17: Cursor-Governance#1198 (36 comments, updated 00:10Z), l9-ci-core#380, l9-graphiti-memory#197, l9-constellation-topology#82, .github#309. |
| Smallest correction | Add the source `cto_registry`. For each in-scope repository, read the registry with the existing read-only helpers in `ops/autonomy/cto_claims.py` (`find_registry`, `load_comments`, `parse_body`), over GET only. Keep `campaign_ledger`, retitled "Program Execution ledger (historical)", with its `updated` stamp in the label. A repository with no registry issue gives `unknown (no registry record)`, never "no campaigns". |
| Regression | `test_campaigns_read_from_registry_not_stale_ledger`: fixture comments with one `active` lane and one `pending` decision; the ledger fixture stamped 2026-08-28. The Executive shows the registry rows, and the ledger tile carries its stamp. `test_registry_absent_is_unknown`. |

**Registry facts the implementation must respect** (from the v2 schema and live
records):
- **Lane `state`** is one of `planned | active | published | merged | released`.
- **Decision `state`** is one of `pending | answered | superseded | retracted`.
  A decision carries `asked_at`, `question`, `options`, `recommended`, `answer`
  and `answered_at`.
- **Notice `kind`** is one of `base-change | interface-change | gate-change`.
- `hold.held` marks a held campaign. A `verdicts[]` entry records audit
  PASS/FAIL per head.

**Two gaps to show, never guess:**
1. **No addressee.** A decision does not say whether it is reserved for the
   Founder or answerable by a master CTO. The queue shows `addressee: unknown`
   unless the question names the Founder verbatim. Adding an `addressee` field
   is an upstream change to the cto-mode decisions schema (owner: Cursor-Governance
   `governance/cto-mode/`), raised separately.
2. **Blocker messages are not in the registry.** `CTO-BLOCKER` lines are
   inter-session messages. The dashboard derives blockers only from records it
   can read: held campaigns, FAIL verdicts at a live head, red required CI on a
   lane PR's live head, and stalled lanes (section 4.3).

Live records also carry `pool` and `obligations`, which the schema's top-level
`properties` do not declare. Read them only through `parse_body` as is, and
record the schema drift as a finding for the cto-mode owner.

## 2. P0 — scope cohort

**Daily coverage** follows the strategic critical path, active campaigns and
production exposure. The full-registry scan (`fleet.load_fleet` without
`--repos`, currently 60 `current` and 1 `retired`) stays the **periodic audit**.

**Mechanism: an operator-selected named scope, no new fleet.**
- **File:** `ops/command_center/scopes/priority.yaml`. Each row gives a registry
  `id`, a `class` and a one-line `reason`.
- **Resolution:** `fleet.load_fleet(explicit=…)` resolves each id to its exact
  coordinate through `semantics/repository_registry.yaml`.
- **Labelling:** the snapshot records it as `kind: operator_selected` and
  `scope_name: priority`. It is never presented as the fleet.
- **Unknown ids:** an id the registry does not know is listed as unresolved,
  not dropped.

| # | Registry id → exact repository | Class | Strategic reason (current) |
|---|---|---|---|
| 1 | `dot-github` → `Quantum-L9/.github` | authority | Org semantics, Foundation releases, founder-decision candidates |
| 2 | `cursor-governance` → `Quantum-L9/Cursor-Governance` | operating plane | Owner of this dashboard, the CTO protocol and the registry; highest PR volume |
| 3 | `l9-state` → `Quantum-L9/l9-state` | semantic critical path | Conformance receipt `l9.state` is `unresolved` (acceptance record) |
| 4 | `l9-semantic-compiler-engine` → `Quantum-L9/l9-semantic-compiler-engine` | semantic critical path | Compiler receipts (Semantics view) |
| 5 | `l9-conformance` → `Quantum-L9/l9-conformance` | semantic critical path | Conformance receipts |
| 6 | `l9-meta-injector` → `Quantum-L9/l9-meta-injector` | semantic critical path | Declared versus executed capabilities (P2) |
| 7 | `l9-constellation-topology` → `Quantum-L9/l9-constellation-topology` | semantic critical path | Dependencies and downstream impact (P2); live registry #82 |
| 8–14 | `l9-ci-core`, `l9-ci-sdk`, `l9-ci-debt-lsp`, `l9-ci-debt-resolver`, `l9-ci-debt-intelligence`, `l9-assurance`, `l9-harness` | CI constellation | Org CI owner and its producers (P2) |
| 15–16 | CI constellation members 8 and 9: **UNRESOLVED** | CI constellation | S0 resolves them from a constellation member output: topology or the Core CI boundary declaration. Candidates in the registry: `l9-pr-repair`, `l9-observability-core`. No member is named here without that evidence. |
| 17 | `constellation-gate` → `Quantum-L9/Constellation.Gate` | production exposure | Gate fronts State and CEG/EIE traffic |
| 18 | `l9-graphiti-memory` → `Quantum-L9/l9-graphiti-memory` | production exposure | Memory service health and handoffs; live registry #197 |

**Selectable by campaign**, not in daily scope:
- `cognitive-engine-graphs` → `Quantum-L9/Cognitive.Engine.Graphs`
- `enrichment-inference-engine` → `Quantum-L9/Enrichment.Inference.Engine`
- `l9-deploy`
- `l9-repo-template`

A campaign scope is `priority` plus the repositories that the in-scope registry
records name in `campaign.repos` or in lane paths.

**Three populations, each recorded and shown separately:**
- **selected:** the resolved scope;
- **accessible:** the scope minus repositories that `make cc-permissions` denied;
- **collected:** repositories whose sections were read, fully or partially.

Today only `scope_declared` and `scope_observed` exist, and "accessible" is
inferred. The header shows `selected 18 · accessible a · collected c`.

## 3. P0 — Executive decision queue

The queue is the Executive view's **first** tile, a ranked table. Lower bands
follow it.

| Band | Rows | Source |
|---|---|---|
| 1. Reserved decisions | Registry decisions with `state: pending`; `.github` `docs/candidates/founder-decisions/*` | `cto_registry`; existing `founder_decisions` |
| 2. Critical blockers | Held campaigns; audit `FAIL` at a lane PR's live head; red required CI on a lane PR's live head; stalled lanes | `cto_registry`; existing pulls and runs sections |
| 3. Actionable operational alerts | Stale or superseded snapshot; collection gaps that hide a band-1 or band-2 source; open or deferred session debt; handoff `human_actions` | existing `freshness`, coverage, `session_debt`, `handoffs` |

**Each row shows:**
- what changed (since the baseline, below);
- why it matters (band, campaign and lane);
- the accountable owner (CTO session, or `Founder`);
- the next action;
- its age (from `asked_at`, `since` or `updated_at`);
- a direct evidence link (registry comment URL, PR, run or file at revision).

`owner_class` is one of:
- `founder_only`: the question names the Founder, or the row is a founder-decision
  candidate;
- `agent_next_step`: the next step belongs to a named CTO or lane;
- `addressee_unknown`: section 1, gap 1.

The dashboard never upgrades `addressee_unknown` to `founder_only`.

**Since last view.**
- The browser keeps the digest the operator last viewed per window in
  `localStorage`. This is client-only and holds no server state.
- A GET-only endpoint `/api/delta?window=<w>&since=<digest>` diffs that snapshot
  against the current one. Both are loaded through `load_current`/digest
  verification, and an unknown or unverifiable digest is refused by name.
- The delta reports: rows added to bands 1–3; rows resolved (decision
  `answered`, lane `merged`/`released`, CI green); and, per metric, the
  `comparable` verdict from `snapshot.comparison`.

| Case | Behavior |
|---|---|
| First visit (no stored digest) | "First view — compared with the previous snapshot of this window (`<digest>`, `<age>`)". If none exists: "no baseline". |
| Baseline pruned or unverifiable | "Baseline `<digest12>` no longer retained; compared with the oldest retained snapshot", or no baseline. |
| Scope changed (`scope_name` or the in-scope set differs) | Band rows still diff. Metric comparisons are refused with "observed population differs" (the existing `comparable` reason). |
| Window changed | The comparison is per window. Switching windows uses that window's own baseline. |

## 4. Hourly cadence and the CTO seam

### 4.1 Window

**Add a window kind `1h`:** the last closed hour, `[HH:00, HH+1:00)` UTC.
- A rolling `today` would be wrong: its 05:00 ET cutoff stays fixed, so an
  hourly refresh of `today` would keep re-measuring one window.
- `comparison()` gains offsets of 1 h and 1 d for `1h`. Equal interval lengths
  keep the existing `comparable` rule valid.
- **Point-in-time sections** (open PRs, registry state, alerts) are what the
  CTO mainly steers on. They are re-read every hour regardless of window.

**Retention:** hourly snapshots 48 h; `today`, `7d` and `30d` 35 days as now. A
snapshot a pointer references is never pruned (unchanged).

**Cost bound:** an hourly refresh reads only the runs created in that hour, plus
the point-in-time sections. S3 records the request spend per refresh in the
snapshot (`request_budget` already exists in `collect.py:182`). Acceptance: one
hourly refresh of the 18 stays under 10 % of the hourly REST rate limit,
measured live.

### 4.2 Who refreshes: the existing authorized loop

**The trigger.** The CTO check-in already runs on a recurring trigger bound to
the CTO session itself (`MODE.yaml` `transport.claude-code.cto_wakeup`). At most
once per hour, as its first step after `tick`, it runs
`make cc-refresh WINDOW=1h SCOPE=priority`, when the current `1h` pointer
predates the last closed hour.

**What is not added:** no new scheduler, workflow, cron or dispatch. The ADR-0062
rule "refresh creates no new CI runs" still holds.

**Transport.** A cloud CTO session's `gh` gateway reads that session's attached
repositories, which is the cohort. Repositories outside it show as `denied` and
are never shown as zero.

**Separate authority.** Scheduled refresh on C1 remains a separate decision under
rules 93/94. It is recorded in section 6 and not proposed here.

### 4.3 CTO-consumable export and steering triggers

**Export.** `make cc-export WINDOW=1h FORMAT=json SINCE=<digest>` writes the same
snapshot (same digest), plus the `/api/delta` body.

**Consumption.** `cto_campaign.py tick --command-center <export.json>` prints
each trigger line once, keyed on `(trigger, subject, snapshot digest)`, inside
tick's existing delta. Tick stays advisory, with `"grants_permission": false`.

| Trigger (evidence) | Steering decision it **may** justify |
|---|---|
| A dependency completed (a lane PR merged, or a `planned` lane whose blocking PR merged) | launch or assign the unblocked lane |
| Merged but not operational (a release published with no deployment receipt; a capability merged with no consumer binding) | assign utilization work |
| Stalled lane (`active` or `published` with no registry `updated_at`, PR head or run change for ≥ 2 check-ins) | nudge or unblock |
| Recurring failure (same workflow/job failing on ≥ 2 heads or repositories in the window) | redirect toward the upstream cause |
| Overlapping lane paths across campaigns (`cto_claims.globs_overlap`) | consolidate |
| Objective complete (all lanes `merged`/`released`) | archive and release capacity |
| No progress over N hours with spend (attempt-minutes without a merged or green head) | reassess or prune |
| A new pending decision | escalate only if the CTO cannot decide it |

**Continuity default.** A row is a trigger only with its evidence link. With no
trigger, the sweep's decision is `continue`.

### 4.4 Sweep record: persisted only through existing paths

The proposed `hourly_cto_sweep` shape is a **checklist for the CTO**, not a new
schema or control plane:
- **evidence:** snapshot digest, previous digest, authority revision, active
  projection identity;
- **analysis:** strategic alignment, critical path, unlocks, utilization,
  effectiveness, cost, conflicts, opportunities;
- **decisions:** `continue` … `escalate`;
- **constraints:** the five listed in the brief.

It is persisted only as:
- the CTO's existing `CTO-STATUS` and `CTO ASSIGN` / `CTO REMEDIATE` messages;
- decisions in `decisions.json`, mirrored to the registry by `push_ledger`;
- the handoff (`ops/memory/HANDOFF_CONTRACT.md`);
- one `memory.write_agent` fact per material steering decision, citing the
  snapshot digest.

Changing `MODE.yaml` `check_in` text to add the refresh step and the continuity
rule is slice S5. It needs cto-mode contract review.

## 5. P1 — drilldowns, access and usability

| View | What it answers | Source (existing) | Change |
|---|---|---|---|
| Executive | Decisions, blockers, advancement, next actions | section 3 | S1, S3 |
| CI Intelligence | Failure ownership and recurrence; PR first-pass yield; expensive workflows | `derive_ci.py` runs, attempts, jobs | S4. Recurrence groups by `(workflow, job)` across heads and repositories. Ownership and root cause stay `unavailable` until Resolver or Debt Intelligence output exists (P2). First-pass yield = share of PRs whose first current-head attempt succeeded, from `ci.pr_runs.current_head`. Execution time stays separate from billable time (`ci.billable_minutes` unavailable). |
| Agents | Active assignments, last evidenced activity, executing or waiting, blocker, owner | `cto_registry` lanes and pool; `agent_registry.yaml` bindings | S1. `active` = lane `active`/`published` with evidence newer than 2 check-ins, else `waiting` or `stalled`. Live session status stays `unavailable`: it is session-API evidence the collector does not hold. |
| Strategy | Milestone dependencies; Founder Promotion blockers; capability realization | registry lanes, holds and verdicts; Planner and Plan Keeper (absent) | Promotion blockers are registry-derived only. Plan graph and realization stay `unavailable (UPSTREAM_DEPENDENCY: Planner persistence)`. |
| Infrastructure | Desired versus deployed revision, readiness, deployment blockers | Memory `/healthz`, `/readyz`; releases; l9-deploy receipts (absent) | Unchanged until l9-deploy publishes receipts (P2). "Published, not deployed" feeds the merged-not-operational trigger. |
| Semantics | Admitted authority; exact consumer bindings; qualification gaps | `foundation_releases` (fixed by P0-1); conformance receipts | S1 fix. Bindings come from conformance `binding_status` (`receipts_source.py:301`). |

### 5.1 `collect.py`: what is omitted, and the cheapest fix

**PR readiness** (`collect.py:169,214-247`) runs only with `--pr-readiness o/r`,
for one repository, for at most 20 open PRs.
- **Decision-relevant subset:** the campaign PRs named in registry lanes.
- **Fix:** read `pr_board.board_for()` for exactly those PRs. This needs no larger
  cap and no fleet-wide readiness.
- **Labelling:** every other open PR shows readiness `not requested`, never `ready`.

**Job sampling** (`collect.py:119`; `github_source.py:455-500`):
- **Now:** `per_repo_jobs = job_budget // repos`, filled newest-run-first. Every
  repository gets the same budget whatever its volume. The acceptance snapshot
  read jobs for 145 of 1,947 attempts, with l9-ci-core at 823 runs and
  l9-ci-debt-intelligence at 109.
- **Effect:** sample fractions differ by repository and by workflow, so
  rankings and trends compare unequal populations.
- **Fix (S4):** after the runs lists are read, allocate the job budget in
  proportion to each repository's attempt count, and within a repository
  round-robin across workflow names. Record `sample_fraction` per repository and
  per workflow.
- **Comparison rule:** a workflow ranking or trend is `comparable` only between
  populations with equal sample fractions, or for workflows read completely.
  Otherwise it is shown as a statistic of the sample, labelled as such
  (`model.counted(additive=False)` wording).

### 5.2 `web/app.js`

The page renders tiles only. History (`comparison`) and the drilldown
(`ci.drilldown`) are in the snapshot but not shown. Changes, all
client-side, keeping the CSP `script-src 'self'`:
- **Rows:** ranked rows with expandable evidence, a direct link and the raw JSON
  one level down.
- **Filters:** critical path, CI, active campaign, exceptions (anything not
  `available`).
- **Search and sort:** search repository, owner and blocker; sort by priority,
  age, repository and owner.
- **Formatting:** readable percentages (`87.4 %`) and durations (`3 h 12 m`).
- **Times:** ET display with exact UTC in `title`.
- **Window availability:** read before switching (`/api/windows`, already
  served), so the selector marks windows that have no snapshot.

### 5.3 Access

- **Today:** `make cc-serve` binds 127.0.0.1 only (ADR-0062 decision 6).
  - The dashboard and the brief already share one snapshot: `cc-export` and
    `/api/snapshot` serve the same digest (`test_export_digest_equals_ui_digest`).
  - The CTO export (4.3) is that same snapshot.
- **Phone or other-device access, or a durable connector-readable export
  location,** is a **Founder deployment decision**. It is listed in section 6 and
  not part of any slice.

## 6. Decisions requiring separate authority

| Decision | Owner | Why separate |
|---|---|---|
| Scheduled refresh on C1 | Founder (rules 93/94) | C1 infrastructure change |
| Hosted or device access, or a durable export location | Founder | Deployment; ADR-0062 decision 6 is localhost-only |
| `addressee` field on CTO decisions | cto-mode contract owner (Cursor-Governance `governance/cto-mode/`) | Schema change to the decisions ledger |
| `MODE.yaml` `check_in` refresh step and continuity rule (S5) | cto-mode contract owner | Contract text change |
| Production collector credential for the 60-repository audit | Founder | Credential scope (acceptance: 18/60 readable on the session transport) |

## 7. P2 — existing producer integrations

A producer is sequenced only if its output changes an operator decision.
Without a qualified output it is an **upstream dependency**, shown as
`unavailable` with the next proof.

| Producer | Output to consume | Decision it improves | Qualification and access now | Disposition |
|---|---|---|---|---|
| Meta (`l9-meta-injector`) | Released declared-versus-executed capability report (released pair v4.6.1 named in `l9-constellation-topology` `docs/campaigns/meta-topo-mem-act/L3-CI-CONST.md`) | Merged-not-operational trigger | Release exists. A stable artifact path and its schema are **unverified**. | S6 after verification |
| Topology (`l9-constellation-topology`) | Dependency and gap results (released v4.1.1; campaign results under `docs/campaigns/meta-topo-mem-act/P3-2/results/`) | Dependency-unlock and downstream-impact triggers | Campaign result files exist. A released, consumer-facing output is **unverified**. | S6 after verification |
| Core (`l9-ci-core`) | Analyze receipts (`l9-core-analyze-receipt-*`); required-workflow ruleset | Binding drift; red required CI | Receipts exist per run; gates are read by `cto_claims.required_gates` | S4 (receipt link per run) |
| Resolver (`l9-ci-debt-resolver`) | Upstream failure-ownership output | CI failure ownership | **UNKNOWN** | Upstream dependency |
| Debt Intelligence (`l9-ci-debt-intelligence`) | Signed defense packs; learning metrics (`l9-intelligence`) | Recurrence mechanism ("shared cause") | Phases P0–P6 exist; a published pack location is **unverified** | Upstream dependency until located |
| Assurance (`l9-assurance`) | Decisions (`schemas/v1/decision.schema.json`) | Verified verdicts | No hosted decision feed (acceptance record) | Upstream dependency |
| Harness (`l9-harness`) | Reproducible verification evidence | Evidence grade on verdicts | **UNKNOWN** | Upstream dependency |
| Memory (`l9-graphiti-memory`) | `/healthz`, `/readyz`; handoffs (`ops/memory/HANDOFF_CONTRACT.md`) | Infrastructure readiness; agent handoffs | Health probe implemented when `L9_MEMORY_HEALTH_URL` is set | Existing; no new slice |
| Planner | Persisted milestones and critical-path graph | Founder Promotion blockers; strategy | No persisted instance (ADR-0062 residual gaps) | Upstream dependency |

## 8. Slices

Slices are ordered by decision value. S1 is independently shippable. No later
slice blocks the Executive view, and each P2 integration is separately
deferrable.

| Slice | Decision benefit | Owner and files | Depends on | Bounded change | Acceptance evidence |
|---|---|---|---|---|---|
| **S1 — Who must decide what, now** | Removes the Founder's recurring task of asking each CTO for pending decisions, holds and lane state | Cursor-Governance: `ops/command_center/receipts_source.py` (`cto_registry`, P0-1), `derive_executive.py` (queue, P0-2, `_campaigns`), `derive_progressive.py` (Agents rows), `web/app.js` (queue table), `tests/ops/command_center/` | #2160 | Read-only registry reader built from `cto_claims` helpers; queue bands 1–2; the P0-1, P0-2 and P0-4 fixes; historical ledger label | The P0-1, P0-2 and P0-4 regressions fail at `d024e853` and pass after. A fixture walkthrough answers Q1 and Q3–Q4 (section 9). A live refresh shows Cursor-Governance#1198 campaigns with links. |
| S2 — Truthful freshness and scope | The Founder can trust what "current" and "N repos" mean | `snapshot.py`, `web/app.js`, `server.py`, `fleet.py`, `scopes/priority.yaml`, `ops/make/command-center.mk` (`SCOPE=`) | S1 not required | P0-3; the three populations; the named scope; CI members 8–9 resolved | `test_window_superseded_at_cutoff_boundary`; the header shows `selected/accessible/collected` |
| S3 — Hourly snapshot and "since last view" | Answers "what advanced since I looked" and feeds the CTO | `window.py` (`1h`), `snapshot.py` (offsets, retention), `server.py` (`/api/delta`), `export_brief.py` (`--since`), `web/app.js` | S2 | Section 3 baseline rules and section 4.1 | Delta fixture tests (first visit, pruned baseline, scope change); live request spend per hourly refresh recorded |
| S4 — Comparable CI intelligence | Answers where compute is wasted and which failures recur | `collect.py`, `github_source.py`, `derive_ci.py`, `web/app.js` | S2 | Section 5.1 sampling; recurrence; first-pass yield; ranked rows | A sampling test shows proportional allocation; a ranking refuses unequal sample fractions |
| S5 — CTO sweep seam | Evidence-bound steering every hour | `ops/autonomy/cto_campaign.py` (`tick --command-center`), `governance/cto-mode/MODE.yaml` `check_in` (contract review) | S3 | Trigger lines (section 4.3), keyed once; no state writes | A tick fixture prints each trigger once, with no output when nothing triggers |
| S6+ — One producer per slice | Per row in section 7 | That producer's reader in `receipts_source.py` | That producer's qualified output | Read and link only | That tile moves from `unavailable` to observed, with its source link |

## 9. Acceptance — timed operator walkthrough

**Setup.**
- **Fixture snapshot,** built from the existing collector fixtures plus registry
  comment fixtures:
  - one campaign with a `pending` decision naming the Founder;
  - one `held` campaign;
  - one `published` lane idle across 2 check-ins;
  - one audit `FAIL` at a live head;
  - one workflow failing on 3 heads;
  - one release with no deployment receipt;
  - a second snapshot 1 h older.
- **Run:** an operator who has not seen the fixture starts a timer at page load.
- **Pass:** each question is answered, or its missing-evidence tile is found, in
  ≤ 60 s total.

| # | Question | Start view | Observable answer | Source link |
|---|---|---|---|---|
| 1 | What needs my decision now? | Executive, band 1 | The pending decision row: question, campaign, age, `owner_class` | Registry comment URL |
| 2 | What materially advanced since I last checked? | Executive, "since last view" | Rows added and resolved against the stored digest; metric `comparable` verdicts | Both digests; PR or run links |
| 3 | What blocks Founder Promotion, and who owns each blocker? | Strategy, then Executive band 2 | Held campaign and FAIL verdict rows, each with its CTO session. The plan graph is `unavailable (Planner)`. | Registry comment; PR head |
| 4 | Which CTOs and coding agents are executing or waiting? | Agents | Lanes by state (active, waiting, stalled), with last evidence time and owner | Registry comment; PR |
| 5 | Which failures recur through a shared cause? | CI Intelligence, recurrence | The `(workflow, job)` group across 3 heads. Shared cause `unavailable (Resolver/Debt Intelligence)` | Run links |
| 6 | What merged but has yet to become operational? | Infrastructure / Executive band 3 | The release row "published, not deployed" | Release URL; deployment `unavailable` |
| 7 | Where is compute being wasted? | CI Intelligence, ranked workflows | Ranked by measured compute, with sample fraction; superseded-head attempts | Run and job links |
| 8 | What is the next highest-leverage action, and why? | Executive, top of queue | Top band-1 or band-2 row with its next action and reason; with no trigger, "continue" | Row evidence link |

**Evidence limits, kept separate:**

| Evidence | What it proves |
|---|---|
| CI on `d024e853`: Analyze (central Core), Test Suite, Lint and Type Check, CodeQL, GitGuardian, Root-file append-only gate all `success` (cancelled duplicate `pr / body` aside) | The parent head passes org CI |
| `acceptance-2026-12-16.md` (33 local tests, live reconciliation, Playwright at 1280/768/390 px on `37219d15`) | That revision and window only |
| This plan | Nothing executed. Every acceptance item above is a requirement on the implementing agent. |

**How the implementing agent closes the gaps:**
- run `pytest tests/ops/command_center` at the slice head;
- the full repository suite is reported `NOT RUN (gate)` with the CI result;
- re-run Playwright at 1280/768/390 px over all six views on the slice head;
- run one live `cc-refresh` on the priority scope, with the request spend
  recorded;
- run the timed walkthrough above, with its time recorded.
