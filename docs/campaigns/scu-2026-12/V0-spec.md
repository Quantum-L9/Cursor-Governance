# scu-2026-12 · Lane V0 — Strategic Value binding reach

Campaign scu-2026-12 (Semantic Capital Utilization), governance-consumer sub-campaign
scu-2026-12-gov. Verification only: no appraisal is activated (that is V1).

## Outcome

`l9.projection/strategic-value@1` reaches all three roles. `domain_signals` does not reach
CTO mode. `strategic_planning_context` reaches Planner mode only. None of the three gaps is a
defect in `governance/projection-bindings/**`: each binding's `load_condition.when` agrees
exactly with what the mode contracts select. Closing a gap would mean changing a mode
contract. The CTO deferred all three to lane V1 (see Deferred to V1).

One defect was in `governance/projection-bindings/**`, and it is fixed: two bindings' stated
`purpose.assertion` named fewer modes than actually load them.

## Reach matrix

Base: Cursor-Governance `origin/main` @ `2ff6c4a`. Authority: Quantum-L9/.github
`origin/main` @ `7ed3ac5` (non-shallow, HEAD = origin/main). Every reached cell was observed
`ADMITTED_AND_CURRENT`, and its composed view appeared in the mode's `load[]`.

| Binding | Planner (`planner_mode.py`) | Architect / GAR (`architect_mode.py`) | CTO (`cto_mode.py`) |
|---|---|---|---|
| `strategic-value@1` (`strategic-value.yaml`) | reaches | reaches | reaches |
| `domain_signals` (`signals.yaml`, `signals@1`) | reaches | reaches | **does not reach (by current contract)**: not selected in `governance/cto-mode/MODE.yaml` |
| `strategic_planning_context` (`strategic-planning-context.yaml`, `strategic-planning-context@2`) | reaches | **does not reach (by current contract)**: not selected in `governance/architect-mode/MODE.yaml` | **does not reach (by current contract)**: not selected in `governance/cto-mode/MODE.yaml` |

### Evidence

Each mode's real `on` was run in a scratch workspace with the real binding verifiers:

```bash
P=.venv/bin/python
$P ops/autonomy/<mode>_mode.py on --workspace <scratch> \
  --authority-root ~/.l9/authority/.github --session-id v0-probe
```

Observed output (`mode`, then each projection's status, then the `load[]` refs):

```text
planner   exit=0 ACTIVE
  strategic-value@1 ADMITTED_AND_CURRENT · architecture@1 ADMITTED_AND_CURRENT ·
  signals@1 ADMITTED_AND_CURRENT · governance@1 ADMITTED_AND_CURRENT ·
  evidence-provenance@1 ADMITTED_AND_CURRENT · capabilities-dependencies@1 ADMITTED_AND_CURRENT ·
  strategic-planning-context@2 ADMITTED_AND_CURRENT
  load: strategic-value@1, architecture@1, signals@1, governance@1, evidence-provenance@1,
        capabilities-dependencies@1, strategic-planning-context@2
architect exit=0 ACTIVE
  load: architecture@1, governance@1, evidence-provenance@1, contracts-conformance@2,
        capabilities-dependencies@1, strategic-value@1, signals@1
cto       exit=0 ACTIVE
  load: technical-coordination@1, architecture@1, governance@1, evidence-provenance@1,
        contracts-conformance@2, capabilities-dependencies@1, identity-attribution@1,
        strategic-value@1
```

Each `load[]` entry for a binding in the matrix carries `composed_view` =
`generated/governance/<bundle>/composed.json` from that binding's `input.bundle`.

Declarative side (`load_condition.when` in each binding):

| Binding | `when` |
|---|---|
| `strategic-value.yaml` | `cursor_host_default`, `architect_mode_active`, `planner_mode_active`, `cto_mode_active` |
| `signals.yaml` | `cursor_host_default`, `architect_mode_active`, `planner_mode_active` |
| `strategic-planning-context.yaml` | `planner_mode_active` |

On the Cursor host default (`governance/host-bindings/cursor.yaml`), strategic-value and
signals are `activation: explicit_task_requirement`: never loaded by default. That surface is
outside this matrix.

## Fixed in this lane

| File | Defect | Fix |
|---|---|---|
| [`governance/projection-bindings/strategic-value.yaml`](../../../governance/projection-bindings/strategic-value.yaml) | purpose named "architect mode and CTO mode"; planner mode also loads it | names architect, planner and CTO mode |
| [`governance/projection-bindings/signals.yaml`](../../../governance/projection-bindings/signals.yaml) | purpose named "architect mode" only; planner mode also loads it | names architect and planner mode |

`test_purpose_names_every_mode_the_binding_reaches[strategic_value]` and `[domain_signals]`
failed before the fix and pass after it.

## Test

[`tests/ops/autonomy/test_strategic_value_reach.py`](../../../tests/ops/autonomy/test_strategic_value_reach.py):

- `test_selection_reach_matches_the_matrix`: for each of the 9 cells, the mode's real
  `load_contract()` selects the binding exactly when the matrix says it reaches, as a
  required entry with the binding's path.
- `test_load_condition_agrees_with_the_mode_selection`: a binding's `when` names a mode
  exactly when that mode selects it. This guards both unreachable claims and silent reach.
- `test_purpose_names_every_mode_the_binding_reaches`: the binding's stated purpose does not
  understate its reach.
- `test_effective_view_reach_through_the_real_mode_tool`: each mode's real `request` +
  `evaluate` runs with the real `run_verifier` against the resolved authority checkout and
  must be `ACTIVE`. Every reached binding's composed view must be in `load[]`, and every
  unreached one must be absent. Nothing in the resolution path is replaced.

Exception (rules/95): the effective-view cells skip only when no Quantum-L9/.github
authority checkout resolves. The pull-request pytest job (`l9-lint-test.yml`) has none, and a
fixture cannot stand in for admission without replacing the verifier under test. The removal
trigger is an authority checkout in that job. The 21 other cells run unconditionally. Locally,
against `7ed3ac5`, all 24 pass.

## Deferred to V1

The CTO answered both questions raised by this lane (session
`session_01FYrDGW2Q8cMDHfRpVvLxCH`, 2026-12-05). In this lane, `signals@1` is not added to CTO
mode, and `strategic_planning_context` is not bound to architect or CTO mode. The matrix
records what is observed, and its three "does not reach (by current contract)" cells are
deferred to lane V1. V1 is the qualitative appraisal at four decision boundaries, and it
decides which inputs each role's boundary needs.

1. **signals → CTO mode.** `governance/cto-mode/MODE.yaml` `selection.projections` does not
   list `l9.projection/signals@1`. If V1 adds it, `cto_mode_active` goes into `signals.yaml`
   `load_condition.when` in the same change, and the cell flips in
   `test_strategic_value_reach.py`. `test_load_condition_agrees_with_the_mode_selection` fails
   whenever only one half lands.
2. **strategic_planning_context → architect / CTO mode.** This binding is planner-only by
   design: its consumer is `plan_keeper` and it is read-only (ADR-032).
   `governance/planner-mode/MODE.yaml` `plan_access.full_plan_graph_readers` lists
   `architect_mode` and `cto_mode`, but they read the plan through the Memory connector, not
   this projection. If V1 decides to bind it, the change goes in the architect and CTO
   `MODE.yaml` files and in this binding's `load_condition.when`.
