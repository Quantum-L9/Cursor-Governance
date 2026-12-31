Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUD-TWO
Brief-Kind: builder
Brief-SHA256: d4a33ffccd42baf1492906ee82c195560bd52fc5693e1a4ee59927e6692f18d2
Repository: Quantum-L9/Cursor-Governance

# AUD-TWO: raise the live-auditor limit from one to two per CTO

## CONTEXT
This lane is urgent: three other CTOs wait for it. Keep it one small pull request and publish it as soon as it is right.

A CTO's pool may hold exactly one live auditor today. `ops/autonomy/swarm_role_gate.py` enforces it at launch (`create_session`) and at unarchive (`_unarchive_reason`) with `SECOND_AUDITOR_REASON`, through `session_role.pool_has_auditor`. The contract says the same in `one_auditor_per_cto` in `governance/cto-mode/MODE.yaml`, in the prompts it renders, in `governance/lcto-pec-mode/MODE.yaml`, and in `commands/lcto.md` and `commands/lcto-pec.md`.

Source of the change: master CTO directive L-56, which relays the operator's words of 2026-12-31: "Tell every sub cto to add a second auditor so work doesn't get bottle necked at the audit". Quote those words in the contract and say they reached this campaign through the master CTO. Do not write that the operator typed them here.

## WRITE PATHS
- `ops/autonomy/swarm_role_gate.py`
- `ops/autonomy/session_role.py`
- `ops/autonomy/cto_mode.py` (text and contract checks about the auditor count only)
- `environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py` (docstring only)
- `governance/cto-mode/MODE.yaml`, `governance/lcto-pec-mode/MODE.yaml`
- `commands/lcto.md`, `commands/lcto-pec.md`
- `tests/ops/autonomy/test_swarm_role_gate_pool.py`, `test_pool_archive.py`, `test_cto_mode.py`, `test_cto_proto_persist.py`, `test_cto_reports_to_master.py`, `test_lcto_pec_mode.py`, `test_auditor_commission_protocol.py` in the same directory, only where they state the count
- `docs/campaigns/12-31-26/autonomy/lanes/AUD-TWO.md` (this spec)
- Generated files that the existing generators rewrite because of these edits

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/AUD-TWO.md` in the same pull request.

- The gate counts live auditors in the pool record and refuses when the pool already holds two. One named constant holds the limit, and launch and unarchive both use it. The refusal text says two, and still says how to free a slot.
- Unarchive judges the whole request: one call that would take the pool above two auditors is refused, also when it names several archived auditors at once.
- Everything that fails closed today still does: an unreadable pool, an unreadable archive record, an unknown role.
- The limit applies to every CTO: a master, a reporting CTO and a `/lcto-pec` sub-CTO.
- The contract gains the new rule and names the earlier lines it supersedes; earlier operator quotes stay as written, following how these files already record a change. Keep the key `one_auditor_per_cto`, because other files and tests refer to it. The text a CTO reads at launch must state the new limit without contradicting itself.
- The rule also says: each pull request has exactly one auditor, no pull request is audited twice, and a repaired pull request returns to the auditor that knows it.
- Tests that pin "exactly one auditor" or "never a second auditor" pinned the old rule. Change them to pin the new one, with the same strictness. Do not delete a test or loosen an unrelated assertion.
- Search for other code that assumes a single auditor, for example in `cto_campaign.py` (relay, liveness, `auditor set`, ready-check). If it already handles a list, say so in the pull request with the line. If it does not, write a CTO-QUESTION; that file belongs to lane P1-FILL.

Acceptance criteria:
- With no auditor or one in the pool, an auditor launch is admitted; with two, a third is refused with the new text. Each is a test.
- Unarchiving an archived auditor is admitted beside one live auditor and refused beside two. Unarchiving two archived auditors in one call beside one live auditor is refused. Each is a test.
- An unreadable pool or archive record still refuses, and the existing tests for that pass unchanged.
- The coding-agent cap, the reporting-CTO launch rule, the auditor commission check, the auditor hold and auditor independence are unchanged, and their tests pass unchanged.
- The rendered reporting-CTO, `/lcto-pec` and auditor prompts, and both command files, state the limit of two, and a test covers each surface that a test covers today.
- The pull request states, with file and line evidence, exactly how a session that is already running picks up the new gate: which file the hook executes, whether it is read on every call, and which existing command updates that clone. It also states what stays old in a running session, such as its launch prompt.
- The pull request names the revert point.

## NON-GOALS
- Who may commission an auditor, `COMMISSION_COMMAND`, or the launch record format.
- `launch-spec --role cto` seed wiring: that is a separate lane.
- Grants, the merge switch, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `CANONICAL_LAW.md`, `AGENTS.md`.
- `ops/autonomy/cto_campaign.py`, `ops/autonomy/pec_fill.py` and `environment/contracts/autonomy/MANIFEST.yaml`: lane P1-FILL owns them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open, so the auditor can start beside CI. Own the pull request until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head. Never merge.

## REPORT
Your first CTO-STATUS carries the coding-agent mode JSON. Do not change code before it says ACTIVE. The mode and any blocker come first; after that report blockers, questions, publication and completion only.

## CTO ANSWER AD-A2 (2026-12-31)
- WRITE PATHS gain `tests/ops/autonomy/test_cto_mode_launch_spec_auditor_role.py` and `tests/ops/autonomy/test_swarm_role_gate_unarchive.py`, for the assertions that pin the count only, and the docstring of `ops/autonomy/pool_archive.py`.
- The fenced auditor test in `tests/ops/autonomy/test_cto_planned_assignment.py` is not edited by the builder. The auditor sends its own patch through `ops/autonomy/audit_patch.py`.
- `relay_due` in `ops/autonomy/cto_campaign.py` names the first idle auditor. That becomes a follow-up lane after P1-FILL merges.

## CTO ANSWER AD-A5 (2026-12-31)
- WRITE PATHS gain the import loop of `environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py`: the hook's own checkout first, the installed clone only when that one is missing.
