<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
Brief-Kind: builder

# Launch brief: S-MYPY

## CAMPAIGN

- Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` revision 4. Pack `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` (README.md, DECISIONS.md, LANE_MATRIX.md).
- REPOSITORIES: `l9-ci-debt-resolver, l9-ci-debt-lsp, l9-ci-debt-intelligence` (read-only); every other repository read-only.
- Base: `l9-ci-debt-resolver 4da3302d8f2aa9fad35d47ac589c216fd9627ed5; l9-ci-debt-lsp 2f912a7dee0cdeba27f2d5479c310eedcc05fecb; l9-ci-debt-intelligence 3838b5a6f41a00a056aab55a220fc94041874282`.
- Read-only lane: use the pinned checkouts at the base SHAs; write only the lane receipt outside every repository.
- First action: `/coding-agent` mode on; no code change until it reports ACTIVE.

## DECISIONS

Read DECISIONS.md D18-D24 before any change. D19 (no Core change that forces a consumer CI failure or repin) binds every Core lane.

## SPEC

`docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/lanes/S-MYPY.md`.

## PUBLISH

No commit and no PR. Return the receipt named in the lane spec.
