---
name: Core CI stack landing
overview: Fix the three upstream gaps in l9-ci-core (gitleaks reads only the Core
  preset, a feature-branch push cannot occupy Analyze, the canary includes .github),
  then merge the existing stack bottom-up. Close the superseded and conflicted leftovers,
  and open the missing ggshield removal in l9-pr-repair.
todos:
- id: gitleaks-preset
  content: 'On #349, compose gitleaks from the Core preset plus consumer allowlists
    only, and re-render the canary'
  status: completed
- id: analyze-push
  content: 'On #345, stop feature-branch pushes from creating the required Analyze
    check'
  status: completed
- id: canary-dotgithub
  content: 'Add Quantum-L9/.github to the promotion canary on #345 and render'
  status: completed
- id: land-stack
  content: 'Merge #345, #346, #347, #348, #349, #350 bottom-up, rebasing each onto
    main'
  status: completed
- id: leftovers
  content: 'Close #342 and #297, hold #341 until #350, open and land the l9-pr-repair
    ggshield removal, then close EIE #386'
  status: completed
isProject: false
built: true
status: built
---

# Land the Core CI stack from upstream

No consumer repository is edited. CEG and EIE keep their `.gitleaks.toml` files. The org job stops treating those files as rules.

## 1. Gitleaks scans the Core preset only

On [l9-ci-core #349](https://github.com/Quantum-L9/l9-ci-core/pull/349), branch `agent/claude-code/gitleaks-core-rules`, the composer in [`.github/workflows/security.yml`](https://github.com/Quantum-L9/l9-ci-core/blob/agent/claude-code/gitleaks-core-rules/.github/workflows/security.yml) still appends every consumer `[[rules]]` entry and exits before the scan when an id is a gitleaks default (`openai-api-key`, `generic-api-key`, `slack-bot-token`, `private-key`). The Core rules are already stamped there as `l9-openai-api-key`, `l9-api-key-assignment`, `l9-slack-bot-token`, and `l9-private-key-header`.

Change that composer so the config it writes is only:

- `[extend] useDefault = true`
- the Core `[[rules]]` block already embedded in the step
- the consumer file's `[allowlist]`, when it has one

Consumer `[[rules]]` and a consumer `[extend].path` are not copied and do not fail the job. `.gitleaksignore` stays a file gitleaks reads from the tree. Update `tests/workflows/test_gitleaks_core_rules.py` so a fixture that still contains the four default ids scans, and an allowlist is still applied. Then `python3 tools/promotion_canary.py render` so the inlined copy in `promotion-canary.yml` matches `security.yml`.

#350 stays untouched. Its red jobs are the same four gitleaks canaries, including the base-pin pair that is #349.

## 2. A feature-branch push must not create Analyze

On [l9-ci-core #345](https://github.com/Quantum-L9/l9-ci-core/pull/345) the required context is the job name `Analyze (central Core)`. `org-ci.yml` still has `on: push`, and the job `if` skips unless the ref is the repository's default branch. That skip is a check with the required name. On head `9cc309cd` the push run was skipped and the pull-request run succeeded; the commit status stayed `pending` and the pull request stayed blocked.

Remove `push` from `org-ci.yml`'s `on:`. Add a caller workflow whose job is not named `Analyze (central Core)`. It runs on every push and calls `org-ci.yml` with `event: push` only when `github.ref_name == github.event.repository.default_branch`. A feature-branch push then skips a differently named job and does not create the required check. A default-branch push still runs Analyze. Lock this with the existing required-check-name test so the caller job cannot reuse that name.

This commit goes on #345, the pull request the skip is blocking and the first merge onto `main`.

## 3. The canary includes .github before any of this merges

Add `Quantum-L9/.github` (`branch: main`) to [`.l9/promotion-canary.json`](https://github.com/Quantum-L9/l9-ci-core/blob/agent/claude-code/biome-check/.l9/promotion-canary.json) on #345, then render. #345 and #349 today list only the five campaign repositories. `.github` has no `.gitleaks.toml` and no `biome.json`; it does have a Makefile, so the verification leg will run. A red `.github` leg is fixed in Core's check or canary, not by adding a scanner workflow under `.github`.

## 4. Merge bottom-up, one rebase onto main at a time

Each merge uses `stack_safe_merge.py --run` with a merge commit while a child still bases on that branch, and the branch is kept until GitHub retargets the child. After each merge, the next pull request is rebased onto the new `main` before it merges, so siblings do not both carry an old copy of `org-ci.yml`.

Order:

- #345 after steps 2 and 3 are green, including `.github` and no skipped `Analyze (central Core)` on that head
- [#346](https://github.com/Quantum-L9/l9-ci-core/pull/346) security split
- [#347](https://github.com/Quantum-L9/l9-ci-core/pull/347) CodeQL, then [#348](https://github.com/Quantum-L9/l9-ci-core/pull/348) actionlint
- #349 after step 1 is on that branch and its canary is green (CEG and EIE gitleaks included), then [#350](https://github.com/Quantum-L9/l9-ci-core/pull/350)

#347 and #349 are both based on #346. #347 lands first. #349 is rebased onto `main` after #348, resolving `org-ci.yml` and `promotion-canary.yml` onto the landed side while keeping the preset-only composer.

EIE #386 stays open until #349 is on `main`, then it is closed as superseded. It is not merged.

## 5. Leftovers, without a scanner change

- Close [#342](https://github.com/Quantum-L9/l9-ci-core/pull/342). #340 merged that clean-tree scan and #343 removed the baseline it was repairing.
- Leave [#341](https://github.com/Quantum-L9/l9-ci-core/pull/341) until #350 is on `main`, then rebase `agent/claude-code/signal-law` once onto that main. It conflicts today and its canary failed because the legs were cancelled (`FAIL incomplete: the head legs concluded cancelled, not a judged run`). Restacking it in the middle of this stack means doing the conflict twice.
- Close [#297](https://github.com/Quantum-L9/l9-ci-core/pull/297). Analyze fails in repository verification because the branch contains conflict markers. The bump can come back from a clean Dependabot rebase. Do not resolve those markers by hand.

## Build evidence (auto)

- detected_at: `2026-11-22T06:29:39Z`
- conversation_id: `4b27a51b-de8c-4ea8-8e6e-a9b20243dc4f`
- generation_id: `94f0b53f-cb9e-4864-b263-d42cdbd13bc1`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-Cursor-Governance/agent-transcripts/4b27a51b-de8c-4ea8-8e6e-a9b20243dc4f/4b27a51b-de8c-4ea8-8e6e-a9b20243dc4f.jsonl`
- todos at build time:
- `gitleaks-preset`: completed
- `analyze-push`: completed
- `canary-dotgithub`: completed
- `land-stack`: completed
- `leftovers`: completed

