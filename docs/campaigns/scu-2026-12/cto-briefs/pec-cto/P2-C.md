CTO ASSIGN P2-C (pec-hardening-2026-12, wave 2). This message is the whole brief. Read the common brief: CAMPAIGN, CONSTRAINTS and PUBLISH are the same as your L2-P1C lane. Use a new worktree: `bash ops/scripts/agent_worktree_start.sh --agent-id claude-code --task-id P2-C`.

# Lane P2-C: PEC publishes per task, from its own integration branch, and can stack on an open PR

## EVIDENCE (ledger rows in docs/campaigns/12-03-26/pec-hardening/PATCH_LEDGER.md; read each issue before you design)
- C3 (#1444, pec-no-per-task-publication): pubtask2.sh and campaign_pub_sync.sh were operator patches. PEC must publish one task from its campaign_sha itself.
- G4d (#1469, pec-integration-branch-tracks-source): the integration branch must track its source revision, not drift.
- H2 (#1482, pec-publish-needs-integration-worktree): a PEC publish entrypoint must resolve programs/<cid>/integration/campaign__<cid> itself. No hand-made worktree.
- H3 (#1485, pec-cannot-stack-campaign-on-open-pr): a campaign declares base_ref (pull/N/head or a SHA) or STACK_ON=<pr>. The base SHA is recorded, disjointness is re-checked there, and the publish goes against that PR's branch. An expected_revision that disagrees with the isolation base fails closed at check-input; today it binds evidence to origin/main silently.

## WRITE PATHS
- environment/program-execution/scripts/** for the publish and stack code, plus the owning tests under environment/program-execution/scripts/tests/.
- ops/make/program-execution.mk, only for a publish target that calls the governance `make pr` (no alternative publisher).
- The PEC schemas a declared base_ref or STACK_ON field needs, with their regenerated digest manifests: environment/program-execution/MANIFEST.json, core/MANIFEST.yaml, controller-template/MANIFEST.yaml.
- docs/campaigns/pec-hardening-2026-12/lanes/P2-C.md (spec).
- First push: an empty placeholder environment/program-execution/scripts/tests/test_pec_publish_stack_audit.py with only a module docstring, so the auditor has a file.
- Anything else is a CTO-QUESTION. Hosted-worker limits (HX3) do not apply to you, since you are a Claude cloud agent. Still, you never touch ops/autonomy gates, CANONICAL_LAW.md, AGENTS.md, governance/*/MODE.yaml or the memory lane.

## SPEC (commit verbatim to the spec file)
1. One task publishes from its own campaign_sha through the governance `make pr` path. The publish runs every gate: overlap, gitleaks, L4 release, file scope. It is never a hand script. Tests: a single-task publish succeeds, and a task whose campaign_sha is not in the integration branch is refused.
2. The publish entrypoint resolves programs/<cid>/integration/campaign__<cid> itself and creates or reuses the integration worktree. A missing campaign or a dirty foreign worktree is refused, never overwritten.
3. The integration branch records the source revision it was built from. A publish whose integration branch no longer descends from that recorded source fails closed and names both SHAs.
4. Stacking: base_ref in the campaign source, or STACK_ON=<pr>, resolves to an exact SHA. The SHA is recorded in the receipt, disjointness is re-checked against that base, and publication targets that PR's head branch (PR_STACK semantics of make pr). An expected_revision that disagrees with the isolation base is refused at check-input with both SHAs. Tests cover both directions: a correct stack is allowed, and a disagreeing or undeclared base is refused.
5. No credential handling changes, no new publisher, no merge.

## PUBLISH
Commit locally as you go. This lane shares the digest manifests with the open chain #1502 <- #1503 <- P2-B2, so when it is done publish with `PR_STACK=auto PR_REMEDIATE=0 make pr` onto the chain tip that exists at that moment. Run authorize-release as its own call first. Regenerate the manifests after merging the parent, never by hand. Link #1444, #1469, #1482 and #1485 in the PR body. Report `CTO-STATUS: published P2-C <pr> <head>`.
