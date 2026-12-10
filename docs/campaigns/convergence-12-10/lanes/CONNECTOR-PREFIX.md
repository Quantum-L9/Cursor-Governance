# CONNECTOR-PREFIX: Memory connector tool-name prefix

Lane: builder. Repository: Quantum-L9/Cursor-Governance. Authority: master CTO
closure directive item 4 (2026-12-10). This is a correctness fix to an existing
capability: architecture frozen, no PEC.

## Defect

`ops/scripts/emit_claude_readiness.py` `CONNECTOR_TOOL_PREFIXES` and the allow and
deny rules in `environment/agents/adapters/claude-code/settings.template.json`
name the account connector by its operator-given name, `L9-Memory`
(`mcp__claude_ai_L9-Memory__`, `mcp__L9-Memory__`). On the hosted cloud surface a
claude.ai connector's tools appear under an opaque `mcp__<connector-uuid>__`
prefix instead. So readiness never observes the connector there, and no rule
matches its tools.

## Evidence for the hosted prefix form

| # | Observation | Source |
|---|---|---|
| E1 | This lane's own cloud session (2026-12-10) lists claude.ai connector tools as `mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__{batch,guide,update,create,read,…}` (a docs connector) and `mcp__69aa048e-0094-4183-94e1-110fbcfe1f9a__{execute_sql,list_projects,…}` (a database connector). No connector tool carries its display name. | session tool list, recorded verbatim in the tests |
| E2 | The Memory CTO observed the same prefix `mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__` in a different live CG cloud session. | CTO ANSWER relayed to this lane, 2026-12-10 |
| E3 | The CLI form is documented: "Tools from connectors Claude Code fetches itself appear as `mcp__claude_ai_<server>__<tool>`". The cloud form for connectors "the cloud host passes in" is not documented. | code.claude.com/docs/en/permissions (MCP), docs/en/mcp; PR #1278 decision 2 |
| E4 | `mcp__L9-Memory__` was recorded as the cloud form "confirmed at the proof step". No session has shown it. | PR #1278, PR #1293, `account/README.md` |

Conclusion: the cloud form is `mcp__<uuid>__<tool>`. The uuid is opaque. It is
stable for one connector across sessions of the same account (E1 and E2 show the
same uuid in two sessions), so it is per account and connector, not per session.
The Memory connector was not attached to this lane's session, so its own uuid is
**UNKNOWN**.

## Permission-rule syntax (verified)

Read through Context7 from `/websites/code_claude` on 2026-12-10:

- permissions, Tool name wildcards: "Allow rules accept tool-name globs only after a literal `mcp__<server>__` prefix. The server segment must be glob-free … An unanchored allow glob such as `"*"`, `"B*"`, or `"mcp__*"` is skipped."
- settings-reference, `permissions.allow`: "`*` can appear only in the tool name after the `mcp__<server>__` prefix … it can't appear in the server name."
- permissions, Tool name wildcards: "Deny and ask rules also accept glob patterns in the tool-name position. The pattern must match the full tool name."
- hooks-guide: a PreToolUse hook returning `permissionDecision: "allow"` skips the prompt; deny and ask rules from settings still apply.

## Fix in this lane

1. **Readiness.** `emit_claude_readiness.py` recognizes the connector under an
   opaque prefix by its tool set. The connector counts as present when a single
   `mcp__<uuid>__` server carries all of `memory_health`, `memory_hydrate` and
   `memory_write_agent`. Other uuid servers, a split signature, and named local
   servers such as the retired `l9-graphite-memory` are not matched. When the
   opaque form is the match, the readiness note says the allow rules do not
   pre-approve those tools.
2. **Allow rules: limitation, documented.** A committed allow rule cannot name
   an opaque prefix. A server glob is skipped by Claude Code, and `mcp__*` would
   approve every server. So the template allows nothing new. It records the
   limitation, and tests pin that no allow rule globs the server segment and
   that no observed non-Memory connector tool is approved.
3. Named-prefix entries are unchanged.

## Open, routed to the CTO

- **Allow route.** A PreToolUse hook with matcher
  `mcp__<uuid-regex>__(<exact allowed memory tools>)` returning
  `permissionDecision: "allow"` is the only portable way to pre-approve the cloud
  connector. It needs a new hook script, which is outside this lane's paths.
- **Deny route.** Today the connector's admin tools (`memory_ingest`,
  `memory_delete`, …) go undenied on cloud. Deny rules accept a full-name glob,
  so `mcp__*__memory_ingest` and similar would close the gap. Only
  memory_/graphiti_-specific names are eligible, never generic ones like
  `search`. The exact deny set is pinned in
  `environment/agents/adapters/claude-code/tests/test_memory_record_reuse_lanes.py`,
  which is outside this lane's paths.
- **Retiring `mcp__L9-Memory__`.** No surface has shown this form (E4).

## Verification

- `tests/ops/scripts/test_emit_claude_readiness.py`:
  `test_connector_tools_present_under_an_opaque_hosted_prefix` and
  `test_other_hosted_connectors_alone_are_not_the_memory_connector` fail against
  `origin/main` @ `b5644737` and pass with the fix.
- `tests/adapters/claude_code/test_capability_friction_contract.py`: allow-rule
  limitation and no-other-server tests.
- `.claude/settings.json` was regenerated with `reconcile_claude_settings.py`.
  The comment change does not project, so the committed file is unchanged.
