#!/usr/bin/env bash
# L9-SCU-OPERATIONAL-CONSUMPTION-01 live witness: a fresh headless Claude Code session
# with this tree's two capability-utilization hooks attached on top of the account's
# own hook set. Nothing here mentions the vault or Topology to the agent.
#
#   bash docs/campaigns/L9-SCU-OPERATIONAL-CONSUMPTION-01/live-witness.sh w1|w2|w3 [outdir]
#
# w1: a task that needs a vault-held credential (Context7 over HTTP).
# w2: write a new source file, then ask for SONAR_TOKEN in plain text.
# w3: the w2 task with NO hooks attached. Whatever fires is what the account's own
#     installed settings run, from the governance clone: automatic adoption, not this tree.
# Each run starts one real session and is billed as one. Output is the host's
# stream-json; read it for tool calls, hook feedback and the final reply.
set -euo pipefail

which="${1:?w1, w2 or w3}"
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
  *)
    echo "unknown witness: $which" >&2
    exit 2
    ;;
esac

attach=(--settings "$out/hooks.json")
if [ "$which" = "w3" ]; then
  attach=()
fi

cd "$out/$which"
claude -p "$prompt" "${attach[@]}" --permission-mode acceptEdits \
  --allowedTools "$tools" --max-turns 25 --output-format stream-json --verbose \
  >"$out/$which.jsonl" 2>"$out/$which.err"
echo "transcript: $out/$which.jsonl"
"$py" "$root/ops/scripts/capability_utilization_report.py"
