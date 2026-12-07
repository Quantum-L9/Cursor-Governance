Brief-Kind: builder

## LANE
P3 — Consume the de-duplicated successor schemas/profiles once admitted; independent equivalence still proves membership. Operator decisions (F1, "accept all"): F1-D1 new file semantics/selector_model_v2.yaml (l9.selector-model/global@2); F1-D2 successor profiles keep only non-derived roots (derived members come from reference_closure); F1-D3 the six contract-only stage profiles are unchanged; F1-D4 a new RC for the closure check, RC-028/037 unchanged for @1.
Build on P2 (merged, PR #117): the operation reference_closure, the opt-in selector string `$.invariants[?(@.id in $sources.contracts[*].source_invariants)]`, successors auditor-execution@2 and strategic-planner-value@2 (+ composition @2), /v2 payload schemas carrying all v1 NORMATIVE consts and required lists (P2's preservation test).
Work now, locally, against the F1 candidate names (.github#312 @31e848d): make the successor path consume the de-duplicated successor schemas (no duplicated membership enums), with an INDEPENDENT equivalence check proving the computed membership equals the intended membership (not the same code path checking itself). DO NOT PUBLISH until I relay that the operator's F-ADMIT .github PR has merged; then merge main, re-pin to the ADMITTED files and digests (authority/admitted/.github + semantics.lock.yaml), flip the pending-admission switch to admitted for exactly those successors, and publish. If an admitted name differs, I will relay it.
Historical @1 profiles stay byte-identical. No change to the six contract-only stage profiles.

## WRITE PATHS
- `src/l9_semantic_compiler/` (successor-path consumption only; the P2 switch)
- `semantics.lock.yaml`, `authority/admitted/.github/` (only the admitted F1 files, after admission)
- `tests/test_scu_p3_successor_consumption.py`, `tests/fixtures/scu_2026_12/p3/`
- `Repo.mk` (sorted insertion)
- `docs/campaigns/scu-2026-12/P3-successor-consumption.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/P3-successor-consumption.spec.md`
- auditor-execution@2 derives exactly the 23 invariants of @1 and strategic-planner-value@2 derives its 12 plus L9-DERIVED-001, each proven by an independent equivalence check that does not reuse the closure implementation.
- The successor payload schemas carry no duplicated membership enum, and every v1 non-membership constraint is preserved (P2's preservation test passes unchanged).
- All @1 profiles and the six contract-only stage profiles compile byte-identically before and after.
- After admission: pins name the admitted .github revision and sha256 of each new file, and the successors are no longer behind the pending-admission switch.
## CAMPAIGN
scu-2026-12 (Semantic Capital Utilization). Compiler CTO session: session_01FYrDGWqhjEWLQJ6VRnx46H. Objective: increase realization throughput by activating meaning L9 already established, not by expanding the Foundation.
Context (read-only, via gh api): Quantum-L9/.github PR #308 — docs/campaigns/01-foundation-compiler-cto-campaign.md and docs/roadmap/12-05-26/01-activating-the-semantic-foundation.md.

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only (attach with add_repo push, clone, register_repo_root). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance (session source). Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, a universal pattern solver, a numerical SV engine, a telemetry platform, a central capability registry, a new projection service, automatic authority migration. No product-specific branches, no pattern-ID-specific hidden templates. Never weaken a normative constraint. Any needed .github successor (selector, profile, schema, pattern representation) is a CTO-QUESTION naming the exact record and evidence — never written by you.

## PUBLISH
Stacking base: origin/main. When the lane is done, commit with explicit pathspecs and publish through the sanctioned path: `PR_REMEDIATE=0 make pr` (from the compiler checkout: `PR_REMEDIATE=0 l9 pr` or `PR_REMEDIATE=0 make -C "$HOME/.cursor-governance" pr WS="$PWD"`). One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. An independent auditor may commit failing tests to your PR; treat them as evidence.

## DECISIONS
OPERATOR DECISIONS (verbatim from decisions.json; binding on this lane; a superseded decision is omitted):
D1 [2026-12-05T21:16:20Z] Swarm topology for the Semantic Capital Utilization campaign
  Answer: A — Master CTO (this session) + 3 repo-scoped reporting CTOs — Compiler (closure, pattern derivation), Governance-consumer (CTO/GAR/Planner adoption, SV boundaries), Foundation (.github candidates + independent evaluation); each pool <=10
  Note: Operator 2026-12-05: primary repositories Quantum-L9/.github, Quantum-L9/Cursor-Governance, Quantum-L9/l9-semantic-compiler-engine. Under D6 the Foundation (.github) lane is the operator-started builder+auditor pair coordinated by the master directly; reporting CTOs are launched for l9-semantic-compiler-engine and Cursor-Governance only.
D2 [2026-12-05T21:16:26Z] Model for launched CTOs and coding agents
  Answer: A — claude-opus-5-5 for all
D3 [2026-12-05T21:16:32Z] Foundation (.github) mutation surface
  Answer: A — Candidates only (docs/candidates/*); you admit semantics/ successors in one batched owner admission per phase gate, each presented as one evidence-bound subject closure
D4 [2026-12-05T21:16:38Z] Merge authority for campaign PRs (switch currently disabled)
  Answer: A — CTO merges compiler + Cursor-Governance lane PRs on required CI green + audit PASS at same head; every .github PR is yours
D5 [2026-12-05T21:16:43Z] A5 comparative witnesses (State topology + Cog dependency topology)
  Answer: A — Quantum-L9/l9-state and Quantum-L9/l9-cognitive-runtime as READ-ONLY witness subjects; no writes there this campaign
D6 [2026-12-05T20:53:19Z] Who runs Quantum-L9/.github work in this campaign
  Answer: A — Only a session the operator starts; the CTO emits its launch prompt and adopts it after launch; the CTO never launches a .github session
  Note: Operator, 2026-12-05: All work in Quantum-L9/.github must be done by a session I start; don't try to launch a coding session for it yourself. Emit the launch prompt and adopt it after I launch.
D7 [2026-12-05T21:08:41Z] Who audits Quantum-L9/.github campaign PRs
  Answer: A — A second operator-started session (auditor); CTO emits its prompt and relays CTO AUDIT <pr> <head>
  Note: Operator, 2026-12-05: I can launch the auditor.
