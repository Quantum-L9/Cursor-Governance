#!/usr/bin/env bash
# sessionEnd — canonical close (continuation capsule + memory.close); fail-open
# Default ON since M-DIR-CG-26 (CANONICAL_LAW MEMORY_ON_V1, superseding MEM16 §8.18):
# only L9_MEMORY_SESSION_END_WRITES=0 stops the close.
# Budget: hooks.json sessionEnd timeout is 30s for the close and its single
# retry (local Phase B was deleted at C15; distill runs in l9-memory).
# Since stage C6 every write here crosses the memory control plane; nothing
# writes a provider, and the fallback is an idempotent canonical close retry.
set -uo pipefail
set +x

REAL_HOOK="$(python3 -c "import os,sys; print(os.path.realpath(sys.argv[1]))" "${BASH_SOURCE[0]}")"
# shellcheck source=graphiti_common.sh
source "$(dirname "$REAL_HOOK")/graphiti_common.sh"

# Resolve project dir from Cursor env / stdin — never ~/.cursor cwd
REPO="${CURSOR_PROJECT_DIR:-}"
INPUT="$(cat 2>/dev/null || true)"
SESSION_ID="${CURSOR_CONVERSATION_ID:-${CURSOR_SESSION_ID:-default}}"
REASON="completed"
TRANSCRIPT_PATH=""
IS_BG="0"

if [ -n "$INPUT" ]; then
  PARSED="$(INPUT="$INPUT" python3 - <<'PY'
import json, os
raw = os.environ.get("INPUT", "")
out = {"repo": "", "session_id": "", "reason": "completed", "transcript_path": "", "background": "0"}
try:
    data = json.loads(raw) if raw.strip() else {}
except json.JSONDecodeError:
    data = {}
if isinstance(data, dict):
    roots = data.get("workspace_roots") or data.get("workspaceRoots") or []
    if isinstance(roots, list) and roots:
        out["repo"] = str(roots[0])
    for key in ("cwd", "workspace_root", "project_dir", "CURSOR_PROJECT_DIR"):
        if data.get(key):
            out["repo"] = str(data[key])
            break
    out["session_id"] = str(
        data.get("session_id")
        or data.get("conversation_id")
        or data.get("CURSOR_CONVERSATION_ID")
        or ""
    )
    out["reason"] = str(
        data.get("reason")
        or data.get("status")
        or data.get("end_reason")
        or "completed"
    )
    tp = data.get("transcript_path") or data.get("transcriptPath") or ""
    out["transcript_path"] = str(tp) if tp else ""
    if data.get("is_background_agent") or data.get("isBackgroundAgent"):
        out["background"] = "1"
print(json.dumps(out))
PY
)"
  REPO_FROM_STDIN="$(echo "$PARSED" | python3 -c "import sys,json; print(json.load(sys.stdin).get('repo',''))" 2>/dev/null || true)"
  [ -n "$REPO_FROM_STDIN" ] && REPO="$REPO_FROM_STDIN"
  SID_FROM_STDIN="$(echo "$PARSED" | python3 -c "import sys,json; print(json.load(sys.stdin).get('session_id',''))" 2>/dev/null || true)"
  [ -n "$SID_FROM_STDIN" ] && SESSION_ID="$SID_FROM_STDIN"
  REASON="$(echo "$PARSED" | python3 -c "import sys,json; print(json.load(sys.stdin).get('reason','completed'))" 2>/dev/null || echo completed)"
  TRANSCRIPT_PATH="$(echo "$PARSED" | python3 -c "import sys,json; print(json.load(sys.stdin).get('transcript_path',''))" 2>/dev/null || true)"
  IS_BG="$(echo "$PARSED" | python3 -c "import sys,json; print(json.load(sys.stdin).get('background','0'))" 2>/dev/null || echo 0)"
fi

[ -n "$REPO" ] || {
  echo "ERROR: no project dir (CURSOR_PROJECT_DIR / workspace_roots) — close skipped" >&2
  exit 0
}

# Memory identity is DERIVED from host markers (ops/memory/agent_identity.py:
# CURSOR_AGENT -> cursor), never configured; a default exported here would only be
# reported as static drift (rules/03, rules/64).
export CURSOR_CONVERSATION_ID="$SESSION_ID"

GOV_ROOT="$(cd "$(dirname "$REAL_HOOK")/../.." && pwd)"
if [ ! -f "$GOV_ROOT/ops/graphiti/hydration/cli.py" ]; then
  GOV_ROOT="${L9_GOVERNANCE_DIR:-$HOME/.cursor-governance}"
fi
PY="${GOV_ROOT}/.venv/bin/python3"
[ -x "$PY" ] || PY="python3"

_record_skip() {
  local status="$1"
  (cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -m ops.graphiti.hydration.cli record-skip \
    --project-dir "$REPO" --session-id "$SESSION_ID" --status "$status") \
    >/dev/null 2>&1 || true
}

graphiti_load_env
if ! graphiti_enabled; then
  echo "ERROR: Graphiti disabled — close skipped" >&2
  # Its own status: Graphiti being off is not the close switched off below
  # (L9_MEMORY_SESSION_END_WRITES), and SessionStart reports each separately
  # (CLOSE_GRAPHITI_DISABLED vs CLOSE_DISABLED).
  _record_skip skipped_graphiti_disabled
  exit 0
fi

if [ ! -f "$GOV_ROOT/ops/graphiti/hydration/cli.py" ]; then
  echo "ERROR: hydration CLI missing — close skipped" >&2
  _record_skip skipped_cli_missing
  exit 0
fi

# Full-words S3 archive on chat close (X-out). Background: do not spend the 30s Graphiti budget.
ARCHIVE_ARGS=(--session-id "$SESSION_ID" --project-dir "$REPO")
[ -n "${TRANSCRIPT_PATH:-}" ] && ARCHIVE_ARGS+=(--transcript-path "$TRANSCRIPT_PATH")
(
  cd "$GOV_ROOT" || exit 0
  PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -m ops.graphiti.hydration.archive_transcript "${ARCHIVE_ARGS[@]}"
) >>"${TMPDIR:-/tmp}/l9-chat-transcript-archive.log" 2>&1 &

# Automatic SessionEnd Memory writes are default ON (operator decision M-DIR-CG-26,
# CANONICAL_LAW MEMORY_ON_V1). Only L9_MEMORY_SESSION_END_WRITES=0 stops the close and
# its retry. Off: no Memory call of any kind, the relay queue is left owed, and
# a local skip receipt records that the close did not run.
if [ "$(printf '%s' "${L9_MEMORY_SESSION_END_WRITES:-}" | tr -d '[:space:]')" = "0" ]; then
  echo "INFO: automatic Memory close off (L9_MEMORY_SESSION_END_WRITES=0; CANONICAL_LAW MEMORY_ON_V1)" >&2
  _record_skip skipped_disabled
  exit 0
fi

CLOSE_ARGS=(
  --project-dir "$REPO"
  --session-id "$SESSION_ID"
  --reason "$REASON"
)
[ -n "$TRANSCRIPT_PATH" ] && CLOSE_ARGS+=(--transcript-path "$TRANSCRIPT_PATH")
[ "$IS_BG" = "1" ] && CLOSE_ARGS+=(--background)

# Ensure cwd for any incidental resolve matches the project (close passes --project-dir)
cd "$REPO" || true

# Capture stdout even when close exits non-zero (the report is still the evidence).
REPORT="$(cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -m ops.graphiti.hydration.cli close \
    "${CLOSE_ARGS[@]}" 2>/dev/null)"
CLOSE_RC=$?

if [[ -n "$REPORT" ]]; then
  echo "$REPORT" | python3 -c '
import sys, json
try:
    d = json.load(sys.stdin)
except Exception:
    print("INFO: session close finished (unparsed)", file=sys.stderr)
    raise SystemExit(0)
status = d.get("status", "?")
writes = int(d.get("write_count") or 0)
warns = int(d.get("warning_count") or 0)
print(
    "INFO: session close status=%s writes=%s warnings=%s phase_a=%s"
    % (status, writes, warns, bool(d.get("phase_a"))),
    file=sys.stderr,
)
if status == "idempotent_skip":
    print("INFO: close receipt already present — skipped duplicate writes", file=sys.stderr)
distill = d.get("distill_status")
if distill:
    print("INFO: canonical distill %s" % distill, file=sys.stderr)
' 2>&1 || echo "INFO: session close finished" >&2
elif [[ "$CLOSE_RC" -ne 0 ]]; then
  echo "ERROR: session close failed — attempting canonical close retry" >&2
fi

WRITE_COUNT="$(echo "${REPORT:-}" | python3 -c 'import sys,json
try:
    d=json.load(sys.stdin)
    print(int(d.get("write_count") or 0))
except Exception:
    print(0)
' 2>/dev/null || echo 0)"
CLOSE_STATUS="$(echo "${REPORT:-}" | python3 -c 'import sys,json
try:
    print(json.load(sys.stdin).get("status") or "")
except Exception:
    print("")
' 2>/dev/null || true)"
if [[ "$CLOSE_STATUS" != "idempotent_skip" ]] && { [[ "$CLOSE_RC" -ne 0 ]] || [[ "${WRITE_COUNT:-0}" == "0" ]]; }; then
  echo "ERROR: close write_count=${WRITE_COUNT:-0} rc=${CLOSE_RC} — one canonical close retry (retry-close)" >&2
  FB_RC=0
  (cd "$GOV_ROOT" && PYTHONPATH="$GOV_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
    "$PY" -m ops.graphiti.hydration.cli fallback-write \
    --project-dir "$REPO" --session-id "$SESSION_ID" \
    --reason "$REASON" \
    ${TRANSCRIPT_PATH:+--transcript-path "$TRANSCRIPT_PATH"}) || FB_RC=$?
  if [[ "$FB_RC" -ne 0 ]]; then
    echo "ERROR: canonical close retry failed — obligation stays close_incomplete; REPAIR: /end-session" >&2
    _record_skip close_failed
  fi
fi
# Memory availability stays fail-open to the hook; the close receipt carries the verdict.
exit 0
