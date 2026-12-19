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
# Fails closed: no token, an unbound session or a missing checkout stops the
# container before the MCP opens. Only the explicit opt-out L9_BINDING_STRICT=0
# serves an unbound session; unset, 1 or any other value is strict (audit F-2214-3).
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

# 1. Session binding (ops/autonomy/host_binding.py). The json format's exit code is
# the verdict: 0 BOUND, 3 DEGRADED or NOT_BOUND, 1 REJECTED. A headline is never
# matched for the word BOUND: the DEGRADED headline contains it too (audit F-2214-3).
binding_rc=0
binding="$("$PY" "$GOVERNANCE/ops/autonomy/host_binding.py" --host manus --format json 2>&1)" \
  || binding_rc=$?
case "$binding_rc" in
  0) status="BOUND" ;;
  3)
    if printf '%s' "$binding" | grep -q '"status": "DEGRADED"'; then
      status="DEGRADED"
    else
      status="NOT BOUND"
    fi
    ;;
  1) status="REJECTED" ;;
  *) status="UNKNOWN" ;;
esac
authority="$(git -C "$L9_AUTHORITY_ROOT" rev-parse --short HEAD 2>/dev/null || printf 'unknown')"
log "session binding status=$status authority=$authority"
if [ "$STRICT" != "0" ] && [ "$status" != "BOUND" ]; then
  log "refusing to serve: session binding is $status (L9_BINDING_STRICT=$STRICT; only 0 opts out)"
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
# umask covers only a newly created file: a pre-existing token file (a persisted
# or shared token dir) would keep its mode, so remove it and create it anew 0600
# (audit F-2214-4).
rm -f -- "$token_file"
printf '%s' "$L9_GOVERNANCE_TOKEN" > "$token_file"
chmod 600 "$token_file"
unset L9_GOVERNANCE_TOKEN

# 3. Serve. Host and port come from L9_MANUS_MCP_HOST / L9_MANUS_MCP_PORT.
exec bash "$GOVERNANCE/environment/agents/adapters/manus/serve_mcp.sh" \
  --governance "$GOVERNANCE" \
  --auth-token-file "$token_file"
