#!/usr/bin/env bash
# Container entrypoint for the Cursor-Governance governance MCP (CG-RELEASE-C2).
#
# The image replaces the l9-governance systemd unit (ops/systemd/). This script
# does in order what the unit and its 10-session-binding.conf drop-in did:
#   1. bind the session against the authority checkout baked into the image
#      (pinned to the admitted revision, read-only; it is never refreshed here,
#      unlike ops/systemd/l9-session-binding.sh, which ran ensure_authority_checkout);
#   2. materialise the bearer token, which l9-deploy delivers as container
#      environment from its rendered 0600 env file (secrets.runtime_mode
#      deploy_render), into a 0600 file on tmpfs, because the server only reads
#      it from a file (--auth-token-file);
#   3. exec serve_mcp.sh, so the server replaces this shell and receives the
#      container's stop signal directly.
#
# Fails closed: no token, an unbound session (with L9_BINDING_STRICT=1, the
# image default) or a missing checkout stops the container before the MCP opens.
set -euo pipefail

GOVERNANCE="${L9_GOVERNANCE_ROOT:-/opt/l9/cursor-governance}"
export L9_AUTHORITY_ROOT="${L9_AUTHORITY_ROOT:-/opt/l9/authority/.github}"
STRICT="${L9_BINDING_STRICT:-1}"
TOKEN_DIR="${L9_GOVERNANCE_TOKEN_DIR:-/dev/shm/l9-governance}"

log() { printf 'cg-entrypoint: %s\n' "$*" >&2; }

PY="$GOVERNANCE/.venv/bin/python"
if [ ! -x "$PY" ]; then
  log "locked interpreter missing at $PY"
  exit 1
fi
if [ ! -d "$L9_AUTHORITY_ROOT" ]; then
  log "authority checkout missing at $L9_AUTHORITY_ROOT"
  exit 1
fi

# 1. Session binding (ops/autonomy/host_binding.py, as l9-session-binding ran it).
binding="$("$PY" "$GOVERNANCE/ops/autonomy/host_binding.py" --host manus --format line 2>&1)" || true
first="$(printf '%s\n' "$binding" | head -n 1)"
case "$first" in
  *"NOT BOUND"*) status="NOT BOUND" ;;
  *BOUND*) status="BOUND" ;;
  *) status="UNKNOWN" ;;
esac
authority="$(git -C "$L9_AUTHORITY_ROOT" rev-parse --short HEAD 2>/dev/null || printf 'unknown')"
log "session binding status=$status authority=$authority"
if [ "$STRICT" = "1" ] && [ "$status" != "BOUND" ]; then
  printf '%s\n' "$binding" | head -n 3 >&2
  log "refusing to serve: session binding is $status (L9_BINDING_STRICT=1)"
  exit 1
fi

# 2. Bearer token: environment -> 0600 file on tmpfs, then out of the environment.
if [ -z "${L9_GOVERNANCE_TOKEN:-}" ]; then
  log "L9_GOVERNANCE_TOKEN is not set; the MCP never serves without a bearer token"
  exit 1
fi
umask 077
mkdir -p "$TOKEN_DIR"
token_file="$TOKEN_DIR/governance.token"
printf '%s' "$L9_GOVERNANCE_TOKEN" > "$token_file"
unset L9_GOVERNANCE_TOKEN

# 3. Serve. Host and port come from L9_MANUS_MCP_HOST / L9_MANUS_MCP_PORT.
exec bash "$GOVERNANCE/environment/agents/adapters/manus/serve_mcp.sh" \
  --governance "$GOVERNANCE" \
  --auth-token-file "$token_file"
