Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-LIMITS
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 31f451e9b9b5e588878a3c92714cba97d79ac41664fc1955e03dfe9c9dd67c3f

# P2-LIMITS: remove six unused authorization fields, mark the Controller policy files as descriptions, correct two texts

## CONTEXT
Lane P2-RUNTIME listed what each runtime part does. The master approved this lane as part of the disentangling. Nothing that is enforced today changes.

## WRITE PATHS
- `environment/program-execution/integrations/autonomy-control-plane/contract_mapper.py`, `autonomy/schemas/campaign-authorization.schema.json`, `autonomy/policy_loader.py`, `autonomy/examples/w7-campaign.json`: only the six fields below
- the policy files in `environment/program-execution/core/program-execution-controller-template/policy/`, except `risk-tiers.yaml`: a description of their role, and the one sentence in `parallelism.yaml` named below
- `environment/program-execution/core/program-execution-controller-template/references/AUTONOMY_BRIDGE.md`
- one existing text that describes where the campaign registry and the hold are stored, for example `governance/cto-mode/state/consumer-contract.yaml`. Not `commands/lcto.md`, `ops/autonomy/cto_campaign.py` or `governance/cto-mode/MODE.yaml`, and no file under `governance/cto-mode/state/schemas/`
- `CHANGELOG.md`: an `[Unreleased]` entry. No version changes anywhere
- tests that state the old content, and generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P2-LIMITS.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-LIMITS.md`, with the `Brief-SHA256:` line in its header. This repository is public: every text describes how it works after the change, and nothing else.

1. Six fields leave the campaign authorization: `max_files_changed`, `max_lines_changed`, `max_runtime_minutes`, `max_tool_failures`, `revoke_on_scope_drift`, `revoke_on_policy_conflict`. Before each one goes, prove that no code path reads it: by name, by iteration over the whole `budgets` or `revocation` object, by digest or signature over the payload, and in Program Execution's own copies. A field that something reads stays, and you report it.
2. Existing authorization documents that still carry the fields stay readable and valid. Show it with a test that loads such a document and one without the fields.
3. `kill_switch_file`, `revoke_on_base_sha_drift`, the agent budgets and the `operator_action` values stay exactly as they are. A decision about them is with the master.
4. Seven Controller policy files say at the top that they are a description, and that the rules in force are the ones in the Controller's code. Do not write that the code applies everything in the file. First prove for each that no code path takes a value from it. Names, schema versions and values stay, because validation and tests read them.
5. `parallelism.yaml` and `AUTONOMY_BRIDGE.md` say what the code does about writers per repository. Cite the code line in your transcript.
6. `AUTONOMY_BRIDGE.md` gets an operating instruction where the kill switch is named: to stop a campaign, run `pec halt`, then `pec fail` on each running task; end a worker process that is already running separately; `pec resume` continues. Take the exact commands and arguments from the code, and try them on a made-up campaign in a temporary folder, offline.
7. One text says that the GitHub registry comment is where the campaign hold is stored, also when other campaign records are in State.
8. The changelog says plainly that the six limits were never applied and are removed, and that the policy files are descriptions.

Acceptance criteria:
- For each field and each file: the search you ran and its result, in the pull request for what is removed or renamed.
- The tests of Program Execution's autonomy control plane, the Controller validator, the root runtime tests and the boundary guard pass. Name them with their numbers.
- The diff changes no check, gate, permission or default. Show that an action that was allowed or refused before is allowed or refused now.
- Payload digests: say whether the digest of a new authorization changes, who compares it, and that a campaign which is already running is not affected.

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

# Amendment to the brief above: [AD-Q59]

Item 6 is not part of this pull request. `AUTONOMY_BRIDGE.md` gets only the description of writers per repository (item 5). This is an agreed change to the brief. `Brief-SHA256` covers the brief above without this section.
