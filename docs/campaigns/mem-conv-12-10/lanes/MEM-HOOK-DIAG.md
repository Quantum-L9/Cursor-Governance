Brief-Kind: builder

# Lane MEM-HOOK-DIAG — keep the OAuth `error_description` in a refused hook-token reason

Campaign: mem-conv-12-10 (sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8). Repository: Quantum-L9/Cursor-Governance.

Operator mandate (binding): ARCHITECTURE FROZEN. NO NEW FEATURES. NO PEC. This is a minimal diagnostic correction of a
demonstrated defect at its authoritative owner. Acceptance blocker it removes: MEM-HOOK-CANARY S7 (CG#1903) could not
name why the Auth0 issuer refused the hook client, because the transport keeps only the OAuth `error` code and drops
`error_description` (RFC 6749 §5.2).

## SPEC

Lane spec file the PR carries: `docs/campaigns/mem-conv-12-10/lanes/MEM-HOOK-DIAG.md` (this brief verbatim plus
`Brief-SHA256: <hex>`).

Defect: `ops/memory/hosted_hook_transport.py` (around lines 495-505) builds
`token request refused: HTTP <status> (<error[:60]>)` and discards `error_description`.

Change (minimal, in that block only):
- Also read `error_description` from the same JSON body when it is a string, collapse whitespace, truncate to at most
  160 characters, and append it after the code: `token request refused: HTTP 400 (invalid_request: <description>)`.
- Never include the request body, client id, client secret, audience or any header; only the issuer's own
  `error`/`error_description` fields. Non-JSON or missing fields keep today's exact output.
- The `_TOKEN_REFUSALS` cache key and value semantics are unchanged (the in-process no-retry rule, §8.15, stays).

Acceptance criteria:
- New tests in `tests/ops/memory/test_hosted_hook_carrier.py`: (a) a 400 body with `error` + `error_description`
  yields a reason containing both, truncated at 160 chars; (b) body with only `error` yields the exact previous string;
  (c) non-JSON body yields the exact previous string; (d) a description containing the client secret value used in the
  test request does not leak it (the reason contains only the issuer's description field; assert the secret string is
  absent).
- Every existing test in that file passes unchanged (the line-516 parametrized expectation stays valid).
- No other file changes outside WRITE PATHS; every check on the PR green.

## WRITE PATHS

- `ops/memory/hosted_hook_transport.py`
- `tests/ops/memory/test_hosted_hook_carrier.py`
- `docs/campaigns/mem-conv-12-10/lanes/MEM-HOOK-DIAG.md`

## PUBLISH

Fresh worktree from origin/main (`ops/scripts/agent_worktree_start.sh`), scoped commits,
`l4_local.py begin --contract-id MEM-HOOK-DIAG`, `authorize-release`, then as a separate call
`PR_REMEDIATE=0 make pr`. Subscribe, drive green, report `CTO-STATUS: ready-to-merge
Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.

Brief-SHA256: 2cafb91dbeaf6aec9b2b55ced007bd3e864bd82a92a0997c64c3b7ee3a71d959 (sha256 of the brief text above this line, as dispatched in CTO ASSIGN MCV-A3; HTML entities decoded)
