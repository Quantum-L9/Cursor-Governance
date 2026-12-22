# L9 Command Center: operator guide

The founder command center is a **read model**: it shows evidence and owns no
truth (`docs/decisions/ADR-0062-founder-command-center-read-model.md`). It reads
GitHub with GET requests only, publishes validated snapshots under the
gitignored `.l9/command-center/`, and serves a dashboard on `127.0.0.1` only.

## Commands

| Command | What it does |
|---|---|
| `make cc-permissions [REPOS=o/r,…]` | Probes each GitHub endpoint family once with the collector's own credential. Run this first. |
| `make cc-refresh WINDOW=today\|7d\|30d [REPOS=…] [JOB_BUDGET=n] [PR_READINESS=o/r]` | Collects, validates and atomically publishes one snapshot. |
| `make cc-verify WINDOW=…` | Re-verifies the current snapshot's schema and digest, and reports freshness. |
| `make cc-status [WINDOW=1h]` | Hosted service: identity, digest, freshness and coverage of the current snapshot. |
| `make cc-read VIEW=ci [WINDOW=1h] [METRIC=…] [REPOSITORY=o/r]` | Hosted service: one view of the current snapshot. |
| `make cc-export WINDOW=… FORMAT=md\|json` | Hosted service: writes the brief export, with the snapshot's digest. |
| `make cc-serve [CC_PORT=8765]` | Serves the dashboard at `http://127.0.0.1:8765/`. GET only. |

Refresh runs only when an operator or agent invokes it. No CI workflow, cron
job or dispatch calls any of these targets, and the dashboard never triggers CI.
Scheduled refresh on C1 is **not yet authorized**; it needs separate C1
approval (rules 93/94).

**Environment variables:**
- `L9_COMMAND_CENTER_STATE` — overrides the state directory.
- `L9_AUTHORITY_ROOT` — a `Quantum-L9/.github` checkout, used for Foundation
  release records and founder-decision candidates.
- `L9_CONFORMANCE_ROOT` — an `l9-conformance` checkout.
- `L9_MEMORY_HEALTH_URL` — the Memory service base URL, probed at `/healthz`
  and `/readyz`.

A source that is not configured is shown as `unavailable`, with the next proof
needed. It is never shown as zero.

## Truth rules

| Situation | What is shown |
|---|---|
| A source was denied, missing or unreadable | `unavailable` (Unknown) with the reason. Never zero. |
| Some repositories or pages were not read (denied, rate limit, budget, 1,000-result cap) | `partial`. The value is a lower bound, with coverage `observed/declared`. |
| The snapshot is too old, or a later refresh failed | The last valid snapshot, labeled `STALE` with its own timestamp. |
| A zero | Only with complete coverage of the declared scope. |
| A count with no meaning in this window | `not_applicable`. |
| Two sources disagree | `conflicting`, with both observations shown. |

**Time measures** are separate observations, never substituted for one another:

| Measure | How it is measured |
|---|---|
| Workflow wall-clock | `run_started_at → updated_at` of each completed attempt |
| Job execution | `started_at → completed_at` of each completed job |
| Job queue | `created_at → started_at` |
| Measured compute | The sum of job execution time per attempt, by runner class (`github-hosted:<label>`, `self-hosted:<group>`) |
| Billable minutes and cost | `unavailable` until verified billing evidence exists |

**Attempts:** an attempt is identified by `(repository, run_id, run_attempt)`.
- The runs list is filtered by run creation, which is when attempt 1 is
  created. The population is therefore *attempts that started in the window, of
  runs created in the window*. A rerun in this window of a run created earlier
  is not listed by that filter; the metric's limitation says so.
- Each later attempt is placed by its own `run_started_at`.
  - A rerun that started outside the window is excluded and counted.
  - An attempt whose start time was not read has unknown window membership,
    which makes the metric `partial`.
- An attempt's conclusion counts only when the attempt was read. Otherwise the
  success rate is `partial`.
- A rerun's jobs are read from the attempt-scoped endpoint, so nothing is
  counted twice.
- Parallel jobs add compute time, not wall-clock time.
- **Retrieval vs measurement.** Compute and queue time are `partial` when jobs
  were not read (retrieval), and also when read jobs have no measurable
  duration (measurement): a job still running, or a completed job without a
  valid start/completion interval.
  - A skipped job never executed. It counts as zero execution, not as a gap.
    GitHub reports skipped jobs with `completed_at` one second before
    `started_at`.
- **PR heads.** A PR attempt is classified as current-head or superseded only
  when that PR's head was read from a completely read pulls section. Anything
  else is `unknown`, never `superseded`.
- **Bounds.** Only sums are lower bounds under partial coverage. A rate, median
  or percentile of a partial population is a statistic of that population and
  bounds nothing.

**Defects:** a failed run is not a root defect. Unique defects stay
`unavailable` until correlation evidence is read.

**Verdicts** are copied verbatim:
- Assurance verdicts: `pass` / `fail` / `conditional` / `indeterminate`.
- Conformance verdicts, e.g. `unresolved`, together with their evidence grade.

They are never re-labeled as a pass.

## Snapshot store and failure behavior

```
.l9/command-center/
  snapshots/<UTCstamp>-<window>-<digest12>.json   immutable, timestamped
  current-<window>.json                            pointer to the last valid snapshot
  refresh-status.json                              outcome of the last attempt per window
```

1. **Integrity.** Each snapshot carries two digests.
   - `digest` is the content identity. It excludes build time, so identical
     evidence keeps the same identity.
   - `integrity` covers the whole envelope, including `generated_at`, so
     editing the timestamp that decides freshness invalidates the snapshot.
   - The window pointer must match the snapshot's digest, `generated_at` and
     window.
2. **Publication.** A candidate is checked before anything moves:
   - it is validated against `schemas/command-center/l9.command-center-snapshot.v1.schema.json`
     (marked `authority: derived`);
   - its digest is recomputed;
   - the truth rules are checked;
   - it is written to a temporary file and fsynced;
   - it is moved into place with `os.replace`, then re-read and re-validated.

   Only after all of that is the window's pointer replaced, the same way. Any
   failure leaves the previous pointer and snapshot untouched.
3. **Serving.** `load_current` re-verifies the snapshot on every read, so a
   truncated or edited file is refused, not served.
4. **Fleet scope.** If the registry read fails (`.github` unreachable), the
   scope of the last valid snapshot is reused and labeled `stale`. The other
   sources keep reporting.
5. **History.** Snapshots are kept for 35 days. A snapshot a pointer still
   references is never pruned. Each snapshot carries a `comparison` against the
   nearest valid snapshots at least 1 and 7 days older, for interval metrics.
   - Each compared metric keeps the earlier value, state and coverage.
   - It is `comparable` only when both values are measured, the coverage is
     equal, the observed repository population is the same, and the intervals
     are the same length.
   - Otherwise the reasons are listed and no improvement or deterioration is
     implied.

## Hourly operational snapshot

`make cc-refresh WINDOW=1h SCOPE=priority` publishes the hourly snapshot.

- **Window.** `1h` is the last closed UTC hour. `today`, `7d` and `30d` keep the
  05:00 America/New_York brief cutoff; the daily and weekly reports are unchanged.
- **Scope.** `ops/command_center/scopes/priority.yaml` names registry ids. They are
  resolved to exact repositories through the repository registry; an id the
  registry does not know is listed as unresolved. The scope is labelled
  operator-selected, never the fleet.
- **Freshness.** An hourly snapshot is stale after 130 minutes, when its window is
  more than one hour behind, or when a later refresh failed.
- **Change since the last snapshot.** `comparison.previous_hour` compares interval
  metrics with the preceding verified hourly snapshot, under the existing
  comparable rule.
- **Retention.** Hourly snapshots are kept 48 hours, the others 35 days. A snapshot
  a pointer references is never pruned.
- **One writer.** A refresh that finds another one running exits with status 3 and
  records no failure.

## Producers

Each source is read through its owner's interface. A source that is not
configured, not authorized or not verifiable is shown as that, with the reason.

| Producer | Read through | Configuration |
|---|---|---|
| State | `ops/autonomy/cto_state_backend.py` (`state.get` through Gate) | `L9_CTO_STATE_BACKEND=1` plus the State client and Gate configuration |
| Memory | public `/healthz` and `/readyz` | `L9_MEMORY_HEALTH_URL` |
| CI Core | Analyze receipt artifacts, `.l9/bindings.yaml` | GitHub read access |
| CI Debt Intelligence | defense-pack channel index | `L9_INTELLIGENCE_ROOT` |
| Conformance | receipts, checked with `l9_conformance.receipt.verify_receipt` | `L9_CONFORMANCE_ROOT` |
| l9-deploy | deployment receipts | `L9_DEPLOY_RECEIPTS_ROOT` |
| Foundation | release records, and the revision each projection bundle is bound to | `L9_AUTHORITY_ROOT` |

## Agent access

Agents read the hosted service, https://command-center.quantumaipartners.com
([Quantum-L9/l9-command-center](https://github.com/Quantum-L9/l9-command-center)),
through one client, `ops/command_center_client.py`. The access token
`L9_COMMAND_CENTER_TOKEN` is bound in-process from Infisical and never printed.

- **Any shell** (Cursor or Claude Code): `make cc-status`, `make cc-read VIEW=…`,
  `make cc-export`. These need no MCP server.
- **MCP:** the service answers `command_center_status` and `command_center_read` itself
  at `https://command-center.quantumaipartners.com/mcp`. Cursor and Claude Code reach
  it through the `l9-command-center` bridge (`ops/secrets/vault-mcp-bridges.json`),
  whether or not the governance MCP is up. The governance server still serves its own
  copy of the two tools until the old application is removed.

Nothing here collects. Every surface returns the digest the page shows for the same
snapshot, and an unreachable service is reported as unavailable, never as healthy.

## Brief export seam

`make cc-export FORMAT=md` produces the hand-off for the daily and weekly brief
and the Chief of Staff. Its first lines are the snapshot digest, window,
coverage and freshness. A brief that cites the digest cites exactly what the
dashboard showed, and does not need to re-collect GitHub.

The brief producer is ChatGPT with its GitHub connector. Its integration is
**UNVERIFIED** until that producer consumes the export. A durable,
connector-readable location is a later founder decision, tied to C1 scheduling.

## Source map

| View | Source | State today |
|---|---|---|
| Executive / CI | GitHub REST: repos, pulls, commits, releases, actions runs, attempts, jobs, alert APIs | Live (see the acceptance record) |
| Fleet scope | `Quantum-L9/.github` `semantics/repository_registry.yaml`, read through `org_dotgithub` | Live |
| Conformance | `l9-conformance` `receipts/<product>/<sha256>.json` (local checkout) | Live, as current as the checkout |
| Campaigns | `environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml` | Live; the ledger's own `updated` stamp is shown |
| Reserved decisions | `.github` `docs/candidates/founder-decisions/`, `.l9/autonomy/session-debt.json`, `.l9/memory/handoff.json` | Partial: the latter two are machine-local |
| PR readiness | `ops/autonomy/pr_board.py` `board_for()` (`PR_READINESS=o/r`) | On request only |
| Agents | `environment/agents/agent_registry.yaml` (configured bindings) | Configured only. Active sessions: unavailable |
| Strategy | Planner plan graph and Plan Keeper realization records | Unavailable: no persisted instance |
| Infrastructure | Memory `/healthz` and `/readyz`; l9-deploy receipts; State via Gate | Unavailable unless configured or live |
| Semantics | `.github` `docs/semantic-foundation/*/RELEASE_VALIDATION.md`; conformance receipts | Live; compiler receipts unavailable |
| Billing and cost | Organization billing | Unavailable (HTTP 403 to the collector) |
