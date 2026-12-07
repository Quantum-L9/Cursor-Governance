Brief-Kind: builder

## LANE
P0 — Reproduce the auditor-admission consumer regression as a permanent discriminating witness (fixture + test). Highest priority.
The auditor admission subject in Quantum-L9/.github (one invariant, one contract, two projection profiles, a composition profile, three schemas — locate it via .github PR/commit history for the auditor projection admission, e.g. l9.projection/auditor-*@1 and its composition profile) required manual membership edits to selectors/schemas before the compiler would accept it. Replay that admission subject against the compiler: build a fixture that captures the subject at its pre-edit state and a test that fails on current main exactly because of the membership double-enforcement (selector vs schema enum/minItems), and that will pass once computed closure (lane P2) lands. The test must discriminate: it must not pass for an unrelated reason, and the fixture must be checked against its source digests. Record in the spec exactly which manual membership edits the admission required (record id, field, before/after).
Since the witness is expected to fail on main until P2 lands, mark it with a strict expected-failure (pytest xfail strict=True) whose reason names lane P2 and the exact failing assertion; also add a companion test that passes today asserting the fixture reproduces the pre-edit subject (digests). This is a documented, narrow, owner-named exception under the test-integrity policy (removal trigger: P2 merge).

## WRITE PATHS
- `tests/fixtures/scu_2026_12/auditor_admission/` (fixture files)
- `tests/test_scu_p0_auditor_admission_witness.py`
- `docs/campaigns/scu-2026-12/P0-auditor-admission-witness.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/P0-auditor-admission-witness.spec.md`
- The fixture reproduces the auditor admission subject (one invariant, one contract, two projection profiles, one composition profile, three schemas) at its pre-edit state, each file pinned to its .github source revision and sha256.
- The spec lists every manual membership edit the admission required, with record id, field, and before/after values.
- The witness test fails on current compiler main at a named assertion attributable to membership double-enforcement, marked xfail(strict=True) with reason naming lane P2; the companion digest test passes.
- The targeted tests run green (xfail counted as expected) under the repository's own test runner and CI.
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
