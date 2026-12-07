# Lane P2-C — PEC publishes per task, from its own integration branch, and can stack on an open PR

## EVIDENCE
Ledger rows are in docs/campaigns/12-03-26/pec-hardening/PATCH_LEDGER.md. Read each issue before you design.
- C3 (#1444): PEC must publish one task from its campaign_sha itself. The pubtask2.sh and campaign_pub_sync.sh operator patches must not be needed.
- G4d (#1469): the integration branch tracks its source revision and must not drift from it.
- H2 (#1482): the publish entrypoint resolves programs/<cid>/integration/campaign__<cid> itself, with no hand-made worktree.
- H3 (#1485): a campaign may declare base_ref (pull/N/head or a SHA) or STACK_ON=<pr>.
  - The base SHA is recorded, disjointness is re-checked against it, and the publish goes to that PR's branch.
  - An expected_revision that disagrees with the isolation base fails closed at check-input. Today it binds evidence to origin/main silently.

## SPEC
1. One task publishes from its own campaign_sha through the governance make pr path. Every gate runs: overlap, gitleaks, L4 release and file scope. It is never a hand script.
   - Tests: a single-task publish succeeds, and a task whose campaign_sha is not in the integration branch is refused.
2. The publish entrypoint resolves programs/<cid>/integration/campaign__<cid> itself and creates or reuses the integration worktree. A missing campaign, or a dirty foreign worktree, is refused, never overwritten.
3. The integration branch records the source revision it was built from. A publish whose integration branch no longer descends from that recorded source fails closed and names both SHAs.
4. Stacking.
   - base_ref in the campaign source, or STACK_ON=<pr>, resolves to an exact SHA, which is recorded in the receipt.
   - Disjointness is re-checked against that base, and publication targets that PR's head branch (make pr's PR_STACK semantics).
   - An expected_revision that disagrees with the isolation base is refused at check-input, naming both SHAs.
   - Tests in both directions: a correct stack is allowed; a base that disagrees with expected_revision, or is undeclared, is refused.
5. No change to credential handling, no new publisher, no merge.

## Lane decisions

Recorded by the builder; the CTO (session_01FYrDGZjJbJujMWivKHEk5R) owns any change.
