Brief-Kind: docs

# CTO ASSIGN MEM-FR01-GRANTS2 — record the MEM23 and G13-COMMENT grants and the unrecoverable MEM-G6 originals

Campaign MEM-FR01 (Memory CTO session_0144YsS1PeqpLHhHQpgMJLRH). Repository: Quantum-L9/Cursor-Governance.
Authority: operator instruction typed in the Memory CTO session on 2026-12-09, verbatim: "finish and publish: unfinished: MEM23, the G13 gate finding, and the lost MEM-G6 original commits"; master CTO ANSWER M-MEM-015 (2026-12-09): "Record both lanes with their paths in your cto-grants.json ... Record 0f3cfd75 and c96f4156 as unrecoverable." Docs-only PR.

## Change

1. `docs/campaigns/memory-12-07-26/cto-grants.json` (schema `governance/cto-mode/schemas/cto-grants.schema.json`): append one entry to `grants`. Change nothing else in the file.
   `{"grantor": "session_0144YsS2S1kQ668c57hE8RJQ", "grantee": "session_0144YsS1PeqpLHhHQpgMJLRH", "granted_at": "2026-12-09T17:29:29Z", "paths": ["docs/campaigns/memory-12-07-26/lanes/MEM23.md", "rules/03-graphiti-memory.mdc", "rules/87-cursor-memory-kernel.mdc", "rules/98-graphiti-memory-gate.mdc", "docs/decisions/ADR-0033-two-lanes-one-memoryservice.md", "agents/cursor/cursor_memory_kernel.yaml", "environment/generated/llm-rules/03-graphiti-memory.md", "environment/generated/llm-rules/87-cursor-memory-kernel.md", "environment/generated/llm-rules/98-graphiti-memory-gate.md", "docs/campaigns/memory-12-07-26/lanes/G13-COMMENT.md", "ops/autonomy/coding_agent_binding_gate.py", "tests/ops/autonomy/test_g13_grant_file_effect.py", "docs/campaigns/memory-12-07-26/lanes/MEM-FR01-GRANTS2.md", "docs/campaigns/memory-12-07-26/MEM-G6-UNRECOVERABLE.md"]}`
2. New file `docs/campaigns/memory-12-07-26/MEM-G6-UNRECOVERABLE.md`, observed facts only:
   - The original MEM-G6 auditor commit `0f3cfd75` (which set `tests/ops/memory/test_hook_envelope.py` to blob `c96f4156`) and the builder branch `agent/p3-mem-cg-a/MEM-G6` (`3b61a45`, `3a2c6efd`) were never pushed. They were lost with their container. On 2026-12-09 GitHub REST returned 422 for `0f3cfd75` and `3a2c6efd` in both Quantum-L9/Cursor-Governance and Quantum-L9/l9-graphiti-memory. No remote ref carries them. The prior Memory CTO, auditor and builder sessions (`session_01X2K…`) were not readable from this account.
   - Status: UNRECOVERABLE. MEM-G6 is finished by its reconstruction: Cursor-Governance#1791 (spec RECONSTRUCTED, decision MEM-FR01-D2: A). The 6 locked tests were re-authored by the Memory auditor and applied via git am as `351695c7` and `7d237c38`; the test file is blob `4e0bb5117d1d60bcb8f60d9fe41ec61e2d0b8143`.
3. First commit: this brief verbatim at `docs/campaigns/memory-12-07-26/lanes/MEM-FR01-GRANTS2.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/cto-grants.json`
- `docs/campaigns/memory-12-07-26/MEM-G6-UNRECOVERABLE.md`
- `docs/campaigns/memory-12-07-26/lanes/MEM-FR01-GRANTS2.md`

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-FR01-GRANTS2.md`
- cto-grants.json validates against its schema and carries the new grant exactly as above; existing entries are byte-unchanged.
- MEM-G6-UNRECOVERABLE.md records 0f3cfd75 and c96f4156 as unrecoverable, with the evidence above.
- The PR diff touches only the 3 WRITE PATHS.

## PUBLISH
Branch from fetched origin/main (`bash ops/scripts/agent_worktree_start.sh --agent-id mem-grants2 --task-id MEM-FR01-GRANTS2`). Scoped commits; `python3 ops/autonomy/l4_local.py begin --contract-id MEM-FR01-GRANTS2`; `authorize-release`; then `PR_REMEDIATE=0 make pr` as a separate call. Report `CTO-STATUS: published <pr> <head>` and the commit SHA that changed cto-grants.json; drive CI green; then `CTO-STATUS: ready-to-merge <pr> <head>`.
