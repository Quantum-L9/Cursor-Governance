Brief-Kind: builder

## LANE
GDR-E2 (SCE-GDR-01 W2(a), operator-decided 2026-12-06), in Quantum-L9/Website-Bot (you have push there; attach with add_repo push, clone, register_repo_root, coding_agent_mode on from that checkout). Website-Bot publishes its DomainSpec as an `l9.semantic-spec/v1` document that the compiler's generic compile path consumes: a deterministic generator producing the envelope from the normalized IR (inputs/quantum_ai_partners/domain_spec.normalized.yaml, sha256 9a6f6b4d…, the operator-chosen QAP spec, GDR-1), plus a machine-readable JSON Schema for the DomainSpec body derived from (and checked against) the existing TypeScript validateDomainSpec contract. Website-Bot owns all of this; no compiler change. Prove consumption by running the compiler's generic compile over the generated envelope (byte-stable twice), as F3b in the W1 spec did.
Also generate the envelope for one materially different client already in Website-Bot (examples/supplemental-insurance-pros normalized spec) for W6.
Publish via the sanctioned make pr path in Website-Bot (`PR_REMEDIATE=0 l9 pr` from that checkout). Never edit generated customer artifacts by hand; do not touch inputs/ spec bytes (that would invalidate the replay seals).

## WRITE PATHS
- Website-Bot: `scripts/` (one generator script), `schemas/` (DomainSpec JSON Schema), `semantic/` (generated envelopes for QAP and supplemental-insurance-pros), `tests/unit/` (one test file), `docs/sce-gdr-01/GDR-E2.spec.md`

## SPEC
- `docs/sce-gdr-01/GDR-E2.spec.md`
- A generator deterministically produces an l9.semantic-spec/v1 envelope for the QAP normalized spec, and regenerating it is byte-identical, asserted by a test.
- A JSON Schema for the DomainSpec body exists, and a test asserts that every spec validateDomainSpec accepts in the repo also validates against it, and at least one invalid spec is rejected by both.
- The compiler's generic compile path consumes the generated envelope twice with byte-identical output; the command and compiler commit are recorded in the spec.
- The same generator produces an envelope for examples/supplemental-insurance-pros with no code change.
- No byte of inputs/quantum_ai_partners/ changes.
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
