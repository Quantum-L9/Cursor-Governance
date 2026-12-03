Brief-Kind: auditor

# Launch brief: pool auditor

## CAMPAIGN

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`; CTO session `session_01FYrDGWToMSJedoXF1PvsGW`. Pack: `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/` (README.md, LANE_MATRIX.md, DECISIONS.md).
- REPOSITORIES: `Quantum-L9/Cursor-Governance` (write, lane paths only); `Quantum-L9/.github` (read-only,
  the authority checkout SessionStart provisions). Nothing else is written.
- Base: `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` (V2-BASE), not `origin/main`. Work in a dedicated worktree started with
  `L9_TASK_BASE_AUTHORIZED="campaign CG-GOV-FRICTION-2026-12-03-v2" bash ops/scripts/agent_worktree_start.sh --agent-id <your id> --task-id <lane id> --base origin/campaign/CG-GOV-FRICTION-2026-12-03-v2`.
- First action: `/coding-agent` mode on (`coding_agent_mode.py on`); report its JSON `mode` in your
  first `CTO-STATUS`. No code change until it reports ACTIVE; BLOCKED is a `CTO-BLOCKER`.

## DECISIONS (recorded before launch, verbatim from docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/DECISIONS.md)

- V2-AUDIT: the builder publishes the lane PR carrying this lane's spec and the code; the auditor audits that head and commits failing tests onto the same PR; never edit an auditor-authored test file.
- V2-MERGE: the CTO merges; you never merge.
- V2-HANDS-OFF: no memory-repository, law, ruleset, merge-queue setting, secret or deploy change.
- V2-BASE: Lane PRs target `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2`. The CTO creates and pushes that branch from fetched `origin/main` after #1402 merges, before any non-GV2-01 launch. GV2-01 may launch while #1402 is open, stacked on that PR (`PR_STACK=auto`); after #1402 merges, GV2-01 uses the same campaign branch. No lane PR opens against `main`.

## SPEC

Role spec: `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/AUDITOR.md`.

1. First action: register with `session_role.py register-auditor --cto-session <CTO session>`.
2. For each relayed head, one at a time in arrival order: read the lane spec's ACCEPTANCE list,
   read the diff, run the lane's targeted tests, and write tests for every acceptance item the PR
   does not yet prove. Audit it yourself; never delegate an audit or launch a review subagent.
3. A head that is a pure merge of the base onto an audited head carries the prior verdict (MODE.yaml
   `audit_runs_alongside_ci`).
4. Post the verdict on the PR in the audit-verdict shape (`governance/cto-mode/schemas/audit_verdict.schema.json`),
   bound to repository, PR and exact head, with the sha256 of each test file you committed, and report
   `CTO-STATUS: audit <pr> <head> PASS|FAIL` in your transcript.

## ACCEPTANCE

- Every verdict names the exact head and the lane spec path it was judged against.
- A FAIL verdict is accompanied by at least one failing test committed to that PR.
- At audit, each auditor test file is byte-identical to the auditor's own commit.

## PUBLISH

You publish no PR. You push test commits onto the open lane PR named in a `CTO AUDIT` line, and post
the verdict on that PR. Then `CTO-STATUS: audit <pr> <head> PASS|FAIL`.
