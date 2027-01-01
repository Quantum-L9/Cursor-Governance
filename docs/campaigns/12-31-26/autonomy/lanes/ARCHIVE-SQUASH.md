Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: ARCHIVE-SQUASH
Brief-Kind: builder
Brief-SHA256: 4c29a83050b96f996c083a0225fd01f96e008e29d2ad61835655b1fe1536962e
Repository: Quantum-L9/Cursor-Governance

# ARCHIVE-SQUASH: a squash-merged branch is not unpushed work

## CONTEXT
`ops/autonomy/branch_inventory.py` decides whether an agent's session is safe to archive. It names its own gap: after a squash merge whose remote branch is deleted, the branch's commits are on no origin branch, so it reads UNPUSHED. Every pull request of our pools is merged that way, so no agent that delivered work can pass. The master approved this lane with exactly the limits below. Issue #1991 reports the same problem.

## WRITE PATHS
- `ops/autonomy/branch_inventory.py`
- its existing tests, or one new file beside them, under `tests/ops/autonomy/`
- text that describes the check, where it would become wrong
- `docs/campaigns/12-31-26/autonomy/lanes/ARCHIVE-SQUASH.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/ARCHIVE-SQUASH.md`, with the `Brief-SHA256:` line in its header.

- A branch, or a detached worktree head, that would read UNPUSHED is CLEAN when its tip equals the head SHA of a merged pull request in the same repository as its origin. Equality of the two SHAs and nothing softer: no comparison of content, titles or branch names.
- The report names the pull request that proves it, for each such branch.
- GitHub that cannot be reached, refuses, or gives an answer that cannot be read leaves the branch UNPUSHED, and the report says why. A repository whose origin is not on GitHub keeps today's answer.
- Ask GitHub over REST, in the way other tools here do, and only for branches that would otherwise be UNPUSHED.
- Stashes, local tags, other local refs and uncommitted changes keep today's rules.

Acceptance criteria:
- Tests: a squash-merged branch is CLEAN; the same branch with one more local commit is UNPUSHED; a closed but unmerged pull request is UNPUSHED; a tip merged only in another repository is UNPUSHED; GitHub out of reach is UNPUSHED.
- For each of these, show that the test fails when its rule is taken out.
- No test sends a request to GitHub.
- The pull request closes #1991.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

The brief ends here. The rest is the builder's.

## WHAT WAS BUILT

- For a tip that would read UNPUSHED, the inventory asks `GET repos/<owner>/<name>/commits/<tip>/pulls` through `gh api`. One entry has to be merged, have this tip as its head commit, and belong to origin's repository.
- With that proof the entry is CLEAN and has `merged_pull_request: <owner>/<name>#<n>`. Without it the entry stays UNPUSHED and has `merged_pull_request_check: <why>`. The report's schema name is unchanged; these two fields are new.
- "Origin's repository" is the URL in the git configuration, and its host must be `github.com`. Any other host is never asked about and gets no new field. A renamed repository whose origin still has the old name gets no proof, so its branch stays UNPUSHED.
- One commit is asked about once. If `gh` is missing or a call times out, the rest of that run does not ask again.

## EACH RULE TAKEN OUT

In `tests/ops/autonomy/test_branch_inventory_squash.py`, with one rule removed from the code at a time:

| Rule removed | Tests that then fail |
|---|---|
| the proof itself | `test_a_squash_merged_branch_is_clean_and_names_its_pull_request` and 13 more |
| the tip equals the head commit | `test_one_more_local_commit_is_unpushed`, `test_an_earlier_commit_of_the_pull_request_is_unpushed` |
| the pull request is merged | `test_a_closed_unmerged_pull_request_is_no_proof` |
| it is in origin's repository | `test_a_merge_in_another_repository_is_no_proof` |
| a failed call is no answer | `test_a_failed_call_is_no_proof_whatever_it_printed` and 3 cases of `test_github_that_gives_no_answer_leaves_the_branch_unpushed` |
| the host is GitHub | `test_an_origin_that_is_not_on_github_keeps_its_answer`, all 3 cases |

## A REAL RUN

On this builder's own clone, the branches of #2488, #2494 and #2500 read CLEAN, each with its pull request. A branch that was never pushed stays UNPUSHED: GitHub answers HTTP 422, because it does not know the commit.
