<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
Brief-Kind: builder

# Launch brief: CORE-SHADOW

## CAMPAIGN

- Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` revision 4, amendment A1. Pack `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` (README.md, DECISIONS.md, LANE_MATRIX.md, FRONTIER.md).
- REPOSITORIES: `l9-ci-core` (write, lane paths only); every other repository read-only.
- Base: `stacked on PR #420 head ad1f9e6df2d94ed3e3c10f4159cef479fa81373d (PR_STACK=auto)`.
- Stacked: start from the parent PR head with `L9_TASK_BASE_AUTHORIZED=<campaign rev 4 D18 stack on the parent PR>` (rule 96 §2) and `agent_worktree_start.sh --base origin/agent/builder-d/ci-class-base-fetch`. Pass `--base` explicitly: without it, `PR_STACK=auto` resolves the open-PR chain tip, which is ambiguous while several PRs are open.
- First action: `/coding-agent` mode on; no code change until it reports ACTIVE.

## DECISIONS

Read DECISIONS.md D18-D28 before any change. D19 (no Core change that forces a consumer CI failure or repin) binds every Core lane.

## SPEC

`docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/lanes/CORE-SHADOW.md`.

## PUBLISH

Scoped commits, then `l4_local.py authorize-release` and, as a separate call, `PR_STACK=auto PR_REMEDIATE=0 make pr` from the governance clone with `WS` set to the lane worktree. No raw push, no merge, no release, no settings change.
