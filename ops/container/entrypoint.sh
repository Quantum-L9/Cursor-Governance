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
#   3. start the command center collector (ADR-0062 amendment 2026-12-20) in the
#      background when L9_COMMAND_CENTER_STATE names the persistent volume: an
#      hourly `refresh --window 1h --scope priority`, plus `today` once a day. It
#      is the only writer of that volume (refresh holds its own flock), it reads
#      GitHub through `gh` with the sole PAT, GITHUB_TOKEN (CANONICAL_LAW §14),
#      handed to it alone as GH_TOKEN and unset before the MCP starts, and
#      a failed pass keeps the last-good snapshot and is retried next interval;
#   4. exec serve_mcp.sh, so the server replaces this shell and receives the
#      container's stop signal directly. The MCP serves the dashboard and the two
#      command center tools from the same snapshots, read-only.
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

# The root filesystem is read-only (.l9/deployment.yaml). Two writable places
# the session binding needs come from the persistent scratch volume
# (L9_CONTAINER_SCRATCH), each owner-only:
#   - TMPDIR: the verifier checks the admitted revision out there (~28 MB);
#   - L9_PROJECTION_EVIDENCE_DIR: the revision-bound admission evidence store
#     (skills/l9-coding-agent/scripts/admission_evidence.py). Without it every
#     start re-derives every historical admission (minutes); with it a restart
#     reuses the sealed records and re-reads the live authority objects.
# Without a scratch volume TMPDIR falls back to /dev/shm and evidence is not kept.
SCRATCH="${L9_CONTAINER_SCRATCH:-}"
private_dir() { (umask 077 && mkdir -p "$1" && chmod 700 "$1") || { log "cannot create $1"; exit 1; }; }
if [ -n "$SCRATCH" ]; then
  if [ ! -d "$SCRATCH" ] || [ ! -w "$SCRATCH" ]; then
    log "L9_CONTAINER_SCRATCH is not a writable directory: $SCRATCH"
    exit 1
  fi
  if [ -z "${L9_PROJECTION_EVIDENCE_DIR:-}" ]; then
    L9_PROJECTION_EVIDENCE_DIR="$SCRATCH/admission-evidence"
    export L9_PROJECTION_EVIDENCE_DIR
  fi
  private_dir "$L9_PROJECTION_EVIDENCE_DIR"
fi
if [ -z "${TMPDIR:-}" ]; then
  if [ -n "$SCRATCH" ]; then
    TMPDIR="$SCRATCH/tmp"
  else
    TMPDIR="${L9_CONTAINER_TMPDIR:-/dev/shm/l9-tmp}"
  fi
  private_dir "$TMPDIR"
  export TMPDIR
fi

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
# The hosted Command Center's access token, for the two command center tools, takes
# the same path: a 0600 file on tmpfs, never the MCP's environment. Without it the
# tools report the service unavailable; the MCP still serves everything else.
if [ -n "${L9_COMMAND_CENTER_TOKEN:-}" ]; then
  cc_token_file="$TOKEN_DIR/command-center.token"
  rm -f -- "$cc_token_file"
  printf '%s' "$L9_COMMAND_CENTER_TOKEN" > "$cc_token_file"
  export L9_COMMAND_CENTER_TOKEN_FILE="$cc_token_file"
else
  log "L9_COMMAND_CENTER_TOKEN is not set; command center tools report unavailable"
fi
unset L9_COMMAND_CENTER_TOKEN

# 3. Command center collector. Absent state root: no collector (local runs). A
# state root that is not a writable directory refuses to start. No GitHub token:
# the collector does not run and every served snapshot reports its own age, so
# the dashboard shows STALE or Unknown rather than a fabricated value.
CC_STATE="${L9_COMMAND_CENTER_STATE:-}"
CC_INTERVAL="${L9_COMMAND_CENTER_INTERVAL_SECONDS:-3600}"
CC_MAX_PASSES="${L9_COMMAND_CENTER_MAX_PASSES:-0}"
cc_pass() {
  # One refresh; never fatal. Output goes to the container log, the token never.
  (cd "$GOVERNANCE" && PYTHONPATH="$GOVERNANCE" "$PY" -m ops.command_center refresh "$@") \
    || log "command center refresh $* failed (exit $?); last-good snapshot kept"
}
cc_collector() {
  local passes=0 last_day=""
  while :; do
    cc_pass --window 1h --scope priority
    day="$(date -u +%F)"
    if [ "$day" != "$last_day" ]; then
      cc_pass --window today --scope priority
      last_day="$day"
    fi
    passes=$((passes + 1))
    if [ "$CC_MAX_PASSES" != "0" ] && [ "$passes" -ge "$CC_MAX_PASSES" ]; then
      return 0
    fi
    sleep "$CC_INTERVAL"
  done
}
if [ -n "$CC_STATE" ]; then
  if [ ! -d "$CC_STATE" ] || [ ! -w "$CC_STATE" ]; then
    log "L9_COMMAND_CENTER_STATE is not a writable directory: $CC_STATE"
    exit 1
  fi
  export L9_COMMAND_CENTER_STATE="$CC_STATE"
  case "$CC_INTERVAL" in
    ''|*[!0-9]*) log "L9_COMMAND_CENTER_INTERVAL_SECONDS must be an integer"; exit 1 ;;
  esac
  if [ -n "${GITHUB_TOKEN:-}" ]; then
    cc_token="$GITHUB_TOKEN"
    unset GITHUB_TOKEN GH_TOKEN
    ( GH_TOKEN="$cc_token" GH_PROMPT_DISABLED=1; export GH_TOKEN GH_PROMPT_DISABLED
      unset cc_token; cc_collector ) &
    unset cc_token
    log "command center collector started (interval=${CC_INTERVAL}s state=$CC_STATE)"
  else
    log "command center collector not started: GITHUB_TOKEN is not set; served snapshots age to STALE"
  fi
fi
# The MCP never holds a GitHub credential.
unset GITHUB_TOKEN GH_TOKEN

# 4. Serve. Host and port come from L9_MANUS_MCP_HOST / L9_MANUS_MCP_PORT.
exec bash "$GOVERNANCE/environment/agents/adapters/manus/serve_mcp.sh" \
  --governance "$GOVERNANCE" \
  --auth-token-file "$token_file"
