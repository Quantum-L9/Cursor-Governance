<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
Brief-Kind: builder

# Launch brief: CORE-CODEQL-OOM

## CAMPAIGN

- Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` revision 4, amendment A1. Pack `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` (README.md, DECISIONS.md, LANE_MATRIX.md, FRONTIER.md).
- REPOSITORIES: `l9-ci-core` (write, lane paths only); every other repository read-only.
- Base: `PR #431 head 9baa91e8543f9945c29ea3fbea90940bc30e1ac0`.
- Finish PR #431 in place: `git fetch origin agent/claude-code/core-codeql-oom-r2`, then create a worktree on that branch with the governance `worktree_add_wired.sh`. Do not use `agent_worktree_start.sh` (it branches from `origin/main` and would open a new PR).
- First action: `/coding-agent` mode on; no code change until it reports ACTIVE.

## DECISIONS

Read DECISIONS.md D18-D28 before any change. D19 (no Core change that forces a consumer CI failure or repin) binds every Core lane.

## SPEC

`docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/lanes/CORE-CODEQL-OOM.md`.

## PUBLISH

Scoped commits, then `l4_local.py authorize-release` and, as a separate call, `PR_STACK= PR_REMEDIATE=0 make pr` from the governance clone with `WS` set to the lane worktree; it advances PR #431. No raw push, no merge, no release, no settings change.
