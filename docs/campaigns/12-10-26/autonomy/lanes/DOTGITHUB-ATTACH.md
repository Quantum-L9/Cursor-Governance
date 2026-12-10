# DOTGITHUB-ATTACH — scope the child prompt's Quantum-L9/.github attach rule

Lane: DOTGITHUB-ATTACH · Convergence Day 2026-12-10 · doc 05 item E
(`docs/campaigns/12-10-26/autonomy/05-pr-scope-universal-bounded-autonomy-activation.md@2b7e557b18f729cf93e906a24d08011f56a5ff9e`).
Base: Cursor-Governance `main` @ `f75935fc`.

This is an activation fix only. It adds no mechanism and no permission. The child prompt now
says what `launch-spec` already grants.

## Defect

`governance/cto-mode/MODE.yaml` `operating_protocol.child_system_prompt`, REPOSITORIES
paragraph (line 657), carried two unconditional sentences:

- "never clone governance or Quantum-L9/.github yourself"
- "Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call add_repo for it."

`cto_mode.py launch-spec --lane-repo Quantum-L9/.github` emits an `add_repo` entry with
`access: push` for that repository. `projection_mode._attachment_list`
(`ops/autonomy/projection_mode.py:483-493`) attaches every lane repository with push except
Cursor-Governance, the session source. So a builder whose lane repository is
Quantum-L9/.github was told to attach it (by launch-spec and by "attach your lane repository with
add_repo (push), clone it") and also told never to attach it. That contradiction blocked both
Foundation builder launches.

## Evidence that launch-spec attaches .github with push

- Code: `_attachment_list` returns `{"owner": owner, "repo": repo, "access": "push"}` for each
  lane from `_lane_coordinates`, filtered only by `_is_governance`.
- Test (added by this lane):
  `tests/ops/autonomy/test_cto_mode.py::test_dot_github_lane_is_attached_with_push_as_the_child_prompt_says`
  asserts `_attachment_list(_lane_coordinates(["Quantum-L9/.github"]))` is
  `[{"owner": "Quantum-L9", "repo": ".github", "access": "push"}]`, and that a Cursor-Governance
  lane attaches nothing.
- The builder could not run the `launch-spec` CLI end to end from its own session:
  `LAUNCH_PARENT_NOT_CALLER` refuses a launch whose `--cto-session` is not the calling CTO.
  That refusal is correct, and the builder did not get around it. The code path and the test
  above are the evidence.

## Before / after

Before (sentence 1):

> never clone governance or Quantum-L9/.github yourself.

After (sentence 1; the guard phrase in `projection_mode.CHILD_PROMPT_REQUIRED` stays a
substring, and governance stays unconditional):

> never clone governance or Quantum-L9/.github yourself, except Quantum-L9/.github when it is your
> lane repository (attached as below); governance is never cloned by you.

Before (sentence 2):

> Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call add_repo for it.

After (sentence 2: the prohibition stays byte-identical and is followed by the one exception):

> Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call add_repo for
> it. The one exception is a lane whose repository is Quantum-L9/.github: then attach it like any
> lane repository (add_repo push, clone, register_repo_root), and its merges stay operator-only: no
> merge without the operator's instruction naming the pull request, and only through its merge
> queue.

## Unchanged

- The .github merge boundary: operator-only, a PR-specific instruction, the merge queue
  (`invariants.read_only_repository_access` and the lcto prompt's QUANTUM-L9/.GITHUB MERGES).
- NESTING, READ-ONLY REPOSITORY ACCESS and the Cursor-Governance source-checkout rules.
- `auditor_system_prompt` and `governance/lcto-pec-mode/MODE.yaml`. lcto-pec does not carry
  the sentence.

## Acceptance criteria

- The rendered child prompt no longer forbids attaching Quantum-L9/.github when it is the lane
  repository. It still forbids cloning, branching, pushing or add_repo for it in every other case.
- The .github merge boundary (operator-only, PR-specific instruction, merge queue) is unchanged.
- The three pinning tests pass with updated expectations that still assert the non-lane
  prohibition. The cto_mode, lcto and cto_proto tests under `tests/ops/autonomy/` pass.
- The PR changes only the REPOSITORIES sentences, their test expectations and this spec file.
  It has no textual conflict with #1681's head.
- Every check on the PR is green.

## Decisions (lane-local)

- The first sentence keeps the guarded substring "never clone governance or Quantum-L9/.github
  yourself" and adds the exception after it. That means `ops/autonomy/projection_mode.py` (not a
  lane write path) needs no change, and governance stays unconditional.
- `ops/autonomy/cto_mode.py` neither renders nor guards this text, so it is unchanged.
- The brief's minimum wording ("Unless Quantum-L9/.github is your lane repository, it is never
  cloned, ...") was tried first. `tests/ops/autonomy/test_cto_fix_first.py:106-109` pins the old
  sentence verbatim, and the binding gate classifies that file as auditor-authored, so a builder
  cannot edit it. The lane therefore keeps the old prohibition byte-identical and adds an explicit
  "The one exception is a lane whose repository is Quantum-L9/.github" sentence after it. The
  meaning matches the brief's target: the non-lane prohibition stands, and a .github lane
  attaches. Every existing pin holds, including the auditor-gated one, and
  `test_cto_mode_read_only_preauth.py` and `test_cto_mode.py` now also pin the exception.

## Open (routed as CTO-QUESTION)

- `invariants.read_only_repository_access` still says "a coding agent never clones, branches or
  pushes it" with no lane exception. That is outside this lane's sentence scope.
