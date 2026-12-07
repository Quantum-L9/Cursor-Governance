Brief-Kind: builder

## LANE
SCE-GDR-01 — Generic Domain Realization (operator-assigned, relayed by the master).
Mission (operator, verbatim): Demonstrate end-to-end deterministic realization of independently owned domain semantics into production-capable website artifacts, using Website-Bot as the primary real-world witness and the existing Semantic Compiler as the sole canonical compilation engine. Strategic objective: increase generic L9 productive capacity, not merely website-generation capability.
Principles (operator): Reuse before extending. Exercise before redesigning. Localize failures before repairing. Preserve existing semantic ownership. Extend only where a concrete witness proves insufficiency. Compile, derive, project and compose through existing mechanisms wherever applicable. Preserve deterministic execution and explicit Unknowns. Never repair generated customer artifacts as a substitute for repairing reusable realization machinery. Do not introduce Website-Bot-specific logic into the compiler core.
Witnesses (operator): W1 existing compiler baseline and exact authority closure; W2 consumption of independently owned website-domain semantics; W3 deterministic realization of the complete supplied QAP website specification; W4 successful build and independent browser verification (run by the campaign auditor, never certified by you); W5 byte-stable recompilation and valid provenance; W6 realization of a materially different client specification without compiler modification; W7 an unrelated domain witness exercising any new generic realization extension; W8 non-regression of existing compiler consumers.
QAP specification (located by the CTO in Quantum-L9/Website-Bot @25ab07a): run input `inputs/quantum_ai_partners/domain_spec.normalized.yaml` (sha256 9a6f6b4d…, operator decision D15 amendment; README there explains provenance) with `inputs/quantum_ai_partners/assets/` (locked logo); source/normalized pair and full build brief at `examples/quantum-ai-partners/` (domain_spec.source.yaml, domain_spec.normalized.yaml, QUANTUM_AI_PARTNERS_FULL_BUILD_BRIEF.md). Establish which is "the complete supplied QAP website specification" with evidence; if they disagree materially, CTO-QUESTION.
FIRST DELIVERABLE (one PR in the compiler repo, docs-and-tests only, before any extension): W1 baseline + exact authority closure; a localized-failure map for W2 and W3 (each failure pinned to file/symbol/record and to its rightful owner: compiler generic machinery, Website-Bot domain semantics, or .github org semantics); and for each witness the smallest generic extension it proves necessary. Then CTO-STATUS and wait for CTO ASSIGN of the extension lanes (the CTO sequences them).
Ownership routing: compiler repo = generic realization machinery only. Website-Bot = its domain semantics and realized artifacts (changes there are their own PR in Website-Bot through the sanctioned make pr path). .github = nothing in this lane; an org-semantics gap is a CTO-QUESTION (Foundation candidate). SCOPE DISCIPLINE (operator): no new compiler, Node, ProductKind, global domain, agent framework or parallel realization pipeline — each such need is a CTO-QUESTION for operator authorization, never a lane decision.
Overlap: stay off the P2 (#117: selector/projection closure, schema grammar engine, tools/build_schema_grammar_candidate.py), A4 (#120: pattern_port_obligations / binding satisfaction modules) and P3 surfaces. Merge main before every publish. Repo.mk: insert test modules at their sorted position; PR_OVERLAP=ignore only if the sole overlap is the repo-test-fast list.
Forbidden without operator approval: deploys, production mutation, Docker-file edits.
Base: origin/main of each repository.

## REPOSITORIES ADDENDUM
Attach with add_repo (push), clone, register_repo_root: Quantum-L9/Website-Bot (it is public). Re-run coding_agent_mode on from each repository you change before changing it. Quantum-L9/.github stays read-only.

## WRITE PATHS
- `docs/campaigns/sce-gdr-01/` (compiler repo: baseline, closure, failure map, spec)
- `tests/test_sce_gdr_01_baseline.py` (compiler repo: W1 baseline and closure assertions)
- `Repo.mk` (compiler repo: only the sorted insertion of the new test module)
- `docs/campaigns/sce-gdr-01/SCE-GDR-01-W1.spec.md`

## SPEC
- `docs/campaigns/sce-gdr-01/SCE-GDR-01-W1.spec.md`
- W1: the compiler baseline at a named main SHA is recorded (version, admitted authority revision, lock pins) and a test asserts the exact authority closure the realization path consumes, with every pinned file's sha256.
- The QAP specification actually used is named by repository, path, commit and sha256, with the evidence for choosing it.
- The W2 and W3 failure map localizes every observed failure to one owner (compiler generic machinery, Website-Bot domain semantics, or .github org semantics) with a file:line or record-id citation and the command that reproduces it.
- For each witness W2–W8, the smallest generic extension it proves necessary is named, or the witness is shown to need none; no extension in the forbidden scope-discipline classes is proposed as a lane change.
- No compiler source change and no Website-Bot change in this first deliverable; targeted tests pass.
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
