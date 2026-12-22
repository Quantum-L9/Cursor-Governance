#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Raw-export gate for EVERY agent surface.
#
# Surface-agnostic by construction: no adapter owns a private copy, and none
# keeps its own secret inventory. ops/secrets is the SSOT (CANONICAL_LAW §14).
#
# This script used to hydrate raw secrets into the agent's environment. That
# path is gone for model-controlled surfaces: everything an LLM can execute can
# read that LLM's environment, filesystem and child processes, so a secret
# placed there is a secret the model possesses.
#
# The capability broker that was meant to stand between a surface and the
# store never shipped and is removed (ops/secrets/RETIRED.md). A model surface
# binds a named credential in-process with ops/secrets/capability_bind.py
# (skill l9-secrets); it never exports one.
#
# Execution classes (ops/secrets/surface_trust.py decides, not this script):
#
#   model-controlled   claude-code, codex, gemini, manus, cursor, generic, and
#                      EVERY unregistered surface. `--export` is denied. No AWS
#                      read. No INFISICAL_CLIENT_SECRET read.
#   trusted-operator   an explicit `--surface operator` from a runtime with no
#                      model-control markers. Retains raw resolution for humans.
#
# Trust is never inferred from the absence of a known surface id: an unknown
# surface is model-controlled, so a new adapter cannot acquire secret access by
# forgetting to register (contract R2).
#
# Usage:
#   bootstrap_agent_env.sh --surface operator --export SONAR_TOKEN   # humans only
#
# Exit 3 when the export is denied, 2 on a bad invocation.
# ---------------------------------------------------------------------------
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GOV_ROOT="$(cd "$HERE/../.." && pwd)"

EXPORT_NAMES=""
SURFACE="${L9_GOVERNANCE_SURFACE:-unknown}"

while [ $# -gt 0 ]; do
  case "$1" in
    --export)  EXPORT_NAMES="${2:?--export needs names}"; shift 2 ;;
    # An EMPTY value is accepted deliberately and classified as unknown, which
    # denies. Erroring out instead would exit non-zero for the wrong reason and
    # make `--surface ""` look like a broken invocation rather than a refusal.
    --surface) SURFACE="${2?--surface needs an id}"; shift 2 ;;
    -h|--help) sed -n '2,34p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "bootstrap_agent_env: unknown argument '$1'" >&2; exit 2 ;;
  esac
done

# Locked interpreter when present — same rule every other governance entrypoint
# uses.
PY="$GOV_ROOT/.venv/bin/python3"
[ -x "$PY" ] || PY="python3"

# --- Trust classification ---------------------------------------------------
# One authority for this decision, shared with the Python side. The shell never
# second-guesses it and never carries its own allow-list.
TRUST="$("$PY" -c "
import sys
sys.path.insert(0, '$HERE')
from surface_trust import classify
t = classify('$SURFACE')
print(t.trust_class)
" 2>/dev/null)" || TRUST="model-controlled"
[ -n "$TRUST" ] || TRUST="model-controlled"

# --- Raw export: denied on every model-controlled surface --------------------
if [ -z "$EXPORT_NAMES" ]; then
  echo "bootstrap_agent_env: nothing to do; the only operation is --export (operator only)" >&2
  echo "  A model surface binds a named credential in-process:" >&2
  echo "    python3 ops/secrets/capability_bind.py --check <NAME>   (skill l9-secrets)" >&2
  exit 2
fi
if [ "$TRUST" != "trusted-operator" ]; then
  echo "DENIED: raw secret export is prohibited on model-controlled surfaces" >&2
  echo "  surface='${SURFACE}' trust='${TRUST}'" >&2
  echo "  Bind a named credential in-process instead:" >&2
  echo "    python3 ops/secrets/capability_bind.py --check <NAME>   (skill l9-secrets)" >&2
  echo "  Registered hosts: ops/secrets/capabilities.yaml" >&2
  exit 3
fi
# Trusted operator path. hydrate_infisical.py enforces the SAME boundary
# independently — this is not the only gate, so bypassing the shell buys
# nothing.
exec "$PY" "$HERE/hydrate_infisical.py" --surface "$SURFACE" --export "$EXPORT_NAMES"
