<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
Brief-Kind: builder

# Launch brief: RES-FEEDBACK

## CAMPAIGN

- Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` revision 4, amendment A1. Pack `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` (README.md, DECISIONS.md, LANE_MATRIX.md, FRONTIER.md).
- REPOSITORIES: `l9-ci-debt-resolver` (write, lane paths only); every other repository read-only.
- Base: `4da3302d8f2aa9fad35d47ac589c216fd9627ed5`.
- Start a dedicated worktree with the governance `agent_worktree_start.sh`.
- First action: `/coding-agent` mode on; no code change until it reports ACTIVE.

## DECISIONS

Read DECISIONS.md D18-D28 before any change. D19 (no Core change that forces a consumer CI failure or repin) binds every Core lane.

## SPEC

`docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/lanes/RES-FEEDBACK.md`.

## PUBLISH

Scoped commits, then `l4_local.py authorize-release` and, as a separate call, `PR_STACK= PR_REMEDIATE=0 make pr` from the governance clone with `WS` set to the lane worktree. No raw push, no merge, no release, no settings change.
