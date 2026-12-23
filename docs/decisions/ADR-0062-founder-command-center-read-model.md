# ADR-0062: The founder command center is a non-authoritative read model in Cursor-Governance

## Status

Proposed

Campaign `command-center-v1` (L9 Command Center dev pack, 2026-12-15 census).
The founder approved the plan and implementation on 2026-12-16. The six-view
product vision is frozen by the dev pack and is not reopened here.

## Date

2026-12-16

## Context

The founder needs one read-only command center with six views: Executive, CI
Intelligence, Agents, Strategy, Infrastructure and Semantics. Two things stood
in the way:

- The only dashboard in this repository is archived and shows mock data:
  `execution-governance/_archived/dashboard/governance-dashboard.html:419-461`
  falls back to mock values, and `:474` invents timestamps.
- The daily executive brief is written by an external ChatGPT task through its
  GitHub connector. Only rendered prose lands here (`docs/12-12-26/`), and no
  collector code exists.

Architecture was evaluated in `/architect` mode against the admitted
`domain_architecture` composition
`sha256:4ad2bdb935454cda3175cc6afd16ca2ef61d720af46ed99a9f10c8ab3623979e`, at
authority `Quantum-L9/.github@56e0bb25`, where Foundation v3.56.0 is admitted.

## Decision

1. **Owner.** Cursor-Governance owns the command center, under
   `ops/command_center/`. The admitted pattern
   `l9.pattern/control-plane-execution-plane-separation@1` assigns the
   `user_agent_operating_plane` role to Cursor-Governance. The evidence readers
   the dashboard must reuse also live here: `ops/scripts/org_dotgithub.py`,
   `ops/autonomy/pr_board.py`, `ops/autonomy/session_debt.py` and the handoff
   files.
2. **Read model, never authority.** The design follows
   `l9.pattern/read-model-non-authority@1`,
   `l9.pattern/facts-plus-lineage-compiled-views@1` and
   `l9.pattern/session-projection-cache@1`:
   - Every value is an observation that carries its source locator, observed
     time, subject, coverage and limitations.
   - Snapshots are digest-addressed.
   - A failed or stale cache never redefines truth.
3. **The snapshot shape is local and noncanonical.**
   `l9.pattern/canonical-source-derived-projections@1` is rejected: its
   precondition `projection_profile_exists` is unmet, because no admitted
   reporting profile exists. So `schemas/command-center/` is marked
   `authority: derived`. It is never cited upstream, and it changes no upstream
   schema.
4. **Refresh is operator-invoked GET reads.** `make cc-refresh` reads GitHub
   REST with GET only. No CI workflow, cron or dispatch is added: a scheduled
   Actions collector would break the acceptance rule "refresh creates no new
   CI runs". Scheduled refresh on C1 is a later step that needs its own
   approval (rules 93 and 94).
5. **Storage is local runtime state.** Snapshots live under the gitignored
   `.l9/command-center/`, which is the repository's existing machine-local
   state mechanism.
   - Each snapshot is timestamped and immutable.
   - A small `current-<window>.json` pointer is advanced only after the replacement
     snapshot validates.
   - A failed refresh records its outcome in `refresh-status.json` and leaves
     the last valid snapshot readable.
   - Retention keeps enough history for the today, 7-day and 30-day
     comparisons.
6. **Viewing is localhost only.** `make cc-serve` binds `127.0.0.1` and serves a
   static page with a strict content-security policy, plus the current snapshot.
   No mutation endpoint exists.
7. **Export seam.** `make cc-export` writes the same snapshot, with the same
   digest, as JSON or Markdown for the daily and weekly brief and the Chief of
   Staff. Integration with the ChatGPT brief producer is unverified until that
   producer consumes the export.

## Consequences

Truth rules, enforced by tests in `tests/ops/command_center/`:

- **Zero needs complete coverage.** A zero is shown only with verified complete
  coverage. A denied, rate-limited or incomplete source is `unavailable` or
  `partial`, never zero.
- **Duration measures stay separate.** Workflow wall-clock duration, job
  execution time, job queue time, billable minutes and monetary cost are five
  different measures. Billable minutes and cost stay unknown without verified
  billing evidence.
- **Attempts are counted once.** Run attempts are identified by
  `(repository, run_id, run_attempt)`, so reruns are never counted twice.
  Parallel jobs add compute time, not wall-clock time.
- **Verdicts are shown verbatim.** Assurance and conformance verdicts keep their
  original words. `conditional`, `indeterminate` and `unresolved` never render
  as a pass.
- **Unsourced views say so.** A panel without a source shows `unavailable` with
  a reason and the proof that would unblock it. Static agent roles are never
  shown as active sessions.

## Options Considered

1. **Cursor-Governance `ops/command_center/` as a non-authoritative read model,
   refreshed on demand (chosen).**
   - Reuses the evidence readers already here: `org_dotgithub`, `pr_board`,
     `session_debt` and the handoff files. This avoids a second collection
     path.
   - Matches the admitted `user_agent_operating_plane` role.
   - Adds no CI run and no new authoritative storage.
2. **`Quantum-L9/quantum-dashboard` as the owner.**
   - It is listed as `lifecycle: current` in `.github`
     `semantics/repository_registry.yaml:474`.
   - Inspection on 2026-12-16 found it unused: `main@2b36b727` is one untouched
     create-next-app commit from 2025-07-10, and its other branches are
     bot-only.
   - Building there would duplicate every evidence reader and add a Node
     server runtime.
   - Rejected. Archiving it, or later reusing it as a hosted shell that reads
     only this export, is a separate founder decision.
3. **A scheduled GitHub Actions collector.**
   - Rejected: each refresh would create CI runs, which breaks the acceptance
     rule "refresh creates no new CI runs".
4. **A database or telemetry backend as the store.**
   - Rejected: it would be new authoritative storage, which the dev pack
     forbids. The local, digest-addressed snapshot store is enough for the
     today, 7-day and 30-day comparisons.

## Residual gaps

- **Collector token scope.** Organization billing, code-scanning and secret
  scanning returned HTTP 403 on the session transport. The production token's
  scope must be checked with `python -m ops.command_center permissions`.
- **Sources that do not exist yet.** These stay `unavailable` with their next
  proof named:
  - Planner plan-graph persistence
  - State reads through Gate
  - a hosted assurance decision feed
  - runtime agent-session records
  - hosted deployment

## Amendment (2026-12-20) — hosted on C2: scheduled collector, authenticated viewing

Founder decisions of 2026-12-20, during the production closure on PR #2214.
They supersede decision items 4 and 6 above, for the hosted deployment only.
The read-model and non-authority rules (items 1–3, 5 and 7) are unchanged.

- **Scheduled refresh, inside the container.** Item 4 deferred scheduled
  refresh to "a later step that needs its own approval". That approval is
  given: the collector runs inside the governance container on C2
  (ADR-0061 amendment), not as a GitHub Actions job.
  - `ops/container/entrypoint.sh` starts it in the background when
    `L9_COMMAND_CENTER_STATE` names the persistent volume.
  - Each pass refreshes the `1h` window (priority scope) hourly, and `today`
    once per UTC day.
  - It is the only writer. `refresh` holds its own flock.
  - It reads GitHub with GET only, through `gh`, with
    the sole PAT, `GITHUB_TOKEN` (CANONICAL_LAW §14), handed to its subshell
    alone.
  - A failed pass keeps the last valid snapshot, which then ages to STALE.
  - "Refresh creates no new CI runs" still holds:
    `tests/ops/command_center/test_cc_snapshot_store.py::test_no_ci_dependency`
    still forbids any workflow that calls the collector.
- **Viewing is authenticated, not localhost-only.** Item 6 stays the rule for
  `make cc-serve` without a token. In hosted mode:
  - `ops/command_center/server.py` refuses a non-loopback bind without a token.
  - Every route needs the token, as `Authorization: Bearer` (agents) or as
    the HTTP Basic password (browsers).
  - Host names are allow-listed explicitly.
- **One port.** l9-deploy renders one service per repository, so the
  governance MCP serves the dashboard routes on 8787 (`mcp_server.py`
  `_serve_dashboard`, via the shared `ops.command_center.server.route`). It
  does so only where the command center tools are enabled.
- **Fail-closed tools.** `command_center_status` and `command_center_read`
  refuse on a tokenless MCP. The one exception is
  `L9_COMMAND_CENTER_LOCAL_UNAUTHENTICATED=1` on a loopback bind.
- **What the dashboard shows.** It re-reads the served snapshot every 60 s
  while visible. It never collects. It renders the snapshot's own
  since-previous-hour and since-previous-day comparisons, including why a
  pair is not comparable.
- **Evidence, 2026-12-20, on the built image.** The dashboard API, the MCP
  tool and `cc-export` served one digest
  (`sha256:e83b3f20…` from a live in-image refresh). The dashboard and the MCP
  both returned 401 without the token.

The residual gap "hosted deployment" above is now the go-live steps in the
ADR-0061 amendment.

## Amendment (2026-12-22) — the application moved to its own service

Founder direction, COMMAND-CENTER-EVICTION-01: Cursor-Governance governs agents. It is
not the application server for what agents consume.

- **Owner.** `Quantum-L9/l9-command-center` owns the collector, the snapshots, the page,
  the read API, the two agent tools and their release. This supersedes decision 1 and
  the 2026-12-20 amendment above. The truth rules carried over unchanged; that
  repository's ADR-0001 records them.
- **Agents.** `command_center_status` and `command_center_read` are served at
  `https://command-center.quantumaipartners.com/mcp` with the same names and arguments.
  Cursor and Claude Code connect through the `l9-command-center` bridge
  (`ops/secrets/vault-mcp-bridges.json`), so a governance MCP outage does not affect them.
- **What stays here.** One read-only client, `ops/command_center_client.py`, behind
  `make cc-status`, `cc-read` and `cc-export`, and the bridge entry.
- **What left.** `ops/command_center/`, its schema and tests, the governance MCP's two
  tools and page routes, and the governance container's collector, snapshot volume and
  settings. Measurements: `docs/command-center/eviction-measurements.md`.
