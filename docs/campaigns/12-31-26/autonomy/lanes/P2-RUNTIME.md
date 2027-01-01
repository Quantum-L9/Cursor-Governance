Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-RUNTIME
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 2cd5dc4e1e194f0deca60819c4c3dda943298739d7464ab4761118ffe77dce69

# P2-RUNTIME: one decision for each runtime, scheduler, lease, claim and ledger, from real use

## CONTEXT
Phase 2 of the campaign, exits P2-08 and P2-10. Root and Program Execution hold several mechanisms that look alike: `autonomy/runtime` and `autonomy/adapters`, `ops/autonomy/cto_claims.py` with State, the CTO lane graph in `ops/autonomy/cto_campaign.py`, and Program Execution's own scheduler, claims, leases and ledgers. In root, the first look at main 0ac0f485 found these users of `autonomy/`: `ops/autonomy/pr_fleet.py`, `environment/agents/lifecycle/compose_start.py`, `environment/agents/results/gateway.py` and `environment/agents/cursor-subagents/result_bridge.py`. The question is which are used, by whom, and what should happen to each.

## WRITE PATHS
- `docs/campaigns/12-31-26/autonomy/lanes/P2-RUNTIME.md` (this spec, and the ledger)
- one file in `docs/campaigns/12-31-26/autonomy/` for the table, if it is too long for the lane document
- no code. A change that the evidence calls for becomes a proposal in the ledger, and I decide on a lane for it.

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-RUNTIME.md`, with the `Brief-SHA256:` line in its header.

- List each mechanism with: path and lines, owner, who calls it directly and through a hook, command or configuration, what starts it in a real session, where it stores its state, and the proof that it is used or not. A file that is only imported by its own tests is not in use; say how you checked dynamic loads.
- Include the rest of the capability table in the campaign pack that concerns mechanisms: the tamper-refusing ledger, effect baselines, the sequence allocator, the descent proof, the inference route reader, the host cap, the launcher-carried effect hook, digest and path normalisation, dormant adapters and settings, the kill switch and the Mission route.
- Give each one disposition: PRESERVE, REBIND, ISOLATE, CONVERGE, EXTRACT_WITH_PROOF, RETIRE_WITH_PROOF, ALREADY_SATISFIED, INVALID or BLOCKED, with the reason, the risk if it is wrong, and the smallest change it would take.
- Two writers of the same state are a finding: name both with lines. A lease that names a lane still needs that lane's State claim (C3); say where that is enforced and tested.
- CTO lanes and Program Execution's programs have separate readiness on purpose (ADR-0063). Do not propose one scheduler for both.
- Whether anything outside this repository uses the self-contained Controller package: check with the topology tools and read-only access. Unknown stays UNKNOWN, and then nothing is extracted.

Acceptance criteria:
- Every mechanism has exactly one row and one disposition; nothing disappears without a word.
- Each claim of "used" or "not used" names a command that another agent can repeat.
- Program Execution stays installed and nothing in it is planned for removal. Nothing about grants is analysed or proposed; mark such rows BLOCKED, "grants are out of this campaign".

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Result (builder, 2026-12-31, main 246d2d0a; the open rows again on 2027-01-01, main da3def72, lane RUNTIME-REST)

**Nothing needs to be merged or extracted.** The table is [RUNTIME-LEDGER.tsv](../RUNTIME-LEDGER.tsv): 77 mechanisms, one row and one disposition each. Row ids below (R root `autonomy/`, O other root, P Program Execution) refer to it. Where a cell says so, the details are with the CTO. The hash in the header is that of the brief as issued; its text above is shortened by one word.

| Disposition | Rows | Count |
|---|---|---|
| PRESERVE | R01 R02 R03 R04 R06 to R13 R16 R18 R19 R20 R22, O01 O02 O03 O05 to O15, P11 P24 P25 P32 | 35 |
| ISOLATE (stays in PE, root does not use it) | P01 P02 P03 P04 P06 P08 P09 P10 P12 to P19 P21 P22 P23 P26 to P29 P31 P33 P37 to P40 | 29 |
| BLOCKED | P07 P20 P34 P36 | 4 |
| RETIRE_WITH_PROOF (root only; all four done) | R14 R15 R17 R21 | 4 |
| ALREADY_SATISFIED | R05 P05 P35 | 3 |
| REBIND | O04 | 1 |
| INVALID | P30 | 1 |
| CONVERGE, EXTRACT_WITH_PROOF | none | 0 |

## What is still blocked

| Row | Missing | Owner |
|---|---|---|
| P07 | nothing in this campaign: grants are out of it | none here |
| P34 | the result of the lane PEC-HALT (#2539), which is running | the CTO of this campaign |
| P36 | one answer: was the Controller package ever given out? | the operator |
| P20 | follows P36 | the operator |

## Who uses what

- **Root's runtime (R01) has one user: PE.** It starts with `make campaign`, or in the `/lcto-pec` container. No registered hook creates its database, and this machine has none after a day of governed sessions (E2, E3).
- **Of the four root users named in the brief, two need no runtime:** `pr_fleet.py` and `result_bridge.py` use pure functions from it (R07, R09) and a role map (R18). `compose_start.py` and `gateway.py` open the database only when a Cursor Task carries an admission token. A documented issuer exists: the skill `l9-bounded-autonomy` and the cursor-subagents README tell an agent to run `mint_admission.py` before the launch. No code runs it, and real use is UNKNOWN (R11).
- **CTO lanes, root's runtime and PE programs are three layers, not three copies.** A CTO lane is claimed in State (O02), a PE task is leased in PE's database (P02), and one worker's effects are bounded by a root lease that is checked against the PE lease and cannot outlive it (R04).
- **PE already takes the shared part from root:** the overlap rule (R07), the capability gateway (R08) and the capacity profile (O12).

## Two writers of the same state

| State | Writers | Verdict |
|---|---|---|
| `.l9/autonomy/runtime.sqlite3` | PE: `grant.py:483-497`, in the program workspace. Root: `host_bridge.py:255,383,397,454`, in the session workspace | Same schema, different files. They meet only if `L9_AUTONOMY_RUNTIME_DB` points one at the other, and nothing in the repository sets it outside tests. Depends on R11 |
| `<program workspace>/runtime/campaign-status.json` | `run_campaign.py:3041-3054` and `pec/controller.py:166-169,398` | In order: the runner writes only before the database exists (P38) |
| CTO ledger: State and `.l9/cto-mode/ledger.json` | both through `cto_campaign.py:5778,5935` | One named authority; the other is history (O06) |
| Lane registry comment and State | `cto_claims.py` chooses one (`:673`); `cto_campaign.py:1253` mirrors decisions into the comment | One authority and a derived copy (O03) |
| `pec` events table and `events.jsonl` | `pec/state.py:1103`, then `pec/ledger.py` | The file is a copy; a difference is refused (P03) |

No case has two live writers of one truth today.

## C3: a lease that names a lane needs the lane's State claim

Enforced in `autonomy/runtime/capability_gateway.py:104-130`, with the verifier in `ops/autonomy/cto_claims.py:1222`. Tested in `tests/ops/autonomy/test_cto_lane_ownership.py` (5 pass): two racing holders, and a lease whose claim cannot be confirmed. It fails closed: without a confirmed State claim the effect is refused. No production code issues a lease that names a lane today (E4, R05).

## Corrections to the campaign pack

- `pe_worker.py` is not dormant: every PE dispatch takes its timeout and lease margin from it (P30).
- PE and root do not write one `runtime.sqlite3`; see the table above.
- `integrations/bootstrap` is used in part: the peer probe loads one of its four files (P31).

## Is the Controller used outside this repository?

**UNKNOWN, so nothing is extracted** (P36, and with it P20 and P21).

- The topology release finds `program-execution-controller` in this repository only. It searched 29 repositories.
- GitHub code search over the organization finds `CONTROLLER.yaml`, `scripts/pec.py` and the policy schema names in this repository only. One other hit, in `l9-observability-core`, is a campaign document that cites a path here.
- The organization graph gave no answer: `CEG_UNAVAILABLE`, no Gate identity in this session.
- A copy outside GitHub, or in a repository this session cannot read, would not show.

## Proposals, for the CTO to decide

| # | Proposal | Rows | Size |
|---|---|---|---|
| 1 | details with the CTO | O04 | |
| 2 | details with the CTO; the part of P35 is done with #2524 | P34 P35 | |
| 3 | Closed: token admission stays. Rule 77 names the route and the instructions still give it, so keeping it needs no decision; retiring it would be a new one of the operator | R11 R03 | none |
| 4 | Done: R15 with #2525, R14 and R17 with RUNTIME-REST. R16 stays, because the `l9-cto` developer pack names it for reuse | R14 R15 R17 | done |
| 5 | Done: the README with #2525, the six files with RUNTIME-REST | R21 | done |
| 6 | Ask the operator whether the Controller package was ever given out | P36 | one question |

Nothing in PE is proposed for removal. Its unused parts (P13 to P16, P26) stay where they are. The only suggestion is a sentence in PE's own README files that they are not connected, if PE's owner wants it.

## Pack entries that are not mechanisms

Bounded autonomy and replanning rules, CTO decision handling, the Strategic Plan, operational lessons, labels and `/lcto-pec` with `make campaign` as commands are not rows here: they are doctrine, roles or entry points, and other lanes have them. All grant entries are out of this campaign; one mechanism touches them and is BLOCKED for that reason (P07). Dormant settings: the codex and gemini folders under `environment/agents/adapters/` hold templates for hosts, no runtime, and were maintained in December; the PE side of those hosts is P28.

## Evidence

Run from the root of the repository. `T` stands for `':!**/tests/**' ':!**/test_*' ':!docs/**'`.

| Id | Command | Shows |
|---|---|---|
| E1 | `git grep -nE '(from\|import) +autonomy\.' -- '*.py' ':!autonomy/**' T` | every importer of root's `autonomy/` |
| E2 | `jq -r '.hooks\|to_entries[]\|.key as $k\|.value[].hooks[].command\|"\($k) \(.)"' .claude/settings.json`; for Cursor `jq -r '.hooks[][].command' ops/hooks/hooks.json.template` | registered hooks; none names `autonomy/runtime` or `autonomy/adapters` |
| E3 | `find / -name runtime.sqlite3 -not -path '/proc/*'; ls ~/.l9/programs` | no runtime database and no program workspace on this machine |
| E4 | `git grep -nE 'lane_claim' -- '*.py'` | the C3 gate and its tests |
| E5 | `git grep -nE 'request_agent\(\|mint_admission\|create_admission\(\|L9_ADMISSION_TOKEN\|cursor/host_bridge\|heartbeat_hook\|tool_hook\|JsonLineBridge\|adapters[./]bridge\|claude_code[./]adapter\|adapters/claude_code/\|build_claude_task\|next_cycle\(' -- '*.py' '*.sh' '*.json' '*.mk' '*.md' '*.mdc' T` | callers of the adapter parts, and the documents that tell an agent to run them |
| E6 | `git grep -nE 'claim_lease\|worker_lane\|join_controller\|merge_coordinator\|state_store\|scope_disjoint\|campaign_host\|pec_fill' -- '*.md' '*.mdc' '*.py' '*.mk' '*.sh' T` | callers inside PE's autonomy folder |
| E7 | `git grep -nE 'plan_ready_set\|sequence_allocator\|worker_process\|worker_effect_hook\|inference_route\|pe_worker\|collect_evidence' -- '*.py' T` | the PE parts that a campaign uses |
| E9 | `git grep -nE 'mission_admission\|bind_mission\|PROGRAM_INTENT_V1' -- '*.md' '*.mdc' '*.py' T` | no caller creates a Mission admission; the intent is a compile entry |
| E10 | `git grep -nE 'peer_readiness\|status_probe\|context_renderer' -- '*.py' T` | the bootstrap users |
| E11 | `grep -nE 'adapter_id\|status' environment/program-execution/registry/EXECUTION_ADAPTER_{REGISTRY,HEALTH}.yaml; sed -n 42p environment/program-execution/scripts/router.py` | dormant adapters, and the router's refusal |
| E12 | `git grep -nE 'sqlite3\.connect\|campaign-status\.json\|_write_json\(\|put_decisions\(' -- '*.py' T` | who writes which store |
| E13 | `python ops/scripts/topology_query.py find program-execution-controller` (attach l9-meta-injector and l9-constellation-topology for reading first); `gh api -X GET search/code -f q='filename:CONTROLLER.yaml org:Quantum-L9'`; `python ops/autonomy/topology_ceg.py dependents Quantum-L9/Cursor-Governance` | no outside user found; the graph did not answer |
| E14 | `cmp environment/program-execution/core/program-execution-controller-template/scripts/pec/validation_ceiling.py environment/program-execution/peer_execution/validation_command.py; git grep -nE 'def (digest_object\|canonical_json\|normalize_path)' -- '*.py' T` | the identical pair, and the digest forms |
| E15 | `git grep -nE 'from \.(attempts\|gates\|exec_env\|ledger\|state\|dispatch\|validation_ceiling) ' -- environment/program-execution/core` | users of the Controller's modules |
| E16 | `python -m pytest -q tests/ops/autonomy/test_cto_lane_ownership.py tests/ops/autonomy/test_lane_graph.py tests/ops/autonomy/test_cto_claims_state.py` | 5, 20 and 36 pass |
| E17 | `python -m autonomy.adapters.tool_hook --phase pre; python -m autonomy.compiler.graph_compiler --help` | both exit with "disabled", also after RUNTIME-REST |
| E18 | `python ops/autonomy/session_state.py show` in a campaign session | this campaign's records in State, written today |
| E20 | `git grep -n 'repo_write_lock' -- '*.sh' T` | users of the write lock |
| E21 | `python environment/agents/tools/validate_executable_peers.py`; `sed -n '14,19p;137,150p' environment/agents/tools/validate_executable_peers.py` | the validator passes; at main 246d2d0a it needed the R17 file, since RUNTIME-REST it does not |
| E22 | `gh api -X GET search/code -f q='<name> org:Quantum-L9'` for `build_claude_task`, `claude_task_json`, `PipelineSimulator`, `GoldenTraceValidator`, `"autonomy.adapters.claude_code"`, `"autonomy.runtime.cli"`, `"wave3_cli"`, `"autonomy.cli"`, `"autonomy/validation"`; the same names in `~/.claude/settings.json`, `.claude/settings.json`, `ops/hooks` and the adapters' host templates; `python ops/scripts/topology_query.py find build_claude_task` | no caller outside this repository and no registration. Two documents elsewhere contain a name: the l9-cto pack (R21) and a lane record in l9-ci-core about another package called `autonomy` |

**Dynamic loads.** E5 and E6 search for the file name as text, so they also find a load by path and a name in a configuration file. Loads that build the name while running were checked with `git grep -nE 'import_module\(|runpy\.|__import__\(|spec_from_file_location\(' -- '*.py' T`: each takes a fixed path or a name from its own package, and none reaches a module marked TESTS. `workflows/runner.py:459` runs what a workflow definition names; no workflow names one of them. A path put together from parts is not found by such a search: `validate_executable_peers.py` builds the R17 path from the peer's name. Searching for the folder names as quoted strings (`git grep -nE '"(autonomy|autonomy/[a-z_/]*|peer_execution|peer_execution/autonomy|mission)/?"' -- '*.py' T`) shows no second case for the rows marked TESTS or TEXT.

**Instructions count as use.** E5, E6 and E9 also read Markdown, because an agent can be told to run a command that no code calls. For R11, R14, R15, R16 and R17 that changed the row; the files of P13 to P16 appear only in the list `filetree.md` (other documents name their folder, not them), and for P26 only PE's own compiler README does.

**Kind of evidence.** Everything here is static reading, except E3, E16, E17, E18 and E21. No PE campaign and no container was run, and no Cursor session was observed. "PE" in the column `use` means that the code of a campaign calls it. When a campaign last ran is UNKNOWN: GitHub's last pull request that matches the branch name `campaign/` is #1515 of 2026-12-04, and runs against other repositories would not show here.
