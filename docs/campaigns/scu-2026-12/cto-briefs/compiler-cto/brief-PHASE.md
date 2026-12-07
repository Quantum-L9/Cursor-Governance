Brief-Kind: docs

## LANE
PHASE-AUDIT — this lane audits compiler checks against the lifecycle boundary in the operator principle (2026-12-06, relayed by the master). It is read-only analysis; the deliverable is a committed report.
The four phases:
1. Selection: only what must be declared in order to choose.
2. Lawful compilation and realization, from admitted or candidate-only inputs.
3. Independent verification: receipts, build, browser and conformance checks, done by someone other than the producer.
4. Acceptance: requires the phase 3 proof.
Inventory every check in Quantum-L9/l9-semantic-compiler-engine at current main. Cover:
- gates, refusals, validators and admission or pending-admission gates;
- pattern-to-port-obligations, reference_closure and selection_const;
- receipt and provenance checks, conformance and "realized" or "closed" claims;
- the CLI exit paths, and the tests that assert them.
Classify each check against two failure modes:
(F1) "proof gate too early": the check refuses compilation or realization because post-realization evidence (phase 3) is missing;
(F2) "declaration as proof": a closure, admission, "realized", "PASS" or "conformant" claim rests only on a declaration or a successful structural compile, with no independent phase 3 witness.
Report one row per check: check (file:line, symbol) | current phase | correct phase | witness (what independent evidence proves it, or MISSING) | verdict OK / F1 / F2 | owner (compiler, or Foundation, naming the .github record id).
For each F1 or F2, propose the minimal fix at its owner. Make NO code change in this lane: fixes become separate lanes that the CTO assigns. A Foundation-owned check is listed for the CTO to route as a candidate, never edited.

## WRITE PATHS
- `docs/campaigns/scu-2026-12/PHASE-AUDIT-lifecycle-boundary.md`
- `docs/campaigns/scu-2026-12/PHASE-AUDIT-lifecycle-boundary.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/PHASE-AUDIT-lifecycle-boundary.spec.md`
- Every gate, refusal, validator and claim-emitting path in the compiler at the recorded main SHA appears exactly once, with a file:line citation. The spec records the enumeration method (the grep patterns and entry points) so that it can be reproduced.
- Each row records the current phase, the correct phase, the witness (or MISSING), the verdict OK/F1/F2 and the owner.
- Each F1 and F2 has a reproducing command or test showing the behavior, plus a minimal proposed fix at the owner.
- Foundation-owned findings name the exact .github record id and evidence, and are marked for CTO routing.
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
