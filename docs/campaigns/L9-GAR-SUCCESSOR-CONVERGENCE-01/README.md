# L9-GAR-SUCCESSOR-CONVERGENCE-01

GAR (`l9-global-architect`) is the single architectural reasoning runtime. `/architect` is an entry point into it. A selected L9 architecture must now show, in its own artifact, that it used the admitted semantics. It merged as #2385 (`2dd2b8135`) on 2026-12-26, and the owner accepted ADR-L9-GAR-008 the same day.

Baselines: Cursor-Governance `205a232a3`, `.github` `1a98aa83` (v3.63.0), compiler `5226b027` (0.20.0). Date: 2026-12-26.

## Before and after

| | Before | After |
|---|---|---|
| `/l9-global-architect` | GAR runtime, bound to `architecture-intelligence@1` only (STALE at v3.63.0) | GAR runtime, bound to gar@2's domains, with `architecture-intelligence@1` retained |
| `/architect` | Its own reasoning procedure, "instead of" GAR. BLOCKED at v3.63.0 | Same command, activation, exit codes and views. Architecture selection continues in GAR |
| Pattern-first procedure, evaluation order | In `governance/architect-mode/MODE.yaml`, unused by GAR | Same place, one owner. GAR references it through [DOMAIN_SEMANTICS_BINDING.yaml](../../../skills/l9-global-architect/integrations/DOMAIN_SEMANTICS_BINDING.yaml) |
| Evidence of use | None. Activation was the only signal | AI-006 and [validate_architecture_synthesis.py](../../../skills/l9-global-architect/scripts/validate_architecture_synthesis.py) |
| Who may invoke the skill | Explicit only | Explicit only |

## Reused

- Architect mode's selection, control, effective view, alternative evaluation and Strategic Value appraisal (`ops/autonomy/architect_mode.py`).
- The shared verifier, admitted-head resolution and verdict store (`ops/autonomy/projection_mode.py`).
- The bound `architecture_synthesis` output contract. Its field names are used as they are.
- The projection producer (`tools/authority/produce_projection_bundle.py`).
- GAR's integrity contract, state machine, run state, reason codes, evals and alignment check.

A gar@2 binding bundle was produced in scratch to test that it can be. Its 28 projections equal the bundles already committed, byte for byte, so it was not committed. The producer marks it `blocked` by `predecessor_migration_dispositions` and `cross_domain_composition`.

## What the evidence shows

| Tier | State | Evidence |
|---|---|---|
| Contract validation | PASS | `scripts/validate_runtime_alignment.py`; `test_domain_semantics_binding.py` compares the binding with gar@2 at the admitted head |
| Runtime qualification | PASS | Architect mode ACTIVE with seven domains ADMITTED_AND_CURRENT; status answers again after a resume; a stale domain blocks |
| Behavioural, recorded tasks | PASS for the checker, on three tasks | Table below, plus 23 defects each refused by its own code |
| Behavioural, fresh session | **NOT RUN** | The campaign agent wrote the tasks and the records and knew the owner-declared answers. The recorded tasks do not show what an uninformed session would find |
| Live operational use | **NOT RUN** | No real decision has gone through AI-006 |

| Recorded task | Report | Selected | Rejected (of 24 in the catalog) |
|---|---|---:|---|
| [State service](utilization/state-service.json) | UNRESOLVED | 8 | 15 no demand, 1 obligation |
| [Memory product](utilization/memory-product.json) | PASS | 5 | 15 no demand, 2 obligation, 1 precondition, 1 preference |
| [Evidence page](utilization/evidence-page.json) | PASS | 4 | 18 no demand, 2 precondition, with one residual gap |

No task names a pattern. The State and Memory selections were compared with what those products' owners declare. Each evidence anchor was read from the named commit. The author of the records also reviewed the anchors; no second reviewer has.

A report proves that the artifact accounts for the bound semantics. It does not prove private reasoning, who wrote the record, or that a quoted line supports its claim.

### Finding: State's capability is not registered

`semantic-core-gate-adapter` is required for l9-state, and its precondition `capability_identity_is_registered` is unmet: the admitted `.github` `semantics/capabilities.yaml` has an empty `capabilities` list, while l9-state's topology names `l9.capability/state`. This is the only reason the State task is UNRESOLVED. The owner decided on 2026-12-26 not to register it globally; see Remaining.

## L9-SCU-OPERATIONAL-CONSUMPTION-01

That campaign merged as #2379 (`adf2f5926`) while this one was being published. An earlier version of this record said no trace of it existed. That was wrong: its open pull request was missed.

The two do different jobs and share no code:

| | SCU operational consumption | GAR |
|---|---|---|
| Question | Did the session call the vault or Topology before asking or rebuilding? | Does the architecture account for the admitted semantics? |
| Evidence | Calls and results in the host transcript (`ops/autonomy/capability_evidence.py`) | The decision's artifact, against obligations recomputed from the verified views |
| Shared rule | A recommendation, an installed tool or an attempt is not evidence | An activation, a file read or a statement is not evidence |

Both apply to a GAR session: the SCU hooks are registered once for every mode. A `topology_query.py find` they record shows a reuse search was made. GAR still needs an anchor in the owner's repository for an `existing_owner` element.

Open seam, for the SCU owner: `capability_evidence.py` does not classify a `validate_architecture_synthesis.py` run, so its report cannot count them. This branch does not edit that module.

| Provider | What GAR consumes | Seam | State |
|---|---|---|---|
| Foundation | Admitted domains, gar@2 | `ops/autonomy/architect_mode.py`, shared verifier | working |
| Compiler | Projection bundles | `tools/authority/produce_projection_bundle.py` | working |
| Conformance | contracts-conformance@2; an outside judgment of a report | AI-006 `report_ref` | domain working; no outside consumer of the report |
| State | Campaign and session record | `ops/autonomy/session_state.py`; the report's status and digests can be recorded as a note | working; GAR's run state is not stored there |
| Memory | Prior decisions and outcomes | `ops/memory`, `memory.write_agent` | working, advisory |
| CEG | Graph evidence for an alternative | `ops/autonomy/planner_ceg.py`, in open PR #2377 | not merged; GAR builds no client of its own |
| EIE | Enriched evidence | none found in this repository | dependency |
| Topology | Reuse search before new code | `ops/scripts/topology_query.py find`, checked by the SCU hooks | merged; advisory to the record |

GAR implements none of these providers. An answer from CEG or EIE is evidence for a record and never settles a precondition by itself.

## Concurrent work

- **#2377** (STRATEGIC-PLANNER-ACTIVATION-01) re-produces the same bundles. The generated files are byte-identical, and this branch uses that PR's text for the shared test note, so either can merge first.
- **#2379** has merged. The two generated skill registries it also changed were regenerated on this branch.
- **`.github` #469** (v3.64.0) merged on 2026-12-26 and changed sources several bundles select. #2392 re-produced those bundles.

## Remaining

| Obligation | Owner |
|---|---|
| Admit the owner's decision on the 34 selections: 27 carried, 7 removed ([matrix](DISPOSITION-MATRIX.md)) | Foundation release |
| Run the behaviour evals in fresh sessions, on new tasks: the recorded answers are on main | This campaign, approved 2026-12-26 |
| Record the owner's ruling that `capability_identity_is_registered` is met by a global registration or by the capability's declaration in its semantic owner's canonical source. The State task is judged again once it is admitted | Foundation release |
| Retire `architecture-intelligence@1` from GAR, after the first row | Foundation owner, then this repository |
