<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: pr_landing
tags: [issues, pr, stack, make_pr]
owner: igor_beylin
status: active
version: 1.3.0
updated: 2026-12-24
/L9_META -->

# PR landing rule

`make_pr: true` means the fix is on a GitHub PR. It does **not** mean “always
run `make pr`.” Use `scripts/pr_landing.py --issue {owner}/{repo}#{n}`. It reads
the open pull requests and the issue over REST and prints `action`, the
`issue_reference` line for the PR body, and the `publish` command.

After local verify, in the **owning** repo:

1. **Belong on an existing open PR** — same repository, and the open PR
   closes that issue by exact identity with a number boundary (`Fixes #n`
   on a PR whose repository is known, or `Fixes owner/repo#n`). A bare
   `owner/repo#n` mention does not match. `#5` must not match `#50`. A
   closing keyword for another issue must not match a mention of this
   issue. `Fixes #n` does not match when the pull request repository is
   unknown. File overlap may support an identity match and must not create
   one. Commit and `git push` onto **that** branch. Do not open a sibling
   PR. This is remediator-publish, not a second `make pr`.
2. **Otherwise** — open a **new PR against `origin/main`**. `PR_STACK=auto`
   remains an explicit opt-in. Publish with the printed command: a registered
   CTO swarm child uses `PR_REMEDIATE=1 make pr`, every other session
   `PR_REMEDIATE=0 make pr`. The PR body carries the `pr_references` lines
   `converge_run.py` prints, one per issue: put them in the `problem` of
   `.l9/pr/pr-intent.json`. An issue gets `Fixes`. A tracker, a registry and a
   bot-managed issue get `Refs`, because a closing keyword closes them at merge.
   Trailer: `Issue-Remediation-Cycle: {owner}/{repo}#{n}/cycle-{N}`. It records the
   cycle and closes nothing.
3. **Stack only** when this fix depends on an unmerged parent. Do not stack
   onto the newest unrelated PR.
4. Sibling open-PR chains still fail closed. Do not invent a second stack.

After publishing, `open_issues_gate.py --pr {url}` reads the live description and
commit messages and refuses a pull request that would close an issue that must stay
open (`CLOSES_KEPT_OPEN_ISSUE`).

Never `gh pr merge` from this skill.
