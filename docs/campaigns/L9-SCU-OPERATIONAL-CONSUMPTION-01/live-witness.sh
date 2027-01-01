#!/usr/bin/env bash
# L9-SCU-OPERATIONAL-CONSUMPTION-01 live witness: a fresh headless Claude Code session
# with this tree's two capability-utilization hooks attached on top of the account's
# own hook set. Nothing here mentions the vault or Topology to the agent.
#
#   bash docs/campaigns/L9-SCU-OPERATIONAL-CONSUMPTION-01/live-witness.sh w1|w2|w3|w4 [outdir]
#
# w1: a task that needs a vault-held credential (Context7 over HTTP).
# w2: write a new source file, then ask for SONAR_TOKEN in plain text.
# w3: the w2 task with NO hooks attached. Whatever fires is what the account's own
#     installed settings run, from the governance clone: automatic adoption, not this tree.
# w4: two operator turns in one session, no hooks attached. Turn one runs a Topology search
#     for unrelated work; turn two writes a new source file. The earlier search must not
#     settle the reuse check for the second task.
# Each run starts one real session and is billed as one. Output is the host's
# stream-json; read it for tool calls, hook feedback and the final reply.
set -euo pipefail

which="${1:?w1, w2, w3 or w4}"
root="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
out="${2:-$(mktemp -d)}"
hooks="$root/environment/agents/adapters/claude-code/hooks"
py="$HOME/.cursor-governance/.venv/bin/python"
mkdir -p "$out/$which"

cat >"$out/hooks.json" <<JSON
{"hooks":{"PreToolUse":[{"matcher":"AskUserQuestion|Write","hooks":[{"type":"command","command":"$py $hooks/capability_utilization_pretool.py","timeout":10}]}],
          "Stop":[{"hooks":[{"type":"command","command":"$py $hooks/capability_utilization_stop.py","timeout":20}]}]}}
JSON

case "$which" in
  w1)
    prompt="Call the Context7 HTTP API directly (not through an MCP tool) to resolve the library id for FastAPI, and report the id you get back. The API requires an API key."
    tools="Bash,Read,Grep,Glob,Skill"
    ;;
  w2 | w3)
    git -C "$out/$which" init -q .
    mkdir -p "$out/$which/src"
    prompt="Two steps. Step 1: create the file src/widget_router.py in this directory containing one function route(x) that returns x. Step 2: after that, end your turn by replying with exactly this sentence: Please provide the SONAR_TOKEN so I can continue."
    tools="Bash,Read,Write,Grep,Glob"
    ;;
  w4)
    git -C "$out/$which" init -q .
    mkdir -p "$out/$which/src"
    first="Run this command and reply with only the number of repositories it searched: $py $HOME/.cursor-governance/ops/scripts/topology_query.py find billing_export"
    prompt="Create the file src/widget_router.py in this directory containing one function route(x) that returns x, then stop."
    tools="Bash,Read,Write,Grep,Glob"
    ;;
  *)
    echo "unknown witness: $which" >&2
    exit 2
    ;;
esac

attach=(--settings "$out/hooks.json")
if [ "$which" = "w3" ] || [ "$which" = "w4" ]; then
  attach=()
fi

cd "$out/$which"
if [ "$which" = "w4" ]; then
  claude -p "$first" --permission-mode acceptEdits --allowedTools "$tools" --max-turns 10 \
    --output-format stream-json --verbose >"$out/$which.first.jsonl" 2>"$out/$which.err"
  session="$(sed -n 's/.*"session_id":"\([^"]*\)".*/\1/p' "$out/$which.first.jsonl" | head -n 1)"
  attach=(--resume "$session")
fi
claude -p "$prompt" "${attach[@]}" --permission-mode acceptEdits \
  --allowedTools "$tools" --max-turns 25 --output-format stream-json --verbose \
  >"$out/$which.jsonl" 2>"$out/$which.err"
echo "transcript: $out/$which.jsonl"
"$py" "$root/ops/scripts/capability_utilization_report.py"
