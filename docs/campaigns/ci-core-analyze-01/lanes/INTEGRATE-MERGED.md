# INTEGRATE-MERGED — cto_integrate verifies a merged PR in place

Campaign `ci-core-analyze-01`. Builder lane (P2), one PR in
Quantum-L9/Cursor-Governance.

## Problem

`cto_integrate.py build` merges every train PR's head into the candidate, even
after the PR has merged. A squash-merged PR's pre-squash head then conflicts with
`main` wherever `main` moved since. The conformance-auditor campaign's close
needed two keep-main conflict resolutions because of this.

## Task (restated from the lane brief)

For a PR that GitHub reports merged, `cto_integrate` verifies it in place:

- confirm the merge commit (or squash commit) is an ancestor of origin/main;
- confirm the PR's file footprint is present on main;
- record the verdict, and never merge the old head again.

Unmerged PRs keep today's behaviour. PR state is read over REST only.
Fence: `cto_integrate` and its tests. No edit to `cto_mode.py`,
`session_role.py`, `first_publication_gate.py` or any AUDITOR-SECTION.

## Changes

- `ops/autonomy/cto_integrate.py`:
  - `read_pr_states` reads each train PR live over REST: `GET /pulls/<n>`, plus
    the paged `/files` for a merged PR. A reviewed `--pr-states-file` can stand in,
    mirroring the existing `--open-prs-file`. State that cannot be read stops the
    build (exit 2); it is never taken as "not merged".
  - `verify_merged_pr` checks two things against `refs/l9/base`: the merge
    commit is an ancestor (`git merge-base --is-ancestor`), and the footprint is
    there (every non-removed path present, every removed path absent).
  - `build` records `merged_prs` (number, merge commit, files checked, verdict,
    reasons) and skips merged PRs in the merge loop and in the head-moved check.
    A failing verdict stops the build with exit 1 (`merged_pr_not_on_base`,
    `failed: [...]`).
  - Open PRs are merged as before.
- `tests/ops/autonomy/test_cto_integrate.py`: the harness writes a reviewed
  states file in which every PR is open unless a test marks it merged. Six new
  tests.

## Acceptance

| Criterion | Test |
|---|---|
| A merged squash PR is verified without a merge attempt | `test_a_merged_squash_pr_is_verified_without_a_merge_attempt` (main moved the same line after the squash; the pre-squash head would conflict) |
| A merged PR whose commit is missing from main is a failure, not a pass | `test_a_merged_pr_whose_commit_is_missing_from_main_fails`, `test_a_merged_pr_with_its_footprint_missing_fails`, `test_merged_without_a_merge_commit_fails` |
| An open PR is unchanged | `test_an_open_pr_is_unchanged`, plus every existing build test |
| Unreadable PR state fails closed | `test_unreadable_pr_states_stop_the_build` |

On `main`'s `cto_integrate.py`, with the harness flag removed: the squash case
stops on a conflict (exit 3), and the missing-commit case passes (exit 0).

## Decision (lane-local)

"Footprint present" means path presence on the base, not blob equality with the
PR head. Later commits on `main` legitimately change the same files after the
merge, so blob equality would fail every merged PR that `main` has since touched.

## Not run

The full suite is CI's (`full suite NOT RUN (gate)`).
