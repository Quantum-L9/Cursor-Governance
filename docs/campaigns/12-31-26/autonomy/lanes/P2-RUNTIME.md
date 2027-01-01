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
- Include the rest of the capability table in the campaign pack that concerns mechanisms: the tamper-refusing ledger, effect baselines, the sequence allocator, the descent proof, the inference route reader, the host cap, the launcher-carried effect hook, digest and path normalisation, dormant adapters and settings, the unwired kill switch and the Mission route.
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

# Result (builder, 2026-12-31, main 246d2d0a)

**Nothing needs to be merged or extracted.** The table is [RUNTIME-LEDGER.tsv](../RUNTIME-LEDGER.tsv): 76 mechanisms, one row and one disposition each. Row ids below (R root `autonomy/`, O other root, P Program Execution) refer to it.

| Disposition | Rows | Count |
|---|---|---|
| PRESERVE | R01 R02 R04 R06 R07 R08 R09 R10 R12 R13 R18 R19 R20 R22, O01 O02 O03 O05 to O15, P11 P24 P25 P32 | 32 |
| ISOLATE (stays in PE, root does not use it) | P01 P02 P03 P04 P06 P08 P09 P10 P12 to P19 P21 P22 P23 P26 to P29 P31 P37 P38 P39 | 27 |
| BLOCKED | R03 R11, P07 P20 P33 to P36 | 8 |
| RETIRE_WITH_PROOF (root only) | R14 R15 R16 R17 R21 | 5 |
| ALREADY_SATISFIED | R05 P05 | 2 |
| REBIND | O04 | 1 |
| INVALID | P30 | 1 |
| CONVERGE, EXTRACT_WITH_PROOF | none | 0 |

## Who uses what

- **Root's runtime (R01) has one user: PE.** It starts with `make campaign`, or in the `/lcto-pec` container. No registered hook creates its database, and this machine has none after a day of governed sessions (E2, E3).
- **Of the four root users named in the brief, two need no runtime:** `pr_fleet.py` and `result_bridge.py` use pure functions from it (R07, R09) and a role map (R18). `compose_start.py` and `gateway.py` open the database only when a Cursor Task carries an admission token, and no production code issues one (R11).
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

No case has two live writers of one truth today. One fact is in the wrong place: **the campaign hold (O04) lives only in an editable GitHub comment**, also when State is the authority for everything else, and `ready-check` decides on it.

## C3: a lease that names a lane needs the lane's State claim

- Enforced in `autonomy/runtime/capability_gateway.py:104-130`, on every authorize call. Without a verifier, or with a malformed claim, the effect is refused (`LANE_CLAIM_UNVERIFIABLE`); with a lost claim it is refused (`LANE_CLAIM_INVALID`).
- The verifier is `ops/autonomy/cto_claims.py:1222`. It renews the State claim, which only the current holder can do.
- Tested in `tests/ops/autonomy/test_cto_lane_ownership.py` (5 pass): two racing holders, and a lease without a verifier.
- **No production code writes `lane_claim` into a lease, and none passes the verifier.** So the rule holds today because it fails closed, not because a claim is checked. Whoever first issues a lease for a lane must connect the verifier.

## Corrections to the campaign pack

- `pe_worker.py` is not dormant: every PE dispatch takes its timeout and lease margin from it (P30).
- `pipeline-invariants.json` is loaded, but the linter never reads it; the rules are in its code (R20).
- PE and root do not write one `runtime.sqlite3`; see the table above.
- `integrations/bootstrap` is used in part: the peer probe loads one of its four files (P31).

## Is the Controller used outside this repository?

**UNKNOWN, so nothing is extracted** (P36, and with it P20, P21 and P33).

- The topology release finds `program-execution-controller` in this repository only. It searched 29 repositories.
- GitHub code search over the organization finds `CONTROLLER.yaml`, `scripts/pec.py` and the policy schema names in this repository only. One other hit, in `l9-observability-core`, is a campaign document that cites a path here.
- The organization graph gave no answer: `CEG_UNAVAILABLE`, no Gate identity in this session.
- A copy outside GitHub, or in a repository this session cannot read, would not show.

## Proposals, for the CTO to decide

| # | Proposal | Rows | Size |
|---|---|---|---|
| 1 | Keep the campaign hold in State and leave the comment as its mirror. Needs a State schema that l9-state admits | O04 | one lane, plus l9-state |
| 2 | Operator decision on `.l9/autonomy/revoke`: enforce it in one place, or remove the field. Until then the schema says that nothing reads it. Somebody who creates the file in an emergency stops nothing | P34 P35 | one question, then small |
| 3 | Decide on token admission: name who issues tokens, or retire the issuing side with the saturation scheduler | R11 R03 | one question, then medium |
| 4 | Retire root's unused adapter parts, in this order: search the other repositories once, PE drops its presence check, then root removes the files | R14 to R17 | small |
| 5 | Correct `autonomy/README.md`: its commands exit with "disabled" | R21 | very small |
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
| E4 | `git grep -nE 'lane_ownership\|lane_claim' -- '*.py'` | the C3 gate, its verifier, and that only tests connect them |
| E5 | `git grep -nE 'request_agent\(\|mint_admission\|create_admission\(\|heartbeat_hook\|tool_hook\|JsonLineBridge\|build_claude_task\|next_cycle\(' -- '*.py' '*.sh' '*.json' '*.mk' T` | callers of the adapter parts |
| E6 | `git grep -nE 'claim_lease\|worker_lane\|join_controller\|merge_coordinator\|state_store\|scope_disjoint\|campaign_host\|pec_fill' -- '*.py' '*.mk' '*.sh' T` | callers inside PE's autonomy folder |
| E7 | `git grep -nE 'plan_ready_set\|sequence_allocator\|worker_process\|worker_effect_hook\|inference_route\|pe_worker\|collect_evidence' -- '*.py' T` | the PE parts that a campaign uses |
| E8 | `git grep -nE 'kill_switch\|revoke_on_\|max_files_changed\|max_runtime_minutes\|max_tool_failures\|\.heartbeat\(' -- '*.py' T` | fields that are written and never read, and the heartbeat that works |
| E9 | `git grep -nE 'mission_admission\|bind_mission\|PROGRAM_INTENT_V1' -- '*.py' T` | no caller creates a Mission admission; the intent is a compile entry |
| E10 | `git grep -nE 'risk-tiers\|"policy/\|peer_readiness\|status_probe\|context_renderer' -- '*.py' T` | the one policy file that is read, and the bootstrap users |
| E11 | `grep -nE 'adapter_id\|status' environment/program-execution/registry/EXECUTION_ADAPTER_{REGISTRY,HEALTH}.yaml; sed -n 42p environment/program-execution/scripts/router.py` | dormant adapters, and the router's refusal |
| E12 | `git grep -nE 'sqlite3\.connect\|campaign-status\.json\|_write_json\(\|put_decisions\(\|set_hold\(' -- '*.py' T` | who writes which store |
| E13 | `python ops/scripts/topology_query.py find program-execution-controller` (attach l9-meta-injector and l9-constellation-topology for reading first); `gh api -X GET search/code -f q='filename:CONTROLLER.yaml org:Quantum-L9'`; `python ops/autonomy/topology_ceg.py dependents Quantum-L9/Cursor-Governance` | no outside user found; the graph did not answer |
| E14 | `cmp environment/program-execution/core/program-execution-controller-template/scripts/pec/validation_ceiling.py environment/program-execution/peer_execution/validation_command.py; git grep -nE 'def (digest_object\|canonical_json\|normalize_path)' -- '*.py' T` | the identical pair, and the digest forms |
| E15 | `git grep -nE 'from \.(attempts\|gates\|exec_env\|ledger\|state\|dispatch\|validation_ceiling) ' -- environment/program-execution/core` | users of the Controller's modules |
| E16 | `python -m pytest -q tests/ops/autonomy/test_cto_lane_ownership.py tests/ops/autonomy/test_lane_graph.py tests/ops/autonomy/test_cto_claims_state.py` | 5, 20 and 36 pass |
| E17 | `python -m autonomy.adapters.tool_hook --phase pre; python -m autonomy.compiler.graph_compiler --help` | both exit with "disabled" |
| E18 | `python ops/autonomy/session_state.py show` in a campaign session | this campaign's records in State, written today |
| E20 | `git grep -n 'repo_write_lock' -- '*.sh' T` | users of the write lock |

**Dynamic loads.** E5 and E6 search for the file name as text, so they also find a load by path and a name in a configuration file. Loads that build the name while running were checked with `git grep -nE 'import_module\(|runpy\.|__import__\(|spec_from_file_location\(' -- '*.py' T`: each takes a fixed path or a name from its own package, and none reaches a module marked TESTS. `workflows/runner.py:459` runs what a workflow definition names; no workflow names one of them.

**Kind of evidence.** Everything here is static reading, except E3, E16, E17 and E18. No PE campaign and no container was run, and no Cursor session was observed. "PE" in the column `use` means that the code of a campaign calls it. When a campaign last ran is UNKNOWN: GitHub's last pull request that matches the branch name `campaign/` is #1515 of 2026-12-04, and runs against other repositories would not show here.
