#!/usr/bin/env bash
# Retired stdio/HMAC entrypoint. Manus reaches Memory through the hosted OAuth connector.
set -euo pipefail

# Preserve the old flag without resolving, reading, or executing its target.
if [ "${1:-}" = "--governance" ]; then
  if [ "$#" -lt 2 ]; then
    printf '%s\n' 'manus-memory-mcp ERROR: --governance needs a path' >&2
    exit 2
  fi
  shift 2
fi
if [ "$#" -ne 0 ]; then
  printf '%s\n' 'manus-memory-mcp ERROR: unexpected argument' >&2
  exit 2
fi
printf '%s\n' 'manus-memory-mcp RETIRED: stdio/HMAC launch retired; add memory-mcp-connector.json to Manus as a hosted-native OAuth custom MCP server instead (render_memory_mcp_connector.py --print-form)' >&2
exit 2
