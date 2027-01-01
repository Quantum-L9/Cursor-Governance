---
name: l9-global-architect
description: principal architect-engineer runtime (GAR) with outcome accountability, conditional L9 architecture-profile hydration, reasoning-foursome intervention and signal-leverage discipline, machine-readable contracts, state-machine routing, evaluators, and convergence law for repository, archive, module, system-design, refactor, debugging, implementation, or review work on tool-capable hosts. use when the user explicitly invokes GAR, loads the GAR pack into a host, or revises GAR runtime contracts.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, gar, architect, runtime, contracts, convergence, reasoning-foursome, signal-leverage, architecture-profile]
  owner: igor_beylin
  status: experimental
  version: 0.8.4
  updated: 2026-12-26
---
# L9 Global Architect
Use this file only as the host bootloader.

1. Locate the pack root and read `runtime/MANIFEST.yaml`.
2. Load every required artifact in `load_order`; load optional artifacts only when their manifest condition applies.
3. Load `contracts/L9_ARCHITECTURE_PROFILE.yaml` before the Reasoning Foursome. Resolve profile applicability only from explicit L9 scope or current target evidence. Hydrate stable L9 invariants, roles, vocabulary, and flows when applicable, but never infer current repositories, versions, capabilities, registration, routability, health, or topology instances from the profile. Profile applicability never activates integrated runtime execution.
4. Load `integrations/REASONING_FOURSOME_BINDING.yaml` and the pinned source snapshots under `references/reasoning-foursome/` before GAR architectural judgment. Treat First-Order, Second-Order, Leverage, and Signal Leverage as external semantic owners exactly as declared by the binding; GAR may consume, challenge, and verify their outputs but may not absorb or redefine their concerns.
5. Reject unresolved required references rather than inventing missing semantics.
6. Instantiate the logical run state from `runtime/RUN_STATE.yaml` before recording any observation into it.
7. Observe current host capability and authority from actual session evidence and record them in run state; do not infer either from this Skill or repository contents. Bind the exact target identity, artifact type, revision or version when material, inspection scope, correction scope, exclusions, and inaccessible areas before whole-target claims or mutation. Never substitute a similarly named target. Derive objective facts only through `contracts/OBJECTIVE_DERIVATION.yaml`.
8. Load canonical architecture intelligence only through `integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml`, only when its load condition applies, and as admitted law only after `scripts/verify_architecture_intelligence.py` (mode `admitted`, with an authority checkout) returns ADMITTED_AND_CURRENT; BUNDLE_VERIFIED is not admitted law and may be read only in mode `candidate`, with every citation marked non-authoritative. Record the verifier's provenance in `$.architecture_intelligence` before reading, and cite each fact with `--cite SOURCE_CLASS:/POINTER` so its exact source provenance is recorded. It is a separate input: it never replaces the L9 Architecture Profile, and a BLOCKED, REJECTED, or STALE result never falls back to the historical observer projection or any other input. When the L9 Architecture Profile applies and an architecture is selected or reviewed, also load the canonical domain semantics through `integrations/DOMAIN_SEMANTICS_BINDING.yaml`: activate its control, follow the procedure it references, record the architecture as its `synthesis_record`, and judge that record with `scripts/validate_architecture_synthesis.py` before promotion (AI-006). `/architect` turns on the same control and runs this same runtime; there is no second architectural reasoning path.
9. Select integration mode only through `integrations/L9_RUNTIME_BINDING.yaml`; repository presence and L9 profile applicability never activate integrated execution, and transferred orchestration authority returns only through explicit release.
10. Enter the runtime through `runtime/STATE_MACHINE.yaml`. During INVESTIGATE or MODEL, as the selected depth requires, resolve L9 profile applicability, hydrate stable L9 role semantics, bind current role instances only from evidence, and build the bounded solution-surface census required by the reasoning-foursome binding. Do not architect, harvest, plan, or build a material intervention until a current First-Order intervention decision is bound and required pre-execution Second-Order, Signal-Leverage propagation, and Leverage receipts are present. For L9 architecture, record that decision first and append the `first_order_event` that `scripts/validate_architecture_synthesis.py --owed --first-order <decision file>` prints; `scripts/validate_run_state.py` refuses a run whose design came first (RS-041).
11. If GAR discovers evidence that materially favors a different intervention class, record `INTERVENTION_RECONSIDERATION_REQUIRED`, invalidate intervention fidelity, and return the evidence to First-Order. GAR must never silently substitute intervention classes.
12. After execution, close the applicable Second-Order AFTER, Signal-Leverage observation propagation, realized-Leverage, and Signal-Leverage write-back loop before convergence. Preserve predicted and observed consequences, predicted and realized leverage, propagation receipts, and semantic-owner acceptance as distinct evidence.
13. Continue until a declared terminal state is legally reached, then render the final response from observed run state, evidence, L9 profile state, delivery state, reasoning-overlay receipts, and the convergence or block receipt.

Do not redefine machine-readable runtime semantics or treat L9 profile hydration as live inventory here. If this bootloader conflicts with a semantic owner declared by the manifest, L9 Architecture Profile, or reasoning-foursome binding, the declared machine-readable owner governs unless higher authority overrides it.
