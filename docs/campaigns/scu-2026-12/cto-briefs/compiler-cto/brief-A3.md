Brief-Kind: builder

## LANE
A3 — Activate l9.derivation/pattern-to-port-obligations@1 in the compiler (operators structural_requirement, capability_requirement, forbidden_surface → port_obligation_ir), generically, inside the existing compiler machinery.
Inputs: A0 census (PR #112, docs/campaigns/scu-2026-12/A0-pattern-realization-census.md) and A5 comparative witness census (PR #113, docs/campaigns/scu-2026-12/A5-comparative-witness-census.md) — read them from those PR branches.
Rules (CTO + master decisions):
- Pin Quantum-L9/.github semantics/architecture_patterns.yaml (and derivation_profiles.yaml if not pinned) in the compiler's semantics.lock.yaml at the current admitted .github main; validate selected pattern ids against the pinned catalog (A0 gap X1).
- Derivation requires an admitted, explicitly selected pattern; refuse on missing selection (`selected_pattern_identity`) — never infer a pattern from code shape.
- Every obligation follows from the pattern record's declared structure or guarantees; every lowering traces to a declared field/binding (record the trace in the IR). Consume only fields uniform across pattern records. No pattern-ID-specific code paths or hidden templates; no product-specific branches.
- Output record kind is port_obligation_ir. Its ir_catalog registration is a pending Foundation candidate: emit it behind a clearly named pending-admission flag/feature gate so nothing claims admitted status; do NOT emit l9.port-ir/v1.
- Patterns missing preconditions/forbidden (ARCH-PATTERN-004/006 unmet) yield applicability / forbidden_surface = UNRESOLVED, never defaulted to pass or empty.
- Role obligations stay unbound to ProductTopology slots; non-uniform structural fields (atomic_unit, rules, invariant, lifecycle, runtime_identity, admission_rule) are non-derivable this campaign.
- Order of proven coverage: runnable-node, semantic-core-gate-adapter, dependency-package, semantic-core-provider-adapter.
- Witnesses: State (reuse tests/specimens/l9-state-354a177) and the Cog declared candidate per A5 cases M1–M8; the same generic mechanism must handle both; the Cog real-repo-without-selection case must refuse.
- Historical admitted profiles and existing receipts (selector equivalence, source currentness, projection digest) stay unchanged.

## WRITE PATHS
- `src/` (new derivation module plus the minimal wiring into the existing pipeline)
- `semantics.lock.yaml`
- `Repo.mk` (only: add the new test module to the repo-test-fast list)
- `tests/test_scu_a3_pattern_port_obligations.py`
- `tests/fixtures/scu_2026_12/a3/`
- `docs/campaigns/scu-2026-12/A3-pattern-port-obligations.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/A3-pattern-port-obligations.spec.md`
- semantics.lock.yaml pins architecture_patterns.yaml at a named .github revision with its sha256, and an unknown selected pattern id is refused with a named error.
- For each of runnable-node, semantic-core-gate-adapter, dependency-package and semantic-core-provider-adapter, a test derives obligations under all three operators, and every obligation carries a trace to the declared pattern field it came from.
- For a pattern lacking preconditions or forbidden, the derived applicability or forbidden_surface is UNRESOLVED, asserted by a test.
- The State witness and the Cog declared-candidate witness both pass through the same code path (no branch on product or pattern id; a test asserts this by grep or AST check), and the Cog real-repo case with no selection refuses on selected_pattern_identity.
- port_obligation_ir output is emitted only behind the pending-admission gate, and no l9.port-ir/v1 record is produced by this lane.
- Existing tests and receipts are unchanged; targeted tests and the repository CI pass.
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
