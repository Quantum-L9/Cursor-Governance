#!/usr/bin/env bash
# Cursor beforeMCPExecution hook — the merge gate (fail closed, D-02 F4), then deny chat
# indexing / get_graph on PlasticOS (that code-graph step stays fail-open on hook errors).
set -uo pipefail

REAL_HOOK="$(python3 -c "import os,sys; print(os.path.realpath(sys.argv[1]))" "${BASH_SOURCE[0]}")"
RESOLVE="$(dirname "$REAL_HOOK")/../scripts/resolve_governance_paths.sh"
# shellcheck source=../scripts/resolve_governance_paths.sh
source "$RESOLVE" 2>/dev/null || true

GATE_LIB=""
if resolve_governance_paths 2>/dev/null; then
  GATE_LIB="$GLOBAL_COMMANDS/skills/l9-code-graph-rag-mcp/scripts/code_graph_plasticos_gate.py"
else
  GATE_LIB="$HOME/.cursor-governance/skills/l9-code-graph-rag-mcp/scripts/code_graph_plasticos_gate.py"
fi

INPUT="$(cat)"

# D-02 F4: the merge gate runs first, fail closed (its own gate is never fail-open).
# A deny prints one {"permission":"deny",...} line and ends the hook; an allow prints nothing.
MERGE_GATE="$(dirname "$REAL_HOOK")/before_mcp_merge_gate.py"
if [ ! -f "$MERGE_GATE" ]; then
  echo '{"permission":"deny","user_message":"merge gate missing at '"$MERGE_GATE"' (D-02 F4, fail closed)"}'
  exit 0
fi
MERGE_VERDICT="$(printf '%s' "$INPUT" | python3 "$MERGE_GATE")" || MERGE_VERDICT='{"permission":"deny","user_message":"merge gate exited non-zero (D-02 F4, fail closed)"}'
if [ -n "$MERGE_VERDICT" ]; then
  printf '%s\n' "$MERGE_VERDICT"
  exit 0
fi

if [ ! -f "$GATE_LIB" ]; then
  echo '{"permission":"allow"}'
  exit 0
fi

python3 "$GATE_LIB" before_mcp "$INPUT" 2>/dev/null || echo '{"permission":"allow"}'
exit 0
