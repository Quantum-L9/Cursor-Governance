# Merge-queue activation runbook: Cursor-Governance `main` only

Owner: the operator activates. Agents prepare, prove and report; no agent edits a ruleset, enqueues outside
`stack_safe_merge.py --queue`, or dequeues. Scope (operator, 2026-12-01, verbatim): "it's important to NOT break merging
without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other repo's stay as
they are". Every other repository keeps today's merge path byte-identical.

Read on `main` @ `5ef08c93` / `51ac9cb2` and the live API on 2026-12-01 ~21:05Z by the Cursor-Governance CTO.

## 1. Preconditions (minimum set merged first)

| Item | Why |
|---|---|
| G34 (#1302) | strict/bypass refusal, the base MQ-f re-reads under a queue |
| MQ-a | the merge tool's queue fixes, regression fixtures for every non-queue repository shape |
| MQ-f | G34's "behind" meaning under a queue |
| MQ-c | denies enqueue routes other than the tool (enqueue routes only) |
| MQ-e (item 1 and item 5 at least) | `make pr` refuses a push to a queued PR before pushing; `pr_board` named state "cannot resolve required workflow" |
| MQ-d (CANONICAL_LAW §6.2.17) | the law that permits enqueue through the tool; publishes last |
| MQ-b | only if `cto_train.py` is used under the queue |
| Orphan ref deleted (MQ2) | `refs/heads/gh-readonly-queue/main/pr-1140-6106fece3ce5469a1c983d27faefdff0dd226482` still exists |

## 2. What runs in the queue (verified)

Every required context reports on `merge_group`:

| Context | Workflow (main) | On `merge_group` |
|---|---|---|
| Lint and Type Check, Test Suite | `.github/workflows/l9-lint-test.yml:21-22` | bounded `make test-fast` (full suite only on schedule/dispatch, :26-31, #1162) |
| Root-file append-only gate | `.github/workflows/root-file-protection.yml:23` | judged against `merge_group.base_sha` (:52), never vacuous (:21-22) |
| governance-self-check | `.github/workflows/governance-self-check.yml:8` | diff steps use `MG_BASE_SHA` (:69, :77) |
| repo-hygiene | `.github/workflows/repo-hygiene.yml:8` | whole-tree checks |
| Analyze (central Core), org `workflows` rule (ruleset 21895545) | `org-ci.yml` in l9-ci-core | observed on all 23 November entries ("Organization CI (Core)") |

November 2026 queue (2026-11-21T17:51Z to 11-22T01:10Z, 23 entries, PRs #1113-#1142), average / max per entry:
Root-File 12 s / 17 s; repo-hygiene 10 s / 13 s; governance-self-check 63 s / 77 s; L9 Lint and Test 741 s / 865 s
(then the full suite, about 8500 tests, before #1162 bounded it); Organization CI (Core) 1283 s / 1611 s, the critical path.

The 8 failed entries were real regressions, not a stall. Job logs read: Test Suite 137038703068, 137032854539,
137029860680 ("2 failed, ~8500 passed" in 568-649 s); Core 137038894117, 137030178971 (step "Enforce repository
verification", 1055-1302 s). Both failures were `tests/ops/memory/test_egress_boundary.py`
(`test_real_tree_inventory_is_fully_allowlisted_and_unexpired`: new provider egress outside the allowlist,
`ops/secrets/provision_memory_operator_grants.py` and `environment/agents/adapters/manus/session_env.sh`;
`test_cli_entrypoint_runs_in_enforce_mode_and_passes`). Entries queued behind the culprit inherited it; every later
entry went green. Core re-runs the repository's tests in the queue, so an entry pays for its tests twice (cost question
with l9-ci-core). The same egress test is in the fast lane since G30 (#1300), so it now fails in minutes.

## 3. Ruleset settings (ruleset 20855699 "main-protection")

Today: `deletion`, `non_fast_forward`, `pull_request` (merge/squash/rebase allowed, thread resolution required),
`required_status_checks` with five contexts and `strict_required_status_checks_policy: true`. Analyze comes from the
organization ruleset 21895545 (non-strict).

Add a `merge_queue` rule:

| Setting | Value | Reason |
|---|---|---|
| merge_method | MERGE | keeps stack ancestry (MQ1; MQ-a 1f) |
| grouping_strategy | ALLGREEN | every entry's own checks must pass |
| max_entries_to_build | 3 | three speculative builds in parallel, each on the ones ahead |
| min_entries_to_merge / max_entries_to_merge | 1 / 3 | |
| min_entries_to_merge_wait_minutes | 5 | lets a group form without holding a lone entry long |
| check_response_timeout_minutes | 45 | Core max observed 27 min |

Group size trade. Size 1 isolates every failure and lands about 2-3 PRs an hour (Core 21-27 min per entry). A group of
N lands N PRs on one Core run; a red group is bisected by GitHub at about log2(N) extra Core runs. With November's 8 of
23 entries failing (~35%), groups above 3 spend more on bisection than they save; 3 lands up to about 7-8 PRs an hour
and costs at most 2 extra runs on a failure. Revisit after one week of data: raise to 5 if the entry failure rate is
below 10%.

Strict: turn `strict_required_status_checks_policy` OFF in the same change that adds the queue rule. The queue re-tests
every entry on the latest base, so strict only forces catch-ups (the #1271 / #1295 churn). Keep it ON until then.

## 4. Proofs after activation

1. One docs-only PR through `stack_safe_merge.py --queue`: all six contexts and Core report on
   `gh-readonly-queue/main/*`; the merge reads back on `main` with `merge_commit_sha` and `merged_by`.
2. Non-queue behaviour unchanged: (i) CI runs the MQ-a fixture suite covering every non-queue repository shape
   (organization rules only: CEG, Constellation.Gate, .github, Gate_SDK; l9-ci-core; EIE; l9-ci-sdk; Cursor-Governance
   without a queue); (ii) one real merge on a real non-queue repository after activation (the master CTO, on its next
   ordinary merge, reported).
3. A deliberately red PR (docs-only plus one failing assertion in a scratch test on its branch, never merged) is
   ejected: `main`'s sha unchanged, no `gh-readonly-queue` ref left, the PR open and unmerged.

## 5. Dequeue

GitHub's dequeue is GraphQL-only and GraphQL is refused on the agent surface, so MQ-a reports `DEQUEUE_UNSUPPORTED`.
Only the operator dequeues ("Remove from queue" in the GitHub UI). Agents never dequeue and never push to a queued PR's
branch: a push silently ejects the entry. MQ-e item 1 makes `make pr` refuse that push with the reason before pushing.
A queued PR that needs a fix is a CTO-BLOCKER to the master, and from the master to the operator.

## 6. Rollback (CANONICAL_LAW §6.2.17 item 5, as approved)

Remove the `merge_queue` rule and restore `strict_required_status_checks_policy: true`. Nothing in the repository
changes; `stack_safe_merge.py` detects the base live and returns to the non-queue path.

## 7. First live day (2026-12-07) and the org rollout bar

What went wrong on Cursor-Governance, and what now holds it:

| Friction | Cause | Fix |
|---|---|---|
| Batches of up to 4 PRs ejected together, no failed check | grouping was HEADGREEN, not the ALLGREEN this runbook specifies: the queue merged entries whose own checks were still running | operator set ALLGREEN ("Require all queue entries to pass required checks") |
| #1573, #1585 ejected twice each | both regenerated `environment/program-execution/*/MANIFEST.*`; GitHub runs no `l9-generated` driver, so their merge group could not be built | `github_merge_probe.py`; `--queue` holds a PR that conflicts with the queue tip; `regen_refresh.py`; `--train` |
| Every two PE PRs conflicted | `core/MANIFEST.yaml` carried a `summary` total every PR rewrote | summary removed; `make pr` regenerates PE manifests |
| Ejects reported only "remediate, then re-enqueue" | the tool read no cause | `eject_cause`: conflict / check_failed / no_visible_cause / undetermined |
| A person re-enqueued and re-merged all afternoon | nothing closed the loop | `stack_safe_merge.py --train <pr>...` |

**Bar for enabling a queue on another repository.** All of these, or do not enable it:

1. `merge_queue` rule with grouping ALLGREEN and merge method MERGE (a stack needs it).
2. `strict_required_status_checks_policy` off in the same change (section 3).
3. Every file the repository regenerates is either declared `merge=l9-generated` in its
   own `.gitattributes` and owned by a generator in `regen_refresh.REGENERATORS`, or not
   committed. A committed derived file with an aggregate line (a total, a count, a hash
   of the whole) conflicts between any two PRs that touch its inputs: remove the line.
4. The repository is listed in `ops/config/merge-queue.json`.
5. The three proofs of section 4 are run there and recorded.

