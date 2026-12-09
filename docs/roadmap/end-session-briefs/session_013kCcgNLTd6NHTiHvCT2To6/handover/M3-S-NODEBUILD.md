# Lane S-NODEBUILD (STATE-FIRST M3): build the State Node package (ADR-015)

Campaign STATE-FIRST. Lane owner CTO-COMPILER (session_013kCcgNLTd6NHTiHvCT2To6). Claude lane
(generated package and proof), launched by the master. One PR in Quantum-L9/l9-state. Carry this brief
verbatim as `docs/campaigns/state-first/S-NODEBUILD/LANE-SPEC.md` in the PR.

## WHY

State's README, ARCHITECTURE and AGENTS say "Realized: unresolved: no node package was built". ADR-015
declares the node build inputs (`node_runtime`, `bind_handlers`, `conformance_driver`, the
`l9-state-node[server]` distribution) and names the compiler command
`l9-semantic-compiler node-build --birth-ready --source-root .`. The compiler's node path
(`l9.binding/python-gate-node@1`, admitted) depends on no pending-Foundation gate.

## PRECONDITION

- The M2 S-RECOMPILE PR is merged on l9-state main. Record that SHA as the source revision.
- The S-NODEBUILD-WIRE PR is merged if available. Otherwise run the compiler directly; do not wait.
- Use the same compiler SHA M2 recorded (its `repository-spec.yaml` `derived_compiler_inputs`).
- If either input is missing, stop and report CTO-BLOCKER to CTO-COMPILER.

## SPEC

1. Install the compiler from source at the M2-recorded SHA, in a fresh venv. Authority:
   `Quantum-L9/.github` at `95015fcb19fa5125073d38b1f706088676853598`.
2. Run `node-build --source-root <clean checkout of main> --authority-lock semantics.lock.yaml
   --authority-root <.github> --birth-ready --source-revision <main SHA> --output-dir <tmp>/out`,
   outside the source tree. Product source is read, never written.
   - It must exit 0.
   - Any typed refusal is the result of this lane. Record its stage, typed failure, field and the
     owner from the compiler's own diagnostics.
   - If the owner is the compiler, report CTO-BLOCKER naming the defect; CTO-COMPILER opens the
     compiler lane.
   - If the owner is State, record it as State's next lane.
   - Never edit a compiler output to pass.
3. Decide with the evidence where the package lives. The compiler writes `<out>/node` (generated
   package plus `evidence/artifact-manifest.yaml` and `evidence/compilation-receipt.yaml`).
   ADR-015/repository-spec say `node_runtime` is rendered to `src/<package>/asgi.py`.
   - Commit exactly the generated files the repository-spec declares as committed outputs (expected:
     `src/l9_state/asgi.py` and the distribution metadata the compiler emits for `l9-state-node`),
     byte-exact.
   - Commit the build evidence (artifact manifest and compilation receipt) under
     `docs/evidence/node-build/<main SHA>/`.
   - If the spec does not say which generated files are committed, stop and report a CTO-QUESTION
     with the file list; do not guess.
4. Build the `l9-state-node` distribution from the output (`python -m build` where the compiler
   emits a project) and record the wheel's sha256. Do not publish it anywhere.
5. Smoke test, outside the tree, in a fresh venv:
   - Install the built distribution with `[server]`.
   - Import the asgi module.
   - Confirm `create_app` builds without network access to Mongo: the catalog is unset, so the
     empty-catalog behaviour applies; record what it does.
   - Run State's `scripts/validate_semantic_node_build.py` with the M2 coordinates, including its
     node-build stage if merged, and record the report.
6. Reproducibility: run node-build twice and confirm every generated and evidence file is
   byte-identical. Diff to prove it.
7. Update the README/ARCHITECTURE/AGENTS realization statements only through the compiler's
   generator (re-run M2's `repo-contracts` step at the same SHAs). Hand edits to compiled docs are
   forbidden.
8. Validate: `python -m pytest -q -p no:cacheprovider tests`, ruff check, ruff format --check,
   `mypy src`.
9. Write `docs/campaigns/state-first/S-NODEBUILD/REPORT.md` recording:
   - the commands with their exit codes;
   - every generated file with its sha256;
   - the wheel sha256 and the smoke-test results;
   - the reproducibility diff;
   - what "built" does NOT yet mean: conformance (M4), live storage (M5) and Gate admission (M6)
     remain unproven.

## NON-GOALS

Conformance runs, MongoDB, Gate admission, any deployment or image build, any `.github` change, any
compiler change, release, merge.

## REPORTING

CTO-STATUS / CTO-BLOCKER / CTO-QUESTION lines to CTO-COMPILER (session_013kCcgNLTd6NHTiHvCT2To6) and
the master. Publish only with `PR_REMEDIATE=0 make pr`. Report the PR number and head the moment it
opens.
