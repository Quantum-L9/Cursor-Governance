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
