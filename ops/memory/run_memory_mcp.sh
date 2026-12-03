#!/usr/bin/env bash
# Spawn wrapper for the local (workstation) l9-graphite-memory stdio server.
#
# Claude Code expands ${HOME} in the projected .mcp.json, then launches this
# script. The wrapper bind-proves the interpreter so a Dock-started desktop
# session does not need L9_MEMORY_INTERPRETER in the parent environment.
# Resolution stays in ops.memory.runtime_binding (one brain). Fail closed:
# an unbound interpreter never execs a guess.
#
# Every memory this server admits must name the agent that wrote it (ADR-0031):
# the server therefore starts only with the signed agent door. The door is
# minted HERE, at spawn, from the local maps export_agent_assertion_env.sh
# reads (~/.config/l9-memory) on a workstation, which adds its key once. A
# hosted Claude Code container runs no stdio server and has no signed door: its
# memory is the claude.ai account connector (OAuth, CANONICAL_LAW §8.10), so
# nothing is minted there and nothing secret goes in the account environment
# settings. A launcher that deliberately supplies one scoped secret,
# L9_MEMORY_AGENT_AUTHORITY_JSON = {"agents_door_secret": …,
# "agent_signing_keys": {"<agent-id>": …}}, still takes precedence. Grants come from the
# canonical registry, never from the secret. Without a door the server does
# NOT fall back to the anonymous local-operator principal (whose writes carry
# no agent); it refuses to start and says why. L9_MEMORY_ALLOW_LOCAL_OPERATOR=1
# is the explicit, audited operator opt-out.
#
# No env block in .mcp.json. Extra argv from .mcp.json is forwarded.
set -euo pipefail

# The checkout that contains this script is the governance tree it binds.
# $HOME/.cursor-governance remains the fallback for a copied wrapper.
# L9_GOVERNANCE_DIR still wins when a caller names a tree on purpose.
_script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_script_gov="$(cd "$_script_dir/../.." && pwd)"
if [[ -n "${L9_GOVERNANCE_DIR:-}" ]]; then
  GOV="$L9_GOVERNANCE_DIR"
elif [[ -f "$_script_gov/CANONICAL_LAW.md" ]]; then
  GOV="$_script_gov"
else
  GOV="$HOME/.cursor-governance"
fi
BIND="$GOV/ops/scripts/lib/bind_memory_interpreter.sh"

if [[ ! -f "$GOV/CANONICAL_LAW.md" || ! -f "$BIND" ]]; then
  echo "run_memory_mcp: governance clone missing at $GOV" >&2
  exit 1
fi

if [[ -x "$GOV/.venv/bin/python3" ]]; then
  PY="$GOV/.venv/bin/python3"
elif [[ -x "$GOV/.venv/bin/python" ]]; then
  PY="$GOV/.venv/bin/python"
else
  PY="$(command -v python3 || true)"
fi

if [[ -z "${PY:-}" || ! -x "$PY" ]]; then
  echo "run_memory_mcp: no python to prove the memory interpreter" >&2
  exit 1
fi

# The MCP server is started in parallel with the SessionStart hook that may be
# installing this .venv. Wait for the install before binding (which imports the
# package) and before exec. Any non-zero readiness result refuses the launch:
# still installing, interrupted, or a probe that could not be read. A later
# reinstall is not covered: the server is long-lived and holds no lock across
# its lifetime. The confirm immediately before exec is the last check; it does
# not stay held.
if [[ ! -f "$GOV/ops/scripts/lib/venv_ready.sh" ]]; then
  echo "run_memory_mcp: venv readiness probe missing; refuse to launch" >&2
  exit 1
fi
# shellcheck source=/dev/null
. "$GOV/ops/scripts/lib/venv_ready.sh"
_ready_rc=0
venv_ready_wait "$GOV" || _ready_rc=$?
if [[ "$_ready_rc" -ne 0 ]]; then
  echo "run_memory_mcp: refuse to launch; governance venv is not ready (rc=${_ready_rc})" >&2
  exit 1
fi

# shellcheck source=/dev/null
. "$BIND"
bind_l9_memory_interpreter "$PY" "$GOV"

if [[ -z "${L9_MEMORY_INTERPRETER:-}" || ! -x "$L9_MEMORY_INTERPRETER" ]]; then
  echo "run_memory_mcp: L9_MEMORY_INTERPRETER unbound — refuse to launch" >&2
  exit 1
fi

# --- Signed agent door (ADR-0031): every memory names its author ------------
export L9_GOVERNANCE_DIR="$GOV"
# The identity is DERIVED from host markers by the one resolver (cursor,
# claude-code). Desktop and mobile are surfaces, not authors.
if ! _agent_id="$(PYTHONPATH="$GOV${PYTHONPATH:+:$PYTHONPATH}" "$PY" -m ops.memory.agent_identity)" \
  || [[ -z "$_agent_id" ]]; then
  echo "run_memory_mcp: no agent identity for this surface (ops/memory/agent_identity.py) — refuse to launch: a memory must name the agent that wrote it" >&2
  exit 1
fi
export L9_MEMORY_AGENT_ID="$_agent_id"
if [[ -n "${L9_MEMORY_AGENT_AUTHORITY_JSON:-}" ]]; then
  _authority_dir="$(mktemp -d "${TMPDIR:-/tmp}/l9-memory-authority.XXXXXX")"
  chmod 700 "$_authority_dir"
  trap 'rm -rf "$_authority_dir"' EXIT
  if ! printf '%s' "$L9_MEMORY_AGENT_AUTHORITY_JSON" \
    | PYTHONPATH="$GOV${PYTHONPATH:+:$PYTHONPATH}" "$PY" -m ops.memory.materialize_agent_authority \
      --agent-id "$L9_MEMORY_AGENT_ID" --governance "$GOV" --output-directory "$_authority_dir"; then
    echo "run_memory_mcp: L9_MEMORY_AGENT_AUTHORITY_JSON is not a valid ${L9_MEMORY_AGENT_ID} authority — refuse to launch" >&2
    exit 1
  fi
  export L9_MEMORY_SECRET_MAP="$_authority_dir/agent_tokens.local.json"
  export L9_MEMORY_GRANTS_MAP="$_authority_dir/agent_grants.json"
fi
unset L9_MEMORY_AGENT_AUTHORITY_JSON L9_MEMORY_HUMAN_DOOR_SECRET
_exporter="$GOV/ops/memory/export_agent_assertion_env.sh"
if [[ ! -f "$_exporter" ]]; then
  echo "run_memory_mcp: $_exporter missing — cannot mint the signed agent door; refuse to launch" >&2
  exit 1
fi
# The six Tier-2 admission values the server reads. The server verifies the
# signature, digest, and actor; this gate only refuses to exec without them.
_door_names=(L9_MEMORY_AGENTS_DOOR_SECRET L9_MEMORY_AGENT_ASSERTION
  L9_MEMORY_AGENT_SIGNING_KEYS_JSON L9_MEMORY_AGENT_GRANTS_JSON
  L9_MEMORY_IDENTITY_ASSERTION_JSON L9_MEMORY_IDENTITY_ASSERTION_HMAC)
# A hosted Claude Code surface (claude-code-web: web and mobile) runs no stdio
# server. Leftover workstation maps in ~/.config/l9-memory stay unused unless
# the launcher supplied L9_MEMORY_AGENT_AUTHORITY_JSON, already materialized
# into _authority_dir. The surface id comes from the one resolver so this
# file does not name the remote host marker. Inherited door values are
# dropped so a container cannot exec on credentials that merely look complete.
_hosted_stdio=0
if [[ -z "${_authority_dir:-}" ]]; then
  _hosted_stdio="$(
    PYTHONPATH="$GOV${PYTHONPATH:+:$PYTHONPATH}" "$PY" -c \
      'from ops.memory.agent_identity import CLAUDE_WEB_SURFACE, resolve_surface_id; print("1" if resolve_surface_id() == CLAUDE_WEB_SURFACE else "0")'
  )" || {
    echo "run_memory_mcp: could not resolve the surface — refuse to launch" >&2
    exit 1
  }
fi
L9_ASSERTION_EXPORT_STATUS=""
if [[ "${_hosted_stdio}" == "1" ]]; then
  unset "${_door_names[@]}"
  echo "run_memory_mcp: hosted surface leaves leftover local keys unused" >&2
else
  # shellcheck source=/dev/null
  source "$_exporter"
fi
if [[ -n "${_authority_dir:-}" ]]; then
  rm -rf "$_authority_dir"
  trap - EXIT
fi
if [[ "${L9_ASSERTION_EXPORT_STATUS:-}" == "failed" ]]; then
  # A refused mint leaves whatever door the parent environment carried. Drop
  # it rather than launch on stale values that merely look complete.
  echo "run_memory_mcp: signed agent door mint FAILED for ${L9_MEMORY_AGENT_ID} — inherited door values discarded" >&2
  unset "${_door_names[@]}"
fi
_door_missing=()
for _name in "${_door_names[@]}"; do
  [[ -n "${!_name:-}" ]] || _door_missing+=("$_name")
done
if [[ "${#_door_missing[@]}" -ne 0 ]]; then
  if [[ "${L9_MEMORY_ALLOW_LOCAL_OPERATOR:-0}" == "1" ]]; then
    echo "run_memory_mcp: WARNING signed agent door absent (${_door_missing[*]}); L9_MEMORY_ALLOW_LOCAL_OPERATOR=1 — writes carry NO agent identity" >&2
  else
    echo "run_memory_mcp: signed agent door unavailable for ${L9_MEMORY_AGENT_ID} (missing ${_door_missing[*]}) — refuse to launch: a memory must name the agent that wrote it. A workstation adds its key once with --add-keys-to (ops/memory/AGENT_WRITE_CONTRACT.md); a hosted container uses the account connector, not this server." >&2
    exit 1
  fi
fi

# 3.4 refuses a canonical identity assertion unless this process carries the
# operator-pinned projection. The receipt is the committed projection, not a
# credential. A caller who already set it keeps that value. A fixture tree
# with no projection file keeps the previous launch behavior.
_receipt="$GOV/generated/governance/canonical_identity.receipt.yaml"
if [[ -z "${L9_MEMORY_IDENTITY_AUTHORITY_RECEIPT_JSON:-}" && -f "$_receipt" ]]; then
  if ! L9_MEMORY_IDENTITY_AUTHORITY_RECEIPT_JSON="$(
    PYTHONPATH="$GOV${PYTHONPATH:+:$PYTHONPATH}" "$PY" -c '
import json
import sys
from pathlib import Path

import yaml

payload = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
if not isinstance(payload, dict):
    raise SystemExit("identity authority receipt is not a mapping")
print(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
' "$_receipt"
  )"; then
    echo "run_memory_mcp: identity authority receipt could not be read — refuse to launch" >&2
    exit 1
  fi
  export L9_MEMORY_IDENTITY_AUTHORITY_RECEIPT_JSON
fi

_ready_rc=0
venv_ready_confirm "$GOV" || _ready_rc=$?
if [[ "$_ready_rc" -ne 0 ]]; then
  echo "run_memory_mcp: refuse to launch; governance venv is not ready (rc=${_ready_rc})" >&2
  exit 1
fi
if [[ $# -gt 0 ]]; then
  exec "$L9_MEMORY_INTERPRETER" "$@"
fi
exec "$L9_MEMORY_INTERPRETER" -m l9_graphite_memory.server --transport stdio
