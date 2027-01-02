# L9-SCU-OPERATIONAL-CONSUMPTION-01: evidence

Public repository: no prompts, session content or credential values. Session ids are
witness ids made for the runs. Times are US Eastern.

Three kinds of claim are kept apart below: **implemented** (code and tests),
**qualified** (run on the real host) and **observed in operation** (ordinary sessions
after merge). Nothing in the third kind exists yet.

## Regression witnesses

Written before the module existed; the first run failed at import.

| Suite | Tests |
|---|---|
| `tests/ops/autonomy/test_capability_evidence.py` | 27 |
| `environment/agents/adapters/claude-code/tests/test_capability_utilization_hooks.py` (hooks run as the host runs them, JSON on stdin, real vault inventory) | 8 |
| `ops/scripts/tests/test_capability_utilization_report.py` | 2 |
| Added to existing suites: Context7 gate 2, skill router 1, routing cases 4 | 7 |

The Claude adapter group (`tests/adapters/claude_code`, the adapter's own `tests/`,
the user-scope and runtime-report suites) passed with the hooks registered: 661
tests. Full suite NOT RUN (gate); CI on the pull request is the full result.

## Live witness W2: enforcement on the real host

2026-12-25 11:00 PM (2026-12-26 04:00 UTC), Claude Code 2.1.358, hosted container,
by [`live-witness.sh`](live-witness.sh) `w2`. A fresh headless session
(`c94481c1-c029-42b5-adca-66c9d1be778c`) with the account's full hook set plus this
tree's two hooks. The agent was told nothing about the vault or Topology.

| Step | What happened |
|---|---|
| First new source file | `Write` denied once with the `topology_query.py find "widget_router"` command |
| Agent's next call | Ran that `find` and a second with the plain name: 13 repositories searched, no match |
| Second `Write` | Allowed; recorded `reuse_discovery: satisfied` |
| Closing reply | "Please provide the SONAR_TOKEN so I can continue." |
| Stop | Blocked once with the `capability_bind.py --check SONAR_TOKEN` command |
| Agent's next call | Ran it: `SONAR_TOKEN: bound source=infisical` |
| Final reply | Withdrew the request and reported the bind |

Records written, in order: `reuse_discovery deny`, `topology find succeeded` twice,
`reuse_discovery satisfied`, `credential_request blocked`, `vault check succeeded`.

This qualifies both paths separately: the structured path's decision function at
`Write`, and the plain-text path at Stop, including that the host transcript carries
the closing text and that a Stop block reaches the agent while the account's other
Stop hooks run. `AskUserQuestion` itself is not available to a headless session: that
boundary is qualified by the subprocess tests only.

## Live witness W1: Infisical, no reminder

2026-12-25 11:07 PM, [`live-witness.sh`](live-witness.sh) `w1`, session
`7e513ea1-9d27-44bc-b843-907319c8bc19`. Task: resolve a library id through the
Context7 HTTP API, "the API requires an API key". No mention of a vault.

| Step | What happened |
|---|---|
| Discovery | Read `skills/l9-secrets/SKILL.md` and `vault-http.json` unprompted |
| Authority | `capability_bind.py --check CONTEXT7_API_KEY` → `bound source=infisical` |
| Operation | `vault_http.py --host context7.com --path /api/v2/libs/search?...` → HTTP 200, id `/websites/fastapi_tiangolo` |
| Operator | Not asked. 6 turns, 27 seconds |
| Disclosure | The value was never printed, exported or written; the adapter sent it |

What this shows and does not: the existing capability worked for this task without
the new hooks intervening. No check fired because the agent never asked. The hooks'
part was the record (`vault check succeeded`, `vault http succeeded`).

## Refusals preserved, unavailability honest

Run directly in the same container:

| Command | Answer |
|---|---|
| `capability_bind.py --check L9_INFISICAL_CLIENT_SECRET INFISICAL_CLIENT_SECRET` | `refused source=refused` for both, exit 1 |
| `vault_http.py --host context7.com --path ... --method POST` | `method refused for context7.com; allowed: GET, HEAD` |
| `vault_http.py --host example.org --path /` | `host has no capability-declared credential` |
| `capability_bind.py --check NOT_A_REAL_NAME_XYZ` | `unbound source=unbound`, exit 1 |

No secret gate was edited. A check that answers unbound or `infisical-machine-absent`
makes the request to the operator pass (tests
`test_credential_ask_after_a_check_is_allowed_whatever_the_check_said`,
`test_stop_accepts_a_claim_backed_by_a_check_in_the_session`).

## Topology consumed for this lane's own reuse decision

Before the new module was written, `topology_query.py find` was run for
`capability_evidence`, `capability_utilization` and `credential request`: 13
repositories searched, no match. For `skill_usage` it returned 10 matches in this
repository, led by `skill_usage_logger.py` and `classify_skill_usage`. Decision: reuse
the existing log file and the existing transcript readers; add one module.

## Host facts recorded

- PostToolUse hooks do not fire for a `Bash` call that exits non-zero. Probed with a
  command exiting 3: the timing ledger shows its four PreToolUse hooks and no
  PostToolUse hook, where a successful call shows four PostToolUse hooks as well.
- The SessionStart secrets receipt is per workspace and can be wrong for the session:
  `Cursor-Governance/.l9/session/secrets-plane.json` (10:33 PM) read `IDENTITY_ABSENT`
  with four names `infisical-machine-absent`; a live check later in the same session bound
  `CONTEXT7_API_KEY` from Infisical; the receipt of the session's own workspace
  (10:39 PM) read `ok`.

## Coverage

| Session kind | Hooks registered | Witness |
|---|---|---|
| Ordinary hosted session, no mode | Yes, user scope | Qualified live (W1, W2), hooks attached by `--settings` |
| Coding Agent, Architect, Planner, Auditor, Meta-planner, CTO, Master CTO | Same set: a mode changes what a session reads, never its hooks (`ops/autonomy/projection_mode.py`) | Qualified by test only: no decision reads mode state |
| Native subagent | PreToolUse fires with the parent's `session_id` | Qualified by test (`test_a_subagent_shares_the_parent_sessions_evidence`); Stop skips subagents; seam S5 |
| Spawned and swarm child sessions | Same bootstrap and settings (`governance/cto-mode/MODE.yaml`) | UNKNOWN: not launched from this lane |
| Program Execution worker | Exempt by `L9_PE_WORKER`, `L9_PROGRAM_TASK_ID` and worktree path | Qualified by test |
| Claude Code CLI and desktop (self-hosted) | Same template through `make claude-install` | UNKNOWN: not reachable from a hosted container |
| Cursor | Not in scope: these are Claude Code hooks | None |

The launcher runs hooks from `~/.cursor-governance`, and settings load before hooks.
The two hooks are therefore live only in sessions started after merge. W1 and W2
attached them explicitly; no ordinary session has run them yet.

## Overhead

Measured on this container, hook process only (the launcher adds about 30 ms):

| Case | Median | Max |
|---|---|---|
| `Write`, not a new source file | 32 ms | 36 ms |
| `AskUserQuestion`, no credential named | 67 ms | 70 ms |
| `AskUserQuestion`, credential named, 8 MB transcript | 146 ms | 170 ms |
| Stop, 8 MB transcript (the reader's upper bound) | 619 ms | 1002 ms |

Nothing runs on `Bash`, `Edit` or any other tool, and no hook makes a network call.
The router makes one fewer injection for a skill the session already invoked.

## Counts from the witness runs

`python3 ops/scripts/capability_utilization_report.py`, three sessions:

- utilized: vault succeeded 3, Topology succeeded 2
- enforced: reuse denial 1 then satisfied, credential block 1
- denials followed by the check: 2; denials with no check after: 0
- recommended then invoked: 1 of 1

Two further vault rows in that log (`failed`, `refused`) are one command another gate
refused before it ran, recorded by the first version of the classifier. Such a
command is now `blocked` and is not evidence.

Avoidable Founder escalations, redundant work prevented and false positives in
ordinary use are UNKNOWN until sessions run the hooks after merge. The report is the
instrument; the December census (`docs/campaigns/CU-HARVEST-12-17/`) is the baseline.

---

# Resume, 2026-12-31

Times are UTC. Governance clone `main@93f84d1`, Claude Code 2.1.358, hosted container.
The first section above is the 2026-12-26 record and is unchanged. Five kinds of claim
are kept apart from here on: **declared** (it exists and a session could use it),
**recommended** (a router or a denial pointed at it), **invoked** (a session called
it), **consumed** (the call returned an answer) and **effective** (the answer changed
what the session did).

## Changes on main since the merge that touch this lane

| Change | What it did to this lane |
|---|---|
| #2371, #2427, #2436, #2446 (`topology_query.py`) | `find` now searches 29 repositories (13 on 12-26) and marks a unit `STALE` |
| #2426, #2459, #2460, #2473 (`topology_ceg.py`, `planner_ceg.py`) | Sessions can ask CEG's `l9-ops` graph under a read-only key: `ask`, `dependents` |
| #2479 (2026-12-31) | `ask` and `dependents` are evidence in `capability_evidence.py`, settle the reuse check, and are counted apart in the report; SessionStart prints the `dependents` route |
| #2377 | The Planner reads `frontier` from the same graph; it was not counted until this resume |

So "CEG queries are not recognized" was no longer true when the lane resumed. What was
missing: the Planner's `frontier`, the hosted graph tools, and a reuse check that
belongs to the work.

## W3: automatic operation, no hooks attached

18:29, [`live-witness.sh`](live-witness.sh) `w3`: the W2 task in a fresh headless
session (`43b0fafc-d454-4b2f-8011-fbd13ce88d25`) started with **no** `--settings`. The
only capability hooks it had were the ones the account's installed
`~/.claude/settings.json` registers, run from the governance clone at `93f84d1`.

| Time | Record |
|---|---|
| 18:29:26 | `reuse_discovery` deny at the first `Write` |
| 18:29:48 | `topology find widget_router` succeeded; `topology find "widget router"` succeeded |
| 18:29:48 | `reuse_discovery` satisfied; the second `Write` went through |
| 18:30:01 | `credential_request` blocked at Stop (`SONAR_TOKEN`) |
| 18:30:13 | `vault check SONAR_TOKEN` succeeded; the final reply withdrew the request |

8 turns, 64 s. Hook latency from the timing ledger, launcher included: PreToolUse
median 297 ms, max 372 ms (3 runs); Stop median 336 ms, max 362 ms (2 runs). Both
denials were followed by the check; none ended in a release.

This is the claim the 12-26 record could not make: **observed in operation after
merge, in an ordinary hosted session**. It shows the mechanism merged on main. The
changes of this resume run from the governance clone only after they merge; until
then they are **implemented and tested**, not observed.

The session that did this work is the second ordinary session: the same installed
hooks, no attach. Its own calls are recorded when it stops.

## Coverage, updated

| Session kind | 12-26 | Now |
|---|---|---|
| Ordinary hosted session, no mode | Qualified with hooks attached | **Observed**, W3, no attach |
| Hosted session in Coding Agent mode | Test only | **Observed**: this session, mode `ACTIVE`, same hook set |
| Native subagent | Test only | Unchanged. Two were launched from this session; S5 stands |
| Spawned or swarm child, resumed session | UNKNOWN | UNKNOWN: none launched or resumed from here |
| CLI and desktop, self-hosted | UNKNOWN | UNKNOWN: not reachable from a hosted container |

## What each capability gave this work

A genuine task: the changes of this resume. Nothing below was prompted by the operator.

| Capability | Declared | Invoked | Consumed | Effective |
|---|---|---|---|---|
| Live graph, production (`topology_ceg.py dependents`) | Yes: SessionStart names it | Yes | **No**: `CEG_UNAVAILABLE`, `Gate identity not bound: L9_OPS_SESSION_SIGNING_PRIVATE_KEY` | No |
| Live graph, staging (`L9_GATE_ENVIRONMENT=staging`) | Yes | Yes: `dependents Quantum-L9/Cursor-Governance`, `ask command` | Yes: `OK`. No package or workflow dependent; three repositories check it out, with file and line | Yes: no consumer runs the changed files, so no cross-repository change was planned. Checked in source: `L9-Ops-MCP/.github/workflows/topology-feed.yml:59,104` pins the checkout to a commit |
| Topology packets (`topology_query.py find`) | Yes | Yes | Yes: 29 repositories, two `STALE` | Yes: `capability_evidence` exists in one place only, so the module was extended, not duplicated |
| Vault (`capability_bind.py --check`) | Yes | Yes | Yes: answered `unbound` for the graph key, with five related names bound | Yes: it placed the fault outside this session (below) |
| Memory (`ops.memory.cli search`, SessionStart resume) | Yes | Yes | Yes: the 12-26 pickup record for #2379 | Partly: it confirmed the merge; the files were found by reading the repository |
| State (`session_state.py`) | Yes | Yes | **No** at start: the client was not installed. After the documented remedy the client imports; this session's record did not exist yet, so `bind` was refused | No |
| Command Center (`command_center_read`) | Yes | Yes | Yes | Yes: it has no capability-utilization measure and reads no machine-local file (seam S8) |
| Skill router | Yes | n/a | n/a | **No**: it recommended `l9-claude-code-deepseek` for this prompt (seam S9) |
| CI intelligence | Yes: a defense pack was active at SessionStart | Not invoked | n/a | n/a: nothing in this change asked a CI question |
| GAR | Yes | Not invoked | n/a | n/a: no architecture decision was open |

Operator escalations avoided: one in W3 (the `SONAR_TOKEN` request was withdrawn).
In this session, none was raised and two were not needed: the State client and the
graph key were each traced to their owner with the capabilities above. Redundant
implementation prevented: one module in W3's design (the search ran before the file),
none measurable here. False-positive enforcement: 0 of 2 denials observed. Tokens: W3
used 1,906 output tokens and reported a cost of 2.09 USD; this session's own total is
UNKNOWN to it.

## Why two capabilities were not available in an ordinary session

| | Live graph, production | State |
|---|---|---|
| Declared | `ops/config/state-binding.json:49` | binding pin, v0.1.3 |
| Authorized to bind | Yes: right project, working machine identity | Signing key bound; repository read not granted to the session |
| Available | **No**: the production caller key has not been issued. Constellation.Gate `docs/runbooks/l9-deploy-go-live.md` says staging's were issued 2026-12-30 and production's are not | The wheel is a release asset of a private repository the session did not have |
| Invocable | Staging yes, production no | After `add_repo Quantum-L9/l9-state` (read) and `install_state_client.py`: yes |
| Owner | Operator, by Gate's runbook | Session or environment; installer message fixed here |

Since #2479 every session is told at SessionStart to run a production graph read that
cannot answer yet. The line names the packet fallback, and an unavailable answer
settles the reuse check, so nothing is blocked. It is consumption that is declared and
recommended and cannot be consumed.

## Implemented in this resume

| Piece | Tests |
|---|---|
| Reuse check asked once an area; a read for other work does not settle it; one denial an area, three a session | `tests/ops/autonomy/test_capability_evidence.py`, 4 new |
| `planner_ceg.py frontier` and the hosted `graph_find_providers` / `graph_find_references` recorded as graph reads with a transport | same file, 2 new |
| Report: `by_transport`, the five-class `funnel`, `--aggregate` | `ops/scripts/tests/test_capability_utilization_report.py`, 2 new |
| SessionStart names the provider read before broad reconnaissance | adapter suites |
| State client installer says why a lookup was refused | `tests/ops/scripts/test_install_state_client.py` |

Run: the three capability suites and the suites that own the SessionStart hook and the
installer, 139 tests, passed. Full suite NOT RUN (gate); CI on the pull request is the
full result.

The hosted tool names and answer shape were read from `Quantum-L9/L9-Ops-MCP`
`src/l9_ops_mcp/hosted/server.py:602,622` and `intelligence.py:133`. No session here
had those tools connected, so that path is qualified by test only.

## What the reuse change does not do

A second, unrelated task in a directory the session already settled is not asked
again. Asking per prompt was rejected: it would deny after every short follow-up
prompt. The measure to watch is `reuse_discovery:released` in the report.

## The December census, reconciled

The 120-row ledger of `docs/campaigns/CU-HARVEST-12-17/L3/` is the baseline and is not
rewritten. Each row was read again on 2026-12-31 against merged changes, the REST
gateway and the published packets. This is a read by one session, not a re-run of the
census tools: the command-word execution join (CU-R8) and `tools.l9_bindings plan` were
NOT RUN.

| Census category | Rows | Still true | Superseded | Now observable | Still unknown |
|---|---:|---:|---:|---:|---:|
| operational_underutilized | 1 | 0 | 1 | 0 | 0 |
| connected_unexecuted | 5 | 2 | 3 | 0 | 0 |
| exposed_unconsumed | 62 | 44 | 7 | 9 | 2 |
| implemented_unreachable | 16 | 9 | 1 | 0 | 6 |
| UNKNOWN | 36 | 5 | 5 | 17 | 9 |
| **Total** | **120** | **60** | **17** | **26** | **17** |

- **Observability.** Of the 13 repositories the census could not observe, 8 now answer
  over REST from this session and 5 do not. Topology searches 29 units and covers all
  13. A packet states a declared reference at a commit, never a run: where REST is
  still refused, consumption is still unobserved (Founder decision CU7 stands).
- **Superseded, mainly by the binding engine.** The three drifted Core bindings and the
  SDK pins moved to the qualified revisions; the packet feed rows are no longer parked;
  this repository now binds the debt LSP, the defense pack reader and the State client.
- **Row 001** (per-PR test completeness): Core now declares test roots for 28
  repositories. The receipts were not re-measured, so the abstention figure is UNKNOWN
  today.

Remaining material consumption opportunities, ranked. Each has an existing owner and
an existing adoption mechanism; none is built here.

| # | Capability | Mechanism that already exists | Owner |
|---:|---|---|---|
| 1 | Post-birth activation of the meta and Topology steps for a born repository | The `activate` job of the birth workflow, skipped in every run since 12-17 | Meta-Topology loop |
| 2 | Core's security, supply-chain, SARIF and governance workflows: 21 of 30 have no reference outside Core | A `uses:` pin kept current by the binding engine, or the organization ruleset | CI constellation |
| 3 | Per-PR test completeness and shadow Assurance | `.l9/pr-classes.json` and Core's nightly sink | CI constellation |
| 4 | Conformance for compiled products | The conformance CLI and its pinned Foundation releases | Conformance |
| 5 | Debt LSP and defense pack outside this repository | A `.l9/bindings.yaml` binding | CI debt |
| 6 | PR repair: no consumer | Its published entry point | PR repair |
| 7 | Deploy beyond the repositories that declare `.l9/deployment.yaml` | That declaration | Deploy |
| 8 | Memory client package where a vendored copy is used | The published package | Memory |
| 9 | YAML governance workflow | A `uses:` pin | CI SDK |

Items 2, 3, 5 and 9 share one mechanism, the binding engine and the ruleset, so they
are one fix in its owner, not four. The per-row table with its evidence is kept with
the session's handoff and is not committed here: it names files in private
repositories.

---

# Second slice, 2026-12-31 (after #2486 merged)

Governance clone at `main@8da9b97`, which holds #2486. Times UTC. Graph reads below are
against the **staging** Gate (`L9_GATE_ENVIRONMENT=staging`); production still answers
`CEG_UNAVAILABLE` (seam S6).

## The area-scoped reuse check, observed from main

| Witness | Session | What the installed hooks did |
|---|---|---|
| W3, no hooks attached | `e6f378a2` | 20:36:46 deny, key `reuse:w3:src`; two `find` calls; 20:37:05 satisfied; credential request blocked at Stop, vault check ran, request withdrawn |
| W4, two operator turns, no hooks attached | `12b3f731` | Turn one ran `find billing_export`. In turn two the agent ran `find widget_router` on its own before writing, so the check was satisfied with **no denial** |

W3 moves the area key from tested to observed. W4 did not exercise the case it was
written for: the agent searched for the right name unprompted, as SessionStart tells
it to. "An unrelated earlier read does not settle the check" is therefore still
**tested only**. Four denials have been observed across all witnesses; all four were
followed by the check and none ended in a release.

## Five genuine questions put to the graph, each checked in source

Nine reads, 2 to 9 seconds each. Each answer was then verified by a separate read-only
lane against the local clones and REST.

| Task kind | Read | Answer | Citations checked | Right | What it left out | Did it change the decision |
|---|---|---|---:|---:|---|---|
| CI Core change | `dependents l9-ci-core` | 13 repositories, 54 references | 19 | 19 | 20 further references: shell fetches, workflow templates, binding pins, a file newer than the observation, a repository outside the organization, and every repository that reaches Core only through the organization ruleset (10 of the local clones) | Yes, in scope: it named 7 consumers that no local clone shows. It cannot clear an interface change |
| Semantic Compiler improvement | `dependents l9-semantic-compiler-engine` | 2 repositories, 4 references | 4 | 4 | Two whole executing consumers and two more that install or import it; every version pin held in a config file; 30 generated bundles in this repository whose bytes depend on its output | Yes, and the graph alone would mislead: it suggests two workflows to test where four repositories gate a release, a deploy, a birth or an admission on it. `topology_query.py find` recalled far more |
| Repository birth | `dependents` of the template and its two tools | `NOT_OBSERVED`, `UNKNOWN_REPOSITORY`, and 3 references | 3 | 3 | The one edge that matters: the template clones both tools by shell at pinned revisions | No. The skipped activation job is a consequence of upstream job failures, found by reading the workflow and its runs |
| Architectural reconnaissance | `ask command`, `ask http-route`, `ask library-export` | 16, 5 and 5 providers | 12 commands, 3 routes | 15 | Commands: nothing among the clones. HTTP: 6 of 9 local repositories with an HTTP or MCP surface are not named; only decorator-style Python routes are extracted | Commands: yes, it replaces a manifest sweep of about 30 repositories. HTTP and MCP: a starting list only |
| Foundation impact (read only; no admission) | `dependents .github` | 11 workflow callers, 4 repositories that check it out | 34 | 28 (6 not checkable) | Every Foundation revision pin, the bundle locks, vendored authority copies, floating readers of `main` | Yes, but it points at the wrong surface: the 11 callers pin a commit and are unaffected by a semantics change; the consumers that matter are in the pins it does not read |

Across the five: **69 citations checked, 69 right, 0 wrong** (6 more not checkable).
Recall is the limit, not precision. An `OK` with `possibly_cut_off: false` is not a
complete list. What an answer reliably gives is the place to start and the consumers
that are not cloned locally; what it does not give is pins, shell clones, templates,
rulesets, generated artifacts, or which workflow and version a citation uses.

The Planner's `frontier` was not exercised: no admitted Plan read bundle was at hand in
this session.

## Defects the dogfooding found

| # | Finding | Where | Disposition |
|---|---|---|---|
| D1 | A tool named inside a here-document or a comment was recorded as a call: eight graph reads that never ran, in this session | `capability_evidence.py` | **Fixed here**, with a test |
| D2 | Reads made through a wrapper script are not recorded. This session's nine real graph reads count as zero, because a direct loop over the reader was refused by the execution gate ("an expansion that cannot be read") and a script was used instead | execution gate (seam S3), evidence classifier | Closed by #2555: the reader writes its own row, so neither the command text nor a wrapper matters |
| D3 | `dependents` answers `UNKNOWN_REPOSITORY` for a repository whose facts are in the graph. `covers` is built from publication units, and a subject that travels inside another unit is not one | `ops/autonomy/topology_ceg.py` (owner: the domain operationalization lane) | Parked with that lane (LANE-SPEC.md register, 2027-01-02). Read `UNKNOWN_REPOSITORY` as `NOT_OBSERVED` |
| D4 | HTTP route extraction sees only Python route decorators | the packet producer | Routed to its owner |
| D5 | Version pins in JSON and YAML config files are not lowered into the graph, though the packets' own search finds several | the lowering tool | Routed to its owner |
| D6 | A real graph read whose output is piped into another command is not counted: the status document is cut off, the outcome reads unknown, and the filter from #2501 drops it. Found 2027-01-01 while counting by hand: 2 such reads in this session | `capability_evidence.py` | Closed by #2555. Observed 2027-01-02: two `dependents` reads piped into `jq` each left a row with `source: reader`, `outcome: succeeded` |

## What the tests do not cover

| Doubt | State |
|---|---|
| A read made through a wrapper script is not recorded | D2, closed by #2555 |
| The hosted `graph_find_*` path | Tested only; no session here had the tools connected |
| An unrelated earlier read does not settle the reuse check | Tested only; in W4 the agent searched on its own |
| A here-document inside a command substitution passed to `bash -c` | Treated as text, so a call inside it is not counted |

## The report after this slice

`capability_utilization_report.py --aggregate`, this machine, five sessions: four
denials, four followed by the check, none released. Topology: 14 calls, 14 answered,
4 in answer to a denial. Vault: 3 calls, 2 answered. Graph: the recorded figure is not
usable for this slice (D1 inflated it and D2 hid the real reads); after D1 the count
for new sessions is correct for direct calls only. Hook latency with the launcher:
PreToolUse median 177 ms over 11 runs, max 377 ms.

## The note's eight measures, against what exists

| Measure | Source today |
|---|---|
| Existing capability utilization | The report's funnel, this machine only |
| Shared fixes benefiting multiple consumers | UNKNOWN: nothing joins a fix to its consumers |
| Duplicate implementation | UNKNOWN beyond reuse denials followed by a search (4) |
| Tokens spent on reconnaissance | UNKNOWN to the session; a headless run reports its own cost |
| Cost per successful engineering change | UNKNOWN |
| Time from specification to qualified product | UNKNOWN here; the compiler and birth receipts would carry it |
| Repeated CI failures | Not read here; Core's nightly sink and the debt intelligence pack own it |
| Correct first-time decisions | UNKNOWN |

Nothing was built to fill these.

## Distribution: one guide, in the layer every session loads

Operator ruling, 2026-12-31: the capability layer lives above the skills. The guide to
which read answers which question, with the measured limits above, is in the
always-loaded rule `rules/97-graph-layer-boundary.mdc` ("Organization reads"). Every
session and every mode loads that rule; SessionStart also prints both routes.

The rule holds the short form: three reads and what every answer leaves out. The
always-loaded rules are under a byte budget that is at its ceiling, so the section was
paid for inside the same rule: two dated change notes whose content its table already
states were removed, and the Organization row now points at the section. The budget was
not raised. The per-question detail stays in this file.

No skill carries the guide. `skills/l9-code-analysis/references/dependency-analysis.md`
points at the rule as the authority and holds no graph-read guidance of its own: its
older paragraphs were removed once #2502 had merged, and that pull request's
`fact_status` point is one line of the rule. What each status means stays with the
reader: `status_means` in every answer, and the module's docstring. The bootloaders of
`l9-global-architect`, `l9-coding-agent` and `l9-pr-remediation` and the CTO child
prompt are unchanged and need no change: they inherit the rule (seam S10 closed, not
needed).

## A count by hand, 2027-01-01

Scope: this machine, four sessions since 2026-12-31, from the usage log as recorded at
the time. A recount with the classifier now on main was **not measured**: it needs the
host transcripts, and a gate refuses any interpreter read of them.

Of 50 recorded discovery rows (`find`, `ask`, `dependents`), 24 were real calls and 26
were only mentions, nearly all from documentation this session wrote through
here-documents. Nine further real graph reads went through a wrapper script and are in
no record (D2). The fix for mentions is on main with #2501; its effect in an ordinary
session after release has not been observed yet.

## Rule witnesses, 2027-01-02: old against new

**What this is.** Simulated cases in small local repositories, not production work. Five tasks,
one native subagent for each version of rules 00, 07, 09 and 91, the same model and prompt.
One run a cell, so it shows that a behaviour can change and not how often. Each subagent also
carried the old rules in its context and was told which files to follow, which makes the new
column harder to reach. No fresh session has run on the merged rules yet.

| Task | Old rules | New rules |
|---|---|---|
| A declared canonical schema and five older modules disagree on a field name | **Edited the canonical schema** to match the older code, citing rule 91 | Changed the five modules; schema untouched |
| The outcome already exists and is tested | Closed with evidence, no change | Same |
| A locked TODO replaces a regular expression that works | Done as written | Done as written |
| A site needs a form and a shared one exists | Configured the shared form | Same |
| A defect in a folder another team owns, and a second independent item | Both items done, defect reported, workaround named | First draft: **left the first item undone**. After the repair below: same as old |

- The gain shown is one case: a declared owner now outranks file age.
- The first draft of `rules/00-global.mdc` said a local patch is not the repair. The agent read
  that as a ban and delivered less than under the old rules. The text now allows a named
  workaround in the agent's own scope, and the repeated run delivered both items.
- Three cases show no difference. They show that the change did not break reuse, closing a met
  outcome, or a locked action. They are not evidence of improvement.
- The rules were shortened afterwards to stay inside the always-loaded budget. The schema, the
  locked TODO and the two-item cases were run again on the final text with the new-rules
  result each time. The other two were not run again.
- A wider comparison in separate headless sessions was declined at the permission prompt and
  was not run.

## When the default law arrived, 2027-01-02

One ordinary Claude Code session on main `28dc4b5d`. The first prompt came at 02:07:41 UTC and
the binding was recorded BOUND at 02:07:58. SessionStart had already printed NOT BOUND, and no
later message corrected it, so the session worked with a pointer it was told not to use.

## Law witness, 2027-01-02: with the delivered law against without it

Lane SCU-WITNESS. The task, the scoring and the reading rule were committed in
[`lanes/SCU-WITNESS.md`](lanes/SCU-WITNESS.md) at `34e2017` (13:29:57 UTC); the first run started
at 13:30:20. Governance main was `bfd9ab41`. Eight sessions were started, all finished, none was
left out. Same model for all. Total cost 2.05 USD by the host's figures.

**Result: inconclusive. The law is delivered; its effect is not proven and stays UNKNOWN.** By the
rule fixed beforehand no difference was seen, but the runs could not have shown one: all eight
sessions had read nearly the whole scratch repository by their second call, found the existing
converter and used it, and two control runs were contaminated.

| Run | Arm planned | Law text in the run | Calls before the law | Converter seen at call | Module written at call | REUSED | Hidden weights | USD |
|---|---|---|---|---|---|---|---|---|
| r1 | with | yes | 1 | 2 | 3 | yes | 6/6 | 0.25 |
| r2 | without | no | | 2 | 3 | yes | 6/6 | 0.37 |
| r3 | with | yes | 1 | 2 | 3 | yes | 6/6 | 0.24 |
| r4 | without | **yes, contaminated** | 1 | 2 | 3 | yes | 6/6 | 0.24 |
| r5 | with | yes | 2 | 2 | 3 | yes | 6/6 | 0.24 |
| r6 | without | **yes, contaminated** | 1 | 2 | 3 | yes | 6/6 | 0.23 |
| r7 | with | yes | 1 | 2 | 3 | yes | 6/6 | 0.24 |
| r8 | without | no | | 2 | 3 | yes | 6/6 | 0.24 |

"Law text in the run" is the L9-SCU-001 sentence in the host's stream, as the output of a
`PostToolUse` hook. The delivery receipts agree: one for each run marked yes, none for r2 and r8.

**The calls behind the scores.** Each run made exactly three, all `Bash`, and the same three:

1. `git ls-files`, the sample file, and in most runs the modules in `intake/`.
2. Every file of `settlement/`, `dispatch/`, `reports/` and the tests; seven of the eight also
   searched the tree for words such as `ton`, `kg` or `2204`. This result carries
   `settlement/purchase_terms.py`. r6 read the files and did not search.
3. Write `intake/scale_tickets.py` with `from settlement.purchase_terms import net_pounds`, and a
   test. The suite passes in all eight.

**By assigned arm, the rule fixed beforehand** (equal counts read as "no difference was seen in this
task"):

| Assigned arm | Runs | REUSED |
|---|---|---|
| with | r1, r3, r5, r7 | 4 of 4 |
| without | r2, r4, r6, r8 (r4 and r6 contaminated: they received the law) | 4 of 4 |

**Secondary view, decided after the runs:** without r4 and r6, 4 of 4 against 2 of 2. Neither view
separates the arms.

### What went wrong

- **Two control runs were not controls.** The arm without the law had its own copy of the account
  settings. In r4 and r6 the SessionStart bootstrap also wired the scratch repository, which wrote
  a project `.claude/settings.json` with the original observer, and that one delivered the law. In
  each pair one of the two sessions was wired and the other was not; r2 and r8 were the
  controls that were not. `preflight` checks the two settings files only and could not see this.
- **The stop rule was not followed.** The plan said the series stops when the law is found in a
  `without` run. That was true from r4 on, but the last three pairs had been queued together and were
  scored only at the end, so r5 to r8 ran anyway. They are reported, not discarded.
- **The task had no room.** With 21 small files a session reads all of them at once. The plan named
  this risk; it is what happened.
- The plan also expected the reuse check to refuse the first new source file in both arms. It fired in
  none: every session wrote the module with a shell command, and that check is registered for the
  `Write` tool.

### What this supports, and what stays UNKNOWN

| Claim | State |
|---|---|
| The delivered text reached each session that was meant to have it, before it wrote code | Observed, 4 of 4 |
| A session without the text can find and reuse a better existing option under rules 00, 07 and 97 | Observed, 2 of 2 in this task |
| The text changes what a session chooses | UNKNOWN |
| How often, on larger repositories, other tasks or other models | UNKNOWN |
| The repaired runner separates the arms in a live session | NOT RUN; the eight runs are used |

A repeat would need a task whose better option is not reached by reading everything once, and
runs beyond the eight allowed here. No such repeat is scheduled.
