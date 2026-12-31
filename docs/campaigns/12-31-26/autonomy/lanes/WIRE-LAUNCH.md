Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: WIRE-LAUNCH
Brief-Kind: builder
Brief-SHA256: c9671a67d15839aabe0d8758bcab39a8f4923e2644547e586512a2040142c52a
Repository: Quantum-L9/Cursor-Governance

# WIRE-LAUNCH: a launched CTO's seed carries its reporting line

## CONTEXT
A CTO that a master launches is commissioned through a chain that its auditor verifies. `ops/autonomy/session_role.py` (`seed_commission_event_reason`) reads the launched CTO's seed message and needs the text `register-cto --reports-to <master>` in it. `cto_mode.py launch-spec --role cto` puts that command only in `append_system_prompt` and prints no seed, so today the master adds the line by hand. When it is forgotten, no auditor can be commissioned.

This is wiring only. Who may commission whom does not change.

## WRITE PATHS
- `ops/autonomy/projection_mode.py` (`build_launch_spec`)
- `ops/autonomy/cto_mode.py` (`build_lcto_pec_launch_spec` and the launch-spec printer, only for this seed)
- `commands/lcto.md`, `commands/lcto-pec.md`, `governance/cto-mode/MODE.yaml` only where they describe what the printed launch contains
- the existing tests of these functions under `tests/ops/autonomy/`
- `docs/campaigns/12-31-26/autonomy/lanes/WIRE-LAUNCH.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/WIRE-LAUNCH.md`.

- `launch-spec --role cto` prints `create_session.prompt` with the registration command, naming exactly the session the spec is for, as the first thing the new CTO does. The same holds for `--mode lcto-pec`.
- The master still adds its assignment text. Say in the printed output or the command file where that text goes, so that adding it does not remove the line.
- Use the existing constant or renderer for the command. Do not write it a second time.
- `session_role.py`, `COMMISSION_COMMAND`, the launch record and the delegation check do not change.

Acceptance criteria:
- A test takes the printed seed, wraps it as the server event the check expects, and `seed_commission_event_reason` accepts it for the right master and refuses it for another.
- A test shows that the seed still passes with an assignment text appended after it.
- Launches for a coding agent and for an auditor print exactly what they print today.
- The existing commission and delegation tests pass unchanged.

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

## CTO AD-N3 (2026-12-31)
- The boundary guard is on main (#2481, 1204421e). Merge main and run `tests/ops/autonomy/test_root_pe_boundary.py`.
- WRITE PATHS gain `tests/ops/autonomy/root_pe_boundary_allowlist.json`, for this lane's own entries only.

## CTO AD-R7 and AD-R8 (2026-12-31)
- Finding F2494-1 (second auditor): `session_state.objective_of` took the seed's registration line as the launched CTO's objective, so State never recorded its assignment.
- The auditor's test `tests/ops/autonomy/test_cto_seed_objective_audit.py` is applied unedited. The repair stays in this lane's files and changes neither `session_state.py` nor `session_role.py`: the seed line is wrapped in a `<role_registration>` tag, which `objective_of` skips.
