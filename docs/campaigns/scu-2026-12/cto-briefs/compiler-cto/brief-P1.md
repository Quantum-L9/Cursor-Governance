Brief-Kind: docs

## LANE
P1 — Selector / payload-schema / consumer-binding dependency census, from the compiler's side (read-only analysis; deliverable is a committed report). Highest-priority workstream P (projection resilience).
Enumerate every place where invariant/contract membership of a projection is enforced: the selector (projection profile selection), payload schema constraints (enum, const, minItems/maxItems, required), composition profiles, and consumer bindings (compiler code that hard-codes ids or counts). Identify every case where membership is enforced twice (selector vs schema enum/minItems), state which enforcement is authoritative, and classify each constraint STRUCTURAL / SELECTION-MEMBERSHIP / NORMATIVE. Never propose weakening a NORMATIVE constraint. Output feeds P2 (computed closure I_effective = I_explicit ∪ I_required_by_selected_contracts) and P3 (de-duplicated successor schemas): list exactly which schema constraints become derivable from the selector under P2, and which .github records (selector, profile, schema) a successor would need — as a list of CTO-QUESTION candidates with record ids and evidence.

## WRITE PATHS
- `docs/campaigns/scu-2026-12/P1-membership-dependency-census.md`
- `docs/campaigns/scu-2026-12/P1-membership-dependency-census.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/P1-membership-dependency-census.spec.md`
- Every projection profile and payload schema consumed by the compiler at current main is listed with the .github revision SHA it was read at.
- Every double-enforcement site (selector plus schema enum/const/minItems/maxItems) is listed with file:line citations on both sides and the authoritative side named.
- Every membership constraint carries exactly one class: STRUCTURAL, SELECTION-MEMBERSHIP or NORMATIVE, with a one-line justification.
- Every compiler-code site that hard-codes an invariant/contract id or count is listed with file:line.
- A candidate list of .github successor records needed for P3 names each exact record id and the evidence; none are written.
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
