# L9 Command Center

Command Center is its own service. Cursor-Governance only reads it.

| | |
|---|---|
| Page | https://command-center.quantumaipartners.com/ |
| Repository, operator guide, runbooks | [Quantum-L9/l9-command-center](https://github.com/Quantum-L9/l9-command-center) |
| Decision | [ADR-0062](../decisions/ADR-0062-founder-command-center-read-model.md), amended 2026-12-22 |
| Before and after the move | [eviction-measurements.md](eviction-measurements.md) |

## Agent access

- **MCP.** The service answers `command_center_status` and `command_center_read` itself at
  `https://command-center.quantumaipartners.com/mcp`. Cursor and Claude Code reach it
  through the `l9-command-center` bridge
  ([vault-mcp-bridges.json](../../ops/secrets/vault-mcp-bridges.json)), whether or not the
  governance MCP is up.
- **Any shell.** These need no MCP server:

  | Command | Returns |
  |---|---|
  | `make cc-status [WINDOW=now]` | identity, digest, freshness and coverage of the current snapshot |
  | `make cc-read VIEW=health [WINDOW=now] [METRIC=…] [REPOSITORY=o/r]` | one view, optionally narrowed |
  | `make cc-export [WINDOW=today] [FORMAT=md\|json]` | the brief hand-off, with the snapshot's digest |

The access token `L9_COMMAND_CENTER_TOKEN` is bound in-process from Infisical and never
printed. Nothing here collects. Every surface returns the digest the page shows for the
same snapshot. A service that cannot be read is reported as unavailable, never as healthy.

[acceptance-2026-12-16.md](acceptance-2026-12-16.md) and
[development-plan.md](development-plan.md) are records from before the move.
