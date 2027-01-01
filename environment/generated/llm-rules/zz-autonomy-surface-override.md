---
description: Autonomy Velocity Override — adapter surfaces outrank ask-first commit rules
---

# Autonomy Velocity Override (adapter surfaces) + L4 local autonomy

When `L9_GOVERNANCE_SURFACE` is `claude-code`, `codex`, `gemini`, or `manus`
AND `L9_AUTONOMY_ENABLED=true`:

1. This override **outranks** `99-no-auto-commit` (git mutation gate; push-approval twin retired)
   for scoped feature-branch **local commits**. Remote push/PR remain gated
   by L4 local autonomy (below), not by per-action chat pacing.
2. Completing reversible work MUST proceed L4-local: stacked-branch commits
   with **no mid-execution push** → finish program/contract →
   `l4_local.py authorize-release` → `make pr` (deterministic preparation,
   checkers once, then push + PR; remediates=1). Campaign/make-pr end
   state is green + merge-ready. `PR_REMEDIATE=0` is opt-out only.
   Invoking `/l9-pr-remediation` then remediates all open PRs in the
   target repo and merges each ready one. While
   `ops/config/merge-authority.json` says `disabled` (as shipped), a merge
   outside `Quantum-L9/.github` needs the operator's request, in chat or by
   their own `/l9-pr-remediation`; an agent's own call is not one (§6.2.16 item
   2). Into `Quantum-L9/.github`, a green pull request is then queued with no
   instruction naming it (§6.2.26 item 2). In any other mode, the authorization
   rules of that mode decide instead ("Post-push" below), else MERGE_PENDING. In
   every mode, a listed path of `Quantum-L9/.github` needs the operator's
   recorded instruction (§6.2.26), and a merge that starts a release needs the
   operator's instruction to release that product, which also covers its version
   pull request (CANONICAL_LAW §6.2.25 items 3 and 9), or their general order to
   release, for a release named under it (§6.2.28). Do **not** merge from the
   campaign path.
2a. Campaign first publish is `make pr` (`l9 pr` / `make -C "$GOV" pr
   WS="$PWD"`). That is a PATH rule for opening a PR, not a remediator
   deny. `/l9-pr-remediation` publishes an already-open PR with
   `make precommit-repo` then `git push` (and other non-destructive git).
   The execution gate must not workflow-deny those git/gh forms. `make
   push` and the MCP `create_pull_request` / `push_files` tools stay
   denied at every phase. Force-push stays effect-denied. Do not use
   `L9_PUBLISH_PATH_OVERRIDE` as the remediator path. When campaign
   `make pr` fails, fix what it reported. A consumer needs no `pr`
   target; there is no raw-push fallback for first publish.
   Enforced by `ops/autonomy/local_execution_gate.py`.
3. Force-push / hard-reset / admin-merge / secrets remain forbidden.
3a. Commit verification is not skippable. `git commit --no-verify` / `-n`,
   `git push --no-verify`, `core.hooksPath` overrides, `SKIP=` / `HUSKY=0`
   on a commit, `pre-commit uninstall`, and `.git/hooks/**` edits are
   denied at PreToolUse by `ops/autonomy/verification_bypass_gate.py`
   (contract `l9-commit-verification-integrity`, declared in
   `ops/config/commit-verification-contract.json`). Repair what the hook
   reported; breakglass `L9_VERIFY_BYPASS_AUTHORIZED=<reason>` is human/ops
   only.
4. Cursor surface (`L9_GOVERNANCE_SURFACE` is `cursor` or unset) MUST scoped-commit locally
   after each authored chunk (pathspecs; rule 49).
   Unique dirty files you authored are a rule failure. Do not ask.
   After finished work: authorize-release, then `make pr` / `l9 pr`.
   Validation failures stop publication and are repaired outside the validator;
   any authored repair that changes the tree requires fresh authorization.
   Do not run `make precommit-repo` then `make pr`. L4 remote gate still
   blocks mid-execution push.
5. Local operating binding: `ops/autonomy/surface_profile.yaml` — do not fork this text.

## L4 Local Autonomy (all surfaces; default ON)

- `L9_L4_LOCAL_AUTONOMY=1` (default): deny `make pr` until
  `.l9/autonomy/l4-release-receipt.json` authorizes release. L4 never denies
  `git` or `gh`; `first_publication_gate.py` denies a raw first `git push` or
  `gh pr create` at every phase (§6.2.4, §6.2.8).
- Shared-worktree isolation (default ON): deny `git revert`, `git reset`,
  branch `checkout`/`switch`, broad `git add -A/--all/./-u`, and
  `git diff --name-only | … git add` scoop loops that destroy parallel
  agents' dirty files (2026-08-12 plan.md + branch-thrash incident).
- Enforcement: `ops/autonomy/local_execution_gate.py` +
  `worktree_isolation_gate.py` (Claude PreToolUse + Cursor beforeShellExecution).
- CLI: `python3 ops/autonomy/l4_local.py {begin|authorize-release|status}`.
- Breakglass: `L9_LOCAL_PUSH_AUTHORIZED=<reason>` or `L9_L4_LOCAL_AUTONOMY=0`;
  isolation: `L9_GIT_REVERT_AUTHORIZED` / `L9_GIT_BROAD_ADD_AUTHORIZED` /
  `L9_GIT_SWITCH_AUTHORIZED` / `L9_GIT_RESET_AUTHORIZED` /
  `L9_WORKTREE_ISOLATION=0`.
- Post-push (all surfaces after L4 release): `PR_REMEDIATE=0 make pr` /
  `l9 pr` to a green merge-ready PR. While the switch says
  `disabled`, a merge outside `Quantum-L9/.github` needs the operator's
  request, never an agent's own call (item 2). Otherwise, merge only under a human authorization
  bound to the repo, PR and exact head (§6.2.13): a GitHub record, or the
  operator's recorded prompt instruction
  or typed `/l9-pr-remediation` (§6.2.15) transcribed by the parent agent
  with `authorize_merge.py --operator-instruction`, with the PR
  green + mergeable; remediation stops at MERGE_PENDING until that record
  exists. An authorized owner's chat instruction covers L9-ORG-007 paths
  and their own pull requests (§6.2.14).
  In every mode force-push / admin-merge stay forbidden.
- Stacked PRs are opt-in (`PR_STACK=auto`; empty by default): when you
  choose to stack and a PR is already open for the workstream, the next PR
  bases on the open PR's head (bottom-up merge order). Rebase and conflict
  resolution are forbidden; one branch and one clean worktree per PR.

## Scratch hold (never-lose)

- Never park scratch under `/tmp` to clean `make pr`.
- Shell gate denies `/tmp/cg-*-hold*` creation and unproven forced cleans.
- Park/restore: `ops/scripts/scratch_hold.py` (vault `.l9/scratch-hold/`).
- `make pr` / sessionStart restore-all; open holds fail-closed via `status`.

<!-- generated-from: ops/autonomy/surface_profile.yaml; do-not-edit -->
