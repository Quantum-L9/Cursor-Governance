#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Program Execution container — in-container steps (lane L3-P2A).
#
# Run ONLY by pec_container.py as the container command. Every input arrives
# as an environment variable the runner rendered from pec-container.yaml; this
# file holds no setting of its own and edits no governance file. Each step is
# an existing governed entry:
#
#   1 bootstrap     environment/agents/adapters/claude-code/cli/bootstrap.sh
#                   (governance clone-if-absent, shared installer, authority)
#   2 coding-agent  ops/autonomy/coding_agent_mode.py on  -> must be ACTIVE
#   3 route         route_preflight.py: route present + credential binds
#   4 toolchain     L9_PE_PYTHON = the clone's locked .venv interpreter
#   5 campaign      make -C <governance> campaign INTENT=<campaign> WS=/workspace
#
# Exit codes: 0 campaign finished, 3 BLOCKED before the campaign, other =
# the failing step's own code. No secret value is read or printed here:
# DEEPSEEK_API_KEY is bound in-process by the worker (inference_route.py).
# ---------------------------------------------------------------------------
set -uo pipefail

blocked() { printf 'PEC BLOCKED: %s\n' "$*" >&2; exit 3; }
step() { printf 'PEC-STEP %s\n' "$*"; }

for name in PEC_CAMPAIGN PEC_WORKSPACE PEC_UNTIL PEC_BOOTSTRAP PEC_ROUTE_PREFLIGHT \
  PEC_ROUTE_PROVIDER L9_PE_INFERENCE_ROUTE HOME; do
  [ -n "${!name:-}" ] || blocked "$name is not set; run through pec_container.py"
done

mkdir -p "$HOME" || blocked "cannot create HOME $HOME"
export PATH="$HOME/.local/bin:$PATH"
GOV="$HOME/.cursor-governance"
AUTHORITY="$HOME/.l9/authority/.github"

step "1 bootstrap"
bash "$PEC_BOOTSTRAP" --workspace "$PEC_WORKSPACE" \
  || blocked "cli bootstrap failed (see output above)"

step "2 coding-agent"
PY="$GOV/.venv/bin/python"
[ -x "$PY" ] || blocked "governance toolchain interpreter missing at $PY"
mode_json="$("$PY" "$GOV/ops/autonomy/coding_agent_mode.py" on \
  --workspace "$PEC_WORKSPACE" --authority-root "$AUTHORITY")" \
  || blocked "coding-agent mode refused: $mode_json"
mode="$(printf '%s' "$mode_json" | "$PY" -c 'import json,sys; print(json.load(sys.stdin).get("mode",""))')"
[ "$mode" = "ACTIVE" ] || blocked "coding-agent mode is '$mode', not ACTIVE: $mode_json"

step "3 route"
"$PY" "$PEC_ROUTE_PREFLIGHT" --governance "$GOV" --provider "$PEC_ROUTE_PROVIDER" \
  || blocked "inference route preflight refused (no fall-back to the default backend)"

step "4 toolchain"
export L9_PE_PYTHON="$PY"

step "5 campaign"
exec make -C "$GOV" campaign \
  INTENT="$PEC_CAMPAIGN" WS="$PEC_WORKSPACE" CAMPAIGN_UNTIL="$PEC_UNTIL"
