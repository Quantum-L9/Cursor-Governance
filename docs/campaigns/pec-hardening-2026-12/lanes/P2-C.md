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

- **Entrypoint.** `run_campaign.py publish --campaign <cid> [--task <TASK>]`, also
  `make -f ops/make/program-execution.mk pec-publish CAMPAIGN=<cid> [TASK=<TASK>]`.
  It calls `campaign_publish`, which runs only the governance SSOT
  `make -C <ssot> pr WS=<tree>`. A whole-campaign publish still requires every
  required task COMPLETED.
- **Integration worktree.** `programs/<cid>/integration/campaign__<cid>` is reused when
  it is a worktree of the target on `campaign/<cid>`. A path there that is anything else
  is refused (`INTEGRATION_WORKTREE_FOREIGN`) and left untouched. When it is absent, a
  worktree that already has the branch checked out is reused; otherwise the canonical
  worktree is created on the existing branch. A missing workspace or branch is
  `CAMPAIGN_MISSING`.
- **Source record.** `ensure_integration_branch` writes
  `runtime/INTEGRATION_SOURCE.json` (`l9.program-execution.integration-source.v1`) with
  the exact commit `campaign/<cid>` was created from. It is written only when the branch
  is created: a branch that already existed gets no made-up source. Publication refuses
  a missing record (`INTEGRATION_SOURCE_UNRECORDED`) and a head that no longer descends
  from it (`INTEGRATION_SOURCE_DRIFT`, naming both SHAs). Campaigns armed before this
  lane have no record and must be re-armed to publish.
- **One task.** The source is the Controller's integration receipt
  `receipts/integration/<TASK>.json`. Its `campaign_sha` must be on `campaign/<cid>`
  (`TASK_NOT_INTEGRATED` otherwise). The task branch `pec/<cid>/<task>` is created once,
  in `programs/<cid>/publish/<TASK>`, at the publication base plus exactly the task's
  `integrated_commits`. A task that does not apply alone is refused
  (`TASK_NOT_INDEPENDENT`), as is a branch or path this publisher did not prepare
  (`TASK_BRANCH_FOREIGN`). Records go in `runtime/publications/<TASK>.json`.
- **Stack declaration.** `targets[].base_ref` (`pull/<N>/head` or a commit id; added to
  `campaign-source.schema.json`) or `STACK_ON=<pr>` / `--stack-on`. The two spellings
  must agree. `STACK_ON` with several targets is ambiguous. A commit id must be the head
  of exactly one open PR of the same repository, because publication needs a PR branch.
  Resolution is read-only: `gh api --method GET repos/<o>/<r>/pulls/<n>`.
- **Record and binding.** The first run records the resolved base in
  `runtime/STACK_BASE.json` (`l9.program-execution.stack-base.v1`), and a resume reuses
  it. The admit stage checks the target clone out at that commit, so EVID-001 binds to
  the stack base, not the remote default. Arm starts `campaign/<cid>` there.
- **Check-input.** A declared `expected_revision` that is not the resolved stack base is
  refused, naming both SHAs. A sentinel (`UNKNOWN`) is accepted and binds to the base.
  An unstacked campaign reads nothing from GitHub. Pending a CTO answer: whether an
  unstacked campaign's `expected_revision` must also equal the remote default tip.
- **Publication on a stack.** `PR_BASE=origin/<pr head ref>`, with `PR_STACK` empty so
  `make pr` does not re-resolve to another chain tip, and `L9_TASK_BASE_AUTHORIZED`
  naming the declared base, the explicit non-main declaration the main-bound gate (E4)
  accepts. At publish time the PR is re-read: it must be open on the same branch, and
  its reported head must equal the fetched branch.
- **Disjointness re-check.** The integration branch must have been built from the
  recorded base and must descend from it. If the PR head moved since the record, the
  move must descend from the recorded base and change no file the campaign changed
  (`STACK_BASE_NOT_DISJOINT`, naming the files). Otherwise it is refused.
- **Unchanged.** No credential handling, no new publisher, no merge.
  `campaign_publish.py` still carries no `gh`, `push` or `create` token; the GitHub
  reads live in `campaign_stack.py`.
