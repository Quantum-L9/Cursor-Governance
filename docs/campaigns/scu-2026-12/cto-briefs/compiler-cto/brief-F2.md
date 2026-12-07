Brief-Kind: builder

## LANE
PHASE-F2: fix PHASE-AUDIT findings F2-1 to F2-4 together (docs/campaigns/scu-2026-12/PHASE-AUDIT-lifecycle-boundary.md, merged in #124). Each is a "declaration as proof" claim. The findings, verbatim:

### F2-1 — Projection receipts call the producer's own re-check "independent"

- **Check.** `_deliver` (`engine/compiler.py:377-420`) writes the artifact, re-verifies it in the same
  process (`verify(load_artifact_file(path))`), and records
  `"verification_mode": "independent_reresolution_from_governing_authority"`
  (`engine/compiler.py:410`) in the compilation receipt's `verification_basis`.
- **Phase.** Current: a phase-3 independence claim inside a phase-2 receipt. Correct: phase 2,
  producer self-check. The independent path already exists: `verify-projection`
  (`passes/projection.py:1537` `verify_projection_artifact`; `cli.py:1187-1201`) can be run by a
  non-producer.
- **Witness.** The claimed independence is MISSING: the producer, process and run are the same. The
  Foundation receipt family `l9.receipt/compilation@1` defines the receipt as evidence of an
  operation that "does not admit compiler output" (`.github:semantics/receipt_catalog.yaml:152-173`).
  The independence wording is the compiler's own.
- **Reproduction.** Any projection run: `tests/test_scu_p2_computed_closure.py:380-392` reads
  `receipt["verification_basis"]`, and `verification_mode` is set unconditionally at
  `engine/compiler.py:410`.
- **Minimal fix (compiler).** Rename the value to `producer_reresolution_from_governing_authority`,
  and name `verify-projection` as the independent check. This changes receipt bytes, so it goes in a
  separate lane that regenerates the affected receipts and goldens.

### F2-2 — `semantic_equivalence: PASS` compares output with a producer-derived reference

- **Check.**
  - P13 `reference_interpretation` (`engine/compiler.py:1290-1304`) takes as its reference the
    pipeline's own target-IR payloads when an output projection is declared, otherwise
    `reference_interpret(sir)`. Both come from the same compiler.
  - P15 (`engine/compiler.py:1331-1340`, `passes/equivalence.py:109-200`) compares the observed
    output with that reference.
  - The receipt records `semantic_equivalence` with `result: "pass"` (`engine/compiler.py:1342-1365`).
  - A test name calls this "proven end to end"
    (`tests/test_acceptance_l9_state.py:292-301`, asserting `semantic_equivalence.result == "PASS"`).
- **Phase.** Current: a "PASS" equivalence claim with no independent reference. Correct: phase 2,
  producer self-consistency (render and observe agree). Independent semantic verification is phase 3
  (an external conformance receipt).
- **Witness.** MISSING. The reference is derived by the producer, and with an output projection it is
  circular: the expectation is the target IR that was rendered.
- **Reproduction.**
  `python -m pytest -q -p no:cacheprovider tests/test_acceptance_l9_state.py::test_l9_state_consumer_path_is_proven_end_to_end_through_the_cli`
  (a slow module, in `REPO_TEST_SLOW`).
- **Minimal fix (compiler).** In `verification_basis.semantic_equivalence`, record
  `reference_source` (`producer_target_ir` or `producer_reference_interpreter`) and
  `independence: producer_self_check`. Keep `result` as the self-consistency verdict. This changes
  receipt bytes, so it needs a separate lane that regenerates receipts and goldens.

### F2-3 — A4 `SATISFIED` rests only on declarations

- **Check.** `resolve_binding_satisfaction` (`passes/obligation_binding_satisfaction.py:333-341`)
  marks an obligation `SATISFIED` when an applicable binding declares its token
  (`reason: applicable_binding_declares_the_obligation_token`). It marks a `forbidden_surface`
  `SATISFIED` when the topology lists it under a forbidden key
  (`passes/obligation_binding_satisfaction.py:231`).
- **Phase.** Current: a satisfaction claim from phase-1/2 declarations. Correct: phase 2, "declared
  by an applicable binding" or "declared absent". Satisfaction of a realized artifact is phase 3.
- **Witness.** MISSING. Nothing observes a realized artifact. The output is behind the A3
  pending-admission gate, which limits but does not remove the overclaim.
- **Reproduction.**
  `python -m pytest -q -p no:cacheprovider tests/test_scu_a4_obligation_binding_satisfaction.py::test_witness_statuses_match_the_hand_derived_expectations`
  (State `role:gate_sdk` is `SATISFIED` from `python-gate-node@1 target.transport_technology`).
- **Minimal fix (compiler).** Rename the status to `DECLARED` (keeping `UNSATISFIED` and `UNRESOLVED`),
  or add `evidence_class: declaration` and `realization_witness: MISSING` to every record. A phase-3
  consumer then binds an independent receipt before anything is called satisfied.

### F2-4 — The no-change compile reports `validation: pass` without validating

- **Check.** When the prior receipt matches, `_compile_impl` takes the no-change branch
  (`engine/compiler.py:1174-1200`). It emits a P16 receipt with `operation: "validation"`,
  `result="pass"` and `verification: {no_change: "pass", outputs_current: True}`
  (`engine/compiler.py:1182-1197`). P12–P15 do not run on this path.
- **What is witnessed.**
  - `validate_receipt_document` (`engine/receipts.py:66-104`) checks the prior receipt's schema,
    type, subject, self-digest and producer name.
  - `plan_incremental` (`engine/incremental.py:130-193`) checks the input digests and the
    verification fingerprint. It also checks that every output's current bytes equal the freshly
    rendered content (`engine/incremental.py:172-181`).
  - The byte-currency claim, `no_change`, is therefore witnessed.
- **What is not witnessed.** Neither function reads the prior receipt's `result`. The receipt
  digest is an unkeyed content digest (`engine/receipts.py:92-98`), so any caller can rewrite it.
- **Phase.**
  - Current: a validation `pass` inherited from a prior receipt whose own verdict is never read.
  - Correct: phase 2, "outputs current with respect to a prior receipt". The validation verdict can
    at most be the prior receipt's, which for a full compile is itself F2-2's producer
    self-consistency.
- **Witness.** MISSING for the `result`. Present (byte equality) for `no_change`.
- **Reproduction.** Run from the compiler checkout with `tests` on the path. It prints
  `second: no_change validation pass` on main `064cbf9`.

  ```python
  import sys
  import tempfile
  from dataclasses import asdict
  from pathlib import Path

  import yaml

  sys.path.insert(0, "tests")
  from test_compile import _req

  from l9_semantic_compiler.engine.canonical import digest
  from l9_semantic_compiler.engine.compiler import SemanticCompiler
  from l9_semantic_compiler.engine.registry import SemanticRegistry

  tmp = Path(tempfile.mkdtemp())
  compiler = SemanticCompiler()
  first = compiler.compile(_req(tmp), registry=SemanticRegistry())
  prior = asdict(first.receipt)
  prior["result"] = "fail"
  prior["receipt_digest"] = digest(
      {k: v for k, v in prior.items() if k != "receipt_digest"}
  )
  path = tmp / "receipt.yaml"
  path.write_text(yaml.safe_dump(prior, sort_keys=True))
  second = compiler.compile(_req(tmp, str(path)), registry=SemanticRegistry())
  print("second:", second.status, second.receipt.operation, second.receipt.result)
  ```

- **Minimal fix (compiler).** In `plan_incremental`, or before it is called, reuse only when the prior
  receipt records `result: "pass"`. Otherwise fall through to the full compile, reporting the reason
  `prior_receipt_not_pass`.
  - This changes no receipt bytes for any prior receipt that passed.
  - Naming the inherited verdict (`validation_inherited_from: <prior receipt digest>`) would change
    receipt bytes, so it belongs with F2-2's receipt lane.


Master pinned-string condition (binding): before changing any receipt or status value, grep every consumer in the constellation for the old value: Quantum-L9/l9-semantic-compiler-engine, Quantum-L9/Cursor-Governance, Quantum-L9/.github (use the read-only authority checkout), Quantum-L9/l9-conformance, Quantum-L9/l9-state and Quantum-L9/l9-gate-sdk. Use gh api search/code with repo:, plus local greps where a checkout exists. Record every command and every hit in the spec. For each hit, either change the consumer in the same coordinated change (a repository outside the compiler is a CTO-QUESTION first), or keep the old value readable and record a successor. A hit in .github means STOP and write CTO-QUESTION: .github work only runs in an operator-started session. The auditor will check this grep.

## WRITE PATHS
- compiler source files named in the four findings (only the lines needed)
- their tests, plus at most one new test file
- `docs/campaigns/scu-2026-12/PHASE-F2.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/PHASE-F2.spec.md`
- F2-1: projection receipts no longer call the producer re-check "independent". The new value is as proposed, or a recorded successor.
- F2-2: semantic_equivalence records that its basis is producer-derived.
- F2-3: A4 status for declaration-only satisfaction is DECLARED, or the old value is kept readable with a successor.
- F2-4: a no-change compile reuses only when the prior receipt verdict is pass, reads that verdict, and names the inheritance.
- Each item has a test.
- The consumer grep is recorded in full, with commands, hits and the disposition of each hit.
- No verdict is relaxed. Only claims are renamed or made accurate, and the F2-4 reuse is narrowed.

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only (attach with add_repo push, clone and register_repo_root if it is not already attached). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance. Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, new ProductKinds or IR families. No compiler-local semantics invented to fill a Foundation gap. Never weaken a normative constraint or a test's intent. Any needed .github successor is a CTO-QUESTION naming the record and its evidence.

## PUBLISH
Base: origin/main. Commit with explicit pathspecs and publish with `PR_REMEDIATE=0 l9 pr` from the compiler checkout. One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. The independent auditor may commit failing tests to your PR; treat them as evidence.

## DECISIONS
D1–D7 are unchanged from your earlier briefs. Operator principle (2026-12-06): lawful compilation first, independent proof second, acceptance last. Master CTO approval (2026-12-06T22:13Z): PHASE-AUDIT fix lanes approved, each independently audited.
