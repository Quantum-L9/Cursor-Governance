#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Program Execution container — in-container steps (lane L3-P2A).
#
# Run ONLY by pec_container.py as the container command. Every input arrives
# as an environment variable the runner rendered from pec-container.yaml; this
# file holds no setting of its own and edits no governance file. Steps:
#
#   1 tools         required, image-provided and mounted tools (gh, gitleaks)
#                   are on PATH
#   2 bootstrap     environment/agents/adapters/claude-code/cli/bootstrap.sh
#                   (governance clone-if-absent, shared installer, authority)
#   2b make-pr tools  every tool make pr calls is on PATH (H1)
#   3 authority     L9_AUTHORITY_ROOT; campaign_preflight.py (E7): non-shallow
#                   authority holding every cited rev; expected_revision == HEAD
#   4 coding-agent  ops/autonomy/coding_agent_mode.py on  -> must be ACTIVE
#   5 route         route_preflight.py: route present + credential binds
#   6 toolchain     validation venv with the target's packages and
#                   requirements (B1); L9_PE_PYTHON; Node on PATH (B3)
#   7 baseline      the target's validation command, recorded, not a gate
#   8 campaign      make -C <governance> campaign INTENT=<campaign> WS=/workspace
#
# Exit codes: 0 campaign finished, 3 BLOCKED before the campaign, other =
# the campaign's own code. No secret value is read or printed here:
# DEEPSEEK_API_KEY is bound in-process by the worker (inference_route.py).
# ---------------------------------------------------------------------------
set -uo pipefail

blocked() { printf 'PEC BLOCKED: %s\n' "$*" >&2; exit 3; }
step() { printf 'PEC-STEP %s\n' "$*"; }

for name in PEC_CAMPAIGN PEC_WORKSPACE PEC_UNTIL PEC_BOOTSTRAP PEC_ROUTE_PREFLIGHT \
  PEC_CAMPAIGN_PREFLIGHT PEC_ROUTE_PROVIDER PEC_AUTHORITY_ROOT PEC_TOOLCHAIN_VENV \
  L9_PE_INFERENCE_ROUTE HOME; do
  [ -n "${!name:-}" ] || blocked "$name is not set; run through pec_container.py"
done

mkdir -p "$HOME" || blocked "cannot create HOME $HOME"
export PATH="$HOME/.local/bin:$PATH"
if [ -n "${PEC_TOOLS_BIN:-}" ]; then
  export PATH="$PEC_TOOLS_BIN:$PATH"
fi
if [ -n "${PEC_NODE_BIN:-}" ]; then
  export PATH="$PEC_NODE_BIN:$PATH"
fi
GOV="$HOME/.cursor-governance"

step "1 tools"
for tool in ${PEC_REQUIRED_COMMANDS:-}; do
  command -v "$tool" >/dev/null 2>&1 || blocked "required command '$tool' is not in the image"
done
if [ -n "${PEC_NODE_BIN:-}" ]; then
  command -v node >/dev/null 2>&1 || blocked "target needs Node; $PEC_NODE_BIN has no node"
fi

step "2 bootstrap"
bash "$PEC_BOOTSTRAP" --workspace "$PEC_WORKSPACE" \
  || blocked "cli bootstrap failed (see output above)"
PY="$GOV/.venv/bin/python"
[ -x "$PY" ] || blocked "governance toolchain interpreter missing at $PY"

step "2b make-pr tools"
missing=()
for tool in ${PEC_MAKE_PR_TOOLS:-}; do
  command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
[ "${#missing[@]}" -eq 0 ] || blocked "make pr needs tools missing in the container: ${missing[*]}"

step "3 authority"
# Set only after bootstrap: ensure_authority_checkout.sh leaves the tree alone
# when L9_AUTHORITY_ROOT is already set, so setting it earlier skips provisioning.
export L9_AUTHORITY_ROOT="$PEC_AUTHORITY_ROOT"
"$PY" "$PEC_CAMPAIGN_PREFLIGHT" --campaign "$PEC_CAMPAIGN" \
  --authority "$L9_AUTHORITY_ROOT" --workspace "$PEC_WORKSPACE" \
  || blocked "campaign preflight refused (E7)"

step "4 coding-agent"
mode_json="$("$PY" "$GOV/ops/autonomy/coding_agent_mode.py" on \
  --workspace "$PEC_WORKSPACE" --authority-root "$L9_AUTHORITY_ROOT")" \
  || blocked "coding-agent mode refused: $mode_json"
mode="$(printf '%s' "$mode_json" | "$PY" -c 'import json,sys; print(json.load(sys.stdin).get("mode",""))')"
[ "$mode" = "ACTIVE" ] || blocked "coding-agent mode is '$mode', not ACTIVE: $mode_json"

step "5 route"
"$PY" "$PEC_ROUTE_PREFLIGHT" --governance "$GOV" --provider "$PEC_ROUTE_PROVIDER" \
  || blocked "inference route preflight refused (no fall-back to the default backend)"

step "6 toolchain"
TOOL_PY="$PEC_TOOLCHAIN_VENV/bin/python"
if [ ! -x "$TOOL_PY" ]; then
  "$PY" -m venv "$PEC_TOOLCHAIN_VENV" || blocked "cannot create toolchain venv $PEC_TOOLCHAIN_VENV"
fi
pip_args=()
for package in ${PEC_PYTHON_PACKAGES:-}; do pip_args+=("$package"); done
for req in ${PEC_REQUIREMENTS_FILES:-}; do
  if [ -f "$PEC_WORKSPACE/$req" ]; then
    pip_args+=(-r "$PEC_WORKSPACE/$req")
  else
    printf 'PEC toolchain: %s not in the target; skipped\n' "$req"
  fi
done
if [ "${#pip_args[@]}" -gt 0 ]; then
  "$TOOL_PY" -m pip install --quiet --disable-pip-version-check "${pip_args[@]}" \
    || blocked "toolchain install failed for target ${PEC_TARGET:-default}"
fi
export L9_PE_PYTHON="$TOOL_PY"
# The target's import roots (pythonpath), relative so every validation resolves
# them inside its own task worktree. Set for the baseline and the campaign.
if [ -n "${PEC_PYTHONPATH:-}" ]; then
  export PYTHONPATH="$PEC_PYTHONPATH${PYTHONPATH:+:$PYTHONPATH}"
fi

step "7 baseline"
if [ -n "${PEC_VALIDATION_COMMAND:-}" ]; then
  (cd "$PEC_WORKSPACE" && PATH="$PEC_TOOLCHAIN_VENV/bin:$PATH" bash -c "$PEC_VALIDATION_COMMAND") \
    >"$HOME/pec-baseline-validation.log" 2>&1
  printf 'PEC baseline validation exit=%s (log %s)\n' "$?" "$HOME/pec-baseline-validation.log"
else
  printf 'PEC baseline validation: none configured for target %s\n' "${PEC_TARGET:-default}"
fi

step "8 campaign"
exec make -C "$GOV" campaign \
  INTENT="$PEC_CAMPAIGN" WS="$PEC_WORKSPACE" CAMPAIGN_UNTIL="$PEC_UNTIL"
