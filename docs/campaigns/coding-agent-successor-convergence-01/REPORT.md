# L9-CODING-AGENT-SUCCESSOR-CONVERGENCE-01 — record

Solo coding-agent session, 2026-12-26. Base `origin/main@226c5f66`. Mode `ACTIVE`:
`l9.projection/coding-agent-execution@1` `ADMITTED_AND_CURRENT`, bundle `@acbd296b0714`,
authority `Quantum-L9/.github` `origin/main@1a98aa83a5c7`. The campaign ran on local
commits; the operator then instructed publication through `make pr` on 2026-12-26.

## Root cause of the disconnect

Two records described one lifecycle and nothing joined them.

| Record | Written by | Read by |
|---|---|---|
| `.l9/coding-agent-mode/session.json` | `coding_agent_mode.py on` | mode status; the gate, for swarm children only |
| `.l9/coding-agent/run.json`, `binding.json` | nobody: the runbook asked the agent to type the shell steps | `coding_agent_binding_gate.py`, for every file mutation while present |

- A solo session whose mode is `ACTIVE` and that never opens a run is not gated at all, so
  `ACTIVE` could be read as execution compliance.
- Opening the run needed a persistent `.github` checkout at the bundle's pinned revision.
  The mode and `tools/authority/verify_coding_projection.py` only ever made a disposable one.
- The skill carries `disable-model-invocation: true`, so no agent could enter it unless the
  operator named it.

## Invocation: what the host does

| Route | Result | Evidence |
|---|---|---|
| Model `Skill` call, operator's typed message names `/l9-coding-agent` as its own word | **Accepted** | This session, after mode `ACTIVE`: the skill loaded |
| Model `Skill` call from a `create_session` seed naming it mid-text | Refused | `docs/campaigns/12-10-26/cto-protocol/lanes/CODING-AGENT-BIND.md` §6 |
| Model `Skill` call, skill not named by the user | Refused | same file, §1 |
| Seed prompt opening with `/` | Refused by `create_session` | same file, §1 |

So the smallest supported activation path exists today and needs no policy change: the
operator's own message names `/l9-coding-agent`. A CTO-commissioned child still cannot enter
the skill. That needs the operator decision listed below. The skill's frontmatter, its
`explicit_only` tier and the registry builder are unchanged.

## What changed

| File | Change |
|---|---|
| `ops/autonomy/coding_agent_run.py` (new) | `begin`, `status`, `end`. `begin` refuses unless the mode is `ACTIVE` for this session, checks the pin out under `.l9/coding-agent/authority`, writes `run.json` and the pack verifier's own `binding.json`. It composes the mode evaluator, the pack verifier and the gate's `reverify`; it defines no convention. `end` closes the run and exits with the verifier's code for the binding it re-checked (`STALE` 4) |
| `tools/authority/verify_coding_projection.py` | `checkout_pin` extracted from `pinned_checkout`, so the persistent checkout reuses the same four git steps |
| `ops/autonomy/projection_mode.py` | A mode contract's `execution_lifecycle` is passed through to its status report |
| `governance/coding-agent-mode/MODE.yaml` 1.1.0 | `execution_lifecycle`: the skill is the execution methodology, entered only by explicit operator invocation; `mode_active_is_execution_contract_compliance: false`. `depends_on_skill: false` stands |
| `commands/coding-agent.md`, `skills/l9-coding-agent/RUNBOOK.md` | Name the step from the mode to the run |
| `skills/l9-coding-agent/runtime/MANIFEST.yaml`, `MANIFEST.md` | `scripts/admission_evidence.py` classified. It was unclassified on `main`, so `validate_runtime_alignment.py` failed there |

Not changed: the gate, every other mode contract, the CTO child prompt, the skill's
frontmatter and routing tier, hook registration, the settings template.

## Enforcement coverage

| Obligation | State |
|---|---|
| Admitted semantic binding, current | Mechanical: mode evaluator, then the gate's live re-verification while a run is open |
| Run opened only from an `ACTIVE` mode in the same session | Mechanical in `begin`; proved by `tests/ops/autonomy/test_coding_agent_run.py` |
| Binding record is the verifier's output | Mechanical; the gate still trusts no label |
| A solo session with mode `ACTIVE` and no run | **Not gated.** Unchanged. Requiring a run would block every swarm child, which cannot enter the skill |
| Target revision, execution contract, semantic envelope, validation, receipt | Instructional: the skill's stages. No hook reads them |

## Successor binding `l9.domain-consumer-binding/coding-agent@2`

Disposition: **unblocked upstream; not migrated here.** Observed at `.github`
`origin/main@ee0d82746ee4`, 2026-12-27. The first assessment of 2026-12-26, at
`1a98aa83a5c7`, was of `coding-agent@1` and found it blocked by `added_selection_review`.

1. `coding-agent@2` is the declared `successor_of` `@1`, in Foundation v3.64.0
   (`bd9cf664`; owner decision recorded in `.github` `368139a7`). `unresolved: []`: the
   authority-neutrality review no longer blocks migration.
2. `@2` requires `contracts-conformance@2`, the version this repository already pins. The
   mismatch with `@1` is gone.
3. `binding_grants_permissions: false` and `action_authority: externally_resolved` are
   unchanged from `@1`, so the wider reading grants no action.

Left in this repository, in order. None was done here:

- Move `governance/authority-bindings/coding-agent-domain-binding.yaml` from `@1`
  (`sha256:3b8ae079…`, at `dcd9d009`) to `@2` (`sha256:d5269423…`).
- Materialize `generated/governance/domain_bindings/coding_agent` with
  `produce_projection_bundle.py --binding`, and verify it with `--binding-bundle`.
- Settle the pin's other two blockers, `cross_domain_composition` and
  `post_merge_trusted_replay`. Whether they still hold was not re-checked.

The admitted predecessor `l9.projection/coding-agent-execution@1` stays the active binding.

## Qualification

| Kind | Result |
|---|---|
| Package validation | `validate_runtime_alignment.py` PASS (1.4.5, 59 behavior cases); `validate_lazy_bootstrap.py` PASS (38 files). Both failed on `main` before the manifest fix |
| Mechanical enforcement | 652 passed across the mode (coding-agent, architect, auditor, planner, meta-planner, lcto-pec), gate, CTO and pack suites; 218 passed across `tests/tools/authority`, the SV-appraisal and G28 suites. These ran at `cf38c43`. The later `end` exit-code change ran the run, mode and binding-gate suites: 78 passed. After merging `main@f1e0555a`: 870 passed, 1 failed. The failure is `test_strategic_planner_binding_bundle.py`, which also fails without this change: it judges the Planner bundle against `.github` `main`, whose `product_topology` source moved |
| Behavioral | One live witness: skill entered after mode `ACTIVE` in an operator-typed session. The 59 behavior cases are package-level, not live |
| Live run on the host | `coding_agent_run.py begin` on the task worktree, 2026-12-26, on the operator's instruction. First call: `BLOCKED`, `MODE_NOT_ACTIVE` (`STALE`, the mode contract had changed since the request). After `coding_agent_mode.py on`: `OPEN`, binding `BOUND` at `acbd296b0714`; `status` re-verified it `CURRENT`. The commits up to `cf38c43` were made before this, with no open run: the host's permission classifier had refused `begin`. `end` then closed the run with `final_binding: CURRENT`. A real `STALE` binding was only simulated in tests |
| Full suite | NOT RUN (gate); CI owns it |

## Remaining operator decisions

1. **Commissioned builders.** Choose how a CTO child enters the skill: remove
   `disable-model-invocation` for `l9-coding-agent` (also needs an exception in
   `ops/scripts/build_claude_skill_registry.py`), or keep children on the mode alone.
2. **Permission to open a run.** Add `coding_agent_run.py begin|status|end` to the allow
   rules in `environment/agents/adapters/claude-code/settings.template.json`, beside
   `coding_agent_mode.py on`. Until then an unattended session cannot open a run.
3. **Solo enforcement.** Decide whether a solo session with mode `ACTIVE` must have an open
   run before a file mutation. Not decidable before item 1.

SCU: no surface of `L9-SCU-OPERATIONAL-CONSUMPTION-01` was found in this checkout under that
id, and none was changed. The skill's stages remain the utilization boundaries.
