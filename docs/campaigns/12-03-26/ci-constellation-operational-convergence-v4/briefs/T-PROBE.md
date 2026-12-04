<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
Brief-Kind: builder

# Launch brief: T-PROBE

## CAMPAIGN

- Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` revision 4, amendment A1. Pack `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` (README.md, DECISIONS.md, LANE_MATRIX.md, FRONTIER.md).
- REPOSITORIES: `l9-ci-sdk` (read-only); every other repository read-only.
- Base: `e9407b71054eca7d2c1c2fdef9e63e6dbf268a02`.
- Read-only lane: use the pinned checkouts at the base SHAs; write only the lane receipt outside every repository.
- First action: `/coding-agent` mode on; no code change until it reports ACTIVE.

## DECISIONS

Read DECISIONS.md D18-D28 before any change. D19 (no Core change that forces a consumer CI failure or repin) binds every Core lane.

## SPEC

`docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/lanes/T-PROBE.md`.

## PUBLISH

No commit and no PR. Return the receipt named in the lane spec.
