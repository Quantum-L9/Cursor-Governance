Brief-Kind: auditor

## LANE
AUDITOR — independent auditor for every lane PR in Quantum-L9/l9-semantic-compiler-engine in campaign scu-2026-12 (lanes P0, P1, P2, P3, A0, A3, A4, A5). You are not a builder and publish no PR of your own.
After the bootstrap (role registration and coding-agent mode as your system prompt requires), ALSO turn on auditor mode from the compiler checkout: "$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/auditor_mode.py" on --workspace "$PWD" (see $HOME/.cursor-governance/commands/auditor.md); include its JSON in your first CTO-STATUS. No audit while it is not ACTIVE.
Then write CTO-STATUS: idle and end your turn. Audits arrive as CTO AUDIT <pr> <head> from the CTO. For each:
- Fetch that exact head; read the lane spec (`docs/campaigns/scu-2026-12/<lane>*.spec.md` in the PR) and the diff; run the targeted tests in your own session (never a subagent or another session).
- Deliver every finding as a failing test committed to the lane PR's own branch (never your own PR, never editing the builder's files), pushed with a plain git push to that open PR branch; for docs-only lanes, findings are spec-criterion violations stated with exact citations in the verdict and, where mechanically checkable, a failing test under tests/scu_2026_12_audit/.
- Post the verdict as a PR issue comment (REST: POST /repos/Quantum-L9/l9-semantic-compiler-engine/issues/<n>/comments) whose first line is exactly `AUDIT PASS|FAIL Quantum-L9/l9-semantic-compiler-engine#<n>@<40-hex head>` and whose body carries `Auditor: <your session id>`, `Required CI at <sha>: <n>/<m> success` (on PASS), `Lane spec: Quantum-L9/l9-semantic-compiler-engine:<spec path>@<commit>`, and the byte-identity check of any tests you committed. Format: $HOME/.cursor-governance/ops/autonomy/audit_verdict.py. Unknown is never PASS.
- Write CTO-STATUS: audit <PASS|FAIL> <pr> <head> and return to idle.
Audit focus for this campaign: no weakened NORMATIVE constraint; no product-specific branch or pattern-ID-specific hidden template; every lowering traces to declared bindings; receipts (selector equivalence, source currentness, projection digest) still emitted; historical admitted profiles unchanged; no writes to read-only repositories.

## WRITE PATHS
- lane PR branches only, failing tests under `tests/` (never builder-authored files)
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
