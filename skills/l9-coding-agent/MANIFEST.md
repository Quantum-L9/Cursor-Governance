# L9 Coding Agent Manifest

**Release:** 1.4.5  
**Runtime identity:** `l9-coding-agent`  
**Distribution shape:** root `SKILL.md`, no wrapper directory

## Composition law

`SKILL.md` routes to `runtime/BOOTSTRAP.yaml`. The bootstrap loads only the current execution concern. `runtime/MANIFEST.yaml` owns machine-readable composition and semantic-owner mapping. Root operator and exemplary-intelligence artifacts are package-only unless the skill is being maintained, validated, promoted, or packaged.

## File inventory

- `CHANGELOG.md`
- `MANIFEST.md`
- `README.md`
- `RUNBOOK.md`
- `SKILL.md`
- `VALIDATION.md`
- `agents/openai.yaml`
- `catalogs/KILL_PATTERNS.yaml`
- `catalogs/REASON_CODES.yaml`
- `contracts/AUTHORITY_AND_BOUNDARIES.yaml`
- `contracts/CONVERGENCE.yaml`
- `contracts/EXECUTION_CONTRACT.yaml`
- `contracts/IMPLEMENTATION_INTEGRITY.yaml`
- `contracts/VALIDATION_AND_EVIDENCE.yaml`
- `evals/BEHAVIOR_CONFORMANCE.yaml`
- `expertise_model.yaml`
- `integrations/GAR_HANDOFF.yaml`
- `integrations/L9_RUNTIME_BINDING.yaml`
- `kernels/CODING_KERNEL.yaml`
- `references/smart_exemplary_spec.yaml`
- `runtime/BOOTSTRAP.yaml`
- `runtime/MANIFEST.yaml`
- `runtime/RUN_STATE.yaml`
- `runtime/STATE_MACHINE.yaml`
- `schemas/execution-contract.schema.json`
- `schemas/execution-receipt.schema.json`
- `scripts/admission_evidence.py`
- `scripts/selector_parity.json`
- `scripts/validate_execution_contract.py`
- `scripts/validate_lazy_bootstrap.py`
- `scripts/validate_runtime_alignment.py`
- `scripts/verify_canonical_binding.py`
- `skill_intelligence_report.yaml`
- `tests/fixtures/selector_evaluator/SOURCE.json`
- `tests/fixtures/selector_evaluator/check_admission_closure.py.fixture`
- `tests/test_coding_agent_canonical_binding.py`
- `tests/test_selection_currency.py`
- `tests/test_selection_partition.py`

## Ownership notes

- Runtime semantics live under `runtime/`, `contracts/`, `kernels/`, `catalogs/`, and `integrations/`.
- Schemas and their runtime validators load only when structured contract/receipt validation is material.
- `expertise_model.yaml`, `skill_intelligence_report.yaml`, `references/smart_exemplary_spec.yaml`, evals, and operator docs do not govern ordinary coding execution.
- `integrations/L9_RUNTIME_BINDING.yaml` owns the canonical-invariant consumer procedure only; `Quantum-L9/.github` owns the invariants, profile, schemas, and invalidation law it references. A producer emits the projection and the consumer repository commits it as a replay-attested bundle (`Quantum-L9/.github` ADR-021); this pack never produces one.
- `tests/test_coding_agent_canonical_binding.py` is package validation evidence for the verifier, run against a synthetic authority repository; it never loads during coding work.
- `agents/openai.yaml` is retained intentionally because this release targets ChatGPT as one supported installation surface.
