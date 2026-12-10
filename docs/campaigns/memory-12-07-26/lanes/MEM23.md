Brief-Kind: builder

# CTO ASSIGN MEM23 — doctrine no longer says the hook-lane sessionEnd distills

Campaign MEM-FR01 (Memory CTO session_0144YsS1PeqpLHhHQpgMJLRH). Repository: Quantum-L9/Cursor-Governance.
Authority: operator instruction typed in the Memory CTO session on 2026-12-09, verbatim: "finish and publish: unfinished: MEM23, the G13 gate finding, and the lost MEM-G6 original commits". MEM23 (answered A) assigned this amendment as a separate PR after MEM-G6.

## Defect (re-verify on fetched origin/main)

MEM-G6 (Cursor-Governance#1791, open) makes the hook lane refuse `distill` and `phase_lock` (REJECTED:envelope), and session-end close reports distill as skipped. The memory server's `HOOK_FORBIDDEN_OPERATIONS` (l9-graphiti-memory `src/l9_graphite_memory/authz/hook_principal.py`) already forbids both for hook principals. Doctrine still says the opposite. Known locations:
- `rules/03-graphiti-memory.mdc:35`: "sessionEnd hands the redacted excerpt to `l9-memory distill`".
- `docs/decisions/ADR-0033-two-lanes-one-memoryservice.md`: the same hook-lane distill statement.
Grep `rules/`, `docs/decisions/ADR-0033*` and `agents/cursor/cursor_memory_kernel.yaml` for every other statement that the hook lane / sessionEnd / subagentStop runs distill (for example rule 87's "sessionEnd calls `l9-memory distill`"). List each hit in the PR.

## Required change

1. Amend each stale statement in the files above with a dated amendment, following the existing pattern (`**Updated: 2026-12-09** — MEM-G6 / MEM23: ...`). Earlier dated paragraphs stay; the new one supersedes them. It states: hook-lane principals cannot distill or phase_lock (server `HOOK_FORBIDDEN_OPERATIONS`, envelope refusal since MEM-G6). Session-end close writes the close record and reports distill as skipped. Distillation of a session is not a hook-lane operation.
2. Rules are the SSOT. Regenerate the projections with the repository's generator (`python3 ops/scripts/project_llm_rules.py --root .` or what `make pr`'s preparation runs). Never hand-edit `environment/generated/**`.
3. `CANONICAL_LAW.md` and `AGENTS.md` are append-only root files. If either states hook-lane distill, do not edit it. Report it as a `CTO-QUESTION` with file:line and keep going.
4. First commit: this brief verbatim at `docs/campaigns/memory-12-07-26/lanes/MEM23.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM23.md`
- `rules/03-graphiti-memory.mdc`, `rules/87-cursor-memory-kernel.mdc`, `rules/98-graphiti-memory-gate.mdc` (only where they state hook-lane distill)
- `docs/decisions/ADR-0033-two-lanes-one-memoryservice.md`
- `agents/cursor/cursor_memory_kernel.yaml` (only if it states hook-lane distill)
- generated projections that the generator rewrites from those rules

## NON-GOALS
- No code change. No change to `ops/config/memory-hook-envelopes.json` or `ops/memory/**` (that is #1791).
- No edit to CANONICAL_LAW.md or AGENTS.md.

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM23.md`
- No rule, ADR-0033 or memory-kernel statement still says the hook-lane sessionEnd/subagentStop runs distill; each is superseded by a dated MEM23 amendment, proven by a grep listed in the PR.
- Generated rule projections match their sources (the repository's projection validator passes).
- The PR body states merge order: after Cursor-Governance#1791 (MEM-G6).

## PUBLISH
Branch from fetched origin/main (`bash ops/scripts/agent_worktree_start.sh --agent-id mem23 --task-id MEM23`). Scoped commits; `python3 ops/autonomy/l4_local.py begin --contract-id MEM23`; `authorize-release`; then `PR_REMEDIATE=0 make pr` as a separate call. Report `CTO-STATUS: published <pr> <head>`; drive CI green (fix-first); then `CTO-STATUS: ready-to-merge <pr> <head>`.
