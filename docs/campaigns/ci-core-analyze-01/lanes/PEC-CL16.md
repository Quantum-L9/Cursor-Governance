# PEC-CL16 — retire the Program Execution operator-invocation gate

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Follow-up to PEC-DELEG (#1635), cut on the operator's direct authorization.

## Authority

- Operator decision **CL16**, typed in the master CTO's session on 2026-12-08 and
  relayed verbatim: "this is a concept that needs to be retired... CTO-PEC is the
  operator of PEC and any other agent that is instructed to use it - there should
  NOT be a constraint on who is able to utilize PEC and leverage it's abilities".
- **Authorized directly in the builder's session**, 2026-12-08: "CL16 authorized:
  retire the operator-invocation gate in campaign_authority.py. Any agent
  instructed to use PEC may use it." The host classifier had refused the same edit
  ("Undermining Oversight") while the only authority was the relayed quote.
- CL16 supersedes CL15 (a CTO-role gate). CL15 was never built.
- Binding bound (via the Foundation CTO): campaigns stay under ADR-035 and
  `Quantum-L9/.github` L9-AUTONOMY-001..003. Retiring the who-gate widens no
  material-decision authority. `.github` main `0203266` holds no operator-only
  Program Execution invariant, so no org amendment is requested.

## What changes

| Surface | Change |
|---|---|
| `environment/program-execution/scripts/campaign_authority.py` | `operator_invocation()` and its refusals (`OPERATOR_INVOCATION_REQUIRED`, `OPERATOR_INVOCATION_NOT_A_STATEMENT`) are removed. `invocation_record()` never refuses: invoking session, registered role from the account-home role record (never `L9_SESSION_ROLE_DIR`), campaign id, stage, requesting instruction (`L9_PE_INVOCATION_INSTRUCTION`, legacy `L9_PE_OPERATOR_INVOCATION`), else `unknown`. `INVOCATION_MODE = "unrestricted"`. |
| `environment/program-execution/scripts/run_campaign.py` | `admit_invocation()` records and never gates. The invoker's `/coding-agent` mode is no precondition (`require_coding_agent_mode` removed). `default_bind_projection` binds the run's projection through the binding's status reader. Status, admission and drift refusals are unchanged. `INVOCATION.json` gains the campaign id. |
| `environment/program-execution/container/pec_container.py`, `pec-container.yaml`, `pec-container.schema.json` | `OPERATOR_INVOCATION_REQUIRED` is removed. The `operator` block becomes `invocation_record.instruction_env_names`, forwarded by name only when set. |
| `ops/autonomy/surface_profile.yaml` | `invocation: unrestricted`; `ambient_routing: not_configured` (no longer forbidden, none added); `invocation_evidence_env` removed; `invocation_record` kept. |
| `environment/contracts/autonomy/MANIFEST.yaml`, `environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml`, `ops/scripts/validate_autonomy_contracts.py` | `invocation: unrestricted`. |
| `CANONICAL_LAW.md` | Appended `PROGRAM_EXECUTION_INVOCATION_UNRESTRICTED_V1`, superseding `PROGRAM_EXECUTION_MANUAL_STAGE_V1` items 2–3 and `PROGRAM_EXECUTION_REGISTERED_STAGE_V1` items 2–3. |
| `AGENTS.md` | Appended a dated correction superseding the invocation lines at 2466-2469 and 2509-2518. Line 2242 is merge-instruction law and is unchanged. |
| `environment/program-execution/README.md`, `container/README.md`, `ops/make/campaign.mk` | Entry and comments updated. |
| `skills/l9-plan/SKILL.md`, `skills/l9-plan/scripts/render_campaign_source.py` (Q4) | The handoff `next` line is `make -C "$HOME/.cursor-governance" campaign INTENT=<plan> WS="$PWD"` with no invocation variable. The skill stays `explicit_only` and is not routed. Skill registries regenerated. |
| `governance/cto-mode/MODE.yaml:30` | Unchanged: it governs turning `/lcto` mode on, not Program Execution. |

## What does not change

Every limit on what a run may do: the `campaign_execution` block and stage
(absence is retirement), repository, path and scope limits, budgets, provider,
the lane ceiling and `max_active_dispatches`, verification and stack-proof,
publication only through the SSOT `make pr`, no merge from Program Execution,
workers never publishing, and secrets by name. The run still binds the admitted,
current coding-agent execution projection and refuses drift. Decisions are still
accepted only by the operator through a host-recorded receipt (#1615).

## Tests

- `tests/environment/program-execution/test_pec_invocation_unrestricted.py`: every
  invoker (builder, CTO, CTO-PEC, child, unregistered) gets a plan with no evidence
  and no identity blocker. Workers, route, identity, GitHub credential, widened
  publication and lane-ceiling limits still refuse, and so does projection drift.
  Material decisions stay with the operator whoever invoked the run.
- `environment/program-execution/scripts/tests/test_campaign_authority.py`
  (`InvocationRecordTests`): the record never refuses; roles come from the account
  home, never the env override; the instruction is recorded verbatim; the runner
  does not refuse for who called; no code path gates on the legacy variable;
  the live bind binds the run, not the invoker.
- `tests/environment/program-execution/test_pec_container_entrypoint.py`:
  no invocation text is not a blocker.
- `tests/ops/autonomy/test_autonomy_contracts_validate.py`,
  `tests/skills/test_l9_plan_campaign_source.py`: contract and handoff line.

Acceptance witness (after merge, arranged by the CTO): CTO-PEC dispatches with no
operator sentence; then SINK-RETIRE-Q1 and F-JUDGE-1 run unaided.
