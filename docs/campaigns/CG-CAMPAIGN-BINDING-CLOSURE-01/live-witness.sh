#!/usr/bin/env bash
# CG-CAMPAIGN-BINDING-CLOSURE-01 live witness. Run from the repository root. Drives this
# checkout's real hook script and CLI against live State with witness session ids, in lanes of
# this campaign and one witness campaign of its own. No mock and no other campaign is touched.
set -u
PY=.venv/bin/python
HOOK=environment/agents/adapters/claude-code/hooks/session_state_hook.py
A=CG-CAMPAIGN-BINDING-CLOSURE-01
RUN=$(date -u +%Y%m%dT%H%M%SZ)
B="$A-WITNESS-$(date -u +%d%H%M)-01"
LANE="WITNESS-$RUN"
S1="bindwit-1-$RUN"; S2="bindwit-2-$RUN"; S3="bindwit-3-$RUN"; S4="bindwit-4-$RUN"; S5="bindwit-5-$RUN"
SCRATCH=$(mktemp -d)
hook() { # session event prompt-or-command
  "$PY" -c 'import json,sys
s,e,t=sys.argv[1:]
d={"session_id":s,"hook_event_name":e,"cwd":"/home/user"}
d.update({"tool_input":{"command":t}} if e=="PostToolUse" else {"prompt":t} if t else {})
print(json.dumps(d))' "$1" "$2" "${3:-}" | "$PY" "$HOOK"; }
cli() { "$PY" ops/autonomy/session_state.py "$@"; echo "exit $?"; }
verdict() { "$PY" ops/autonomy/session_state.py ready --session "$1" | "$PY" -c 'import json,sys; d=json.load(sys.stdin); print({k:d.get(k) for k in ("state","ready","campaign","lane","reason","memory")})'; }
new_container() { rm -f "$HOME/.l9/session-state/$1.json"; echo "(local marker of $1 removed)"; }
step() { echo; echo "=== $*"; }
brief() { printf 'Campaign: %s\nLane: %s\n\nRole: coding agent\n\nOBJECTIVE\n\nWitness %s: bind a campaign, checkpoint bounded work, be replaced and continue from State.' "$1" "$2" "$RUN"; }

step "1 bare heading, as the SCE campaigns were commissioned: said, never inferred"
hook "$S1" UserPromptSubmit "$(printf '%s\n\nRole: coding agent\n\nWitness %s' "$B" "$RUN")"; verdict "$S1"
step "2 the same campaign stated, not registered yet"
hook "$S2" UserPromptSubmit "$(brief "$B" L1)"; verdict "$S2"
step "3 registered by the existing command; its tool call binds the session"
"$PY" ops/autonomy/cto_campaign.py --workspace "$SCRATCH" init --campaign "$B" --cto-session "$S2" --repo Quantum-L9/Cursor-Governance >/dev/null; echo "init exit $?"
hook "$S2" PostToolUse "python ops/autonomy/cto_campaign.py init --campaign $B"; verdict "$S2"
step "4 a second registration by another owner is refused"
mkdir -p "$SCRATCH/other"; "$PY" ops/autonomy/cto_campaign.py --workspace "$SCRATCH/other" init --campaign "$B" --cto-session other --repo a/b --force; echo "init exit $?"
step "5 late binding of the session of step 1, then a replaced container"
cli bind --session "$S1" --campaign "$A" --lane "$LANE" | tail -4
cli note --session "$S1" --unfinished "witness $RUN: step two" --blocker "witness $RUN: a blocker" --next "witness $RUN: step one"
new_container "$S1"; hook "$S1" SessionStart; verdict "$S1"
step "6 a replacement agent takes the lane; the first one no longer writes it"
hook "$S3" UserPromptSubmit "$(brief "$A" "$LANE")"; cli note --session "$S3" --done "witness $RUN: a blocker" --next "witness $RUN: the successor's step"
cli note --session "$S1" --next "witness $RUN: must not land"; hook "$S1" UserPromptSubmit "continue"; verdict "$S1"; verdict "$S3"
step "7 a parallel lane"
hook "$S4" UserPromptSubmit "$(brief "$A" "$LANE-B")" | head -3; cli note --session "$S4" --next "witness $RUN: lane B only"
step "8 State-informed Memory for the bound successor"
"$PY" -m ops.memory.state_task --session "$S3" --objective "bind governed agents to campaigns in State and recover their binding" | cut -c1-240 | head -5; verdict "$S3"
step "9 State unreachable"
export GATE_URL=http://127.0.0.1:9 # nothing listens there
hook "$S5" UserPromptSubmit "$(brief "$A" "$LANE-C")"; verdict "$S5"; cli note --session "$S5" --next "must fail"
unset GATE_URL; echo "-- State is back"; hook "$S5" UserPromptSubmit "continue" | head -3; verdict "$S5"
step "10 an ordinary session"
hook "$S5-plain" UserPromptSubmit "Fix the flaky test."; verdict "$S5-plain"
step "11 successor ends; read-back from State"
hook "$S3" SessionEnd
"$PY" - "$A" "$LANE" "$LANE-B" "$S1" <<'PYEOF'
import json, sys
sys.path.insert(0, "ops/autonomy")
import cto_state_backend as b, session_state as s
store = b.CtoStateStore(b.GateStatePort("quantum-l9"))
a, lane, lane_b, first = sys.argv[1:]
for scope, obj in ((b.campaign_scope(a), s.work_object(lane)), (b.campaign_scope(a), s.work_object(lane_b)), (s.scope(first), s.BINDING_OBJECT)):
    r = store.read(scope, obj); ref, p = r["state_ref"], r["payload"]
    print(json.dumps({"scope": scope, "object": obj, "revision": ref["revision"], "state_digest": ref["state_digest"][:16], **{k: p.get(k) for k in ("session", "objective", "next_action", "unfinished_work", "blockers", "ended_at")}}))
PYEOF
