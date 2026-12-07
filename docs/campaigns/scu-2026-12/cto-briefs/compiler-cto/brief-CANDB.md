Brief-Kind: builder

## LANE
CAND-B, a candidate-only compiler qualification run for Quantum-L9/.github#316 at 6567e7a (resolve it to the full sha; it carries #305, stacked on #315). It is Foundation phase-3 evidence, needed before admission. Master CTO directive, 2026-12-06T22:19Z.
Using the compiler at current origin/main of Quantum-L9/l9-semantic-compiler-engine, produce the implementation-ir v2 emission (l9.implementation-ir/v2) for the Cog W2 witness: compiler commit fea45a69, docs/evidence/cog-rebirth-01/W2/run1/product/product-topology.yaml lines 154-157. The run must prove two things:
(1) exact preservation of public_programmatic_surfaces {id, capability_ref, contract_ref} from the topology into the v2 IR;
(2) @1 consumers are unchanged: the l9.implementation-ir/v1 emission for the same input is byte-identical to compiler main without the candidate.
Read the authority at exactly that head: fetch refs/pull/316/head read-only into a scratch copy of the authority checkout, or use git archive. Never push, branch or open anything on .github.
The run is UNPUBLISHED: work on a local branch named cand/gh316-6567e7a, with no PR and no push.
If #316's head moves, re-pin and rerun.
Deliverable is a receipt with:
- the authority head
- the compiler commit
- the sha256 of the v2 IR and of the v1 IR, with and without the candidate
- a field-by-field preservation table for every public_programmatic_surface
- the exact reproduction command
- a verdict
Store it as a tarball in your scratchpad and record its sha256. Then write CTO-STATUS: CAND-B receipt <path> <sha256> <verdict>.
If the current compiler cannot emit l9.implementation-ir/v2, write a CTO-QUESTION naming the missing capability. Do not add compiler-local semantics.

## WRITE PATHS
- none in any repository: a local unpublished compiler branch and your scratchpad only

## SPEC
- `CAND-B.receipt.md` (written to your scratchpad and never committed)
- the authority head matches #316's live head at run time
- the v2 IR is emitted for the W2 witness, with an exact field-by-field match for every {id, capability_ref, contract_ref}
- the v1 IR is byte-identical with and without the candidate authority
- running the run twice gives byte-identical digests

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only (attach with add_repo push, clone and register_repo_root if it is not already attached). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance. Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, new ProductKinds or IR families. No compiler-local semantics invented to fill a Foundation gap. Never weaken a normative constraint or a test's intent. Any needed .github successor is a CTO-QUESTION naming the record and its evidence.

## PUBLISH
Base: origin/main. Commit with explicit pathspecs and publish with `PR_REMEDIATE=0 l9 pr` from the compiler checkout. One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. The independent auditor may commit failing tests to your PR; treat them as evidence.

## DECISIONS
D1–D7 are unchanged from your earlier briefs. Operator principle (2026-12-06): lawful compilation first, independent proof second, acceptance last. Master CTO approval (2026-12-06T22:13Z): PHASE-AUDIT fix lanes approved, each independently audited.
