#!/usr/bin/env bash
# Claude Code SessionStart capability preflight.
#
# Purpose: remove capability-plane ambiguity before an agent starts work.
# This hook does not grant platform permissions and does not mutate GitHub.
# It identifies the already-selected primary checkout and emits the exact
# transport/ownership doctrine the agent must follow.
#
# L9 ownership boundaries:
# - filesystem governance SSOT: $HOME/.cursor-governance
# - durable memory: l9-graphite-memory -> MemoryService
# - interactive memory write: memory.write_agent (ordinary, ADR-0031);
#   memory.phase_lock -> memory.write_governed (conflict-sensitive only)
# - PR convergence: make pr -> l9-pr-remediation, not Send Later
#   (ops/autonomy/surface_profile.yaml l4_local_autonomy.post_push.pr_watch)
# - GitHub publication: make pr only
# - Claude hosted GitHub transport: repository-scoped REST, never a known-bad GraphQL probe
set -uo pipefail

WORKSPACE="${CLAUDE_PROJECT_DIR:-$PWD}"
GOV="$HOME/.cursor-governance"
LINES=()
LINES+=("L9 Claude bootstrap remediation mode: ENABLED")
LINES+=("governance SSOT: $GOV")
LINES+=("Do not invoke Register Repo Root to create or attach a second governance clone; use $GOV locally.")
LINES+=("Durable agent memory: canonical l9-graphite-memory control plane terminating at MemoryService.")
LINES+=("Interactive durable write: ordinary facts use memory.write_agent (no phase lock, ADR-0031); conflict-sensitive facts use memory.phase_lock then memory.write_governed. The memory phase lock governs memory-write consistency only; it is not repository-write authority.")
LINES+=("This session's State record is what a successor continues from. At each milestone, before a long wait and before you finish, note it: \"\$HOME/.cursor-governance/.venv/bin/python\" \"\$HOME/.cursor-governance/ops/autonomy/session_state.py\" note --next '<next action, or none>' --unfinished '<an open item>' --done '<an item that was open>' --blocker '<what blocks, and its owner>' --hold '<what waits, and for what>'. It grants nothing and copies nothing into memory.")
LINES+=("Do not invoke retired graphiti-memory provider tools, provider aliases, or generic memory.ingest as an autonomous-write bypass.")
LINES+=("Do not invoke Send Later for PR watching; make pr handoff + l9-pr-remediation own convergence/polling (surface_profile post_push.pr_watch: subscribe_pr_activity_events_only). Exception: a /lcto CTO session schedules its own swarm check-in into itself (governance/cto-mode/MODE.yaml cto_wakeup); that is not PR watching.")
LINES+=("Do not publish with raw git push, gh pr create, MCP create_pull_request, or push_files; publication is make pr only.")
# L9-SCU-OPERATIONAL-CONSUMPTION-01: the routes, not an inventory and not a status.
# Status is whatever the command prints now; a SessionStart receipt from an earlier
# bootstrap is not evidence (observed stale 2026-12-26).
LINES+=("Use a capability before asking for it or rebuilding it. Both checks below are compared with what this session actually ran, at AskUserQuestion, at the first new source file, and at Stop.")
LINES+=("Credential: $GOV/.venv/bin/python $GOV/ops/secrets/capability_bind.py --check NAME (or --for-host HOST, or --list for the declared names). It prints the name and its source, never the value. bound: use it and do not ask the operator. unbound or infisical-machine-absent: that line is the blocker to report.")
LINES+=("Reuse: $GOV/.venv/bin/python $GOV/ops/scripts/topology_query.py find \"<name>\" searches every published repository before you write a new module.")
LINES+=("Declared, authorized-to-bind, available and invocable are separate facts: a bind is not an action grant, and every gate on the action still applies.")

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  LINES+=("GitHub transport: REST_ONLY. Never probe gh pr view/list/checks/create/merge or gh repo view; use gh api --method GET for read-only GitHub inspection.")
fi

repo_slug=""
if git -C "$WORKSPACE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  remote="$(git -C "$WORKSPACE" remote get-url origin 2>/dev/null || true)"
  case "$remote" in
    git@github.com:*) repo_slug="${remote#git@github.com:}" ;;
    ssh://git@github.com/*) repo_slug="${remote#ssh://git@github.com/}" ;;
    https://github.com/*) repo_slug="${remote#https://github.com/}" ;;
    http://github.com/*) repo_slug="${remote#http://github.com/}" ;;
  esac
  repo_slug="${repo_slug%.git}"
fi

# The live graph answers what refers to a repository; the packets are the fallback.
LINES+=("Impact: before you change a shared component (a package, workflow, action or contract another repository may use), run $GOV/.venv/bin/python $GOV/ops/autonomy/topology_ceg.py dependents ${repo_slug:-OWNER/NAME} and read what it names. An empty answer is NOT_OBSERVED, not \"none\"; when the graph cannot answer, fall back to $GOV/.venv/bin/python $GOV/ops/scripts/topology_query.py find \"<name>\".")

# Who already provides it, before a wide read of many repositories. Advisory: never a
# precondition, and an answer is a lead to verify in the source, not a finding.
LINES+=("Discovery: before broad reconnaissance across repositories, ask who already provides the capability: $GOV/.venv/bin/python $GOV/ops/autonomy/topology_ceg.py ask KIND (command, http-route, library-export), then read the candidates it names in their source. Keep what the answer says it covers. If it answers CEG_UNAVAILABLE, say so and use topology_query.py find; work does not wait on the graph.")

if [ -n "$repo_slug" ]; then
  LINES+=("primary workspace GitHub repository: $repo_slug")
  LINES+=("Repository scope: PRIMARY_CHECKOUT. Do not invoke Add Repo for this repository at SessionStart; the selected checkout is the initial task scope.")
  LINES+=("If execution later requires a genuinely different repository and the hosted platform reports that exact repository unavailable, request scope once for only that newly required repository; never clone around the platform boundary.")
else
  LINES+=("primary workspace GitHub repository: UNKNOWN from local origin; do not invent repository scope or invoke Add Repo speculatively.")
fi

# Claude SessionStart hook output. Escape through Python only if available;
# otherwise use a small shell escaper so bootstrap remains stdlib/runtime-free.
ctx="$(printf '%s\n' "${LINES[@]}")"
if command -v python3 >/dev/null 2>&1; then
  CTX="$ctx" python3 - <<'PY'
import json, os
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": os.environ["CTX"]}}))
PY
else
  ctx=${ctx//\\/\\\\}
  ctx=${ctx//\"/\\\"}
  ctx=${ctx//$'\n'/\\n}
  printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s"}}\n' "$ctx"
fi

exit 0
