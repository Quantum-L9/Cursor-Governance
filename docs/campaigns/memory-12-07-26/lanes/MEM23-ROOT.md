Brief-Kind: builder

# CTO ASSIGN MEM23-ROOT — append superseding sections to CANONICAL_LAW.md and AGENTS.md

Campaign MEM-FR01 (Memory CTO session_0144YsS1PeqpLHhHQpgMJLRH). Repository: Quantum-L9/Cursor-Governance.
Authority: operator instruction typed in the Memory CTO session 2026-12-09 ("finish and publish: unfinished: MEM23, ..."); master decision MEM-FR01-D4: A (2026-12-09).

## Defect

After MEM-G6 (#1791, 9edf76cf) and MEM23 (#1800, 475f34c4), two append-only root files still state hook-lane distill:
- `CANONICAL_LAW.md` §8.6 items 1, 2 (producer table: hook route "write / ingest_candidate / distill / close") and 5 (around lines 1141-1172 on origin/main).
- `AGENTS.md` lines 1803-1804: "sessionEnd hands the redacted excerpt to `l9-memory distill`".

## Required change (binding limits from the master)

1. APPEND ONLY. Add exactly one new dated section at the END of `CANONICAL_LAW.md`, titled "… (2026-12-09) — supersedes §8.6 items 1, 2 and 5 hook-lane distill phrasing". Add exactly one at the END of `AGENTS.md`, titled "… (2026-12-09) — supersedes lines 1803-1804". Follow each file's existing pattern for dated superseding sections (numbering and heading style).
2. Each section states ONLY what MEM-G6 and MEM23 already made true, with no new law:
   - hook principals cannot distill or phase_lock;
   - the session-end close writes the capsule and `memory.close`, and reports distill as SKIPPED.
   Cite the memory server's `HOOK_FORBIDDEN_OPERATIONS` (l9-graphiti-memory `src/l9_graphite_memory/authz/hook_principal.py`), `ops/config/memory-hook-envelopes.json`, rules 03 and 87, and ADR-0033.
3. Change NO existing line in either file. Per rule 00 an append needs no deletion token and no protected-root PR template. Do not chase one. If the root-file protection gate refuses a pure append, report the refusal verbatim as CTO-BLOCKER.
4. Add one entry to `grants` in `docs/campaigns/memory-12-07-26/cto-grants.json`: `{"grantor": "session_0144YsS2S1kQ668c57hE8RJQ", "grantee": "session_0144YsS1PeqpLHhHQpgMJLRH", "granted_at": "2026-12-09T19:10:40Z", "paths": ["CANONICAL_LAW.md", "AGENTS.md", "docs/campaigns/memory-12-07-26/lanes/MEM23-ROOT.md"]}`. Existing entries must stay byte-unchanged. Merge order puts #1801 first; if #1801 has merged, fetch origin/main before you branch. If it has not, branch from origin/main anyway and merge origin/main in later if the file conflicts. Never rebase.
5. First commit: this brief verbatim at `docs/campaigns/memory-12-07-26/lanes/MEM23-ROOT.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM23-ROOT.md`
- `CANONICAL_LAW.md` (append at end only)
- `AGENTS.md` (append at end only)
- `docs/campaigns/memory-12-07-26/cto-grants.json` (one appended grant entry)

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM23-ROOT.md`
- CANONICAL_LAW.md and AGENTS.md each gain exactly one dated superseding section at end of file; `git diff` shows additions only, at end of file, no other hunks.
- The sections assert only merged MEM-G6/MEM23 behaviour, with the citations above.
- cto-grants.json gains exactly the grant entry above, validates against its schema, existing entries unchanged.

## PUBLISH
Branch from fetched origin/main (`bash ops/scripts/agent_worktree_start.sh --agent-id mem23-root --task-id MEM23-ROOT`). Scoped commits; `python3 ops/autonomy/l4_local.py begin --contract-id MEM23-ROOT`; `authorize-release`; then `PR_REMEDIATE=0 make pr` as a separate call. Report `CTO-STATUS: published <pr> <head>` and the commit SHA that changed cto-grants.json; drive CI green; then `CTO-STATUS: ready-to-merge <pr> <head>`.
