# Lane TRUSTED-REPLAY-TRIGGER — campaign cg-consolidation-12-11

Copy of the CTO lane brief (CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ`; original at
`.l9/cto-mode/lanes/TRUSTED-REPLAY-TRIGGER.md` in the CTO workspace). Brief-Kind: builder.
FIX-FIRST. Master ruling M-ANS-CG-117 authorizes this workflow edit; no other CI surface is in
scope.

## Spec

- Switch `.github/workflows/l9-projection-bundle-trusted-replay.yml` from `pull_request_target`
  to `pull_request`, with a same-repository guard on every job (fork PRs skip).
- Keep the trusted checkouts on the default branch and the protected main SHA; never check out or
  execute PR code beyond fetching the bundle as data.
- Update every test or validator that pins the trigger; targeted tests pass.
- After the PR opens, the replay workflow starts on it with jobs (not `startup_failure`); report its
  run id.

## Changes

| File | Change |
|---|---|
| `.github/workflows/l9-projection-bundle-trusted-replay.yml` | Trigger `pull_request_target` → `pull_request`. The `replay` and `status` jobs both require `github.event.pull_request.head.repo.full_name == github.repository` on a pull request. The driver checkout uses `ref: default_branch` on `pull_request` (there `github.sha` is the PR merge commit) and `github.sha` on push/dispatch (main). A new step records the SHA actually checked out, and that SHA becomes the attestation's `trusted_driver_sha` (previously `github.sha`). The workflow file joins the `pull_request` and `push` path filters, because under `pull_request` the definition comes from the PR. The trust-model header is rewritten. |
| `tests/test_extract_bundle_data.py` | The trigger set is now `{pull_request, push, workflow_dispatch}`. The rule "no `pull_request` trigger" becomes "no `pull_request_target`, and every job skips fork PRs". New assertion: the driver checkout ref is the default branch on `pull_request`. The checks on credentials, checkout heads, uploads and write scopes are unchanged. |
| `ARCHITECTURE.md` (tier `managed`) | Trigger description for the workflow. |

The pinned compiler and `Quantum-L9/.github` checkouts are unchanged. They are still pinned to SHAs
on those repositories' protected main, gated by the trust-gate step.

`tests/ops/scripts/test_pr_ci_test_coverage.py` already counts both `pull_request` and
`pull_request_target` as PR events, so it needed no change.

## Trust trade-off (recorded)

Under `pull_request` the workflow definition comes from the pull request, so a same-repository
author can change what runs, including the job that receives `GH_TOKEN`. Same-repository authors
already hold write access to this repository. Fork PRs run no job and receive no secret. The
startup failure that made `pull_request_target` unusable is recorded in
`docs/campaigns/cg-consolidation-12-11/evidence/REPLAY-STARTUP-FAILURE.md`.

## Evidence

- `actionlint` and `zizmor --offline` on the workflow: no findings.
- Targeted tests: `tests/test_extract_bundle_data.py`,
  `tests/ops/scripts/test_trusted_replay_status_matrix.py`,
  `tests/ops/scripts/test_pr_ci_test_coverage.py`,
  `tests/ops/scripts/test_required_ci_collects_all_tests.py`,
  `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`,
  `tests/ops/autonomy/test_planner_mode.py`, `tests/test_coding_projection.py`: 136 passed.
  Before the test edit, `test_trusted_workflow_reads_pull_requests_only_as_data` failed on the old
  "no pull_request" rule.
- The replay run on this PR is reported in the PR and in CTO-STATUS.

## Amendment: the pull_request run is advisory (audit F03, master ruling M-ANS-CG-228)

The ruling replaces the trade-off above. "There is no trust model for same-repository authors."

- The `status` job runs only on push and dispatch (`if: … && github.event_name != 'pull_request'`).
  A pull_request run posts no `l9/projection-bundle-trusted-replay/*` commit status, so its verdict
  appears only as its own `replay (…)` check runs. Those are advisory.
- The authoritative attestation is the push-to-main run, whose definition comes from the
  protected default branch.
- New tests in `tests/test_extract_bundle_data.py` (already in this PR's footprint and collected
  by the required check):
  - `test_trusted_replay_pull_request_run_posts_no_commit_status`: the status job excludes
    `pull_request`, it is the only `statuses: write` job, and `replay` posts no status.
  - `test_merge_policy_pr_board_and_admission_consume_no_replay_status`: `ops/autonomy/merge_policy.py`,
    `ops/autonomy/pr_board.py` and every tracked non-test Python module under `ops/`, `skills/`,
    `tools/`, `autonomy/` and `environment/` (admission and binding verifiers included) contain no
    `l9/projection-bundle-trusted-replay` reference.
- `tests/test_extract_bundle_data.py` now pins the same-repository guard on `replay` and the
  pull_request exclusion on `status`. `ARCHITECTURE.md` records the advisory PR run.
