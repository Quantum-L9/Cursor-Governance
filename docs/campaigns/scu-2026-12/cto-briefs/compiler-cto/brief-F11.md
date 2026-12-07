Brief-Kind: builder

## LANE
PHASE-F1-1: fix PHASE-AUDIT finding F1-1 (docs/campaigns/scu-2026-12/PHASE-AUDIT-lifecycle-boundary.md, merged in #124), the proof gate that sits too early. The finding, verbatim:

### F1-1 — Stage 8/12 conformance compilation blocks the build

- **Check.** `compile_conformance_stages` (`src/l9_semantic_compiler/passes/conformance.py:110-130`)
  is called from `compile_product`. When the lock pins the fixture-IR and conformance-IR schemas and
  the RepositorySpec declares fixture files, it always returns `refused` with
  `fixture_lowering_unavailable_until_fixture_ir_schema_bytes_are_bound`. It also sets the gate checks
  `fixture_ir_valid: false` and `conformance_ir_valid: false`.
- **Effect.** `compile_product` merges those checks into `resolved_manifest_gate`
  (`product/compiler.py:2696-2700`), so the manifest is not `resolved`. `manifest_gate_failures`
  (`passes/implementation.py:361-407`) then refuses `implementation-build` and `node-build` on any
  failing gate other than the unknowns gate.
- **Phase.** Current: 2, gating the product build. Correct: the fixture and conformance IR is
  phase-3 apparatus. Its failure belongs to `final_conformance`, a post-build stage the compiler
  already names (`passes/implementation.py:278`). It is not a precondition of compiling or realizing
  the product.
- **Witness.** MISSING. Nothing about the product is wrong; the compiler's own conformance lowering
  is unavailable on this path, even though `birth-closure` lowers Stage 8/12 through
  `l9.binding/conformance-closure@1`.
- **Reproduction.**
  `python -m pytest -q -p no:cacheprovider tests/test_conformance_stages.py::test_declared_fixtures_that_cannot_be_lowered_are_refused_and_gate_fails`
  passes on main. It asserts `build.resolved is False` with
  `resolved_manifest_gate:fixture_ir_valid` and `:conformance_ir_valid` in `unresolved`
  (`tests/test_conformance_stages.py:73-86`).
- **Minimal fix (compiler).** Treat `fixture_ir_valid` and `conformance_ir_valid` as post-build gates:
  - Keep recording them in the manifest's `conformance.compilation`.
  - Exclude them from the build refusal in `manifest_gate_failures`, the same way the unknowns gate is
    staged.
  - Keep them blocking at `final_conformance` and admission.

  Leave `resolved` unchanged as the admission rule, as `manifest_gate_failures` already documents
  (`passes/implementation.py:362-367`).


Master condition: acceptance must stay refused. This is the proof-gate-too-early fix, not a relaxation. The build and realization may proceed. fixture_ir_valid and conformance_ir_valid still block final_conformance and admission, and `resolved` stays false while they fail. Update tests/test_conformance_stages.py so that it asserts both: the build proceeds, and acceptance, admission and final_conformance stay refused with those two gates named. Do not delete the refusal assertion; move it to the acceptance boundary.

## WRITE PATHS
- `src/l9_semantic_compiler/passes/implementation.py`, `src/l9_semantic_compiler/passes/conformance.py`, `src/l9_semantic_compiler/product/compiler.py` (only the lines needed)
- `tests/test_conformance_stages.py`, plus at most one new test file
- `docs/campaigns/scu-2026-12/PHASE-F1-1.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/PHASE-F1-1.spec.md`
- With fixture lowering unavailable, implementation-build and node-build are no longer refused on fixture_ir_valid or conformance_ir_valid. A test shows this.
- The same case still yields resolved false, and refusal at final_conformance and admission, naming both gates. A test shows this, and no assertion about acceptance is weakened.
- Every other gate in manifest_gate_failures still refuses the build exactly as before. A test covers at least one other gate.
- The spec states which phase each gate is in before and after the fix.

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only (attach with add_repo push, clone and register_repo_root if it is not already attached). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance. Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, new ProductKinds or IR families. No compiler-local semantics invented to fill a Foundation gap. Never weaken a normative constraint or a test's intent. Any needed .github successor is a CTO-QUESTION naming the record and its evidence.

## PUBLISH
Base: origin/main. Commit with explicit pathspecs and publish with `PR_REMEDIATE=0 l9 pr` from the compiler checkout. One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. The independent auditor may commit failing tests to your PR; treat them as evidence.

## DECISIONS
D1–D7 are unchanged from your earlier briefs. Operator principle (2026-12-06): lawful compilation first, independent proof second, acceptance last. Master CTO approval (2026-12-06T22:13Z): PHASE-AUDIT fix lanes approved, each independently audited.
