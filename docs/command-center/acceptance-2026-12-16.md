# Command center acceptance record — 2026-12-16

**Revision tested.** Cursor-Governance `37219d15`, on branch
`claude-code-web/beautiful-pascal-8mwv36` from `origin/main@6067eef5`. The code
is in `ops/command_center/` and the tests in `tests/ops/command_center/`.

**Live window.** `today` ran from 2026-12-14T10:00:00Z to 2026-12-15T10:00:00Z,
which is 05:00 to 05:00 America/New_York, the daily brief cutoff.

**Live snapshot.** Digest
`sha256:682e2bd4a4f78f468c96122ebcda0c5219d5e33504b3dd974869cc4ed4ff4161`,
generated 2026-12-16T04:53:44Z. It was collected with `make cc-refresh
WINDOW=today JOB_BUDGET=600` and verified with `make cc-verify`.

**Collector transport.** The collector ran on a Claude Code cloud session, where
`gh` is supplied by the session gateway. That gateway scopes REST access to the
session's 18 attached repositories. This record is **not** evidence about the
production collector credential.

**Evidence classes:**
- Fixture tests prove behavior only.
- Live readback proves connectivity and reconciliation for this window only.
- No assurance was self-issued.

## Coverage of the live snapshot

| Item | Observed |
|---|---|
| Fleet scope | 60 `current` repositories and 1 `retired`. Source: `Quantum-L9/.github@56e0bb25` `semantics/repository_registry.yaml`, read over REST through `org_dotgithub` |
| Readable | 18 of 60. The other 42 were `denied` by the session gateway, so every fleet count is `partial` (a lower bound), never a fleet total |
| Permission probe | Probe repository `Quantum-L9/.github`. Readable: metadata, pulls, commits, releases, actions runs, Dependabot alerts. HTTP 403: code-scanning alerts, secret-scanning alerts. The organization billing API returned 403 in the session probe |
| Jobs | Read for 145 of 1,947 attempts (job budget 600), so measured compute and queue time are `partial` |
| Rate limit | 15,000/h. About 900 requests were left unspent after the run |

## Independent reconciliation (three repositories)

The independent reads used different query paths from the collector:
- server-side `status=` filtered run totals;
- the Search API for merged PRs and commits;
- individual `actions/runs/{id}` reads.

Method: `gh api` GET, run after the snapshot.

| Repository | Measure | Snapshot | Independent | Result |
|---|---|---|---|---|
| l9-ci-core | runs created in window | 823 | 823 (`total_count`) | match |
| | latest-attempt success | 725 | 718 (`status=success` filter) | filter undercount, see below |
| | failure / cancelled / skipped | 9 / 19 / 70 | 9 / 19 / 70 | match |
| | PRs merged | 26 | 26 (Search `is:merged merged:`) | match |
| | default-branch commits | 27 | 27 (Search commits `committer-date:`) | match |
| Cursor-Governance | runs created in window | 248 | 248 | match |
| | success / cancelled | 222 / 17 | 212 / 15 (filters) | filter undercount, see below |
| | failure / skipped | 7 / 2 | 7 / 2 | match |
| | PRs merged / commits | 1 / 1 | 1 / 1 | match |
| l9-ci-debt-intelligence | runs created in window | 109 | 109 | match |
| | success / failure / cancelled | 63 / 0 / 0 | 63 / 0 / 0 | match |
| | skipped | 46 | 45 (filter) | filter undercount, see below |
| | PRs merged / commits | 3 / 3 | 3 / 3 | match |

**Why the filtered counts disagree.** GitHub's `status=` filtered list is
internally inconsistent: for l9-ci-core, its four filtered conclusions sum to
816, while GitHub's own unfiltered total is 823. Every run missing from a
filtered list was read individually and has the conclusion the snapshot
recorded:

| Run | Read individually | Check suite |
|---|---|---|
| Cursor-Governance 49504233715 | `completed/success` | `success` |
| Cursor-Governance 49396323458 | `completed/success` | — |
| Cursor-Governance 49397366342 | `completed/cancelled` | — |
| l9-ci-debt-intelligence 49453611556 | `completed/skipped` | — |

All 10 success runs missing from Cursor-Governance's `status=success` list are
present in the unfiltered list with `conclusion: success`. The snapshot is
therefore consistent with per-run records. **Finding:** the `status=` list
filter is not a reliable independent count, and the collector deliberately
does not use it.

**Sample links**, each opened through the API:
- PRs: `Quantum-L9/.github#416`, `Cursor-Governance#2133`, `Cursor-Governance#2122`
  (merged 2026-12-14T12:51:11Z, inside the window), `l9-assurance#74`,
  `l9-constellation-topology#151`, `l9-graphiti-memory#347`.
- Scheduled runs: `.github` runs 49481029319 (`schedule`, `failure`),
  49473705057 and 49457476954 (`schedule`, `success`). All were created inside
  the window.
- Each link points at the repository and record the tile names.

## Acceptance matrix

| Probe | Result | Evidence |
|---|---|---|
| API unavailable / permission denied | PASS | `test_unavailable_not_zero`, `test_findings_unknown_when_denied`. Live: 42 denied repositories are listed in `coverage.denied`, and code-scanning and secret-scanning show UNKNOWN |
| Partial pagination / rate limit | PASS | `test_incomplete_pages_partial`, which also checks that pages read before a cut stay evidence, as `partial`. `test_runs_cap_splits_window` checks the 1,000-result cap is split, not truncated |
| Stale cache | PASS | `test_failed_refresh_retains_last_good_stale`. Live negative control: a refresh with `gh` removed from PATH left the digest unchanged and labeled the snapshot `stale` with the reason (2026-12-16T04:53:19Z) |
| Valid empty result | PASS | `test_zero_only_with_complete_coverage`; schema and store reject `available` with incomplete coverage |
| Skipped / cancelled / in-progress run | PASS | `test_raw_conclusions_distinct`. Live: `startup_failure` and `waiting` are kept as their own categories |
| Rerun and duplicate delivery | PASS | `test_attempt_identity_dedup` (identity `(repo, run_id, run_attempt)`), `test_unfetched_earlier_attempt_is_partial_not_assumed` |
| Superseded PR head | PASS | `test_superseded_history_current_separate`. Live: 50 current-head and 197 superseded attempts are shown separately |
| Queue time vs execution | PASS | `test_queue_and_exec_separate_missing_unknown` |
| Parallel jobs | PASS | `test_compute_sums_jobs_not_wallclock` (two parallel 10-minute jobs give 20 compute minutes and 10 minutes of wall-clock) |
| Missing billing evidence | PASS | `test_cost_unknown`. Live: billable minutes and cost are UNKNOWN |
| Multiple failures without correlation | PASS | `test_root_defects_unknown`. Live: 40 failed attempts, root defects UNKNOWN |
| Conditional / indeterminate assurance | PASS | `test_assurance_verbatim_never_green`. Live: the conformance receipt `l9.state` shows `unresolved` with grade `candidate_authority_rehearsal`, verbatim |
| Package published, deployment skipped | PASS | `test_lifecycle_states_distinct`: releases carry "not a deployment", and deployments are UNKNOWN |
| Static agent role, no runtime evidence | PASS | `test_no_active_agent_claim`. Live: 6 configured bindings are shown; active sessions are UNKNOWN |
| Conflicting sources | PASS (model) | `test_conflict_exposes_both`. No live source pair disagreed in this window. The run-filter disagreement above is a transport artifact resolved by per-run reads, not two sources of record |
| Security scan success, findings inaccessible | PASS | `test_findings_unknown_when_denied`. Live: Dependabot is `partial` (18/60), and code and secret scanning are UNKNOWN |
| Source links | PASS | `test_links_repo_revision_window`, plus the sample-link checks above |
| Secrets | PASS | `test_no_token_in_outputs` scans the snapshot, pointer, status, export and web files. The collector never reads a token; `gh` holds it |
| Dashboard outage | PASS | `test_no_ci_dependency`: no workflow references the command center. The server is a separate local process |
| Refresh | PASS | `test_refresh_issues_only_get`: `gh api -X GET` only, with no dispatch, rerun or cancel path. The live refresh created no workflow runs |
| Mobile / desktop | PASS | Playwright at 1280, 768 and 390 px over all six tabs: no horizontal overflow, 0 clipped tiles, badges or values, 0 console errors, and every `unavailable` tile badge reads UNKNOWN |
| Brief parity | PASS (seam) / UNVERIFIED (integration) | `test_export_digest_equals_ui_digest`: the export and the dashboard API serve the same digest. Consumption by the ChatGPT brief producer is not verified |
| Live reconciliation | PASS | The three-repository table above |
| Atomic publication; corrupt write never replaces evidence | PASS | `test_corrupt_or_incomplete_write_never_replaces_valid_evidence`, `test_transport_down_keeps_last_good_instead_of_publishing_unknowns` |
| History for comparisons | PASS | `test_history_retained_for_comparison_and_pruned` (previous day and previous week, 35-day retention) |
| Permissions verified early, without blocking | PASS | `test_permission_probe_does_not_block_independent_sections`, plus the live probe above |

## Tests and gates run

| Run | Scope | Result |
|---|---|---|
| `pytest tests/ops/command_center` | 33 tests | passed |
| Nearest existing groups: `tests/ops/scripts/test_makefile_capability_graph.py`, `ops/scripts/tests/test_org_dotgithub.py`, `tests/ops/autonomy/test_root_file_advisory.py` | together with the above, 71 tests | passed |
| `ruff check` + `ruff format --check` | `ops/command_center`, `tests/ops/command_center` | clean |
| `mypy` | `ops/command_center` | clean |
| `biome ci` | `ops/command_center/web`, `schemas/command-center` | clean |
| `validate_adr_identity.py` | — | PASS (71 files) |
| `validate_root_file_protection.py --base origin/main` | — | OK (`Repo.mk` +5 additive) |
| Full repository suite | — | **NOT RUN** (the gate leaves the catalog to CI) |

## Not operational, and why

- **Fleet coverage is 18/60 on this transport.** A complete fleet view needs a
  collector credential that can read all 60 repositories.
  `make cc-permissions` on the operator workstation is the first proof.
- **These sources stay UNKNOWN by design until their next proof exists:**
  code and secret scanning, billing and cost, root defects, assurance
  decisions, active agent sessions, the Planner plan graph, capability
  realization, Memory, State and deployment health, and compiler receipts.
- **No scheduled refresh exists**, by decision. C1 scheduling needs separate
  approval.
- **Brief integration is unverified** until the ChatGPT producer consumes
  `make cc-export`.
- **Nothing has been deployed.** The dashboard is localhost only.

## Addendum: source-level audit of PR #2160 (head `0d7913d4`)

The founder's partial audit reported six findings (CC-01 to CC-06). All six were
confirmed against the code and fixed on this PR, each with a regression test.
Every new or corrected regression **fails on `0d7913d4`** (8 failed in an
isolated export of that head) and passes on the fix.

| Finding | Confirmed defect | Fix | Regression |
|---|---|---|---|
| CC-01 High — unknown PR head counted as superseded | `_head_split` compared against a head that may never have been read | Three buckets: current, superseded and unknown (with reasons). Only a completely read pulls section can confirm a head. Unknown makes current and superseded `partial` | `test_cc01_unknown_pr_head_is_not_superseded` |
| CC-02 High — reruns contaminating the window | `attempts_of` expanded every attempt into the run's window | Each attempt is placed by its own start. Attempt 1 by run creation; later attempts by `run_started_at`. An unread start is unknown membership (`partial`); a start outside the window is excluded and counted. The label now names the population exactly | `test_cc02_rerun_outside_window_is_excluded`, corrected `test_unfetched_earlier_attempt_is_partial_not_assumed` |
| CC-03 High — compute coverage overstated | Coverage measured job retrieval only | Retrieval gaps and measurement gaps (running jobs; completed jobs without a valid interval) each make the metric `partial`. Skipped jobs count as zero execution | `test_cc03_full_retrieval_with_missing_duration_is_partial` |
| CC-04 High — freshness outside the digest | `generated_at` was excluded from the only digest | `integrity` digest over the whole envelope, verified on every read. The pointer must also match the snapshot's digest, time and window | `test_cc04_generated_at_tamper_is_detected` |
| CC-05 Medium — unequal populations compared | Comparison kept values only | Each compared metric keeps the earlier coverage and gets a `comparable` verdict, with reasons on population, coverage, interval length and state | `test_cc05_comparison_refuses_unequal_populations` |
| CC-06 Medium — window-selection race | `load()` rendered whichever response arrived last | The superseded request is aborted. A response renders only if it still matches the selected window, and the server's window must equal the request | `test_cc06_window_switch_drops_superseded_responses`, plus a browser check (below) |

**One related wording defect**, also fixed: partial rates and medians were
described as "a lower bound". Only sums are. `model.counted(additive=False)` now
says a partial statistic bounds nothing. Regression:
`test_partial_statistics_do_not_claim_a_bound`.

**Browser check for CC-06.** Playwright delayed the `today` response by 1.5 s
and switched to `7d` before it arrived. The page stayed on `7d` (its own
"no valid snapshot" state), and the late `today` payload was dropped. This was
not run against the old head.

**Live effect on the fleet snapshot** (`sha256:de324124…`, generated
2026-12-16T05:17:59Z, same window):
- **CC-02:** one rerun started outside the window, so run attempts are now
  1,946, down from 1,947.
- **CC-03:**
  - At first, 47 completed jobs looked unmeasurable. Inspection showed that
    every sampled case was a skipped job, which GitHub reports with
    `completed_at` one second before `started_at`.
  - With skipped jobs counted as zero execution (86 in the live snapshot), 0
    completed jobs lack a valid interval.
  - Compute stays `partial` for real reasons only: jobs were read for 144 of
    1,946 attempts, and 2 jobs were still running.
- **CC-01:** 0 attempts had an unknown head in this window. The fix changes no
  live count here, but missing pulls evidence can no longer inflate
  `superseded`.

**Still not done:** the audit's remaining coverage (changed-symbol census,
review of all 29 files, independent execution of the suite) was not repeated by
me. That is for the next reviewer. The full repository suite was **NOT RUN**
locally; it runs in CI.
