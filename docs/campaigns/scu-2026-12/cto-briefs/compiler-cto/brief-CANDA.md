Brief-Kind: builder

## LANE
CAND-A, a candidate-only compiler qualification run for Quantum-L9/.github#315 at ad53cb103c906ef8ded011aeb19f0376c220698c. It is Foundation phase-3 evidence, needed before admission. Master CTO directive, 2026-12-06T22:19Z.
Using the compiler at current origin/main of Quantum-L9/l9-semantic-compiler-engine, produce the F1 /v2 output payload schemas under ADR-043 D7 for:
- l9.projection/auditor-execution@2
- l9.projection/strategic-planner-value@2, carrying L9-DERIVED-001 as an explicit delta
- compose/strategic-planner-value@2
Each must preserve every v1 non-membership constraint.
Read the authority at exactly that head: fetch refs/pull/315/head read-only into a scratch copy of the authority checkout, or use git archive. Never push, branch or open anything on .github.
The run is UNPUBLISHED: work on a local branch of the compiler named cand/gh315-ad53cb10, with no PR and no push.
If #315's head moves, re-pin and rerun.
Deliverable is a receipt with:
- the authority head
- the compiler commit
- the sha256 of every emitted schema and payload
- the exact reproduction command
- a verdict per profile, PASS or FAIL with the reason
Store the receipt and outputs as a tarball in your scratchpad and record its sha256. Then write CTO-STATUS: CAND-A receipt <path> <sha256> <verdict>. The CTO relays it to the auditor for independent verification, and then to the Foundation CTO.
Any compiler change you find necessary is a CTO-QUESTION, not part of this lane.

## WRITE PATHS
- none in any repository: a local unpublished compiler branch and your scratchpad only

## SPEC
- `CAND-A.receipt.md` (written to your scratchpad and never committed)
- the authority head matches #315's live head at run time
- all three /v2 schemas are emitted, and each is checked against ADR-043 D7
- strategic-planner-value@2 carries L9-DERIVED-001 as an explicit delta
- a generic check shows v1 non-membership constraints are preserved in v2
- running the run twice gives byte-identical digests

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only (attach with add_repo push, clone and register_repo_root if it is not already attached). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance. Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, new ProductKinds or IR families. No compiler-local semantics invented to fill a Foundation gap. Never weaken a normative constraint or a test's intent. Any needed .github successor is a CTO-QUESTION naming the record and its evidence.

## PUBLISH
Base: origin/main. Commit with explicit pathspecs and publish with `PR_REMEDIATE=0 l9 pr` from the compiler checkout. One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. The independent auditor may commit failing tests to your PR; treat them as evidence.

## DECISIONS
D1–D7 are unchanged from your earlier briefs. Operator principle (2026-12-06): lawful compilation first, independent proof second, acceptance last. Master CTO approval (2026-12-06T22:13Z): PHASE-AUDIT fix lanes approved, each independently audited.
