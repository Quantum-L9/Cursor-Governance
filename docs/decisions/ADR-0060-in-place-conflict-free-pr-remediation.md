# ADR-0060: In-place, conflict-free PR remediation

## Status

Accepted (operator ruling, 2026-12-18). Supersedes ADR-0052 in part.

## Date

2026-12-18

## Context

ADR-0052 made an open PR immutable to any file outside its footprint: a fix that
touched such a file had to be published as a new stacked PR. Its reason was to
keep a remediation from colliding with newer open PRs.

A `/l9-pr-remediation` run on `Quantum-L9/l9-ci-core` on 2026-12-18 (16 open PRs)
showed the cost of applying that refusal to every out-of-footprint file:

- a two-line fixture repair that no other open PR touched became a new PR
  (l9-ci-core #694) instead of a commit on the PR it fixed (#690);
- the skill treated `.github/workflows/**` and `.github/actions/**` as off-limits,
  so P0 findings in a repository whose product *is* its workflows stayed unfixed;
- decision threads were left open by design, and blocked fixes were replied
  "deferred", leaving 17 unresolved threads;
- PRs based on main that carried another open PR's commits were invisible as a
  stack, so a parent fix had to be carried up by hand;
- "done" accepted a fleet that was still red.

The operator ruled that remediation must leave every open PR green, open no new
PRs, and close every thread.

## Decision

1. Keep ADR-0052's purpose, drop its blanket refusal. A remediation update may
   touch a file outside the PR's footprint when every other open PR touching that
   file merges cleanly with the pushed revision under `git merge-tree`
   (`first_publication_gate._conflict_free_expansion`). A real conflict, or a
   probe that cannot run, still routes to a stacked PR.
2. Workflows and actions are code the remediator fixes. The secret plane,
   `CODEOWNERS`, branch protection, rulesets and settings stay out of reach
   (`protocol.may_patch`, `pr_fleet.IN_PLACE_FORBIDDEN_PATHS`,
   `pr_fleet.py assign --in-place`).
3. The remediator decides decision threads (narrowest option consistent with
   repository law), implements the decision, replies `decided`, and resolves.
4. Converge resolves every thread (`reply_threads.py --converge` refuses
   `deferred`).
5. The fleet planner links containment stacks (`kind: contains`, from REST
   compare), so `stack_propagate.py` carries a parent fix up them.
6. Done means every open PR green, conflict-free and thread-clean.

The default behaviour of `pr_fleet.py assign` and `reply_threads.py` without the
new flags is unchanged, so auditor-pinned contracts for other callers still hold;
the skill passes `--in-place` and `--converge`.

## Consequences

- Fewer PRs and fewer CI runs: a fix costs one push to the PR it repairs.
- A remediation may now edit workflow files. The guard is the review of that PR
  and the rule that a fix repairs a check and never weakens it.
- The gate does more GitHub reads for an out-of-footprint push (open PRs, their
  files, a head fetch per overlapping PR). All are fail-closed.
- `git merge-tree` exits 1 for an unresolvable argument as well as for a
  conflict; both merge probes (`first_publication_gate._merge_tree_conflicts`,
  `pr_overlap_check.probe_ref_conflicts`) now require the written tree id before
  reading a result as a merge, so an unresolvable ref is "probe did not run",
  never "clean".

## References

- CANONICAL_LAW §6.2.24 (`IN_PLACE_CONFLICT_FREE_REMEDIATION_V1`)
- ADR-0052 (superseded in part)
- Tests: `tests/ops/autonomy/test_conflict_free_expansion.py`,
  `tests/ops/autonomy/test_pr_fleet_in_place.py`,
  `tests/skills/l9_pr_remediation/test_reply_threads_converge.py`
