Brief-Kind: builder

## LANE
P2 — Computed closure in the existing selector/projection machinery: I_effective = I_explicit ∪ I_required_by_selected_contracts.
Inputs: your own P1 census (PR #114, docs/campaigns/scu-2026-12/P1-membership-dependency-census.md) and the P0 witness (PR #115: tests/test_scu_p0_auditor_admission_witness.py + tests/fixtures/scu_2026_12/auditor_admission/).
Rules:
- Bounded closure: only explicitly selected contract roots and their governing-invariant references; no unrestricted recursion, no transitive walk beyond that one declared reference edge; deterministic order.
- Implemented inside the existing selector/projection code; emits the same receipts (selector equivalence, source currentness, projection digest), plus the computed closure members with provenance (explicit vs required_by:<contract id>) in the receipt.
- Historical admitted profiles stay immutable: their compiled output and digests must be byte-identical before/after (prove with a regression test over every admitted profile the compiler currently compiles). Closure applies only on the successor path, selected by an explicit profile-level opt-in that the master's relayed Foundation candidate will define; until that candidate is relayed, implement the opt-in as a pending-admission switch exercised only by tests/fixtures, never by an admitted profile.
- Never weaken a NORMATIVE constraint; SELECTION-MEMBERSHIP double enforcement is resolved by computing membership, not by deleting schema checks from admitted schemas.
- P0 witness: P2 must make the P0 witness pass. After #115 merges into main, merge main into your branch and remove the strict xfail marker on that witness (its declared removal trigger is P2); until then prove it with an equivalent assertion in your own test over the same fixture.
Stacking base: origin/main.

## WRITE PATHS
- `src/` (selector/projection closure, minimal)
- `tests/test_scu_p2_computed_closure.py`
- `tests/fixtures/scu_2026_12/p2/`
- `Repo.mk` (only: add the new test module to the repo-test-fast list)
- `tests/test_scu_p0_auditor_admission_witness.py` (only: remove the xfail marker after #115 merges)
- `docs/campaigns/scu-2026-12/P2-computed-closure.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/P2-computed-closure.spec.md`
- Closure computes I_effective = I_explicit ∪ I_required_by_selected_contracts limited to selected contract roots and their governing-invariant references, proven by a test where a second-hop reference is NOT pulled in.
- Every admitted profile currently compiled by the compiler produces byte-identical output and digests before and after the change, asserted by a regression test.
- Receipts still carry selector equivalence, source currentness and projection digest, and additionally list each closure member with provenance explicit or required_by:<contract id>.
- The auditor-admission subject from the P0 fixture compiles with zero manual membership edits under the opt-in successor path.
- No admitted schema's enum/const/minItems constraint is deleted or relaxed; a test or diff check demonstrates it.
- Closure is reachable only via the explicit pending-admission opt-in; no admitted profile enables it.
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
