Brief-Kind: docs

# CTO ASSIGN MEM-G6-SEED — seed the Memory campaign cto-grants.json for MEM-G6

Campaign MEM-FR01 (Memory CTO session_0144YsS1PeqpLHhHQpgMJLRH). Repository: Quantum-L9/Cursor-Governance (your source checkout). Authorized by master CTO ANSWER M-MEM-002 (decision MEM-FR01-D2: A). Docs-only PR; put nothing else in it.

## Change

Edit only `docs/campaigns/memory-12-07-26/cto-grants.json` (schema `governance/cto-mode/schemas/cto-grants.schema.json`):

1. Append to `auditors` (keep the existing entry unchanged):
   `{"session": "session_0144YsS3gHmnZQ2j8WiV3svX", "cto_session": "session_0144YsS1PeqpLHhHQpgMJLRH", "author": "Claude <noreply@anthropic.com>", "brief_sha256": "bac203b188d8522f85fe53b5eb96ce8372d5bbe58f401b1a369cccc6ae26e8a9"}`
   (verify the author identity against how the auditor's commits are authored in this environment: `git config user.name` / `user.email` in a Claude Code cloud session; if it differs, use the actual identity and say so in the PR).
2. Append to `grants`:
   `{"grantor": "session_0144YsS2S1kQ668c57hE8RJQ", "grantee": "session_0144YsS1PeqpLHhHQpgMJLRH", "granted_at": "<UTC now, ISO 8601>", "paths": ["docs/campaigns/memory-12-07-26/lanes/MEM-G6.md", "ops/config/memory-hook-envelopes.json", "ops/memory/hook_envelope.py", "ops/memory/control_plane_client.py", "ops/graphiti/hydration/close_session.py", "tests/ops/memory/test_hook_envelope.py", "tests/ops/memory/test_close.py", "tests/ops/memory/test_hosted_hook_carrier.py", "tests/ops/memory/test_hook_relay.py"]}`
3. Run the cto-grants validator named in `docs/campaigns/ci-core-analyze-01/lanes/AUD-PATCH-ROUTE.md` (schema and validator tests: `tests/ops/autonomy/test_aud_patch_route.py -k "validator or schema"`) and the owning test for the file; report results.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/cto-grants.json`
- `docs/campaigns/memory-12-07-26/lanes/MEM-G6-SEED.md` (lane spec, added under MEM-FR01-D3)
- `docs/campaigns/memory-12-07-26/lanes/AUDITOR.brief.md` (auditor launch brief, M-MEM-005)

## SPEC
- `docs/campaigns/memory-12-07-26/cto-grants.json`
- The file validates against `governance/cto-mode/schemas/cto-grants.schema.json` and carries the new auditor and grant entries exactly as above.
- The PR diff touches only `docs/campaigns/memory-12-07-26/cto-grants.json`.

## PUBLISH
Scoped commit; `python3 ops/autonomy/l4_local.py begin --contract-id MEM-G6-SEED` (if not begun); `authorize-release`; then `PR_REMEDIATE=0 make pr` as a separate call. Then `CTO-STATUS: published Quantum-L9/Cursor-Governance#<n> <head>`. Drive every check green (fix-first); then `CTO-STATUS: ready-to-merge <pr> <head>`.
