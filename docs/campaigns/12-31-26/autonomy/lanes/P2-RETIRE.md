Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-RETIRE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 597ddd451f1355b86eb2d1b9a76c1c68b5907ec4ec59609ad157e306e5e54f87

# P2-RETIRE: remove two unused adapter parts and correct the README that documents disabled commands

## CONTEXT
`docs/campaigns/12-31-26/autonomy/RUNTIME-LEDGER.tsv` (#2521, main bc7441e3) marks R15 and R16 as RETIRE_WITH_PROOF, and says for R14 and R21 that `autonomy/README.md` shows commands that exit with "disabled". The campaign allows a narrow removal with proof and no bulk cleanup. An auditor removed the two files together in a copy; the three root validators it ran still passed.

## WRITE PATHS
- `autonomy/adapters/heartbeat_hook.py` (R15) and `autonomy/adapters/bridge.py` (R16): removal, with the tests that test only them
- `autonomy/adapters/claude_code/adapter.py`: only the lines that name the heartbeat command, and the tests that state them
- `autonomy/README.md`
- the two rows R15 and R16 in `docs/campaigns/12-31-26/autonomy/RUNTIME-LEDGER.tsv`: a note that they are done, with the pull request number
- generated files that the existing generators rewrite, and the boundary allowlist only if the guard itself reports an entry as no longer needed
- `docs/campaigns/12-31-26/autonomy/lanes/P2-RETIRE.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-RETIRE.md`, with the `Brief-SHA256:` line in its header.

1. Before you remove anything, search the other Quantum-L9 repositories once for both module names and file names (GitHub code search and the topology release; read only). If you find a user, or the search cannot give an answer, keep that file and report it.
2. Remove R15 and R16. Check imports, entry points, package data, manifests, workflows, Makefiles, hooks and documents.
3. The README describes only commands that run today. Where a command is disabled, say what does the job instead, if something does; otherwise leave it out. Run every command that stays.
4. Not part of this lane: R11 and R03 (token route), R13 and the file `tool_hook.py`, R17 (the file `adapter.py` stays, two checks need it), the files of R21, and everything in Program Execution.

Acceptance criteria:
- The search of the other repositories, with query, date and result.
- Before and after: root runtime tests, `environment/agents/tools/validate_executable_peers.py`, the peer and provider tests of Program Execution, and the boundary guard. Name the tests that went away and why no behaviour that is in use lost its test.
- The list of README commands with the result of each.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Result (builder, 2027-01-01, main bc7441e3)

`heartbeat_hook.py` (R15) is removed. `bridge.py` (R16) is kept: the developer pack of `l9-cto` names it for reuse, and the brief says that such a file stays. The CTO confirmed it; decide again when that pack is built or dropped. The README shows only commands that run.

## Search of the other repositories, 2027-01-01

| Where | Query | Result |
|---|---|---|
| GitHub code search, `org:Quantum-L9`, every answer complete | `heartbeat_hook`, `filename:heartbeat_hook.py`, `"adapters.heartbeat_hook"`, `send_heartbeat L9_ADAPTER_SESSION_ID` | this repository only |
| same | `JsonLineBridge`, `"autonomy.adapters.bridge"`, `"adapters import bridge"`, `filename:bridge.py path:autonomy/adapters` | no code outside this repository |
| same | `"autonomy/adapters/bridge.py"` | this repository, and six documents in the developer pack of `l9-cto` (776bf15, October 2026): `dev pack/machine/file_dispositions.json:87` marks it `REUSE_WHERE_APPLICABLE`. That repository holds no program that imports it |
| Topology release (29 repositories) | `topology_query.py find` for both modules | this repository only |
| Organization graph | `topology_ceg.py dependents` | no answer: `CEG_UNAVAILABLE` |

GitHub code search reads default branches only. A copy outside GitHub would not show.

## What named the heartbeat command

- `autonomy/adapters/claude_code/adapter.py`: the `heartbeat` entry of the rendered task. Removed.
- `autonomy/tests/test_swarm_contracts.py`: one assertion on that entry. Removed; the test and its other four assertions stay.
- `autonomy/README.md`. Corrected.
- `filetree.md:253` still lists the file. That list is a protected root file, was already out of date, and is not written by the lane.
- No import, entry point, package data, manifest, workflow, Makefile or registered hook names it.

**No test went away.** The ledger said "tests" for R15 and R16, but no test imports either file; both rows are corrected. What is in use keeps its tests: `LeaseManager.heartbeat` in `autonomy/tests/test_lease_heartbeat_renewal.py` and `test_wave2.py`, and the heartbeat that Program Execution (PE) sends itself in the tests of `integrations/autonomy-control-plane`.

## Before and after

| Tests | Before | After |
|---|---|---|
| `autonomy/tests` | 135 passed | 135 passed |
| Boundary guard and its audit file | 46 passed | 46 passed |
| `environment/agents`: tools, lifecycle, results, cursor-subagents | 111 passed | 111 passed |
| PE `integrations/autonomy-control-plane/tests` | 48 passed | 48 passed |
| PE `adapters/claude-code` (provider) | 41 passed | 41 passed |
| PE `test_existing_runtime_boundaries.py`, `test_full_adapter_matrix.py` | 4 passed | 4 passed |
| `validate_executable_peers.py`, also with `--schema-only` | PASS | PASS |
| `make autonomy-policy-check`, `validate_autonomy_contracts.py` | PASS | PASS |

`test_token_without_runtime_database_stays_denied` fails when `.l9/autonomy/runtime.sqlite3` exists in the folder where the tests run. The heartbeat and bridge commands create that file when they run with their defaults. It has nothing to do with the removal, and it passes once the file is gone.

## README commands

| Command | Result | Now |
|---|---|---|
| `python -m autonomy.compiler.graph_compiler` (twice) | exit 1, disabled | `compile_graph()` in a Python example |
| `python -m autonomy.validation.graph_linter` | exit 1, disabled | `GraphLinter(...).assert_valid()` in the same example |
| `python -m autonomy.runtime.cli` (nine commands) | exit 1, disabled | `AutonomyRuntime` in the same example |
| `python -m autonomy.adapters.tool_hook --phase pre` | exit 1, disabled | named as the library it is |
| `python -m autonomy.adapters.heartbeat_hook` | ran, needs a session | removed; `AdapterOrchestrator.heartbeat()` |
| inline script that wrote a SHA into `autonomy/examples/w7-campaign.json` | changed a tracked file | the example sets the SHA in memory |
| `python -m unittest discover -s autonomy/tests -v` | exit 0 | stays |
| `python -m autonomy.adapters.bridge --root .` | exit 0 | stays with R16, with a sentence on what it is for |
| `make autonomy-policy-embed`, `make autonomy-policy-check` | exit 0, no change to the tree | stay |

The Python blocks up to Wave 3 are one script. Taken out of the README and run from the repository root, it ends without an error: 14 actions, the decision is `ALLOWED`, the artifact is accepted and the receipt chain verifies. The scheduler calls in Wave 4 (`next_actions`, `next_cycle`, `record_provider_throttle`, `record_provider_recovery`) were run after it and work too.

**Revert point:** revert the pull request; the base is `bc7441e3`.
