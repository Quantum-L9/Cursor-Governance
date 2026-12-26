#!/usr/bin/env bash
# STATE-MEMORY-INTEGRATION live witness. Run from the repository root. It feeds this checkout's
# real hook scripts the host's payloads, the State hook and the Memory hook side by side as the
# host runs them, against live State (Gate, StateClient) and live hosted Memory. It writes only
# session and work records under two registered witness campaigns; it writes nothing to Memory.
# Faults are injected into one process only. No mock.
set -u
PY=/root/.cursor-governance/.venv/bin/python
HOOKS=environment/agents/adapters/claude-code/hooks
export A=STATE-MEMORY-WITNESS-A B=STATE-MEMORY-WITNESS-B L9_GOVERNANCE_DIR="$PWD"
export RUN LANE; RUN=$(date -u +%Y%m%dT%H%M%SZ); LANE="WITNESS-$RUN"
P1="smi-p1-$RUN"; P2="smi-p2-$RUN"; PB="smi-b-$RUN"; TMP=$(mktemp -d)
SEED=70f1fa9e-c944-4c00-841d-9463afcd1617
# The backticks are part of M5's verbatim task text.
# shellcheck disable=SC2016
TASK='Run the claude-code adapter SessionStart tests in Cursor-Governance (`environment/agents/adapters/claude-code/tests/test_memory_prefetch_guard.py`) and report the result. Hydrate memory for your task first.'
brief() { printf 'Lane %s\n\nCampaign: %s\n\nBrief-Kind: builder\n\nOBJECTIVE\n\n%s' "$LANE" "$1" "$2"; }
event() { $PY -c 'import json,sys; print(json.dumps({"session_id":sys.argv[1],"hook_event_name":"UserPromptSubmit","cwd":sys.argv[3],"prompt":sys.argv[2]}))' "$1" "$2" "$PWD"; }
# prompt <session> <text>: both registered hooks on one event, then what the agent receives.
prompt() {
  event "$1" "$2" > "$TMP/e"
  $PY $HOOKS/session_state_hook.py < "$TMP/e" > "$TMP/state" & local state=$!
  local t0; t0=$(date +%s.%N)
  $PY $HOOKS/plan_memory_prefetch_wrap.py < "$TMP/e" > "$TMP/memory"
  local t1; t1=$(date +%s.%N); wait $state
  grep -E 'continuity: (HYDRATED|REFUSED|UNAVAILABLE|DEGRADED|NOT BOUND)' "$TMP/state" | cut -c1-150
  $PY - "$TMP/memory" "$SEED" "$t0" "$t1" "$1" <<'PYEOF'
import json, sys
sys.path.insert(0, ".")
from ops.memory import state_task as st
raw = open(sys.argv[1]).read()
text = (json.loads(raw) if raw.strip() else {}).get("hookSpecificOutput", {}).get("additionalContext")
print("memory hook:", (text or "nothing added to the prompt").splitlines()[0][:330])
r = st.read_receipt(sys.argv[5])
print("  seconds %.1f; seed served %s; receipt %s" % (float(sys.argv[4]) - float(sys.argv[3]),
      sys.argv[2] in (text or ""), json.dumps({"status": r.get("status"), "digest": str(r.get("context_digest"))[:12],
      "records": len(r.get("record_ids") or []), "tokens": r.get("tokens_used"), "state_refs": len(r.get("state_refs") or [])})))
PYEOF
}
step() { echo; echo "=== $*"; }
echo "run $RUN; tree $(git rev-parse --short HEAD); memory $($PY -c 'import importlib.metadata as m; print(m.version("l9-graphite-memory"))')"
step "0 a session in no campaign"; prompt "smi-none-$RUN" "fix the typo in the readme"
step "1 participant 1 joins campaign A"; prompt "$P1" "$(brief $A 'Repair the hydration token budget so that lessons are not crowded out of a bounded Memory hydrate.')"
step "2 unchanged context"; prompt "$P1" "continue"
step "3 the objective changes materially"; prompt "$P1" "$(printf 'OBJECTIVE\n\nPublish a Cursor-Governance pull request through make pr after the L4 release receipt goes stale.')"
step "4 another participant records a blocker; participant 1's window has passed"
$PY - "$P1" <<'PYEOF'
import os, sys
sys.path[:0] = [".", "ops/autonomy"]
import cto_state_backend as b, session_state as s
from ops.memory import state_task as st
store = b.resolve_backend().store
binding = {"campaign": os.environ["A"], "lane": os.environ["LANE"]}
held = s.campaign_view(store, binding)["work"]["payload"]
print("work record:", s.checkpoint(store, binding, {**held, "blockers": ["the ADR-0052 footprint gate refuses a new path on an open PR"]}, label="work.witness")[0])
r = st.read_receipt(sys.argv[1]); r["checked_at"] -= st.FRESH_SECONDS + 1; st._write_receipt(sys.argv[1], r)
PYEOF
prompt "$P1" "continue"
step "5 participant 1 checkpoints its next step; participant 2, newly assigned, states no objective"
$PY ops/autonomy/session_state.py note --session "$P1" --next "Run the adapter SessionStart tests after the hook change and report the result." | cut -c1-150
prompt "$P2" "$(printf 'Lane %s\n\nCampaign: %s\n\nContinue.' "$LANE" $A)"
step "6 campaign B, M5 agent B's task verbatim"; prompt "$PB" "$(brief $B "$TASK")"
step "7 resume of the B participant (SessionStart path)"
$PY - "$PB" "$SEED" <<'PYEOF'
import sys, time
from pathlib import Path
sys.path[:0] = [".", "environment/agents/adapters/claude-code/hooks"]
import memory_prefetch as m
t = time.time(); status, lines = m._session_resume(sys.argv[1], Path("."), ["quantum-l9"])
print(status, "|", lines[0][:200]); print("  seconds %.1f; seed served %s" % (time.time() - t, sys.argv[2] in "\n".join(lines)))
PYEOF
step "8 State unavailable (Gate address replaced, this process only)"
$PY - "$P1" <<'PYEOF'
import os, sys
sys.path[:0] = [".", "ops/autonomy"]
os.environ["GATE_URL"] = "https://127.0.0.1:9"
from ops.memory import state_task as st
print(st.participate({"session_id": sys.argv[1], "prompt": "", "cwd": "."}, force=True))
PYEOF
step "9 Memory unavailable (live endpoint, 1 ms timeout, this process only)"
$PY - "$P1" <<'PYEOF'
import sys
sys.path[:0] = [".", "ops/autonomy"]
from ops.memory import state_task as st
from ops.memory.hosted_hook_transport import HostedHookTransport
def client(session):
    made = st._client(session); made._hosted_transport = HostedHookTransport(timeout=0.001); return made
print(st.participate({"session_id": sys.argv[1], "prompt": "", "cwd": "."}, force=True, client_factory=client))
PYEOF
step "10 a namespace the hook principal does not hold"
$PY - <<'PYEOF'
import sys
sys.path.insert(0, ".")
from ops.memory import state_task as st
for spaces in (["not-a-granted-namespace"], ["quantum-l9", "not-a-granted-namespace"]):
    read = {"task": "publish through make pr", "namespaces": spaces, "max_records": 3, "token_budget": 400, "memory_classes": ["insight"]}
    lines, result = st._retrieve([read], st._client("smi-scope"), ".", 20)
    print(spaces, result["status"], len(result["record_ids"]), [ln for ln in lines if "refused" in ln or "not read" in ln])
PYEOF
step "11 a campaign State does not hold"; prompt "smi-x-$RUN" "$(brief "NOT-REGISTERED-$RUN" 'Anything at all.')"
step "12 cold start: State unreachable at the first prompt, verified later on a tool call"
PC="smi-cold-$RUN"; event "$PC" "$(brief $B "$TASK")" > "$TMP/e"
tool() { $PY -c 'import json,sys; print(json.dumps({"session_id":sys.argv[1],"hook_event_name":"PostToolUse","tool_name":"Bash","tool_input":{"command":"true"},"cwd":sys.argv[2]}))' "$PC" "$PWD"; }
GATE_URL=https://127.0.0.1:9 $PY $HOOKS/session_state_hook.py < "$TMP/e" | grep -o 'continuity: UNAVAILABLE' &
$PY $HOOKS/plan_memory_prefetch_wrap.py < "$TMP/e" | grep -o 'NOT RETRIEVED: State has not verified'; wait
echo "tool call before State verified it: [$(tool | $PY $HOOKS/plan_memory_prefetch_wrap.py)]"
sleep 31; tool | $PY $HOOKS/session_state_hook.py | grep -o 'continuity: HYDRATED campaign [A-Z-]*'
tool | $PY $HOOKS/plan_memory_prefetch_wrap.py | $PY -c 'import json,sys; b=json.load(sys.stdin)["hookSpecificOutput"]; print(b["hookEventName"], "|", b["additionalContext"].splitlines()[0][:170], "| seed served", sys.argv[1] in b["additionalContext"])' "$SEED"
echo "next tool call: [$(tool | $PY $HOOKS/plan_memory_prefetch_wrap.py)]"
