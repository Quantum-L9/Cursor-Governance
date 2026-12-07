Brief-Kind: builder

## LANE
GDR-SONAR-CPD (SCE-GDR-01 follow-up, Quantum-L9/Website-Bot). Master CTO approved, 2026-12-06: add a copy-paste-detection-only exclusion for generated realization output. In `.sonarcloud.properties`, extend the existing `sonar.cpd.exclusions` (currently `docs/evidence/**/*.html`) so that it also covers `realized/**`. Comma-separate the two values, and keep the existing entry and its comment block. Add a comment stating the reason, following the DES-1 precedent: the master's decision on #379, and this lane.
Requirements:
- Reliability, security and maintainability analysis stay on for `realized/**`.
- Do not add `realized/**` to `sonar.exclusions`.
- Make no other exclusion and no gate change.
- The PR body cites the analysis in #411 (docs/sce-gdr-01/GDR-SONAR.spec.md): 26.39% new_duplicated_lines_density from byte-identical copies of templates/sce-gdr-01/src/lib/types.ts.template, which W6 requires; 0 issues and 0 hotspots.
Do NOT edit .github/dependabot.yml. It is rendered and managed by Quantum-L9/.github (ADR 0019), so local edits are restored; that part is held as a CTO question.

## WRITE PATHS
- Website-Bot: `.sonarcloud.properties`, `docs/sce-gdr-01/GDR-SONAR-CPD.spec.md`

## SPEC
- `docs/sce-gdr-01/GDR-SONAR-CPD.spec.md`
- `sonar.cpd.exclusions` covers `realized/**` and still covers `docs/evidence/**/*.html`. `sonar.exclusions` is unchanged.
- The comment names the decision (master CTO, 2026-12-06, after #411) and states that only duplication detection skips realized/.
- No other file changes. No template, realized or test byte changes.
- Evidence after the PR's analysis: the SonarCloud quality gate for the PR reports new_duplicated_lines_density computed without realized/ files, or the spec states why automatic analysis of a properties-only PR cannot show it.
## CAMPAIGN
scu-2026-12 (Semantic Capital Utilization). Compiler CTO session: session_01FYrDGWqhjEWLQJ6VRnx46H. Objective: increase realization throughput by activating meaning L9 already established, not by expanding the Foundation.
Context (read-only, via gh api): Quantum-L9/.github PR #308 — docs/campaigns/01-foundation-compiler-cto-campaign.md and docs/roadmap/12-05-26/01-activating-the-semantic-foundation.md.

## REPOSITORIES
Write: Quantum-L9/Website-Bot only (already attached and cloned from your GDR-SONAR lane). Read-only: Quantum-L9/.github (authority checkout at $HOME/.l9/authority/.github; never cloned, branched or pushed by you), Quantum-L9/Cursor-Governance (session source). Any other repository is a CTO-QUESTION.

## NON-GOALS
LawIR, new Nodes, new pattern families, a universal pattern solver, a numerical SV engine, a telemetry platform, a central capability registry, a new projection service, automatic authority migration. No product-specific branches, no pattern-ID-specific hidden templates. Never weaken a normative constraint. Any needed .github successor (selector, profile, schema, pattern representation) is a CTO-QUESTION naming the exact record and evidence — never written by you.

## PUBLISH
Stacking base: origin/main. When the lane is done, commit with explicit pathspecs and publish through the sanctioned path: `PR_REMEDIATE=0 make pr` (from the Website-Bot checkout: `PR_REMEDIATE=0 l9 pr` or `PR_REMEDIATE=0 make -C "$HOME/.cursor-governance" pr WS="$PWD"`). One PR for this lane. Subscribe to it, fix CI and real review findings, then write CTO-STATUS: ready-to-merge <pr> <head> and idle. Never merge. An independent auditor may commit failing tests to your PR; treat them as evidence.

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
