Brief-Kind: builder

## LANE
PHASE-F1-2: fix PHASE-AUDIT finding F1-2 (docs/campaigns/scu-2026-12/PHASE-AUDIT-lifecycle-boundary.md, merged in #124), the proof gate that sits too early. The finding, verbatim:

### F1-2 — `reference_closure` is refused outside a test-only opt-in

- **Check.** `_check_closure_opt_in` (`passes/projection.py:1107`) raises
  `UnknownSemanticOperator("the membership-closure selector operation is pending admission")` unless
  the caller is inside `pending_admission_membership_closure()` (`passes/projection.py:362`). Only
  tests and fixtures enter it (`passes/projection.py:323-326`;
  `tests/test_scu_p2_computed_closure.py:262`).
- **Phase.** Current: phase 2, refusing a compile because the operation is not admitted, which is
  phase-4 acceptance evidence. Correct: phase 2 may compile from candidate-only inputs if the output
  carries the candidate label. Admission of `l9.selector-model/global@2` (`Quantum-L9/.github#312`)
  belongs to phase 4.
- **Witness.** MISSING. No path outside tests can compile a candidate profile.
- **Reproduction.**
  `python -m pytest -q -p no:cacheprovider tests/test_scu_p2_computed_closure.py::test_operation_is_refused_outside_the_pending_admission_switch`
  passes on main.
- **Minimal fix (compiler).** Expose the existing opt-in as an explicit, named request field or CLI
  flag, as A3's `--pending-admission-gate` does (`passes/pattern_port_obligations.py:540`). Output
  produced under it keeps `pending_admission: MEMBERSHIP_CLOSURE_PENDING_ADMISSION`
  (`passes/projection.py:1113,1254`) and never claims admitted status. Admission itself stays with the
  Foundation.


Master condition: acceptance must stay refused where it is refused today. This is the proof-gate-too-early fix, not a relaxation. Expose the existing opt-in as an explicit, named request field or CLI flag. The default stays as today, with no behavior change for callers who do not opt in. The opt-in is recorded in the receipt and provenance, so that a consumer can see that reference_closure was requested. Admission and acceptance still require their existing evidence.

## WRITE PATHS
- `src/l9_semantic_compiler/passes/projection.py`, `src/l9_semantic_compiler/cli.py`, plus the request schema or model file that carries the field (only the lines needed)
- the existing reference_closure tests, plus at most one new test file
- `docs/campaigns/scu-2026-12/PHASE-F1-2.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/PHASE-F1-2.spec.md`
- A caller outside tests can request reference_closure through a named, documented field or flag, and a test shows it works without any test-only hook.
- Without the opt-in, behavior is byte-identical to main. A test shows this.
- The receipt and provenance record the opt-in.
- No acceptance, admission or final_conformance requirement is relaxed. The spec lists them and shows each is unchanged.

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only (attach with add_repo push, clone and register_repo_root if it is not already attached). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance. Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, new ProductKinds or IR families. No compiler-local semantics invented to fill a Foundation gap. Never weaken a normative constraint or a test's intent. Any needed .github successor is a CTO-QUESTION naming the record and its evidence.

## PUBLISH
Base: origin/main. Commit with explicit pathspecs and publish with `PR_REMEDIATE=0 l9 pr` from the compiler checkout. One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. The independent auditor may commit failing tests to your PR; treat them as evidence.

## DECISIONS
D1–D7 are unchanged from your earlier briefs. Operator principle (2026-12-06): lawful compilation first, independent proof second, acceptance last. Master CTO approval (2026-12-06T22:13Z): PHASE-AUDIT fix lanes approved, each independently audited.
