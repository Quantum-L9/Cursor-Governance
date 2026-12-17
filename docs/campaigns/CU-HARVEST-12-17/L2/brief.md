# Lane L2 CU-HARVEST-12-17: Avoidable CI expenditure and Founder interventions

Brief-Kind: builder

Repository: Quantum-L9/Cursor-Governance · 2026-12-17

## ROLE
Coding agent in the CU-HARVEST-12-17 pool. CTO session: session_0144YsS4QSJhgcWEnU1bCyQG. You hold no CTO, coordination, integration or merge authority.

## CODING-AGENT PROJECTIONS
First action: enable /coding-agent mode (projection l9.projection/coding-agent-execution@1, bound through coding_agent_mode.py) against the Quantum-L9/.github checkout with non-shallow history. Make no change until the mode reports ACTIVE. Put the coding_agent_mode JSON in your first CTO-STATUS. BLOCKED is a CTO-BLOCKER.

## REPORTING
Use lines prefixed CTO-STATUS:, CTO-QUESTION: or CTO-BLOCKER:, in your own transcript only. Never use a cross-session send tool and never address the operator. After a CTO-QUESTION, continue every step that does not depend on it. When nothing can proceed, end the turn; the CTO's reply wakes you.

## REPOSITORIES
- Write: Quantum-L9/Cursor-Governance only, your session source. Attach nothing for it.
- Read-only (pre-authorized; attach with add_repo access "read", never push): Quantum-L9/l9-ci-core, l9-ci-sdk, l9-ci-debt-resolver, l9-ci-debt-intelligence, l9-ci-debt-lsp, l9-assurance, l9-harness, l9-conformance, l9-deploy, l9-graphiti-memory, l9-semantic-compiler-engine, l9-meta-injector, l9-constellation-topology, Cognitive.Engine.Graphs, Enrichment.Inference.Engine, .github (read via ops/scripts/org_dotgithub.read_org_file), plus l9-state, l9-pr-repair and the repo-template and command-center repos if add_repo admits them (decision CU2).
- A repo still unreachable is recorded as UNKNOWN in your ledger. It is never a workaround and never a question.
- GitHub reads use `gh api --method GET` (REST) only. Page with per_page=100&page=N, never --paginate. No GraphQL, no `gh pr`/`gh repo`.

## CAMPAIGN RULES (binding)
- Read-only everywhere except your claimed paths. In any repo, never open a PR, comment, label, review, push or merge, except your own lane PR in Cursor-Governance. Peer campaigns (cg-drain-12-16 "CTO 12-16", "CI Constellation integration", "Meta-Topology Loop") own their repos' work; do not touch their branches or PRs.
- No new capability. Use only shipped or merged tools. A tool run from source at an unreleased revision is marked `source_bound: true` and never described as released.
- Assurance/Harness verdicts are SHADOW evidence and advisory only. The `l9.tests` observations in Assurance #77 / Harness #49 are derived.
- CI minutes are WALL-CLOCK runner minutes from job started_at/completed_at. The timing endpoint reports billable_ms=0. Never write dollars or "billed".
- Every finding row ends in exactly one disposition: ROUTED, MEASURED or PARKED. You PROPOSE the route (`ROUTED{to, via, ref: "proposed"}`); the CTO sends notices and files issues and then fills in the ref (decision CU4). Do not file issues or send notices yourself.
- Findings are evidence-bound. Every number reproduces from a committed evidence file or a cited run/artifact id with its sha256. Unknown stays `UNKNOWN`, never guessed.
- Evidence files are each under 1 MB. Larger raw dumps are cited by run or artifact id plus sha256, not committed.
- Exclusions (do not analyse as work items): Meta–Topology 8/8 closure, packet feed and release qualification, defense-pack publication, LSP effectiveness feedback, Resolver↔PR Repair live delegation, Observability Core adoption, Assurance enforcement promotion, Z3 wiring, Core #655 implementation, Core #664 and the Meta pin.
- Repository-wide invariants: run only your lane's own test file. A full-suite run is refused by the gate; report it as `full suite NOT RUN (gate)` plus the CI result.

## PUBLISH
When the lane is done, scoped-commit your paths, then run `python3 ops/autonomy/l4_local.py begin --contract-id CU-HARVEST-12-17-<LANE>` (if not begun) and `python3 ops/autonomy/l4_local.py authorize-release` as one call. Then, as a separate call, run `PR_REMEDIATE=1 make pr`. Before make pr, write `.l9/pr/pr-intent.json` with title, problem and reviewer_focus for this HEAD. Then subscribe to your PR and fix every red check in the same turn. Never ask anyone to approve publishing.

## OWN THE PR
You own the lane PR until it is ready to merge: CI green at the live head and AUDIT PASS at that head. Commit the auditor's failing tests' fixes into your PR. Then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. You get new work only by CTO ASSIGN. You never merge.

## SCOPE
- Paths you may write (claimed, registry issue #1198, lane L2):
  - docs/campaigns/CU-HARVEST-12-17/lanes/L2.md
  - docs/campaigns/CU-HARVEST-12-17/L2/**
- You READ the schema docs/campaigns/CU-HARVEST-12-17/schema/finding.schema.json and the test tests/campaigns/test_cu_harvest_ledgers.py, which lane L1 creates. Never edit them.
  - If L1's PR has not merged when you need them, read them from L1's PR head (the CTO sends you its number by CTO ASSIGN).
  - Until then, collect data. The two lanes stay independent PRs.
- Base: origin/main. No stacking.
- Non-goals: implementing receipt reuse (Core #655); changing any workflow; removing any check.

## TASK
1. Window: 2026-12-03T00:00Z to T0. For each reachable repo, collect:
   - runs: `GET repos/{o}/{r}/actions/runs?created=>=2026-12-03&per_page=100&page=N`;
   - jobs: `GET actions/runs/{id}/jobs?per_page=100`;
   - phase durations: where present, the `l9-core-phase-durations-<run>-<attempt>-<matrix>` artifact (l9.core-phase-durations/v1).
2. Runner minutes = the sum of the job wall-clock time (completed_at − started_at). Label it "wall-clock runner minutes (billable unavailable: timing billable_ms=0)".
3. Waste classes. Measure each one; never estimate it.
   - identical_tree_repeat: same `commits/{head_sha}` tree.sha, same workflow, and a conclusive earlier run. Every repeat after the first is avoidable. The org-ci subset is the **Core #655 savings baseline**: state it as one number with its method, as an upper bound.
   - superseded: a cancelled run, or a run that finished after the PR head moved. Count the minutes after the head moved.
   - rerun_attempts: run_attempt > 1 on an unchanged head.
   - repeated_central_failure: runs that failed on a central CI cause. Join to L1's cause ids when L1's ledger is readable; otherwise use the ci-triage class `upstream:core`.
   - dependency_install: setup/install phase seconds ÷ run seconds, per repo.
   - low_decision_value: a check that changed no merge outcome in the window. This is a CANDIDATE only; never assert it is removable.
4. Founder-intervention census, same window:
   - Sources:
     - (a) list_sessions is not available to you, so the CTO gives you a session dump by CTO ASSIGN; use only that;
     - (b) committed `docs/campaigns/**/handoff/decisions.json` and `docs/campaigns/**/decisions*.json` in Cursor-Governance;
     - (c) PR and issue comments by the operator's GitHub account (`GET repos/{o}/{r}/issues/comments?since=2026-12-03`). Use the account only to filter locally, and never write it into the ledger: record it as `operator`.
   - Classify each as merge approval, tool-prompt approval, cto-grants registration, L-1 re-paste, credential/setup, or strategic decision.
   - Mark it avoidable only by naming the existing shipped capability or recorded ruling that would have resolved it.
5. Write L2/findings.jsonl and L2/REPORT.md. Waste is ranked by avoidable minutes and interventions by count × avoidability. Propose routes per CU4.

## SPEC
Spec file: docs/campaigns/CU-HARVEST-12-17/lanes/L2.md (commit it in your PR; it restates this TASK and these criteria, and carries `Brief-SHA256: <sha256 of this brief>`).
Acceptance criteria:
- Every waste row states measured wall-clock minutes and cites the run ids it was computed from, with the raw jobs JSON committed or cited by sha256.
- REPORT.md states the Core #655 identical-tree baseline as a single number of wall-clock runner minutes over the window, with its method.
- REPORT.md contains no dollar amount and no "billed" figure, and labels every minute figure as wall-clock.
- Every Founder intervention row has a class, an avoidable yes/no, and, when yes, the named existing capability or recorded ruling.
- tests/campaigns/test_cu_harvest_ledgers.py passes on L2/findings.jsonl.

OPERATOR DECISIONS (verbatim from decisions.json; binding on this lane; a superseded decision is omitted):
CU1 [2026-12-17T00:08:49Z] Reporting line for CU-HARVEST-12-17 relative to CTO 12-16
  Answer: A — peer root CTO, collision-avoidance only
  Note: Founder 2026-12-17: 'you and the other cto are peers make sure your work doesn't collide but work mostly independently' (supersedes earlier answer 'Nest under CTO 12-16')
CU2 [2026-12-17T00:08:56Z] Treatment of out-of-scope repos (l9-state, repo template, command center, l9-pr-repair)
  Answer: A — attach read-only via add_repo; residual UNKNOWN
  Note: Founder 2026-12-17 answer: Attach read-only
CU3 [2026-12-17T00:09:10Z] Ledger home
  Answer: A — docs/campaigns/CU-HARVEST-12-17/ in Cursor-Governance, one PR per lane
  Note: CTO-decided (policy-determined realization, one_pr_per_lane)
CU4 [2026-12-17T00:09:17Z] Finding routing rule
  Answer: A — peer-owned area -> direct CTO NOTICE to that peer; unowned repo -> one issue per upstream cause; no access -> Founder BLOCKERS; strategic -> Founder
  Note: CTO-decided per approved plan Phase 3
