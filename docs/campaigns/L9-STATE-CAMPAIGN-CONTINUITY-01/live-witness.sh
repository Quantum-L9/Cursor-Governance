#!/usr/bin/env bash
# L9-STATE-CAMPAIGN-CONTINUITY-01 live witness. Run from the repository root. It drives this
# checkout's real hook script and CLI against live State (Gate, StateClient) and writes witness
# records under the two registered witness campaigns. No argument, no mock, no direct database.
set -u
PY=/root/.cursor-governance/.venv/bin/python
HOOK=environment/agents/adapters/claude-code/hooks/session_state_hook.py
A=L9-STATE-CAMPAIGN-CONTINUITY-01
B=L9-STATE-CAMPAIGN-CONTINUITY-01-WITNESS-B
RUN=$(date -u +%Y%m%dT%H%M%SZ)
C1="witness-child-1-$RUN"; C2="witness-child-2-$RUN"; CB="witness-b-$RUN"
brief() { printf 'Lane WITNESS-1\n\nCampaign: %s\n\nBrief-Kind: builder\n\nOBJECTIVE\n\nLive continuity witness %s: checkpoint bounded work, be replaced, continue.' "$1" "$RUN"; }
event() { $PY -c 'import json,sys; print(json.dumps({"session_id":sys.argv[1],"hook_event_name":sys.argv[2],"cwd":"/home/user/Cursor-Governance","prompt":sys.argv[3]}))' "$1" "$2" "$3"; }
step() { echo; echo "=== $*"; }
step "1 child-1 launch prompt (campaign A) -> UserPromptSubmit hook"
event "$C1" UserPromptSubmit "$(brief "$A")" | $PY $HOOK
step "2 child-1 checkpoints bounded work (note)"
$PY ops/autonomy/session_state.py note --session "$C1" --unfinished "witness $RUN step 2 of 3: replacement must finish this" --next "witness $RUN: mark step 2 done and record step 3"
step "3 child-1 Stop hook, then it is interrupted (no SessionEnd)"
event "$C1" Stop "" | $PY $HOOK
step "4 concurrent session in campaign B"
event "$CB" UserPromptSubmit "$(brief "$B")" | $PY $HOOK
$PY ops/autonomy/session_state.py note --session "$CB" --next "witness $RUN: B only"
step "5 replacement child-2 launch prompt (campaign A) -> UserPromptSubmit hook"
event "$C2" UserPromptSubmit "$(brief "$A")" | $PY $HOOK
step "6 child-2 continues from the committed checkpoint"
$PY ops/autonomy/session_state.py note --session "$C2" --done "witness $RUN step 2 of 3: replacement must finish this" --unfinished "witness $RUN step 3 of 3" --next "witness $RUN: close out"
step "7 child-2 SessionEnd hook"
$PY -c 'import json,sys; print(json.dumps({"session_id":sys.argv[1],"hook_event_name":"SessionEnd","reason":"other","cwd":"/home/user/Cursor-Governance"}))' "$C2" | $PY $HOOK
step "8 a session naming an unregistered campaign"
event "witness-x-$RUN" UserPromptSubmit "$(brief "NOT-A-REGISTERED-CAMPAIGN-$RUN")" | $PY $HOOK
step "9 read-back of both work records from State"
$PY - "$A" "$B" <<'PYEOF'
import sys, json
sys.path.insert(0, "ops/autonomy")
import cto_state_backend as b, session_state as s
store = b.CtoStateStore(b.GateStatePort("quantum-l9"))
for c in sys.argv[1:]:
    r = store.read(b.campaign_scope(c), s.work_object("WITNESS-1"))
    ref, p = r["state_ref"], r["payload"]
    print(json.dumps({"scope": ref["scope_ref"], "object": ref["object_id"], "revision": ref["revision"], "state_digest": ref["state_digest"][:16], "schema_digest": ref.get("schema_digest", "")[:16], "session": p["session"], "next_action": p.get("next_action"), "unfinished_work": p.get("unfinished_work"), "ended_at": p.get("ended_at")}, sort_keys=True))
PYEOF
