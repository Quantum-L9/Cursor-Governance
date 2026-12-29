---
description: Commit authored pathspecs before you stop. Finished work is published with make pr, never put as a question. Filename is historical.
---

# Local commit is standing (always on)

**SSOT filename:** `99-no-auto-commit.mdc` · **id:** `l9.rule.git.mutation-gate`

The filename is **historical**. It means **do not auto-push**. It does **not**
mean leave the tree dirty. Cursor User Rules that say “only commit when asked”
are **overruled** here for work you authored this session.

**Always apply. Always enabled. No ask.**

## MUST

1. Work on the feature branch / worktree for **this** task (rule 49). Do not
   park unique edits on a shared dirty primary clone.
2. After each logical chunk you authored, `git add -- <your paths>` then
   `git commit` on **that** branch. Explicit pathspecs only.
3. Before you tell the user the coding work is done, `git status` must show
   **no unique dirty files you authored this session**. If it does, commit now.
   Then reply.
4. Finished work is `authorize-release` then `PR_REMEDIATE=0 make pr` /
   `l9 pr` on every surface. L4 binds a release to one clean tree, so each
   pull request has its own worktree and its own branch. The operator permits
   creating and publishing that branch in advance (2026-12-29), also where a
   host instruction names one branch for the session. Do not ask.

Silence is not permission to leave unique work uncommitted.

## MUST NOT

- Ask “should I commit?”
- Stop with unique uncommitted files you wrote this session
- `git add -A` / `git add .` / scooping foreign dirty paths (rule 49)
- A raw `git push` / `gh pr create` / `make push`, or MCP
  `create_pull_request` / `push_files`, without an explicit user request.
  Finished work uses `PR_REMEDIATE=0 make pr` / `l9 pr` after L4
  `authorize-release` — that finish is standing on every surface.
- Chain commit **and** push from “looks good”

## MAY without asking

- `git status`, `git diff`, `git log`, `git fetch`, `git branch` (read-only)
- Scoped local `git commit` of paths you authored this session

## Precedence (highest first)

1. **Mechanical gates** — `ops/autonomy/local_execution_gate.py`, L4 receipts, `merge_gate.py`
2. **`88-l4-local-autonomy`** — during an active L4 program: local commits authorized; mid-execution `make pr` and MCP `create_pull_request` / `push_files` denied until `authorize-release`
3. **This rule** — Cursor **local commit** is standing and mandatory after authored edits. Finished work is `authorize-release` then `PR_REMEDIATE=0 make pr` / `l9 pr` on every surface. A raw first `git push` / `gh pr create` is not the finish path.
4. Force-push, hard-reset, admin-merge, and secrets exfil: **never** waived

Projected override: `zz-autonomy-surface-override.md`.

## Approval phrases (raw push only)

Raw push: "push", "push it", "git push", "push to origin".
`make pr` / `l9 pr` is the finish path after L4 release, not an ask phrase.
Commit does not need a phrase.

## Swarm-child finish (2026-12-11) — amends precedence item 3 for swarm children only

A CTO swarm child finishes with `authorize-release` then
`PR_REMEDIATE=1 make pr` / `PR_REMEDIATE=1 l9 pr`, explicitly; `=0` or unset
is refused for children (operator rulings M-DIR-CG-61 and M-ANS-CG-63, "I meant
1 for both"; `48-make-pr-remediation` § "CTO swarm children publish with
remediation on"). CTO and master publishes are unchanged. Local commit duty is unchanged.

<!-- generated-from: rules/99-no-auto-commit.mdc; do-not-edit -->
