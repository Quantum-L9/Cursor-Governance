Brief-Kind: builder

## LANE
GDR-E3 (SCE-GDR-01 W3/W5/W7 compiler side, operator decision GDR-2 = A). Add ONE generic target class to the existing generic `compile` path: a templated-text binding that renders a declared text template using $select over the semantic spec (reuse the mechanism l9.binding/repository-readme-regions@1 already uses; extend it, do not fork it), plus a digest-pinned opaque binary-asset passthrough (F7). Templates and assets are supplied as pinned inputs by the domain owner; the compiler holds no website logic (no HTML/Astro/website-specific code, names or branches). Output must be byte-stable; provenance/receipt must include each template's and asset's digest (W5). A template or asset whose digest does not match fails closed with a typed error. W7: add an unrelated-domain fixture (non-website, e.g. a small L9 product rendering a text report from its own semantic spec) exercising the same target in tests.
Scope discipline: no new ProductKind, Node, compiler, stage, or pipeline; no .github change (if one is needed, CTO-QUESTION). Stay out of node-build/stage-14 paths.

## WRITE PATHS
- `src/l9_semantic_compiler/passes/` (lower/bind/render additions for the generic target only)
- `src/l9_semantic_compiler/resources/bindings.yaml` (the new generic binding declaration)
- `tests/test_sce_gdr_e3_templated_text.py`
- `tests/fixtures/sce_gdr_01/e3/` (W7 unrelated-domain fixture and template/asset fixtures)
- `Repo.mk` (sorted insertion)
- `docs/campaigns/sce-gdr-01/GDR-E3-templated-text-target.spec.md`

## SPEC
- `docs/campaigns/sce-gdr-01/GDR-E3-templated-text-target.spec.md`
- The generic compile path renders a pinned text template with $select over a semantic spec into a file, and two runs are byte-identical, asserted by a test.
- A pinned binary asset passes through byte-for-byte; a digest mismatch on a template or asset is a typed refusal, asserted by tests.
- Provenance/receipt lists the digest of every template and asset consumed, asserted by a test.
- An unrelated non-website domain fixture renders through the same target with no code branch on domain, asserted by a test and an AST/grep check that the compiler source contains no website-specific identifiers introduced by this lane.
- All existing targets, outputs and receipts are byte-identical; targeted tests and CI pass.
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
