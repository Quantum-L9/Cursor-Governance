# DOTGITHUB-ATTACH-2: align `read_only_repository_access` with the .github lane exception

Lane: DOTGITHUB-ATTACH-2 · Convergence Day 2026-12-10 · doc 05 item E follow-up.
Base: Cursor-Governance `main` @ `e53f0926`, which includes the merge of #1854.

This is an activation fix only. It adds no mechanism and no permission. The invariant now says
what the child prompt (#1854) and `cto_mode.py launch-spec --lane-repo Quantum-L9/.github`
(add_repo push) already say.

## Defect

Lane DOTGITHUB-ATTACH (#1854) found this. `governance/cto-mode/MODE.yaml`
`operating_protocol.invariants.read_only_repository_access` still said "a coding agent never
clones, branches or pushes it" about Quantum-L9/.github, with no lane exception. That
contradicted the child prompt as #1854 merged it, and contradicted launch-spec, which attaches a
.github lane with push (`ops/autonomy/projection_mode.py` `_attachment_list`, pinned by
`tests/ops/autonomy/test_cto_mode.py::test_dot_github_lane_is_attached_with_push_as_the_child_prompt_says`).

## #1854's merged wording (child prompt, REPOSITORIES)

> Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call add_repo for
> it. The one exception is a lane whose repository is Quantum-L9/.github: then attach it like any
> lane repository (add_repo push, clone, register_repo_root), and its merges stay operator-only: no
> merge without the operator's instruction naming the pull request, and only through its merge
> queue.

## Before / after (invariant)

Before:

> … agents never merge into Quantum-L9/.github, and a coding agent never clones, branches or pushes
> it; secrets, admin settings, C1 and deploys stay operator-reserved.

After:

> … agents never merge into Quantum-L9/.github, and a coding agent never clones, branches or pushes
> it. The one exception is a lane whose repository is Quantum-L9/.github: its coding agent attaches
> it like any lane repository (add_repo push, clone, register_repo_root), and its merges stay
> operator-only: no merge without the operator's instruction naming the pull request, and only
> through its merge queue; secrets, admin settings, C1 and deploys stay operator-reserved.

The prohibition text, "agents never merge into Quantum-L9/.github", and the secrets/C1/deploys
clause are byte-identical to before. The exception text matches #1854's from "The one exception is
a lane whose repository is Quantum-L9/.github:" through "only through its merge queue". The only
difference is the subject: the invariant says "its coding agent attaches it", where the prompt
addresses the agent directly.

## Acceptance criteria

- `invariants.read_only_repository_access` no longer contradicts the child prompt. It allows the
  .github lane-repository case and keeps the prohibition for every other case.
- The .github merge boundary (operator-only, PR-specific instruction, merge queue) is unchanged.
- `test_cto_mode_read_only_preauth.py` passes with an updated pin that still asserts the non-lane
  prohibition. The cto_mode, lcto and cto_proto tests under `tests/ops/autonomy/` pass.
- The PR changes only that invariant sentence, its pins and this spec file. It has no textual
  conflict with #1681's head.
- Every check on the PR is green.

## Tests

- `test_github_never_push_and_never_merge_rules_still_render` pins the new invariant text: the
  non-lane prohibition, the exception and the merge-queue boundary.
- `test_invariant_and_child_prompt_state_the_same_dot_github_lane_exception` (new) asserts that
  the invariant and the rendered child prompt carry the same exception and merge-boundary text, so
  the two cannot drift apart again.
- No other file holds a contract-equal copy of the invariant. A repository grep found only
  `MODE.yaml` and this test.
