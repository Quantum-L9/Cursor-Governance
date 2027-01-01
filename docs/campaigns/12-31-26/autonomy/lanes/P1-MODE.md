Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-MODE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 354c814d8e2c6f03de9108be13a83ad1d05ddfa6d707866e3c78031b55cfe51d

# P1-MODE: /lcto-pec refuses honestly when Program Execution is absent

## CONTEXT
`/lcto-pec` is an optional CTO mode whose workers are PE containers. Its contract is `governance/lcto-pec-mode/MODE.yaml`, and its launch code is in `ops/autonomy/cto_mode.py`. The contract check compares text only. With PE absent, `launch-spec --mode lcto-pec` and `on --mode lcto-pec` would still succeed and create a sub-CTO that has no workers.

`ops/autonomy/swarm_role_gate.py`, `ops/autonomy/session_role.py` and `ops/autonomy/session_debt.py` also know the mode. That code restricts a session that holds the `/lcto-pec` receipt. A restriction must hold whether or not PE is installed, so it stays in root.

P1-FILL added `ops/autonomy/consumer_registry.py` and moved the container fill to `environment/program-execution/container/pec_fill.py`. Three texts still name the old path.

## WRITE PATHS
- `ops/autonomy/cto_mode.py` (the `/lcto-pec` functions only)
- `governance/lcto-pec-mode/MODE.yaml`, `commands/lcto-pec.md`
- `environment/contracts/autonomy/MANIFEST.yaml` only if the existing extension point cannot answer whether the runner is available
- `environment/program-execution/campaigns/README.md` (line 8 only)
- `environment/agents/adapters/claude-code/hooks/session_debt_wrap.py` only if absence breaks it; no registered hook runs it today
- the existing tests: `tests/ops/autonomy/test_lcto_pec_mode.py`, `test_lcto_pec_mode_audit.py`, `test_lcto_pec_multi_sub_cto.py`, `test_session_debt.py` in the same directory
- PE manifest files and other generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P1-MODE.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-MODE.md`.

- `launch-spec --mode lcto-pec`, `child-prompt --mode lcto-pec` and `on --mode lcto-pec` refuse with one named reason when PE's container runner is not available. They ask the existing consumer registry. No receipt is written, no launch arguments are printed, and nothing starts.
- `off` and `status` still work with PE absent. A session that already holds the receipt keeps every restriction with PE absent: losing PE never widens what a session may do.
- With PE present, output and behaviour are byte-identical to today, except the three corrected paths.
- Correct the texts that name the old location: `ops/autonomy/cto_mode.py` near the `campaign_host.max_concurrent_containers` constant if it is wrong there, `governance/lcto-pec-mode/MODE.yaml` near line 224, `commands/lcto-pec.md` near line 31, and `environment/program-execution/campaigns/README.md:8`, which still names the surface profile as a source of the campaign roster (#2483 removed it).
- #2494 (WIRE-LAUNCH) changes the end of `build_lcto_pec_launch_spec` and is still open. Put the refusal before anything is built, keep out of its lines, and merge main into your branch once #2494 has merged.
- The constants in `cto_mode.py` that pin PE paths check that the contract text is complete. They are not loads. Keep them unless the registry already gives the same value; record the disposition and the reason.
- Record a disposition for each audited PE-worker predicate: `session_debt_wrap.py`, `session_start_claude_governance.sh`, `ops/autonomy/capability_evidence.py`. Lane P1-LATCH owns `ops/hooks/plan_kernel_gate.py`. Test each with PE absent. If one only reads an environment variable or matches text, it is PRESERVE. If one breaks and is not in your write paths, write a CTO-QUESTION. `ops/autonomy/capability_evidence.py` came with #2486, which belongs to the operator's own session: read and test it only, never edit it, its tests, or any other file of that pull request.

Acceptance criteria:
- In a temporary copy without PE, the three commands refuse with the named reason and leave no receipt, and `/lcto`, `launch-spec` for a coding agent and an auditor, and the role gate work. Each is a test.
- A session holding the receipt is still refused a coding-agent launch with PE absent. This is a test.
- With PE present, the rendered prompt and launch arguments are byte-identical before and after, apart from the corrected paths; show the comparison.
- All existing `/lcto-pec` tests pass with their assertions unchanged.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

# Dispositions recorded by this lane

| Subject | Disposition | Reason |
|---|---|---|
| Constants in `cto_mode.py` that pin PE paths (`LCTO_PEC_RUNNER_MAKEFILE`, `LCTO_PEC_RUNNER_ENTRY`, `LCTO_PEC_RUNNER_CONFIG`, `LCTO_PEC_BUDGET_REGISTRY`, `LCTO_PEC_CAP_SOURCE`) | PRESERVE | They are compared with the contract's text and load nothing. The registry gives none of these values: it names the runner's module, not its makefile, command line, settings or budgets. |
| `container-runner` in `environment/contracts/autonomy/MANIFEST.yaml` | Added | `container-fill` names the queue filler. A tree can hold it without the runner, so it cannot answer whether the runner is available. |
| `environment/agents/adapters/claude-code/hooks/session_debt_wrap.py` | PRESERVE | It loads PE's verifiers. With PE absent the load fails, no session is a verified worker, and the debt gate runs as for anyone. Tested. No registered hook runs it. |
| `environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh` | PRESERVE | It reads two environment variables and matches the workspace path. The path match is tested without PE; the variables were read in source. |
| `ops/autonomy/capability_evidence.py` | PRESERVE | It reads the same two variables and matches paths. The path match is tested without PE; the variables were read in source. Not edited (#2486). |
| `LCTO_PEC_CAP_SOURCE` near `campaign_host.max_concurrent_containers` | No change | It names the cap's owner, which did not move. |

# Amendment to the brief above: [AD-Q16]

`tests/ops/autonomy/root_pe_boundary_allowlist.json` joins the write paths for two entries only:

- `MANIFEST.yaml`, one `optional-registered` entry for the new `container-runner` extension point: "It is declared data, which is what that class is for."
- `governance/lcto-pec-mode/MODE.yaml`: "as a replacement of the old path by the new one, one for one."

Higher counts for `test_lcto_pec_multi_sub_cto.py` were refused: "Let the tests take the path from the consumer registry instead of repeating it." They do.
