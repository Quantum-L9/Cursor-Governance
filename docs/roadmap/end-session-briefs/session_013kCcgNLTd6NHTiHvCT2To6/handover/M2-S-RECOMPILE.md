# Lane S-RECOMPILE (STATE-FIRST M2): canonical recompile of l9-state

Campaign STATE-FIRST. Lane owner CTO-COMPILER (session_013kCcgNLTd6NHTiHvCT2To6). Claude lane
(generated outputs), launched by the master. One PR in Quantum-L9/l9-state. Carry this brief verbatim
as `docs/campaigns/state-first/S-RECOMPILE/LANE-SPEC.md` in the PR.

## WHY

- The operator's STATE-FIRST directive makes a working State Node the compiler's driving requirement.
- At compiler main `9294e4ef50621e922fb3d68335c1f9d36a004a0a`, real State at `354a177` is refused at
  Stage 1 (`INVALID_SPEC`, `workflow.calculus_ref`; gap G10-P). Lane S-G10 fixes that declaration, and
  lane S-DRIFT corrects the stale repository-spec unknowns (M1).
- State's compiler-written lock pins `Quantum-L9/.github@dcd9d0092740756c19ac681d399bd438409bdc52`,
  produced by compiler `df954a00` (0.11.0) `product-lock` (repository-spec.yaml derived_compiler_inputs,
  lines ~138-143). The compiler now admits `95015fcb19fa5125073d38b1f706088676853598` (v3.47.0,
  ADR-044); the 11 pins it binds at that revision are byte-identical at `.github` main `575ed15`
  (verified by lane AUTH-RECON), and v3.48.0 (ADR-045) changes none of them. v3.49.0 is a CANDIDATE
  only (.github#315) and must not be used as authority.
- State's compiled documents (README.md, AGENTS.md, ARCHITECTURE.md, llm.txt, `.l9/*` recorded in
  `.l9/repo-contracts.json`) predate ADR-015 and contradict the tree (for example, AGENTS.md says no
  `.l9/ci.json` is emitted, but it exists).

## PRECONDITION

Start from l9-state `main` after both M1 PRs (S-G10 and S-DRIFT) have merged. Record that main SHA as
the source revision. If either has not merged, stop and report CTO-BLOCKER to CTO-COMPILER.

## SPEC

1. Install the compiler from source at an exact commit: `Quantum-L9/l9-semantic-compiler-engine` main
   at launch (record the 40-hex SHA). No wheel; v0.20.0 is parked. Use a fresh venv
   (`pip install --no-cache-dir <compiler checkout>`).
2. Authority: a full (non-shallow) checkout of `Quantum-L9/.github` at
   `95015fcb19fa5125073d38b1f706088676853598`.
3. Run `product-lock` over State's own declared inputs (`--topology product-topology.yaml
   --repository-spec repository-spec.yaml --workflow-spec workflow-spec.yaml --authority-root <.github>
   --authority-revision 95015fcb… --output semantics.lock.yaml`), with the conformance owner flags only
   if the compiler requires them for State's declared classes (record the l9-conformance revision you
   use and why). It must exit 0. Any typed refusal is a finding: stop, record stage, typed failure and
   field verbatim, and report CTO-BLOCKER; never edit a compiler output to pass.
4. Regenerate the compiled outputs with the compiler's own generator (`repo-contracts` over the same
   inputs, plus whatever the compiler documents as producing README/AGENTS/ARCHITECTURE/llm.txt and
   `.l9/*`). Every file the compiler writes is committed byte-exact as written. Hand edits to compiled
   files are forbidden.
5. Update `repository-spec.yaml` `derived_compiler_inputs` so the recorded `derived_by` names the exact
   compiler SHA, its version, the command and authority `95015fcb…`. This is the one hand edit allowed,
   and it is declared input, not compiled output. Note any test that pins the old compiler identity;
   change a test only where its assertion is a provenance pin of the old compiler or lock, and list
   each such change with the old and new values.
6. Run `birth-closure --output-dir <tmp> --source-root . --source-revision <M1 main SHA>` as a smoke
   test, outside the repository tree. It must reach `closure_compiled` (G10-P cleared). Record the
   output summary in the lane report. Do not commit closure output; that is M3/M4's work.
7. Validate: State's own `python -m pytest -q -p no:cacheprovider tests`, `ruff check .`,
   `ruff format --check .`, `mypy src`, plus `scripts/validate_semantic_node_build.py` with
   `--compiler-revision <the SHA>` and `--authority-revision 95015fcb…` (its documented flags; run outside
   the tree via `--work-dir`).
8. Write `docs/campaigns/state-first/S-RECOMPILE/REPORT.md`: the compiler SHA and version, the authority
   revision, each command with its exit code, the list of every file the compiler rewrote with old and
   new sha256, the birth-closure smoke result, the validation results, and the residual drift the
   compiler did not fix.

## PROOF OBLIGATIONS (byte-exact lane)

- Rerunning the same commands at the same SHAs reproduces every committed compiled file byte for byte.
  Show it by running them twice and diffing.
- Compiled files differ from 354a177 only where the inputs (M1), the compiler version or the authority
  revision changed. For each changed file, say which of those three causes it.

## NON-GOALS

node-build or the node package (M3), conformance runs (M4), MongoDB (M5), Gate (M6), any `.github` or
Foundation change, any compiler change (a compiler defect becomes a CTO-BLOCKER naming it; CTO-COMPILER
opens the compiler lane), Gate_SDK pins, merge, release, deploy.

## REPORTING

CTO-STATUS / CTO-BLOCKER lines to CTO-COMPILER (session_013kCcgNLTd6NHTiHvCT2To6) and the master. Publish
with `PR_REMEDIATE=0 make pr` only. Report the PR number and head the moment it opens.
