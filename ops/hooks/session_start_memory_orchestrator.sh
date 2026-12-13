#!/usr/bin/env bash
# sessionStart — code-graph health + canonical memory health (no record retrieval).
# Emits hydrate_markdown + codegraph_markdown + additional_context (JSON).
# Resume SSOT is the canonical memory control plane (ops/memory) — never
# memory-bank, and since stage C8 never a provider call.
set -uo pipefail

REAL_HOOK="$(python3 -c "import os,sys; print(os.path.realpath(sys.argv[1]))" "${BASH_SOURCE[0]}")"
HOOK_DIR="$(dirname "$REAL_HOOK")"
# shellcheck source=graphiti_common.sh
source "$HOOK_DIR/graphiti_common.sh"

REPO="${CURSOR_PROJECT_DIR:-}"

# Memory identity is DERIVED from host markers (ops/memory/agent_identity.py:
# CURSOR_AGENT -> cursor), never configured; a default exported here would only be
# reported as static drift (rules/03, rules/64).
# SessionStart owns session_id (once per session). conversation_id is a later
# chat key and must not become the session id — that lets every agent share one
# write-gate pass.
if [ -z "${CURSOR_SESSION_ID:-}" ] || [ "${CURSOR_SESSION_ID}" = "default" ]; then
  _HOOK_SID="$(python3 -c '
import json, os
raw = os.environ.get("L9_HOOK_PAYLOAD", "")
try:
    data = json.loads(raw) if raw.strip() else {}
except (json.JSONDecodeError, TypeError):
    data = {}
sid = ""
if isinstance(data, dict):
    sid = str(data.get("session_id") or data.get("sessionId") or "").strip()
print(sid if sid and sid != "default" else "")
' 2>/dev/null || true)"
  if [ -n "$_HOOK_SID" ]; then
    export CURSOR_SESSION_ID="$_HOOK_SID"
  fi
  unset _HOOK_SID
fi
export CURSOR_SESSION_ID="${CURSOR_SESSION_ID:-default}"
if [ -z "${CURSOR_CONVERSATION_ID:-}" ] || [ "${CURSOR_CONVERSATION_ID}" = "default" ]; then
  _HOOK_CID="$(python3 -c '
import json, os
raw = os.environ.get("L9_HOOK_PAYLOAD", "")
try:
    data = json.loads(raw) if raw.strip() else {}
except (json.JSONDecodeError, TypeError):
    data = {}
cid = ""
if isinstance(data, dict):
    cid = str(data.get("conversation_id") or data.get("conversationId") or "").strip()
print(cid if cid and cid != "default" else "")
' 2>/dev/null || true)"
  if [ -n "$_HOOK_CID" ]; then
    export CURSOR_CONVERSATION_ID="$_HOOK_CID"
  fi
  unset _HOOK_CID
fi
export CURSOR_CONVERSATION_ID="${CURSOR_CONVERSATION_ID:-}"

CODEGRAPH_MD="skipped"
if [ -n "$REPO" ] && [ -d "$REPO/plasticos_base" ]; then
  CG_HOOK="$HOME/.cursor/hooks/code-graph-health.sh"
  if [ -x "$HOOK_DIR/code-graph-health.sh" ] || [ -x "$CG_HOOK" ] || [ -L "$CG_HOOK" ]; then
    CG_OUT="$(CURSOR_PROJECT_DIR="$REPO" bash "$CG_HOOK" 2>/dev/null || true)"
    CODEGRAPH_MD="$(echo "$CG_OUT" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('additional_context','') or 'skipped')" 2>/dev/null || echo "skipped")"
    [ -n "$CODEGRAPH_MD" ] || CODEGRAPH_MD="skipped"
  fi
fi

graphiti_load_env
GOV_ROOT="$(cd "$(dirname "$REAL_HOOK")/../.." && pwd)"
if [ ! -f "$GOV_ROOT/ops/graphiti/hydration/cli.py" ]; then
  GOV_ROOT="${L9_GOVERNANCE_DIR:-$HOME/.cursor-governance}"
fi

HYDRATE_MD="Graphiti disabled — no resume memory"

# Open latch is local visibility (ADR-0028). Write it even when Graphiti is disabled
# so the next session still sees how the prior close ended: CLOSE_GAP for a close
# owed, CLOSE_DISABLED for one switched off, CLOSE_GRAPHITI_DISABLED for one skipped
# because Graphiti was disabled (neither of the last two is a gap).
PY="${GOV_ROOT}/.venv/bin/python3"
[ -x "$PY" ] || PY="python3"

# ONE lifecycle id, resolved before the open latch (audit P573-F2).
# SessionStart is the only hook that knows a new session began: when the
# payload carried no session id (Cursor's conversation-only payload) the id is
# generated HERE, once, persisted under .l9/memory/session.json, and handed to
# the open latch below (and to sessionEnd close) — never "default" for the
# latch while another stage invents a UUID of its own. A real id (env or
# payload) passes through unchanged; rotate=True means a pointer left by a
# previous session is never reused, so previous_opened.json rotates and a
# missed close surfaces as a close-gap. Persistence is fail-open; a resolver
# fault keeps the default.
if [ -n "$REPO" ] && [ -f "$GOV_ROOT/ops/graphiti/hydration/session_latches.py" ]; then
  _LIFECYCLE_SID="$(cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -c 'import sys; from ops.graphiti.hydration.session_latches import resolve_or_create_session_id; print(resolve_or_create_session_id(sys.argv[1], explicit=sys.argv[2], rotate=True, conversation_id=sys.argv[3]))' \
    "$REPO" "$CURSOR_SESSION_ID" "$CURSOR_CONVERSATION_ID" 2>/dev/null || true)"
  if [ -n "$_LIFECYCLE_SID" ]; then
    export CURSOR_SESSION_ID="$_LIFECYCLE_SID"
  fi
  unset _LIFECYCLE_SID
fi

if [ -n "$REPO" ] && [ -f "$GOV_ROOT/ops/graphiti/hydration/cli.py" ]; then
  # macOS ships bash 3.2, where "${arr[@]}" of an empty array is an unbound-variable
  # error under `set -u`; the guarded expansion below keeps an empty BG_OPEN safe there.
  BG_OPEN=()
  if [ "${CURSOR_IS_BACKGROUND_AGENT:-}" = "1" ] || [ "${L9_MEMORY_BACKGROUND:-}" = "1" ]; then
    BG_OPEN+=(--background)
  fi
  (cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -m ops.graphiti.hydration.cli open \
    --project-dir "$REPO" --session-id "$CURSOR_SESSION_ID" \
    ${BG_OPEN[@]+"${BG_OPEN[@]}"} >/dev/null 2>&1) || true
fi

# SessionStart memory is ON (M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1, superseding the
# 2026-10-13 health-only rule): one bounded health call, then, when healthy, ONE
# bounded canonical hydrate (cursor-session-start envelope: max_read_records 40,
# max_token_budget 2000) whose sections are injected as resume context. The
# session identity, open latch and code-graph diagnostics above are unchanged.
# Output lines use classify_hydrate_state.py's markers so the runtime report
# stays truthful: DEGRADED (memory ran, unhealthy) / ENVIRONMENT_FAULT (never
# reached memory).
if graphiti_enabled; then
  if [ -f "$GOV_ROOT/ops/memory/cli.py" ]; then
    HYDRATE_MD="$(cd "$GOV_ROOT" && L9_SESSION_START_REPO="$REPO" \
      PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
      "$PY" -c '
import json, os, subprocess, sys
from ops.graphiti.graphiti_gate_lib import gates_enabled
from ops.memory.control_plane_client import fault_class_for

on_demand = "on demand: cd \"$HOME/.cursor-governance\" && .venv/bin/python -m ops.memory.cli hydrate \"<task>\" --workspace <repo>"
conversation = os.environ.get("CURSOR_CONVERSATION_ID", "").strip() or "default"
if gates_enabled():
    # GATES-002 is opted in: edits stay denied until this conversation has a
    # fresh hydration, so the advertised command must record one.
    on_demand += " --record-session %s (required: L9_MEMORY_WRITE_GATES=1)" % conversation
try:
    proc = subprocess.run(
        [sys.executable, "-m", "ops.memory.cli", "--surface", "cursor-session-start",
         "--timeout", "10", "health"],
        capture_output=True, text=True, timeout=15, check=False,
    )
    doc = json.loads(proc.stdout or "{}")
except (subprocess.TimeoutExpired, ValueError) as exc:
    doc = {"status": "TIMEOUT" if isinstance(exc, subprocess.TimeoutExpired) else "INVALID_RECEIPT",
           "error": type(exc).__name__}
status = str(doc.get("status") or "UNKNOWN").rsplit(".", 1)[-1]
print("### memory status")
print("- SessionStart memory is ON (CANONICAL_LAW 8.22): health, then one bounded hydrate")
resume = []
if doc.get("ok"):
    print("- memory health: OK")
    repo = os.environ.get("L9_SESSION_START_REPO", "").strip()
    try:
        from ops.memory.hydration import canonical_hydrate

        hydration = canonical_hydrate(
            repo or os.getcwd(),
            task="session start: resume prior work, decisions and open items",
            surface="cursor-session-start",
            token_budget=2000,
            max_records=40,
            check_health=False,
        )
        sections = [s for s in hydration.sections if str(s.content).strip()]
        print("- session hydrate: %s (%d sections)" % (hydration.status, len(sections)))
        used = 0
        for section in sections:
            block = "[%s]\n%s" % (section.memory_class, str(section.content).strip())
            if used + len(block) > 12000:
                resume.append("[truncated: injection cap reached]")
                break
            resume.append(block)
            used += len(block)
    # The failures SessionStart tolerates, named (CIR-L6): an unimportable memory
    # package or contract module (ImportError), filesystem/git/subprocess faults,
    # a refused argument or binding (ValueError, RuntimeError), and a hydration
    # result whose shape drifted (AttributeError, TypeError). Anything else
    # exits this program non-zero and the `|| printf` fallback below still
    # reports DEGRADED, so SessionStart stays fail-open.
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.SubprocessError,
            AttributeError, TypeError) as exc:
        print("- session hydrate: failed (%s)" % type(exc).__name__)
elif fault_class_for(status) == "environment":
    print("ENVIRONMENT_FAULT memory runtime did not answer health (%s)" % status)
    print("REPAIR: make memory-readiness")
else:
    print("DEGRADED memory health %s: %s" % (status, str(doc.get("error") or "")[:200]))
print("- " + on_demand)
if resume:
    print("### memory resume (SessionStart hydrate; advisory, verify against the code)")
    print("\n".join(resume))
' 2>/dev/null || printf '%s\n' '### memory status' 'DEGRADED memory health check failed to run' '- on demand: python -m ops.memory.cli hydrate "<task>" --workspace <repo>')"
  else
    HYDRATE_MD="$(printf '%s\n' '### memory status' 'ENVIRONMENT_FAULT memory CLI missing (ops/memory/cli.py)' 'REPAIR: make memory-readiness')"
  fi
else
  HYDRATE_MD="Graphiti disabled — no resume memory"
fi

# Close-gap visibility (local receipts only; this check makes no memory call,
# CANONICAL_LAW §8.9 as amended by MEMORY_ON_V1). The open latch above rotated the
# prior session into previous_opened.json; a prior session with no successful
# close receipt is a lifecycle CLOSE_GAP (ADR-0032), repaired by /end-session.
# classify_hydrate_state.py types the leading CLOSE_GAP marker for the runtime
# report. Without this line a failed sessionEnd close was invisible.
if [ -n "$REPO" ] && [ -f "$GOV_ROOT/ops/graphiti/hydration/session_latches.py" ]; then
  CLOSE_GAP_TEXT="$(cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -c 'import sys
from pathlib import Path
from ops.graphiti.hydration.session_latches import close_gap_reason
print(close_gap_reason(Path(sys.argv[1]), sys.argv[2]))' "$REPO" "$CURSOR_SESSION_ID" 2>/dev/null || true)"
  if [ -n "$CLOSE_GAP_TEXT" ]; then
    HYDRATE_MD="$(printf '%s\nCLOSE_GAP %s\nREPAIR: /end-session' "$HYDRATE_MD" "$CLOSE_GAP_TEXT")"
  else
    # Not a gap: the same status lines Claude's memory_prefetch.py close_lines prints.
    # A close switched off (CANONICAL_LAW §8.18) and one skipped because Graphiti was
    # disabled are different causes, each with its own status and no repair prompt.
    CLOSE_SKIP_TEXT="$(cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
      "$PY" -c 'import sys
from pathlib import Path
from ops.graphiti.hydration.session_latches import close_disabled_reason, graphiti_disabled_reason
root, sid = Path(sys.argv[1]), sys.argv[2]
off = close_disabled_reason(root, sid)
if off:
    print("CLOSE_DISABLED " + off)
else:
    no_graphiti = graphiti_disabled_reason(root, sid)
    if no_graphiti:
        print("CLOSE_GRAPHITI_DISABLED " + no_graphiti)' "$REPO" "$CURSOR_SESSION_ID" 2>/dev/null || true)"
    if [ -n "$CLOSE_SKIP_TEXT" ]; then
      HYDRATE_MD="$(printf '%s\n%s' "$HYDRATE_MD" "$CLOSE_SKIP_TEXT")"
    fi
  fi
fi

# Never emit memory-bank as a resume path
HYDRATE_MD="$(printf '%s' "$HYDRATE_MD" | sed 's/memory-bank/Graphiti/g')"
COMBINED="$(printf '%s\n---\n%s' "$HYDRATE_MD" "$CODEGRAPH_MD")"

HYDRATE_MD="$HYDRATE_MD" CODEGRAPH_MD="$CODEGRAPH_MD" COMBINED="$COMBINED" python3 - <<'PY'
import json, os
print(json.dumps({
    "env": {
        "GRAPHITI_MEMORY_ENABLED": os.environ.get("GRAPHITI_MEMORY_ENABLED", "1"),
        "GRAPHITI_WRITE_GATES": os.environ.get("GRAPHITI_WRITE_GATES", "0"),
    },
    "hydrate_markdown": os.environ.get("HYDRATE_MD", ""),
    "codegraph_markdown": os.environ.get("CODEGRAPH_MD", "skipped"),
    "additional_context": os.environ.get("COMBINED", ""),
}))
PY
exit 0
