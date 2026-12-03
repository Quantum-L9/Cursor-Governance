# CG-GOV-FRICTION-2026-12-03-v2

Cursor-Governance friction campaign, round 2. CTO session `session_01FYrDGWToMSJedoXF1PvsGW`
(Claude Code cloud), opened 2026-12-03 under the operator's instruction: "read the governance end
session briefs ... identify the next 5-10 highest leverage items to fix, build a campaign pack and
launch coding agents making sure projections are working ... Don't ask me for anything ... just
get it done".

## Precondition

CTO mode and the default projection binding were BLOCKED: `.github` v3.46.0 (ADR-043, merged as
`acbd296`) made `contracts-conformance@1` non-producible and left `operating_plane_v2` STALE.
Cursor-Governance #1402 (lane G28 of the v1 campaign) re-binds to `@2` and re-produces every
producible bundle at `acbd296`. `cto_mode.py on` must report ACTIVE in the worktree that launches.

Launch is two rules, not one (decision V2-BASE):

- **GV2-01 may launch while #1402 is open.** It stacks on #1402 (`PR_STACK=auto`, branch
  `claude/determined-pascal-tqnjoh`), so that worktree already contains the rebind. This is the
  only pre-merge child. It does not open a pull request against `main`. If #1402 has already
  merged, GV2-01 uses the campaign integration branch below instead of `origin/main`.
- **Every other lane, and the auditor, wait until #1402 has merged** and `cto_mode.py on` reports
  ACTIVE from the governance clone. The CTO then creates and pushes
  `campaign/CG-GOV-FRICTION-2026-12-03-v2` from that fetched `origin/main` before any of those
  launches. Their worktrees pass `L9_TASK_BASE_AUTHORIZED="campaign CG-GOV-FRICTION-2026-12-03-v2"`
  and `--base origin/campaign/CG-GOV-FRICTION-2026-12-03-v2`. They publish with
  `PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2 PR_STACK= PR_REMEDIATE=0 make pr`.
  They do not open pull requests against `main`.

## Sources read

| Source | Path |
|---|---|
| v1 campaign handoff (halt 2026-12-02) | `docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/handoff/HANDOFF.md` |
| Master CTO end-session (LAST-MILE) | `docs/campaigns/12-01-26/LAST_MILE_MASTER_CTO/handoff/MASTER_CTO_END_SESSION_2026-12-01.md` |
| Master CTO decisions 2026-12-02 | `docs/campaigns/12-02-26/MASTER_CTO/DECISIONS.md` |
| Website-Bot/SEO-Bot C9 friction brief | `docs/end-session-briefs/2026-12-01-website-seo-bot-campaign-9/GOVERNANCE_FRICTION_BRIEF.md` |
| Memory Layer 3 friction brief | `docs/end-session-briefs/2026-11-30-layer3-memory-agent-interaction-repair-v1/GOVERNANCE_FRICTION_BRIEF.md` |
| Executor design evidence (registry mirror) | `docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/EVIDENCE.md` |

Every v1 handoff PR was verified on GitHub before selection: the merge-queue chain, E2-E5, G30,
G13, G27, G35 and CI-DEDUP-CG have landed; they are not re-opened here.

## Selection (highest leverage first)

| Lane | Why it is next |
|---|---|
| GV2-01 AUDITOR-MODE | The auditor is a first-class role (operator ruling 2026-12-01) with no projection binding; `.github` v3.46.0 admitted `l9.projection/auditor-execution@1`, so v1 lane G26 is now unblocked. Every audit in every campaign depends on it. |
| GV2-02 RUNNABLE-REFUSALS | `make pr` refusals print commands the execution gate itself refuses (`authorize-release && make pr`), and stale kernel steps. Hit on every publish retry (C9 friction 1, 2, 16). |
| GV2-03 OVERLAP-DECLARED-GENERATED | The overlap gate blocks repository-regenerated files (C9 friction 12: ~40 minutes of rerouting, a refused `PR_OVERLAP=ignore`). |
| GV2-04 ISOLATION-SCOPE | The shared-worktree gate denies `git worktree add` and branch switches in scratch and non-governed clones where its rationale does not apply (C9 friction 3; hit again this session on a compiler clone). |
| GV2-05 REGISTRY-ADOPT | The campaign registry mirror failed in every repository for two campaigns (no claim yet, or a claim owned by an archived CTO), so decisions lived only in local files. |
| GV2-06 PUBLISH-HANDOFFS | The Stop hook demands both post-publish handoffs again after every `make pr` (C9 friction 6). |

Deferred, with reason:

- `architecture_intelligence` bundle: STALE and unproducible at `acbd296` (`AMBIGUOUS_SEMANTICS`,
  `gate-sdk` in `technology_capabilities` and `repository_registry`, from `.github` #254). The fix is
  semantics in `Quantum-L9/.github` (spec PR `.github` #288) and needs owner admission. Recorded as
  session debt `architecture-intelligence-ambiguous-gate-sdk`.
- `coding-agent-domain-binding.yaml` pin to `@2`: upstream `l9.domain-consumer-binding/coding-agent@1`
  and `gar@1` still require `@1` at `acbd296`; it moves when `.github` publishes their successors.
- v1 #1325 (G28 acceptance tests): stays open until the two items above land; its file assertions
  for generated receipts (`predecessor: ...@1`) need the auditor's amendment then.
- l9-graphiti-memory: on hold (owner decisions MEM-DEFER, MEMORY-HANDS-OFF).
- Law, rulesets, merge-queue settings, secrets: owner-reserved (OP-DELEGATE); none is touched.

## Files

- [LANE_MATRIX.md](LANE_MATRIX.md): lanes, exclusive write paths, order.
- [DECISIONS.md](DECISIONS.md): decisions recorded for this campaign.
- `lanes/*.md`: one spec per lane (each lane PR carries its spec, SPEC-IN-PR).
- `briefs/*.md`: the launch brief each pool agent receives (`cto_mode.py launch-spec --brief`).
