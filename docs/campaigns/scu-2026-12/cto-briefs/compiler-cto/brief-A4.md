Brief-Kind: builder

## LANE
A4 — Connect A3's derived port obligations (port_obligation_ir, PR #118) to the compiler's EXISTING qualified realization bindings (authority/admitted/.github/binding_catalog.yaml and the compiler code that realizes bindings today — A0 census "Realization" column: 9 patterns realized by hand against bindings). For each derived obligation, resolve which existing qualified binding(s) satisfy it, or report it UNSATISFIED / UNRESOLVED with the reason. No new bindings, no new binding kinds, no binding registry; only matching through declared fields. Generic: no branch on product, pattern or binding id.
Output: a satisfaction record per obligation (obligation id → binding id(s) | UNSATISFIED | UNRESOLVED, with the field-level trace), behind the same pending-admission gate as A3, emitted alongside A3's output. A forbidden_surface obligation is satisfied only by proven absence of the surface in the product topology; never by absence of evidence (UNRESOLVED instead).
Witnesses: State (tests/specimens/l9-state-354a177) and the Cog declared candidate — same code path; record which hand-built realizations from A0's census the derivation now reproduces and which it does not.
Base: origin/main; merge main after #118 lands (you depend on A3's module). Until then base your branch on #118's head and say so in the PR body; never rebase.

## WRITE PATHS
- `src/` (a satisfaction module next to A3's derivation module, minimal wiring)
- `tests/test_scu_a4_obligation_binding_satisfaction.py`
- `tests/fixtures/scu_2026_12/a4/`
- `Repo.mk` (only: insert the new test module into repo-test-fast per the list's insertion rule)
- `docs/campaigns/scu-2026-12/A4-obligation-binding-satisfaction.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/A4-obligation-binding-satisfaction.spec.md`
- Every obligation derived for the State and Cog witnesses receives exactly one status: SATISFIED with binding ids, UNSATISFIED, or UNRESOLVED, each with a field-level trace, asserted by tests.
- A forbidden_surface obligation is SATISFIED only by proven absence in the declared topology; missing evidence yields UNRESOLVED, asserted by a test.
- No branch on product, pattern or binding id exists in the new code (asserted by an AST or grep test), and no binding or binding kind is added to any catalog.
- The spec tabulates which of A0's hand-built realizations the derivation reproduces and which it does not, with reasons.
- Output exists only behind the pending-admission gate; existing receipts and admitted outputs are byte-identical.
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
