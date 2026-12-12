#!/usr/bin/env bash
# Changed-files local PR gate. Full-tree = nightly CI / make pr-full / make precommit.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=resolve_governance_paths.sh
source "$SCRIPT_DIR/resolve_governance_paths.sh"
# Sourcing does NOT bind which clone is authoritative (rules/06). Without this
# call GOV_ROOT below was derived from $SCRIPT_DIR alone — the "deriving
# governance from the installed directory" the rule forbids — and the file's
# own EXIT trap warned about it on every `make pr`. `|| true` matches
# pr_preflight.sh: the gate must still run in a consumer checkout.
resolve_governance_paths || true
# shellcheck source=lib/fetch_receipt.sh
source "$SCRIPT_DIR/lib/fetch_receipt.sh"
# shellcheck source=lib/resolve_pr_stack.sh
source "$SCRIPT_DIR/lib/resolve_pr_stack.sh"
# Script-relative ON PURPOSE, and NOT "${GOV_ROOT:-...}".
#
# The resolver above binds GOV_ROOT to the machine SSOT ($HOME/.cursor-governance).
# This variable means something different: the governance tree THESE scripts
# belong to, which is what `"$WS" != "$GOV_ROOT"` below compares to decide
# whether a governance-local hook can resolve its entry path. Honouring the
# resolver here made a second gov clone compare against the SSOT and skip
# gh-package-deps-preflight inside the governance workspace itself —
# tests/ops/scripts/test_gov_only_hook_skip.py caught it.
GOV_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
WS="${WS:-$(pwd)}"
WS="$(cd "$WS" && pwd)"
PR_BASE="${PR_BASE:-origin/main}"
PR_SECURITY_ADVISORY="${PR_SECURITY_ADVISORY:-0}"
PR_MYPY_STRICT="${PR_MYPY_STRICT:-0}"

cd "$WS"
export WS PR_BASE PR_SECURITY_ADVISORY

_GATE_RECEIPT="$WS/.l9/pr/gate-receipt.json"
#: A3b expected-red marker (CA-Q3 Q3): written by the pytest stage only when every
#: failure is confined to an admitted auditor contribution; read once at the end.
_EXPECTED_RED="$WS/.l9/pr/expected-red.json"
_GATE_FAILURE="$WS/.l9/pr/gate-failure.json"
_GATE_LOG="$WS/.l9/pr/last-gate.log"
_GATE_TIMING="$WS/.l9/pr/gate-timing.json"
_GATE_FAILURE_PY="$SCRIPT_DIR/pr_gate_failure.py"
_gate_failed=0
_prefetch_pid=""
GATE_TIMING_DIGEST_MS=0
GATE_TIMING_WRITERS_MS=0
GATE_TIMING_FETCH_MS=0
GATE_TIMING_TOTAL_MS=0
GATE_TIMING_WAVE=""
GATE_TIMING_SKIPPED=""
_GATE_T0=""

_now_ms() {
  python3 -c 'import time; print(int(time.time() * 1000))' 2>/dev/null || echo 0
}

_write_gate_timing() {
  mkdir -p "$WS/.l9/pr" || return 0
  local total=0
  if [[ -n "${_GATE_T0:-}" ]]; then
    total=$(($(_now_ms) - _GATE_T0))
  fi
  GATE_TIMING_TOTAL_MS="$total"
  export GATE_TIMING_DIGEST_MS GATE_TIMING_WRITERS_MS GATE_TIMING_FETCH_MS
  export GATE_TIMING_TOTAL_MS GATE_TIMING_WAVE GATE_TIMING_SKIPPED
  python3 - "$_GATE_TIMING" <<'PY' || true
import json
import os
import sys
from datetime import datetime, timezone

path = sys.argv[1]
wave = {}
for item in os.environ.get("GATE_TIMING_WAVE", "").split():
    if "=" not in item:
        continue
    name, _, raw = item.partition("=")
    try:
        wave[name] = int(raw)
    except ValueError:
        continue
skipped = os.environ.get("GATE_TIMING_SKIPPED", "")
doc = {
    "schema": "l9.gate_timing.v1",
    "written_at": datetime.now(timezone.utc)
    .replace(microsecond=0)
    .isoformat()
    .replace("+00:00", "Z"),
    "digest_ms": int(os.environ.get("GATE_TIMING_DIGEST_MS") or 0),
    "writers_ms": int(os.environ.get("GATE_TIMING_WRITERS_MS") or 0),
    "fetch_ms": int(os.environ.get("GATE_TIMING_FETCH_MS") or 0),
    "wave": wave,
    "total_ms": int(os.environ.get("GATE_TIMING_TOTAL_MS") or 0),
}
if skipped:
    doc["skipped"] = skipped
with open(path, "w", encoding="utf-8") as handle:
    handle.write(json.dumps(doc, indent=2) + "\n")
print(f"gate timing written: {path}")
PY
  {
    echo "gate timing: digest_ms=${GATE_TIMING_DIGEST_MS} writers_ms=${GATE_TIMING_WRITERS_MS} fetch_ms=${GATE_TIMING_FETCH_MS} wave=${GATE_TIMING_WAVE} total_ms=${GATE_TIMING_TOTAL_MS}"
    cat "$_GATE_TIMING" 2>/dev/null || true
  } >>"$_GATE_LOG" 2>/dev/null || true
}

# Key the receipt on tree CONTENT, not on history.
#
# The old digest was HEAD + `git status --porcelain`. Both change when you
# stage and commit, while the bytes the gate just validated do not — so the
# ordinary finish -> gate -> publication sequence
# was guaranteed to miss its own cache and re-run the full suite, twice.
# Hashing the worktree instead is invariant across `git add` and `git commit`
# and changes the moment a file's content does. Costs ~0.7s over ~3.7k files
# against the ~5.5 minutes it saves.
#
# The digest must also cover the GATE'S OWN code, which the worktree hash above
# cannot reach. When $WS is a linked worktree the gate executes from $GOV_ROOT —
# a different checkout — so editing run_pr_gate.sh changed nothing the receipt
# could see. A green or red verdict from the previous gate version was then
# reused against the new one, and the only way to validate a gate fix was to
# delete the receipt by hand. Folding these bytes into the content digest
# invalidates the receipt exactly when the verdict could differ.
_GATE_CODE_FILES=(
  "ops/scripts/run_pr_gate.sh"
  "ops/scripts/run_pr_precommit.sh"
  "ops/scripts/run_python_test_suites.py"
  "ops/scripts/pr_overlap_check.py"
  "ops/scripts/pr_gate_failure.py"
  "ops/config/python-contract.json"
  # Owns the exact-tree digest used by L4 release authorization and gate-authored
  # writer-extension re-binding.
  "ops/autonomy/receipt_binding.py"
  ".pre-commit-config.yaml"
  "ops/scripts/run_pr_security.sh"
  "ops/scripts/lib/fetch_receipt.sh"
  "ops/scripts/lib/resolve_pr_stack.sh"
  "ops/scripts/resolve_stack_tip.py"
)
_gate_code_digest() {
  local rel present=()
  for rel in "${_GATE_CODE_FILES[@]}"; do
    [[ -f "$GOV_ROOT/$rel" ]] && present+=("$GOV_ROOT/$rel")
  done
  if [[ ${#present[@]} -eq 0 ]]; then
    # No gate code readable: do not fabricate a stable digest, or a receipt
    # would survive a change this function failed to observe.
    printf 'unreadable-%s' "$RANDOM"
    return
  fi
  cat "${present[@]}" 2>/dev/null | cksum | awk '{print $1}'
}
_gate_state_digest() {
  local tracked others list paths content
  tracked="$(mktemp)"
  others="$(mktemp)"
  list="$(mktemp)"
  git ls-files -z >"$tracked" 2>/dev/null || true
  git ls-files --others --exclude-standard -z >"$others" 2>/dev/null || true
  # Membership is part of the candidate: a tracked path that becomes
  # untracked (git rm --cached, bytes left on disk) is a deletion of the
  # publication tree, not the same state. Prefix each stream so the two
  # sets cannot collapse into one path+blob union. Staging or committing
  # an already-tracked path does not cross this boundary.
  {
    printf 'T\0'
    cat "$tracked"
    printf 'U\0'
    cat "$others"
  } >"$list"
  # Paths and contents are digested separately: a rename that preserves both
  # content and sort position would otherwise slip through as unchanged.
  paths="$(cksum <"$list" | awk '{print $1}')"
  content="$(
    {
      xargs -0 -r git hash-object <"$tracked" 2>/dev/null
      xargs -0 -r git hash-object <"$others" 2>/dev/null
      _gate_code_digest
    } | cksum | awk '{print $1}'
  )"
  rm -f "$tracked" "$others" "$list"
  printf '%s %s %s' "$paths" "$content" "$PR_BASE"
}

# One seam, so callers never reimplement the algorithm. The lifecycle test used
# to carry its own shell copy of this digest, which is precisely why changing it
# was expensive enough to defer.
if [[ "${1:-}" == "--print-state-digest" ]]; then
  _gate_state_digest
  printf '\n'
  exit 0
fi

# PR_STACK=auto binds the unique open-PR chain tip before receipt + changed-files.
# Empty PR_STACK keeps PR_BASE. Must run after --print-state-digest (tests pin that).
pr_stack_apply_publish_base "$WS" || exit $?
export PR_BASE
_gate_head_sha() {
  # A repository with no commits has no HEAD to record. That is the documented
  # "no head recorded" case, not a failure to swallow: pr_gate_failure.py then
  # falls back to digest-only matching. Handled explicitly rather than with
  # `|| true`, which the swallowed-failure ratchet counts and rightly so.
  local head
  if head="$(git rev-parse HEAD 2>/dev/null)"; then
    printf '%s' "$head"
  fi
}

_gate_receipt_matches() {
  [[ -f "$_GATE_RECEIPT" ]] || return 1
  python3 - "$_GATE_RECEIPT" "$(_gate_state_digest)" <<'PY'
import json, sys
path, current = sys.argv[1], sys.argv[2]
try:
    doc = json.loads(open(path, encoding="utf-8").read())
except (OSError, json.JSONDecodeError):
    raise SystemExit(1)
want = f"{doc.get('paths_digest', '')} {doc.get('content_digest', '')} {doc.get('pr_base', '')}"
raise SystemExit(0 if want == current else 1)
PY
}

_GATE_T0="$(_now_ms)"
# PASS skip first. A matching FAIL receipt then refuses a second full gate
# (STOP LOOPING) so agents cannot wait through the same red tree again.
_t_digest="$(_now_ms)"
if _gate_receipt_matches; then
  GATE_TIMING_DIGEST_MS=$(($(_now_ms) - _t_digest))
  GATE_TIMING_SKIPPED="receipt_reuse"
  _write_gate_timing
  echo "OK: gate receipt matches unchanged state — skipping full validation"
  echo "RESULT: PASS — local PR gate clean (receipt reuse)"
  exit 0
fi
GATE_TIMING_DIGEST_MS=$(($(_now_ms) - _t_digest))
if [[ -f "$_GATE_FAILURE_PY" ]]; then
  _gate_refuse_rc=0
  python3 "$_GATE_FAILURE_PY" refuse "$_GATE_FAILURE" "$(_gate_state_digest)" \
    --head-sha "$(_gate_head_sha)" || _gate_refuse_rc=$?
  if [[ "$_gate_refuse_rc" -eq 2 ]]; then
    exit 2
  fi
fi

# Isolates bind PATH to the donor/primary locked interpreter. UV_PROJECT is
# the gated checkout when it has pyproject.toml, so uv/ruff cannot re-wrap
# worktree Python against a sibling clone's toolchain.
# The caller's PATH before the gate binds the governance toolchain: the core
# phases run the workspace's own facade in the environment CI gives it, never in
# the governance venv (see _core_make).
_GATE_ORIG_PATH="$PATH"
_isolate_venv_existed=0
if is_l9_isolate_workspace "$WS"; then
  [[ -d "$WS/.venv" ]] && _isolate_venv_existed=1
  bind_isolate_toolchain "$WS" "$HOME/.cursor-governance"
fi

# The governance generators and validators target the locked project interpreter
# (3.12+, `from datetime import UTC`). A bare `python3` can be Homebrew/system
# and lack yaml/pydantic/jsonschema. Fail closed — never fall through.
bash "$GOV_ROOT/ops/scripts/ensure_gov_python.sh" "$GOV_ROOT"
export PATH="$GOV_ROOT/.venv/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="$GOV_ROOT/.venv"
export UV_LOCKED=1

# Never-lose: restore open/legacy holds around the gate; fail closed if still open.
_scratch_hold_cli="$GOV_ROOT/ops/scripts/scratch_hold.py"
_scratch_hold_restore() {
  if [[ -f "$_scratch_hold_cli" ]]; then
    python3 "$_scratch_hold_cli" --workspace "$WS" restore --all || true
  fi
}
_scratch_hold_status() {
  if [[ -f "$_scratch_hold_cli" ]]; then
    python3 "$_scratch_hold_cli" --workspace "$WS" status
  fi
}

_scratch_hold_restore

# Repo-write lock held for the whole gate. pre-commit blames "files were
# modified by this hook" on whichever hook was running when the tree changed
# (pre_commit/commands/run.py _run_single_hook), so backgrounded reconcilers
# must not write during the run. Advisory: a missed lock warns, never blocks.
# shellcheck source=lib/repo_write_lock.sh
. "$GOV_ROOT/ops/scripts/lib/repo_write_lock.sh"
export L9_REPO_WRITE_LOCK_LABEL="make-pr-gate"
if repo_write_lock_acquire "$WS" "${PR_LOCK_WAIT_S:-30}"; then
  echo "repo-write lock: held for this gate run"
else
  echo "WARN: $(repo_write_lock_skip_note "$WS") — continuing; concurrent writes may be misattributed"
fi
_gate_failed=1
#: Set before exiting on a condition OUTSIDE the tree — telemetry the gate could
#: not reach, not a check the diff failed. The STOP LOOPING receipt exists, in
#: its own words, "so agents cannot wait through the same red tree again", and
#: it keys on paths_digest + content_digest + pr_base + head_sha. An
#: environmental block shares none of that: the tree is green, so the digest
#: never changes, so the refusal outlives the condition that caused it and the
#: branch is pinned permanently — including after the very thing the message
#: tells you to do ("Restore telemetry, then re-run make pr") has been done.
#:
#: Observed: a gh-api outage blocked the overlap probe under E6, the exit trap
#: recorded STOP LOOPING with failed_nodes=[], failed_hooks=[] and an empty
#: recheck_command — nothing to fix — and after GitHub access was restored every
#: subsequent `make pr` was still refused, pointing at a log whose last line was
#: a clean gate. Re-running is the correct action there, so no receipt is
#: written and the block simply recurs while the condition holds.
#:
#: An open-PR overlap block is the same class: routing state about the base and
#: other open PRs. Observed (Website-Bot, 2026-10-24): the receipt then refused
#: the documented PR_OVERLAP=ignore re-run, and the receipt had to be deleted
#: by hand.
#:
#: A conflict with this branch's own base is not that class. The checker tells
#: the caller to refresh and resolve or close the branch, which changes the
#: tree digest, so the STOP LOOPING receipt is the right latch. Only telemetry
#: denial and open-PR routing blocks set _gate_env_block.
_gate_env_block=0
_gate_red_cause=""
# >>> gate-receipt-latch (tests/ops/autonomy/test_gate_prose_and_proc_cwd.py runs this block)
#: A required scanner that is NOT INSTALLED is the environment, exactly like the
#: telemetry case above (G7f, #1483): the tree digest does not move when the tool
#: is installed, so a STOP LOOPING receipt latched on it outlived the cure — its
#: failed_nodes, failed_hooks and recheck_command were all empty, and the
#: unchanged tree stayed refused until the receipt was moved aside by hand.
#: Asked BEFORE the reader wave, which judges the tree (no stage after the wave
#: may suppress the receipt: ADR-0057). Prints each blocking scanner that the
#: gate-mode security wave (run_pr_security.sh) would find absent; a security
#: wave in PR_SECURITY_ADVISORY=1 does not block on a missing scanner.
_gate_missing_scanners() {
  [[ "${PR_SECURITY_ADVISORY:-0}" = "1" ]] && return 0
  if ! command -v gitleaks >/dev/null 2>&1 && [[ ! -x "$HOME/.local/bin/gitleaks" ]]; then
    echo "gitleaks (provision: bash ops/scripts/bootstrap_agent_environment.sh --surface local)"
  fi
  if ! command -v uvx >/dev/null 2>&1 && ! command -v uv >/dev/null 2>&1; then
    echo "uv/uvx for bandit and semgrep (provision: install uv, https://astral.sh/uv)"
  fi
  return 0
}
#: True when a red-tree receipt names nothing to fix (no failed node, no failed
#: hook, no recheck command) and the gate recorded no red-tree cause of its own
#: (``_gate_red_cause``, set by a stage such as the own-base conflict whose fix is
#: to change the tree). Such a receipt can only pin an unchanged tree to a failure
#: nobody can act on, so it is never kept.
_gate_receipt_names_nothing() { # $1 = receipt path
  python3 - "$1" <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        doc = json.load(handle)
except (OSError, ValueError):
    raise SystemExit(1)
if not isinstance(doc, dict):
    raise SystemExit(1)
empty = (
    not doc.get("failed_nodes")
    and not doc.get("failed_hooks")
    and not str(doc.get("recheck_command") or "").strip()
)
raise SystemExit(0 if empty else 1)
PY
}
#: Write the STOP LOOPING receipt for a red tree, and only for a red tree.
#: A run that ended by a signal (`_gate_interrupted`: SIGPIPE from a closed
#: reader such as `| head`, SIGINT, SIGTERM, SIGHUP, or any exit >= 128) never
#: finished judging the tree, so it is reported as interrupted, not latched
#: (CIR-L9: a SIGPIPE-killed run latched a receipt that refused the next run).
_gate_latch_receipt() {
  if [[ -n "${_gate_interrupted:-}" ]]; then
    echo "NOTE: gate run interrupted (${_gate_interrupted}) before it judged the tree —" \
      "no STOP LOOPING receipt written; the next make pr evaluates the tree again." >&2
  elif [[ "${_gate_env_block:-0}" = "1" ]]; then
    echo "NOTE: environment- or routing-blocked (not a red tree) — no STOP LOOPING receipt written."
  elif [[ "${_gate_failed:-0}" = "1" && -f "$_GATE_FAILURE_PY" ]]; then
    mkdir -p "$(dirname "$_GATE_FAILURE")"
    # With the workspace, failed nodes must name its real test files (CIR-L9).
    local ws_args=()
    [[ -n "${WS:-}" ]] && ws_args=(--workspace "$WS")
    python3 "$_GATE_FAILURE_PY" write "$_GATE_FAILURE" "$(_gate_state_digest)" \
      --head-sha "$(_gate_head_sha)" \
      --log "$_GATE_LOG" \
      --precommit "${precommit_log:-}" \
      ${ws_args[@]+"${ws_args[@]}"} \
      --pytest "$GOV_ROOT/.venv/bin/pytest" || true
    if [[ -f "$_GATE_FAILURE" && -z "${_gate_red_cause:-}" ]] \
      && _gate_receipt_names_nothing "$_GATE_FAILURE"; then
      rm -f "$_GATE_FAILURE"
      echo "NOTE: the red-tree receipt named no failed node, hook or recheck command — refused," \
        "not latched; the next make pr evaluates the tree again."
    fi
  fi
}
# <<< gate-receipt-latch
_gate_on_exit() {
  # First statement: $? is the gate's own exit status here. >= 128 means a signal
  # ended it (or a stage reported one, see the core phases below).
  local _exit_rc=$?
  if [[ "$_exit_rc" -ge 128 && -z "${_gate_interrupted:-}" ]]; then
    _gate_interrupted="exit ${_exit_rc}"
  fi
  if [[ -n "${_gate_interrupted:-}" ]]; then
    # The reader may be gone: a write to it must fail quietly, not kill the
    # cleanup below (the repo-write lock release among it).
    trap '' PIPE
  fi
  if [[ -n "${_CORE_DONOR_SHIM:-}" && -d "${_CORE_DONOR_SHIM}" ]]; then
    # The shim holds exactly these two files, so the directory is then empty.
    rm -f -- "${_CORE_DONOR_SHIM}/python" "${_CORE_DONOR_SHIM}/python3"
    rm -d -- "${_CORE_DONOR_SHIM}"
  fi
  if [[ -n "${_prefetch_pid:-}" ]]; then
    wait "$_prefetch_pid" 2>/dev/null || true
    _prefetch_pid=""
  fi
  _write_gate_timing || true
  _gate_latch_receipt
  rm -f "${status_before:-}" "${changed_file:-}" "${precommit_log:-}" "${py_list:-}"
  repo_write_lock_release
}
trap '_gate_on_exit' EXIT
# A signal ends the run as interrupted, never as a red tree (CIR-L9). PIPE is
# trapped so a closed reader (`make pr | head`) exits through the EXIT trap with
# the interruption recorded instead of a half-written verdict.
trap '_gate_interrupted=SIGINT; exit 130' INT
trap '_gate_interrupted=SIGTERM; exit 143' TERM
trap '_gate_interrupted=SIGHUP; exit 129' HUP
trap '_gate_interrupted=SIGPIPE; exit 141' PIPE

# P2-12 corpus scans on every make pr are retired. Markdown-only mutations
# no longer pay full-tree residue/pin/contract-surface scans on the velocity
# path. Corpus ownership is make pr-full / make precommit. Do not restore a
# changed-file-independent validator block — that is the velocity contract,
# not a missing check. Domain-gated validators run after resolve (below).

echo "=== make pr (changed files vs ${PR_BASE}; full-tree = make pr-full / nightly) ==="

status_before="$(mktemp)"
changed_file="$(mktemp)"
precommit_log="$(mktemp)"
py_list="$(mktemp)"
mkdir -p "$WS/.l9/pr"
rm -f "$_EXPECTED_RED"
: >"$_GATE_LOG"
trap '_gate_on_exit' EXIT
git status --porcelain >"$status_before"

# $1: what the security wave proved for this receipt — "pass" (the blocking
# wave ran and passed), "advisory" (PR_SECURITY_ADVISORY=1: findings did not
# block) or "not_run" (nothing to gate). compose_pr_body.py ticks a security
# Gate box only for "pass" on a receipt still bound to the tree it describes;
# a receipt that cannot say which is never read as a clean scan.
_gate_write_receipt() {
  _gate_failed=0
  rm -f "$_GATE_FAILURE"
  mkdir -p "$WS/.l9/pr"
  python3 - "$_GATE_RECEIPT" "$(_gate_state_digest)" "${1:-not_run}" "$(_gate_head_sha)" <<'PY'
import json, sys
from datetime import datetime, timezone

path = sys.argv[1]
paths, content, pr_base = sys.argv[2].split(" ", 2)
doc = {
    "schema": "l9.pr_gate_receipt.v2",
    "paths_digest": paths,
    "content_digest": content,
    "pr_base": pr_base,
    "security": sys.argv[3],
    "head_sha": sys.argv[4],
    "passed_at": datetime.now(timezone.utc)
    .replace(microsecond=0)
    .isoformat()
    .replace("+00:00", "Z"),
}
open(path, "w", encoding="utf-8").write(json.dumps(doc, indent=2) + "\n")
print(f"gate receipt written: {path}")
PY
}

# Two dirtiness domains, deliberately reported apart:
#   tracked   — git diff, exactly what pre-commit compares (run.py _get_diff)
#   worktree  — git status --porcelain, which also sees untracked files
_tracked_diff_digest() {
  # cksum, not shasum/sha1sum: POSIX and present on every runner. This only
  # needs to detect change, not resist collision attacks.
  git diff --no-ext-diff --no-textconv --ignore-submodules | cksum | awk '{print $1}'
}
tracked_before="$(_tracked_diff_digest)"

# shellcheck source=lib/precommit_log.sh
. "$GOV_ROOT/ops/scripts/lib/precommit_log.sh"

# Print "<hook-id> (exit <n>)" for every hook that genuinely returned non-zero.
# A hook that only tripped the modified-files check prints no exit-code line.
_precommit_failing_hooks() {
  precommit_failed_hooks "$1" | while read -r hook_id code; do
    printf '  %s (exit %s)\n' "$hook_id" "$code"
  done
}

# Compare the current worktree against $status_before. 0 = clean or only
# generated/scratch churn (WARN), 1 = non-generated dirt the caller must handle.
_gate_classify_dirtiness() {
  local phase="$1" after rc=0
  after="$(mktemp)"
  git status --porcelain >"$after"
  if diff -q "$status_before" "$after" >/dev/null; then
    rm -f "$after"
    return 0
  fi
  if bash "$SCRIPT_DIR/classify_generated_dirtiness.sh" "$WS" "$status_before" "$after"; then
    echo "WARN: generated/scratch artifacts changed during ${phase} — stage them with your commit:"
    git status --short
  else
    rc=1
  fi
  rm -f "$after"
  return "$rc"
}

_gate_commit_writer_dirt() {
  # Commit only paths the writers/heal made dirty. Pre-existing tracked dirt
  # stays out of the automatic commit (fail closed at classify, do not scoop).
  #
  # This commit moves HEAD, which used to stale the L4 release receipt the
  # caller had just issued — so `make pr` invalidated its own precondition and
  # failed at the remote check with "L4 receipt stale", telling the operator to
  # re-run authorize-release and the whole gate. _gate_extend_l4_receipt below
  # re-binds the receipt across this commit instead, but only when the
  # declared writers reproduce it (rebind-writers, #1069 / CL12). Capture HEAD
  # first: the CLI refuses unless the sha it is handed is exactly what the
  # receipt attests.
  # `if` consumes a failed read, so no `|| true` is needed and the swallowed-
  # failure ratchet (test_bootstrap_invariants SWALLOW_BASELINE) stays at its
  # measured count. An unreadable HEAD leaves this empty, which makes
  # _gate_extend_l4_receipt a no-op and leaves the downstream L4 remote check
  # as the authority — the same outcome as before this function existed.
  local l4_head_before=""
  if git -C "$WS" rev-parse HEAD >/dev/null 2>&1; then
    l4_head_before="$(git -C "$WS" rev-parse HEAD)"
  fi

  python3 - "$WS" "$status_before" <<'PY'
import subprocess
import sys
from pathlib import Path

def _tracked(text: str) -> str | None:
    if text.startswith("??") or len(text) < 4:
        return None
    rel = text[3:]
    if " -> " in rel:
        rel = rel.split(" -> ", 1)[1]
    if rel.startswith(".l9/"):
        return None
    return rel

ws = Path(sys.argv[1])
before_text = Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace")
before = {p for line in before_text.splitlines() if (p := _tracked(line))}
porc = subprocess.check_output(["git", "status", "--porcelain", "-z"], cwd=ws)
entries = [e.decode() for e in porc.split(b"\0") if e]
after: list[str] = []
for text in entries:
    rel = _tracked(text)
    if rel:
        after.append(rel)
paths = [rel for rel in after if rel not in before]
if not paths:
    raise SystemExit(0)
subprocess.run(["git", "add", "--", *paths], cwd=ws, check=True)
proc = subprocess.run(
    [
        "git",
        "commit",
        "-m",
        "style: commit gate writer rewrites so make pr finishes once",
    ],
    cwd=ws,
    capture_output=True,
    text=True,
    check=False,
)
if proc.returncode != 0:
    sys.stderr.write(proc.stderr or proc.stdout or "git commit failed\n")
    raise SystemExit(1)
print(f"OK: committed {len(paths)} writer-rewrite path(s) — continuing this make pr")
PY

  _gate_extend_l4_receipt "$l4_head_before"
}

_gate_extend_l4_receipt() {
  # Re-bind the L4 release receipt across the commit _gate_commit_writer_dirt
  # just authored, so `make pr` stops invalidating its own precondition.
  #
  # Only on reproduced material equivalence (#1069, decision CL12):
  # `l4_local.py rebind-writers` replays the declared writers (pre-commit
  # fixers and the pinned ruff, at the versions the receipt recorded) on the
  # authorized bytes of every path this commit changed, substitutes the
  # generator outputs the receipt captured, and requires the reconstruction
  # to hash to the authorized tree exactly. It refuses with "L4 receipt stale"
  # on any other delta, a writer or generator version change, or rewritten
  # history. On success it writes a NEW receipt for the new head whose lineage
  # names the original. Branch and ancestry alone (extend-release) are not
  # enough: they let anything in this commit inherit the authorization.
  local before="${1:-}" head="" l4_cli out=""
  l4_cli="$GOV_ROOT/ops/autonomy/l4_local.py"
  if git -C "$WS" rev-parse HEAD >/dev/null 2>&1; then
    head="$(git -C "$WS" rev-parse HEAD)"
  fi
  [ -n "$before" ] && [ -n "$head" ] || return 0
  [ "$before" != "$head" ] || return 0          # nothing was committed
  [ -f "$l4_cli" ] || return 0
  [ "${L9_L4_LOCAL_AUTONOMY:-1}" != "0" ] || return 0
  if out="$(python3 "$l4_cli" --workspace "$WS" rebind-writers \
      --from-head "$before" --generator-root "$GOV_ROOT" 2>&1 >/dev/null)"; then
    echo "OK: new L4 receipt for the gate's writer-rewrite commit, reproduced by the declared writers (${before:0:12} -> ${head:0:12})"
  else
    # Never silent, and never fatal here: the remote check downstream is the
    # authority and refuses with its own message. Saying nothing would make a
    # failed re-bind look like a successful one.
    echo "WARN: L4 receipt not re-bound across the gate commit — authorize-release will be required" >&2
    printf '%s\n' "$out" | sed 's/^/      /' >&2
  fi
}

_gate_run_precommit() {
  local stage="${1:-}"
  local rc=0
  set +e
  PR_CHANGED_FILE="$changed_file" PR_PRECOMMIT_STAGE="$stage" \
    bash "$SCRIPT_DIR/run_pr_precommit.sh" "$WS" 2>&1 | tee "$precommit_log"
  rc="${PIPESTATUS[0]}"
  set -e
  if [[ -f "$precommit_log" ]]; then
    cat "$precommit_log" >>"$_GATE_LOG" || true
  fi
  return "$rc"
}

# Resolve once, before pre-commit. Soft-empty: nothing to gate is PASS.
_resolve_rc=0
PR_ALLOW_EMPTY=1 PR_BASE="$PR_BASE" WS="$WS" bash "$SCRIPT_DIR/resolve_changed_files.sh" \
  >"$changed_file" 2> >(grep -E '^(SOURCE:|ERROR:)' >&2 || true) || _resolve_rc=$?
if [[ "$_resolve_rc" -eq 3 ]]; then
  # The change set could not be computed: the clone lacks the base history
  # (no merge base). That is the environment, not a red tree — the tree digest
  # does not move when the clone is deepened, so a STOP LOOPING receipt would
  # refuse every re-run after the cure. Block publication, write no receipt.
  echo "FAIL: change set undeterminable vs $PR_BASE — base history unavailable (environment, not a red tree)"
  echo "      Deepen the clone (git fetch --deepen=200 origin ${PR_BASE#origin/}), then re-run make pr."
  _gate_env_block=1
  exit 1
elif [[ "$_resolve_rc" -ne 0 ]]; then
  exit "$_resolve_rc"
fi
if [[ ! -s "$changed_file" ]]; then
  echo "OK: nothing to gate vs $PR_BASE (no committed or working-tree changes outside scratch)"
  _gate_write_receipt not_run
  echo "RESULT: PASS — local PR gate clean (nothing to gate)"
  exit 0
fi

echo "=== governance validators (domain-gated) ==="
if grep -Eq '^\.github/workflows/|^ops/scripts/validate_workflow_action_pins\.py$' "$changed_file"; then
  python3 "$GOV_ROOT/ops/scripts/validate_workflow_action_pins.py"
else
  echo "OK: skip workflow pins (workflows unchanged)"
fi
if grep -Eq '^(ops/secrets/|environment/agents/)' "$changed_file"; then
  python3 "$GOV_ROOT/ops/secrets/validate_capability_contract.py"
else
  echo "OK: skip capability-contract (ops/secrets and environment/agents unchanged)"
fi
echo "OK: skip doctrine residue / contract surface / git-denial (make pr-full owns corpus)"

_generated_sources_changed() {
  grep -Eq '^(rules/|skills/|commands/|environment/agents/|ops/generated/)' "$changed_file"
}

_projection_sources_changed() {
  grep -Eq '^(skills/|commands/|rules/|environment/agents/adapters/claude-code/|environment/mcp/|\.mcp\.json$)' "$changed_file"
}

_wiring_sources_changed() {
  grep -Eq '^(ops/hooks/|ops/scripts/setup_workspace_symlinks\.sh$|ops/scripts/check_governance_wiring\.sh$|ops/scripts/ensure_workspace_wired\.sh$)' "$changed_file"
}

_root_level_changed() {
  grep -Eq '^[^/]+$' "$changed_file"
}

_gate_run_sync() {
  echo "--- sync-generated-artifacts ---"
  # Serialized writer: never run this in the parallel reader wave. The heal
  # writes generated files; a reader hook's wall-clock window would then
  # report "files were modified by this hook" (check-yaml) as Error 1.
  if ! _generated_sources_changed; then
    echo "OK: skip generated heal (generated sources unchanged)"
    return 0
  fi
  # Consumer repositories may have their own top-level skills/ or rules/ and
  # carry none of the governance manifests the heal rewrites; the same guard
  # gates the local-activation heal below.
  if [[ ! -f "$WS/skills/AUTONOMY_MANIFEST.yaml" ]]; then
    echo "OK: skip generated heal (no skills/AUTONOMY_MANIFEST.yaml in this workspace)"
    return 0
  fi
  python3 "$GOV_ROOT/ops/scripts/sync_generated_artifacts.py" \
    --root "$WS" \
    --changed-file "$changed_file"
}

_gate_run_pe_manifests() {
  echo "--- program-execution manifests ---"
  # Program Execution owns these generators (#696); sync_generated_artifacts.py stays free
  # of any PE surface. A PR that changed a hashed PE file without regenerating used to
  # publish stale manifests: CI checks only the controller template, so the root and core
  # manifests were caught by nobody, and the merge queue saw them only as conflicts
  # (2026-12-07). Regenerate here, in the order .gitattributes documents; the writer-dirt
  # commit below picks the result up like any other heal.
  if ! grep -Eq '^environment/program-execution/' "$changed_file"; then
    echo "OK: skip PE manifests (environment/program-execution unchanged)"
    return 0
  fi
  local pe="$WS/environment/program-execution"
  if [[ ! -f "$pe/scripts/generate_manifest.py" || ! -f "$pe/core/scripts/generate_manifest.py" ]]; then
    echo "OK: skip PE manifests (no Program Execution generators in this workspace)"
    return 0
  fi
  local target
  for target in core/program-execution-controller-template core/program-execution-blueprint-template core; do
    if [[ -f "$pe/$target/MANIFEST.yaml" ]]; then
      (cd "$WS" && python3 -B "$pe/core/scripts/generate_manifest.py" "$pe/$target") >/dev/null || return 1
    fi
  done
  (cd "$WS" && python3 -B "$pe/scripts/generate_manifest.py") >/dev/null || return 1
  echo "OK: PE manifests regenerated"
}

_gate_run_projection_heal() {
  echo "--- local-activation heal ---"
  is_local=0
  if [[ -z "${CI:-}" && -z "${GITHUB_ACTIONS:-}" && -d "${HOME}/.cursor" && -w "${HOME}/.cursor" ]]; then
    is_local=1
  fi
  if [[ "$is_local" -ne 1 || ! -f "$WS/skills/AUTONOMY_MANIFEST.yaml" ]]; then
    echo "OK: skip local-activation heal (CI or non-writable ~/.cursor)"
    return 0
  fi
  if ! _projection_sources_changed; then
    echo "OK: skip local-activation heal (projection sources unchanged)"
    return 0
  fi
  if [[ -f "$GOV_ROOT/ops/scripts/project_llm_rules.py" ]]; then
    python3 "$GOV_ROOT/ops/scripts/project_llm_rules.py" --root "$WS" --quiet
  fi
  # env -u L9_MEMORY_INTERPRETER: Claude Code's memory entry is the spawn
  # wrapper (not _requires_env-gated). CI and the committed .mcp.json must
  # still render that wrapper without a parent interpreter. Healing with a
  # bound interpreter used to rewrite the tracked file and fail
  # tests/ops/memory/test_mcp_surfaces.py::test_committed_projection_is_current
  # _for_an_unbound_environment. Render the way CI does.
  env -u L9_MEMORY_INTERPRETER python3 "$GOV_ROOT/ops/scripts/claude_projection.py" \
    --root "$WS" --workspace "$WS" --domains skills,commands,rules,mcp \
    --quiet --no-receipt
  PR_HEALED_PROJECTION=1
  export PR_HEALED_PROJECTION
}

echo "=== writers (once) ==="
_base_ref="${PR_BASE#origin/}"
if [[ "${PR_EARLY_OVERLAP:-0}" = "1" ]]; then
  echo "--- prefetch origin/${_base_ref} (background) ---"
  _t_fetch="$(_now_ms)"
  git fetch origin "$_base_ref" &
  _prefetch_pid=$!
fi
_t_writers="$(_now_ms)"
PR_PRECOMMIT_DEFER_DIRTY_STOP=1 _gate_run_precommit writers && precommit_rc=0 || precommit_rc=$?

if [[ "$precommit_rc" -ne 0 ]]; then
  if [[ -f "$SCRIPT_DIR/attribute_tree_writers.sh" ]]; then
    bash "$SCRIPT_DIR/attribute_tree_writers.sh" "$WS" "$status_before" "$precommit_log" || true
  fi
  if grep -q '^- exit code: ' "$precommit_log"; then
    echo "FAIL: pre-commit hook(s) failed:"
    _precommit_failing_hooks "$precommit_log"
  elif grep -q 'tracked files dirty after precommit-repo' "$precommit_log"; then
    echo "FAIL: writer rewrote tracked files — commit the rewrite, then re-run make pr."
    echo "      Do not rebase status_before over that dirt. Do not retry hooks."
  else
    echo "FAIL: writers stage exited ${precommit_rc}"
  fi
  exit 1
fi

echo "=== generated heal (serialized writer) ==="
_heal_tmp="$(mktemp)"
set +e
_gate_run_sync >"$_heal_tmp" 2>&1
_heal_rc=$?
if [[ "$_heal_rc" -eq 0 ]]; then
  _gate_run_pe_manifests >>"$_heal_tmp" 2>&1
  _heal_rc=$?
fi
if [[ "$_heal_rc" -eq 0 ]]; then
  _gate_run_projection_heal >>"$_heal_tmp" 2>&1
  _heal_rc=$?
fi
set -e
cat "$_heal_tmp"
cat "$_heal_tmp" >>"$_GATE_LOG" || true
rm -f "$_heal_tmp"
if [[ "$_heal_rc" -ne 0 ]]; then
  echo "FAIL: generated heal exited ${_heal_rc}"
  echo "FAIL: generated heal exited ${_heal_rc}" >>"$_GATE_LOG" || true
  exit 1
fi
# Generated-only rewrite is the heal doing its job. Fail-closing here forced a
# second full make pr (empty pytest/hook receipt) after every companion catch-up.
_cls_tmp="$(mktemp)"
set +e
_gate_classify_dirtiness "generated-heal" >"$_cls_tmp" 2>&1
_cls_rc=$?
set -e
cat "$_cls_tmp"
cat "$_cls_tmp" >>"$_GATE_LOG" || true
rm -f "$_cls_tmp"
if [[ "$_cls_rc" -ne 0 ]]; then
  echo "WARN: non-generated tracked files dirty after writers/heal — committing rewrites and continuing this make pr"
  git status --porcelain | awk '!/^\?\?/'
  if ! _gate_commit_writer_dirt; then
    echo "FAIL: could not commit writer rewrites — fix the tree, then make pr once"
    exit 1
  fi
  _cls_tmp="$(mktemp)"
  set +e
  _gate_classify_dirtiness "generated-heal-after-commit" >"$_cls_tmp" 2>&1
  _cls_rc=$?
  set -e
  cat "$_cls_tmp"
  rm -f "$_cls_tmp"
  if [[ "$_cls_rc" -ne 0 ]]; then
    echo "FAIL: tree still dirty after writer-rewrite commit"
    git status --porcelain | awk '!/^\?\?/'
    exit 1
  fi
fi
if [[ -f "$WS/.l9/pr/regen-required.txt" ]]; then
  rm -f "$WS/.l9/pr/regen-required.txt"
fi
GATE_TIMING_WRITERS_MS=$(($(_now_ms) - _t_writers))

if [[ -n "${_prefetch_pid:-}" ]]; then
  if ! wait "$_prefetch_pid"; then
    echo "FAIL: cannot fetch origin/${_base_ref} — collision state undeterminable"
    _prefetch_pid=""
    exit 1
  fi
  _prefetch_pid=""
  _fetched_sha="$(git rev-parse "origin/${_base_ref}")"
  fetch_receipt_write "$WS" "$_base_ref" "$_fetched_sha"
  GATE_TIMING_FETCH_MS=$(($(_now_ms) - _t_fetch))
fi

# Stage 3 — overlap once on make pr only (PR_EARLY_OVERLAP inherited from `pr:`).
if [[ "${PR_EARLY_OVERLAP:-0}" = "1" ]]; then
  echo "--- early overlap (PR_OVERLAP=${PR_OVERLAP:-block}) ---"
  if fetch_receipt_reusable "$WS" "$_base_ref"; then
    echo "OK: reuse fetch-receipt (age < ${FETCH_RECEIPT_TTL_S}s, sha matches origin/${_base_ref})"
  else
    if ! git fetch origin "$_base_ref"; then
      echo "FAIL: cannot fetch origin/${_base_ref} — collision state undeterminable"
      _gate_env_block=1
      exit 1
    fi
    _fetched_sha="$(git rev-parse "origin/${_base_ref}")"
    fetch_receipt_write "$WS" "$_base_ref" "$_fetched_sha"
  fi
  mkdir -p "$WS/.l9/pr"
  _overlap_log="$(mktemp)"
  _overlap_rc=0
  python3 "$SCRIPT_DIR/pr_overlap_check.py" \
    --workspace "$WS" --base "$PR_BASE" \
    --write-receipt "$WS/.l9/pr/overlap-receipt.json" 2>&1 | tee "$_overlap_log" || _overlap_rc=$?
  if [[ "$_overlap_rc" -ne 0 ]]; then
    # 3 = telemetry denied (pr_overlap_check.TELEMETRY_DENIED_EXIT): an outage
    # outside the tree. Open-PR overlap is routing state, resolved by
    # PR_STACK=auto, PR_BASE=origin/<open-pr-head>, or PR_OVERLAP=ignore — none
    # of which move the tree digest, so a receipt would refuse every one of
    # them. An own-base conflict is a red tree: the checker says to refresh and
    # resolve or close the branch, and that changes the digest, so the STOP
    # LOOPING receipt stays. Publication is denied either way. Exit 3 is checked
    # first: under PR_OVERLAP=warn the base text is printed and the run goes on,
    # so a later telemetry denial would otherwise be latched as a red tree.
    _own_base=0
    if [[ "$_overlap_rc" -ne 3 ]] && grep -q "conflicts with its own base" "$_overlap_log"; then
      _own_base=1
    fi
    rm -f "$_overlap_log"
    if [[ "$_own_base" -eq 0 ]]; then
      _gate_env_block=1
    fi
    if [[ "$_overlap_rc" -eq 3 ]]; then
      echo "FAIL: early overlap blocked publish — telemetry unavailable, not a red tree (PR_OVERLAP=${PR_OVERLAP:-block})"
    elif [[ "$_own_base" -eq 1 ]]; then
      _gate_red_cause="own-base conflict with ${PR_BASE}"
      echo "FAIL: early overlap blocked publish — branch conflicts with its own base (red tree; STOP LOOPING receipt applies) (PR_BASE=${PR_BASE})"
      echo "      Refresh from the base and resolve, or close the branch."
    else
      echo "FAIL: early overlap blocked publish — routing decision, not a red tree (PR_OVERLAP=${PR_OVERLAP:-block}, PR_STACK=${PR_STACK:-}, PR_BASE=${PR_BASE})"
      echo "      Pick a routing option above and re-run make pr."
    fi
    exit 1
  fi
  rm -f "$_overlap_log"
fi

# Stage 4 — one parallel read-only wave. Jobs do not call each other.
_gate_run_uv_lock() {
  echo "--- uv lock ---"
  if grep -Eq '^(uv\.lock|pyproject\.toml|requirements.*\.txt|constraints\.txt)$' "$changed_file"; then
    if [[ -f uv.lock ]]; then
      uv lock --check
    else
      echo "OK: no uv.lock present, skipping"
    fi
  else
    echo "OK: skip uv-lock-check (dependency manifests unchanged)"
  fi
}

# A3b expected-red (CA-Q3 Q3; SPEC A3b §2.4). Called only after the scoped pytest run
# failed. Succeeds only when ALL hold, else the stage fails exactly as before:
#   1. the contribution decision admits this branch's outgoing commits (the session
#      holds an assignment receipt and is the open PR's assigned auditor; exit 3 =
#      no receipt = not applicable);
#   2. it names at least one newly contributed test file;
#   3. each such file, run alone, exits 1 (tests failed) - never a collection error,
#      interrupt, usage error or "nothing collected": a broken file is no criterion;
#   4. the same scoped run with every contributed file --ignore'd exits 0, so the
#      failure is confined to the contributed criteria.
# It then writes $_EXPECTED_RED. Nothing is marked green: the end of the gate writes no
# PASS receipt for this tree, CI on the PR stays red, and no merge gate is waived.
_gate_expected_red() {
  local decision rc=0 files f run_rc
  decision="$("$_pytest_py" "$GOV_ROOT/ops/autonomy/first_publication_gate.py" contribution \
    --root "$WS" --branch "$(git -C "$WS" rev-parse --abbrev-ref HEAD)" --remote origin \
    --if-receipt 2>/dev/null | tail -n 1)" || rc=$?
  [[ "$rc" -eq 0 ]] || return 1
  files="$(printf '%s' "$decision" | "$_pytest_py" -c \
    'import json,sys; print("\n".join(json.load(sys.stdin).get("contributed") or []))')" || return 1
  [[ -n "$files" ]] || return 1
  local ignore_args=()
  while IFS= read -r f; do
    [[ -n "$f" ]] || continue
    run_rc=0
    # "Alone" means alone: an inherited PYTEST_ADDOPTS can name test files as
    # positional arguments (Core's pr-test-scope argsfile does), which would run
    # them with $f and decide the verdict for them (CIR-L9).
    (cd "$WS" && env -u PYTEST_ADDOPTS "$_pytest_py" -m pytest -q -p no:cacheprovider -- "$f") \
      >/dev/null 2>&1 || run_rc=$?
    if [[ "$run_rc" -ne 1 ]]; then
      echo "NOTE: $f exits $run_rc alone (not a failing criterion); not expected-red"
      return 1
    fi
    ignore_args+=("--ignore=$f")
  done <<<"$files"
  run_rc=0
  "$_pytest_py" "$SCRIPT_DIR/run_python_test_suites.py" \
    --profile local \
    ${_pytest_repo_root_args[@]+"${_pytest_repo_root_args[@]}"} \
    --changed-file "$changed_file" \
    -- "${pytest_args[@]}" "${ignore_args[@]}" >/dev/null 2>&1 || run_rc=$?
  if [[ "$run_rc" -ne 0 ]]; then
    echo "NOTE: the run still fails without the contributed files; not expected-red"
    return 1
  fi
  printf '%s\n' "$decision" >"$_EXPECTED_RED"
  echo "EXPECTED-RED: $(printf '%s' "$files" | tr '\n' ' ')fail on this head" \
    "(implementation REJECTED; criterion contributed by the assigned auditor)"
  return 0
}

_gate_run_pytest() {
  echo "--- pytest ---"
  # Host publish knobs must not leak into overlap / remediates tests.
  unset PR_OVERLAP PR_OVERLAP_TELEMETRY PR_STACK PR_REMEDIATE
  # run_python_test_suites.py runs the GOVERNANCE suite registry
  # (ops/config/python-contract.json) and derives REPO_ROOT from its own location,
  # so it only ever describes this repository. Handing it a consumer workspace's
  # changed files made the selector emit paths such as src/<consumer_pkg>/ that do
  # not exist under REPO_ROOT, so the repo-root suite matched nothing and pytest
  # exited 4 -- failing the gate before any push, for every consumer repo with a
  # changed .py file. Scope it to the workspaces it actually describes, the same
  # way this file already gates the wiring check below.
  _pytest_ws_kind="$(classify_workspace_kind "$WS")"
  if [[ "${PR_SKIP_PYTEST:-0}" == "1" ]]; then
    echo "OK: skip pytest (PR_SKIP_PYTEST=1)"
  elif [[ "$_pytest_ws_kind" != "ssot" && "$_pytest_ws_kind" != "ssot_checkout" ]]; then
    echo "OK: skip governance pytest registry (workspace kind=$_pytest_ws_kind)"
    echo "NOTE: consumer tests are owned by the consumer repository and its CI;" \
         "this gate did not run them"
  elif grep -Eq '\.py$' "$changed_file"; then
    pytest_args=(--tb=short -q)
    if ! grep -Eq '^(tests/ops/secrets/|ops/secrets/)' "$changed_file"; then
      pytest_args+=(--ignore=tests/ops/secrets)
      echo "OK: skip secrets capability suite (ops/secrets unchanged)"
    fi
    _pytest_py="${GOV_TOOLCHAIN_ROOT:-$GOV_ROOT}/.venv/bin/python"
    if [[ ! -x "$_pytest_py" ]]; then
      _pytest_py="$(command -v python3)"
    fi
    if [[ ! -x "$_pytest_py" ]]; then
      echo "FAIL: no python interpreter for scoped pytest"
      exit 1
    fi
    : "${_pytest_ws_kind:=$(classify_workspace_kind "$WS")}"
    _pytest_repo_root_args=()
    if [ "$_pytest_ws_kind" = "ssot" ] || [ "$_pytest_ws_kind" = "ssot_checkout" ]; then
      if [ "$(cd "$WS" && pwd -P)" != "$(cd "$GOV_ROOT" && pwd -P)" ]; then
        _pytest_repo_root_args=(--repo-root "$WS")
        echo "OK: pytest root -> workspace ($_pytest_ws_kind; governance clone, \$GOV differs)"
      fi
    fi
    # `${a[@]+"${a[@]}"}` rather than `"${a[@]}"`: under `set -u`, bash 3.2 calls
    # an empty array unbound and aborts the gate. macOS ships 3.2 as /bin/bash and
    # the Makefile resolves `bash` from PATH, so publishing from a governance
    # checkout there (WS == GOV_ROOT leaves this array empty) never reached pytest.
    _pytest_rc=0
    "$_pytest_py" "$SCRIPT_DIR/run_python_test_suites.py" \
      --profile local \
      ${_pytest_repo_root_args[@]+"${_pytest_repo_root_args[@]}"} \
      --changed-file "$changed_file" \
      -- "${pytest_args[@]}" || _pytest_rc=$?
    if [[ "$_pytest_rc" -ne 0 ]]; then
      if _gate_expected_red; then
        return 0
      fi
      return "$_pytest_rc"
    fi
  else
    echo "OK: skip pytest (no changed Python files)"
  fi
}

_gate_run_root_protect() {
  echo "--- root-file protection ---"
  if ! _root_level_changed; then
    echo "OK: skip root-file protection (no root-level path in change set)"
    return 0
  fi
  _root_protect_py="$GOV_ROOT/ops/scripts/validate_root_file_protection.py"
  if [[ -f "$_root_protect_py" && -f "$WS/ops/config/root-file-protection.json" ]]; then
    python3 "$_root_protect_py" --base "$PR_BASE" --head HEAD --repo "$WS"
  else
    echo "OK: skip root-file protection (no ops/config/root-file-protection.json in this workspace)"
  fi
}

_gate_run_skill_activation() {
  echo "--- skill-activation ---"
  if [[ -f "$WS/environment/agents/adapters/claude-code/validate_skill_activation.py" ]]; then
    if grep -Eq '^(skills/|ops/skill_routing/|ops/generated/skill-registry\.json|environment/agents/adapters/claude-code/)' "$changed_file"; then
      python3 "$WS/environment/agents/adapters/claude-code/validate_skill_activation.py"
    else
      echo "OK: skip skill-activation (skills/routing unchanged)"
    fi
  fi
}

_gate_run_projection_check() {
  echo "--- local-activation ---"
  is_local=0
  if [[ -z "${CI:-}" && -z "${GITHUB_ACTIONS:-}" && -d "${HOME}/.cursor" && -w "${HOME}/.cursor" ]]; then
    is_local=1
  fi
  if [[ "$is_local" -ne 1 || ! -f "$WS/skills/AUTONOMY_MANIFEST.yaml" ]]; then
    echo "OK: skip local-activation (CI or non-writable ~/.cursor)"
    return 0
  fi
  if [[ "${PR_HEALED_PROJECTION:-0}" == "1" ]]; then
    echo "OK: skip local-activation --check (healed this run)"
    return 0
  fi
  if ! _projection_sources_changed; then
    echo "OK: skip local-activation --check (projection sources unchanged)"
    return 0
  fi
  if [[ -f "$GOV_ROOT/ops/scripts/project_llm_rules.py" ]]; then
    if ! python3 "$GOV_ROOT/ops/scripts/project_llm_rules.py" --root "$WS" --check --quiet; then
      echo "FAIL: llm-rules projection drift — re-run: python3 ops/scripts/project_llm_rules.py --root \"$WS\""
      python3 "$GOV_ROOT/ops/scripts/project_llm_rules.py" --root "$WS" --check
      exit 1
    fi
    echo "OK: llm-rules projection matches rules/*.mdc"
  fi
  if ! python3 "$GOV_ROOT/ops/scripts/claude_projection.py" \
    --root "$WS" --workspace "$WS" --domains skills,commands,rules,mcp \
    --check --quiet --no-receipt; then
    echo "FAIL: Claude projection --check drifted — re-run: python3 ops/scripts/claude_projection.py --root \"$WS\" --workspace \"$WS\""
    python3 "$GOV_ROOT/ops/scripts/claude_projection.py" \
      --root "$WS" --workspace "$WS" --domains skills,commands,rules,mcp --check --summary --no-receipt
    exit 1
  fi
  echo "OK: Claude projection (skills, commands, rules) matches SSOT"
}

_gate_run_wiring() {
  echo "--- wiring ---"
  is_local=0
  if [[ -z "${CI:-}" && -z "${GITHUB_ACTIONS:-}" && -d "${HOME}/.cursor" && -w "${HOME}/.cursor" ]]; then
    is_local=1
  fi
  if [[ "$is_local" -ne 1 || ! -f "$WS/skills/AUTONOMY_MANIFEST.yaml" ]]; then
    echo "OK: skip wiring (CI or non-writable ~/.cursor)"
    return 0
  fi
  WS_KIND="$(classify_workspace_kind "$WS")"
  if { [ "$WS_KIND" = "ssot_checkout" ] || is_l9_isolate_workspace "$WS"; } && ! _wiring_sources_changed; then
    echo "OK: skip wiring (isolate/ssot_checkout; wiring sources unchanged)"
    return 0
  fi
  # Heal missing gitignored .cursor links under the existing make-pr lock.
  # Not sessionStart — reconcilers skip while this lock is held. Without the
  # heal the wiring check below fail-closes on links the gate could have
  # restored itself.
  if [[ -x "$GOV_ROOT/ops/scripts/ensure_workspace_wired.sh" ]]; then
    L9_WIRE_LINKS_ONLY=1 bash "$GOV_ROOT/ops/scripts/ensure_workspace_wired.sh" "$WS" \
      || echo "WARN: ensure_workspace_wired failed — wiring check will fail-closed"
  fi
  if [ "$WS_KIND" = "ssot" ] || [ "$WS_KIND" = "ssot_checkout" ]; then
    wiring_args=("$WS")
    if ! is_cursor_host_surface; then
      wiring_args=(--workspace "$WS")
    fi
    if ! bash "$SCRIPT_DIR/check_governance_wiring.sh" "${wiring_args[@]}"; then
      echo "FAIL: governance wiring incomplete — see FAIL lines above"
      exit 1
    fi
    if [ "${#wiring_args[@]}" -eq 2 ]; then
      echo "OK: ssot-family workspace ($WS_KIND) — consumer links not required;" \
           "Cursor desktop wiring skipped by surface=${L9_GOVERNANCE_SURFACE}"
    else
      echo "OK: ssot-family workspace ($WS_KIND) — consumer links not required"
    fi
  elif should_skip_consumer_symlink_checks "$WS"; then
    if is_l9_isolate_workspace "$WS"; then
      if ! bash "$SCRIPT_DIR/check_governance_wiring.sh" --machine "$WS"; then
        echo "FAIL: check_governance_wiring.sh failed — see FAIL lines above"
        exit 1
      fi
      echo "OK: skip consumer workspace wiring (isolate under \$HOME/.l9)"
    else
      echo "OK: skip Cursor desktop wiring (CI, partial clone, or surface=${L9_GOVERNANCE_SURFACE:-unset})"
    fi
  else
    if ! bash "$SCRIPT_DIR/check_governance_wiring.sh" "$WS"; then
      echo "FAIL: governance wiring incomplete — see FAIL lines above"
      exit 1
    fi
  fi
}

_gate_run_security() {
  echo "--- security ---"
  PR_CHANGED_FILE="$changed_file" bash "$SCRIPT_DIR/run_pr_security.sh" --mode gate "$WS"
}

# Core phases (PREPUB-PARITY, 2026-12-12). A workspace that declares Core's
# repository execution contract (.l9/repo-workflow.json, l9.repo-execution/v2)
# runs, before publishing, the phases CI's Analyze (central Core) runs on a
# pull request: setup, validate, check, then test-fast (make-v2) or test
# (make-v1), through the workspace's own generated facade, in Core's order,
# stopping at the first failure (l9-ci-core run-repository-verification/run.py
# v2_run_phases / run_v2). Nothing here re-implements a phase: each is the
# workspace's `make <phase>`, exactly as CI calls it. Hosted-only checks
# (CodeQL, dependency review, secret-scanning services, replay, admission) stay
# hosted. A workspace without the contract is not gated here. The PASS receipt
# and the STOP LOOPING latch of this gate cover this job like every other one.
#
# Base-aware (master ruling M-BLK-CG-254): a failing phase is re-run at the
# merge base with PR_BASE, in a temporary detached worktree. A failure this
# change introduces blocks. A failure already present at the base is printed
# verbatim and recorded as a finding (ops/autonomy/session_debt.py record); it
# does not block the local publish, and the later phases still run, because CI
# enforces FIX-FIRST at merge. "Present at the base" is exact: for a pytest
# phase, every failing node id at HEAD also fails at the base; for any other
# phase, every failure line at HEAD also appears at the base. The base re-run
# uses HEAD's already provisioned environment (the workspace .venv) and never
# provisions a second one, so it compares the code change alone; a pytest phase
# re-runs only HEAD's failing node ids. When a dependency manifest differs
# between base and HEAD one environment cannot stand for both, and a failing
# setup has no environment at all: both count as introduced, as does a base
# that cannot be checked out or compared (fail closed).
# >>> core-phases (executed alone by tests/ops/scripts/test_pr_gate_core_phases.py)
_core_phases_for() {
  local contract="$1" facade
  facade="$(sed -n 's/.*"facade"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$contract" | head -n 1)"
  if ! grep -q '"schema"[[:space:]]*:[[:space:]]*"l9.repo-execution/v2"' "$contract"; then
    echo "INVALID"
    return 0
  fi
  case "$facade" in
    make-v2) echo "setup validate check test-fast" ;;
    make-v1) echo "setup validate check test" ;;
    *) echo "INVALID" ;;
  esac
}

# A phase runs as CI runs it: the workspace's own facade, with nothing the outer
# make or this gate bound. Without this, Repo.mk's exported PYTHON and the gate's
# UV_PROJECT_ENVIRONMENT / venv PATH pointed a consumer's (or a base worktree's)
# `make setup` at the governance or HEAD venv.
#: A directory holding only `python` and `python3`, each exec'ing the donor
#: interpreter (CIR-L9). The donor venv's whole bin was prepended before; its
#: other executables then shadowed the consumer's own tools (Core's bandit test ran
#: the donor's bandit 1.8.6, which has no `-f sarif`). Printed; created once a run.
_core_donor_shim() {
  if [[ -z "${_CORE_DONOR_SHIM:-}" || ! -x "${_CORE_DONOR_SHIM}/python3" ]]; then
    _CORE_DONOR_SHIM="$(mktemp -d)"
    local name
    for name in python python3; do
      printf '#!/bin/sh\nexec "%s" "$@"\n' "$_CORE_DONOR_PY" >"$_CORE_DONOR_SHIM/$name"
      chmod 0755 "$_CORE_DONOR_SHIM/$name"
    done
  fi
  printf '%s\n' "$_CORE_DONOR_SHIM"
}
_core_make() {
  if [[ -n "${_CORE_DONOR_PY:-}" ]]; then
    # A donor-backed isolate with no .venv of its own: the gate forbids
    # materializing one, so the facade runs on the donor's interpreter with its
    # environment prerequisites (venv, gov-python) taken as satisfied.
    # PYTHON stays a command-line override (a facade's `PYTHON :=`, CG's Repo.mk
    # among them, must lose to it), and `MAKEOVERRIDES=` keeps it out of the
    # MAKEFLAGS a recipe's own children inherit (CIR-L9: it reached the nested
    # make Core's release-engine tests run and beat their fixture's own PYTHON).
    local shim
    shim="$(_core_donor_shim)"
    (cd "$1" && env -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u PYTHON -u VIRTUAL_ENV \
      -u UV_PROJECT_ENVIRONMENT -u UV_LOCKED -u PYTHONPATH \
      PATH="$shim:${_GATE_ORIG_PATH:-$PATH}" \
      make --no-print-directory -o venv -o gov-python PYTHON="$_CORE_DONOR_PY" MAKEOVERRIDES= "$2")
    return
  fi
  (cd "$1" && env -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u PYTHON -u VIRTUAL_ENV \
    -u UV_PROJECT_ENVIRONMENT -u UV_LOCKED -u PYTHONPATH \
    PATH="${_GATE_ORIG_PATH:-$PATH}" make --no-print-directory "$2")
}

# HEAD's log with the failures of an admitted auditor's contributed criteria
# removed. The wave's pytest job admits them (A3b expected-red, $_EXPECTED_RED,
# whose "contributed" list names the test files); test-fast runs them again and
# must not undo that admission. Prints the filtered log's path.
_core_without_contributed() {
  local log="$1" out py contributed
  out="$(mktemp)"
  cp "$log" "$out"
  if [[ -n "${_EXPECTED_RED:-}" && -f "$_EXPECTED_RED" ]]; then
    py="${GOV_TOOLCHAIN_ROOT:-${GOV_ROOT:-}}/.venv/bin/python"
    [[ -x "$py" ]] || py="python3"
    contributed="$("$py" -c 'import json, sys; print("\n".join(json.load(open(sys.argv[1])).get("contributed") or []))' \
      "$_EXPECTED_RED" 2>/dev/null)" || contributed=""
    if [[ -n "$contributed" ]]; then
      # grep exits 1 when every line was a contributed failure: still a result.
      local grc=0
      grep -vF -f <(printf '%s\n' "$contributed" | sed -E 's/^(.*)$/FAILED \1::/; p; s/^FAILED /ERROR /') \
        "$log" >"$out" || grc=$?
      [[ "$grc" -le 1 ]] || cp "$log" "$out"
    fi
  fi
  printf '%s\n' "$out"
}

# The real failing test node ids a phase log reports, relative to $2 (CIR-L9):
# pytest `FAILED|ERROR path::name` and unittest `FAIL:|ERROR: name (dotted)`
# outcomes whose test file exists under $2. Node-id-shaped text a passing test
# prints (Core's fixtures print `FAILED tests/test_x.py::test_y`) and runner
# summary text (`FAILED (errors=1)`) are not outcomes. pr_gate_failure.py is the
# one parser; the receipt and the base re-run read the same nodes.
_core_real_nodes() {
  local log="$1" root="$2" parser
  parser="${_GATE_FAILURE_PY:-${GOV_ROOT:-}/ops/scripts/pr_gate_failure.py}"
  if [[ -f "$parser" ]]; then
    python3 "$parser" nodes "$log" --workspace "$root" | LC_ALL=C sort -u
    return
  fi
  # No parser (never in the gate): node-shaped pytest ids only.
  sed -nE 's/^(FAILED|ERROR) ([^ (]+\.py[^ ]*).*$/\2/p' "$log" | LC_ALL=C sort -u
}

# The failure signature of a phase log: its real failing test node ids when it
# reports any, else every non-empty output line except make's own chatter. The
# checkout path is replaced so a base worktree's lines compare with HEAD's.
_core_failure_signature() {
  local log="$1" root="$2" nodes
  nodes="$(_core_real_nodes "$log" "$root")"
  if [[ -n "$nodes" ]]; then
    printf '%s\n' "$nodes"
  else
    sed "s#${root}#<ws>#g" "$log" | grep -vE '^make(\[[0-9]+\])?: |^[[:space:]]*$' | LC_ALL=C sort -u
  fi
}

# 0 when the failure in HEAD's log for $phase is present, identically, at the
# merge base; prints the introduced signature lines otherwise.
_core_failure_inherited() {
  local phase="$1" head_log="$2" base tmp base_log rc=0 introduced
  base="$(git -C "$WS" merge-base HEAD "${PR_BASE:-origin/main}" 2>/dev/null)" || {
    echo "core phase '$phase': no merge base with ${PR_BASE:-origin/main}; treated as introduced"
    return 1
  }
  if [[ "$phase" == "setup" ]]; then
    echo "core phase 'setup': a failing setup leaves no environment to compare in; treated as introduced"
    return 1
  fi
  local manifests
  manifests="$(git -C "$WS" diff --name-only "$base" HEAD -- uv.lock pyproject.toml \
    'requirements*.txt' package.json package-lock.json 2>/dev/null)"
  if [[ -n "$manifests" ]]; then
    echo "core phase '$phase': dependency manifests changed since the base" \
      "($(printf '%s' "$manifests" | tr '\n' ' ')); one environment cannot stand for both;" \
      "treated as introduced"
    return 1
  fi
  tmp="$(mktemp -d)/base"
  base_log="$(mktemp)"
  if ! git -C "$WS" worktree add --detach --quiet "$tmp" "$base" >/dev/null 2>&1; then
    echo "core phase '$phase': base worktree at ${base:0:12} not created; treated as introduced"
    return 1
  fi
  local env_path="${_GATE_ORIG_PATH:-$PATH}" py="python3" nodes line
  if [[ -n "${_CORE_DONOR_PY:-}" ]]; then
    # The donor interpreter only, never the donor's whole bin (CIR-L9).
    env_path="$(_core_donor_shim):$env_path"
    py="$_CORE_DONOR_PY"
  elif [[ -x "$WS/.venv/bin/python" ]]; then
    env_path="$WS/.venv/bin:$env_path"
    py="$WS/.venv/bin/python"
  fi
  # Only real failing node ids are re-run at the base (CIR-L9: fixture text a
  # passing test printed was passed to pytest as "(errors=1)" and similar).
  nodes="$(_core_real_nodes "$head_log" "$WS")"
  if [[ -n "$nodes" ]] \
    && grep -Eq 'Required test coverage of .* not reached|INTERNALERROR' "$head_log"; then
    # A coverage threshold or an internal error is a whole-run condition: the
    # node re-run at the base cannot reproduce it, so it is never inherited.
    git -C "$WS" worktree remove --force "$tmp" >/dev/null 2>&1 || rm -rf "$tmp"
    rm -f "$base_log"
    echo "core phase '$phase': a coverage threshold or internal error failed besides the" \
      "failing tests; it cannot be compared at the base; treated as introduced"
    return 1
  fi
  if [[ -n "$nodes" ]]; then
    # Only HEAD's failing node ids, at the base, in HEAD's environment.
    local node_args=()
    while IFS= read -r line; do node_args+=("$line"); done <<<"$nodes"
    (cd "$tmp" && env -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u UV_PROJECT_ENVIRONMENT \
      -u UV_LOCKED PATH="$env_path" PYTHONPATH="$tmp" TESTING=true \
      "$py" -m pytest -q -p no:cacheprovider -rfE -- "${node_args[@]}") >"$base_log" 2>&1 \
      || rc=$?
  else
    # Never provisions at the base: its environment prerequisites are taken as
    # satisfied and the phase runs on HEAD's interpreter.
    (cd "$tmp" && env -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u UV_PROJECT_ENVIRONMENT \
      -u UV_LOCKED -u VIRTUAL_ENV -u PYTHON PATH="$env_path" \
      make --no-print-directory -o venv -o gov-python PYTHON="$py" MAKEOVERRIDES= "$phase") \
      >"$base_log" 2>&1 || rc=$?
  fi
  introduced="$(LC_ALL=C comm -23 <(_core_failure_signature "$head_log" "$WS") \
    <(_core_failure_signature "$base_log" "$tmp"))"
  git -C "$WS" worktree remove --force "$tmp" >/dev/null 2>&1 || rm -rf "$tmp"
  # Kept beside the gate log so a verdict can be checked against the base run.
  mkdir -p "$WS/.l9/pr"
  mv -f "$base_log" "$WS/.l9/pr/core-phase-base-${phase}.log"
  echo "core phase '$phase': base run log: .l9/pr/core-phase-base-${phase}.log (exit $rc)"
  if [[ "$rc" -eq 0 ]]; then
    echo "core phase '$phase' passes at the base ${base:0:12}: this change introduced the failure"
    return 1
  fi
  if [[ -n "$introduced" ]]; then
    echo "core phase '$phase' also fails at the base ${base:0:12}, but these failures are new:"
    printf '%s\n' "$introduced" | sed 's/^/  /'
    return 1
  fi
  _CORE_BASE="$base"
  return 0
}

_core_record_base_red() {
  local phase="$1" head_log="$2" signature py
  signature="$(_core_failure_signature "$head_log" "$WS" | head -n 40 | tr '\n' ';')"
  py="${GOV_TOOLCHAIN_ROOT:-${GOV_ROOT:-}}/.venv/bin/python"
  [[ -x "$py" ]] || py="python3"
  if ! "$py" "${GOV_ROOT:-}/ops/autonomy/session_debt.py" record \
    "core-phase-base-red-${phase}-${_CORE_BASE:0:12}" --workspace "$WS" \
    --source "make pr core phases" \
    --detail "make ${phase} fails at the merge base ${_CORE_BASE} identically: ${signature}"; then
    echo "WARN: the base-red finding could not be recorded (session_debt.py); it is printed above"
  fi
}

_gate_run_core_phases() {
  echo "--- core phases (l9.repo-execution/v2) ---"
  local contract="$WS/.l9/repo-workflow.json" phases phase t0 log
  if [[ ! -f "$contract" ]]; then
    echo "OK: skip core phases (no .l9/repo-workflow.json in the workspace)"
    return 0
  fi
  phases="$(_core_phases_for "$contract")"
  if [[ "$phases" == "INVALID" ]]; then
    echo "FAIL: .l9/repo-workflow.json is not an l9.repo-execution/v2 make-v1/make-v2 contract"
    return 1
  fi
  _CORE_DONOR_PY=""
  if declare -F is_l9_isolate_workspace >/dev/null && is_l9_isolate_workspace "$WS" \
    && [[ ! -d "$WS/.venv" && -x "${GOV_TOOLCHAIN_ROOT:-}/.venv/bin/python" ]]; then
    _CORE_DONOR_PY="$GOV_TOOLCHAIN_ROOT/.venv/bin/python"
    echo "core phases: isolate without its own .venv; running on the donor interpreter" \
      "($_CORE_DONOR_PY), setup skipped"
  fi
  local filtered
  for phase in $phases; do
    if [[ -n "$_CORE_DONOR_PY" && "$phase" == "setup" ]]; then
      echo "OK: core phase setup skipped (the isolate's environment is its donor's)"
      continue
    fi
    echo "core phase: make $phase"
    t0="$(_now_ms)"
    log="$(mktemp)"
    if _core_make "$WS" "$phase" >"$log" 2>&1; then
      cat "$log"
      rm -f "$log"
      echo "OK: core phase $phase ($(($(_now_ms) - t0)) ms)"
      continue
    fi
    cat "$log"
    filtered="$(_core_without_contributed "$log")"
    if ! cmp -s "$log" "$filtered" && ! grep -Eq '^(FAILED|ERROR) ' "$filtered" \
      && ! grep -Eq 'Required test coverage of .* not reached|INTERNALERROR' "$filtered"; then
      echo "EXPECTED-RED: core phase '$phase' fails only on the admitted auditor's contributed" \
        "criteria ($_EXPECTED_RED); not blocking, nothing marked green"
      rm -f "$log" "$filtered"
      continue
    fi
    mv -f "$filtered" "$log"
    echo "core phase '$phase' failed at HEAD; re-running it at the merge base"
    if _core_failure_inherited "$phase" "$log"; then
      echo "BASE-RED: core phase '$phase' fails identically at the merge base ${_CORE_BASE:0:12};" \
        "not introduced by this change. CI enforces it at merge (FIX-FIRST). Failures:"
      _core_failure_signature "$log" "$WS" | sed 's/^/  /'
      _core_record_base_red "$phase" "$log"
      rm -f "$log"
      continue
    fi
    rm -f "$log"
    echo "FAIL: core phase '$phase' failed (CI's central Core check runs the same make $phase)"
    return 1
  done
}
# <<< core-phases

# No ci-parity job (2026-12-03,
# docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md): CI's required
# Analyze (central Core) check runs Biome, and Core's nightly sink runs Semgrep
# and CodeQL. The security wave above runs Semgrep on the changed files.

_gate_run_readers() {
  echo "--- pre-commit readers (once) ---"
  local rc=0
  _gate_run_precommit readers && rc=0 || rc=$?
  if [[ "$rc" -eq 0 ]]; then
    return 0
  fi
  if grep -q '^- exit code: ' "$precommit_log"; then
    echo "FAIL: pre-commit hook(s) failed:"
    _precommit_failing_hooks "$precommit_log"
    return 1
  fi
  if [[ -f "$SCRIPT_DIR/attribute_tree_writers.sh" ]]; then
    bash "$SCRIPT_DIR/attribute_tree_writers.sh" "$WS" "$status_before" "$precommit_log" || true
  fi
  if grep -q '^- files were modified by this hook' "$precommit_log"; then
    if _gate_classify_dirtiness "pre-commit readers"; then
      echo "WARN: reader hooks reported a modified-files window; tree is generated-only or unchanged vs start — continuing"
      return 0
    fi
    echo "FAIL: non-generated dirt during reader hooks — commit the rewrite, then re-run make pr."
    return 1
  fi
  echo "FAIL: pre-commit readers exited ${rc}"
  return 1
}

_missing_scanners="$(_gate_missing_scanners)"
if [[ -n "$_missing_scanners" ]]; then
  # A scanner the security wave requires is not installed: the environment, not
  # the tree (G7f, #1483). Blocked before the wave judges anything, with no
  # STOP LOOPING receipt, so the run after installing it evaluates the tree.
  _gate_env_block=1
  echo "FAIL: required scanner(s) not installed — environment, not a red tree:"
  printf '  - %s\n' "$_missing_scanners"
  echo "      Install, then re-run make pr. No STOP LOOPING receipt is written."
  exit 1
fi

echo "=== reader wave (once, parallel) ==="
export PR_CHANGED_FILE="$changed_file"
_wave_dir="$(mktemp -d)"
_wave_pids=()
_wave_names=()
_wave_start() {
  local name="$1"
  shift
  (
    _t0="$(_now_ms)"
    set +e
    "$@"
    _rc=$?
    set -e
    echo $(($(_now_ms) - _t0)) >"$_wave_dir/$name.ms"
    exit "$_rc"
  ) >"$_wave_dir/$name.log" 2>&1 &
  _wave_pids+=("$!")
  _wave_names+=("$name")
}
_wave_start readers _gate_run_readers
_wave_start uv-lock _gate_run_uv_lock
_wave_start pytest _gate_run_pytest
_wave_start root-protect _gate_run_root_protect
_wave_start skill-activation _gate_run_skill_activation
_wave_start projection _gate_run_projection_check
_wave_start wiring _gate_run_wiring
_wave_start security _gate_run_security
_wave_rc=0
_wave_i=0
while [ "$_wave_i" -lt "${#_wave_pids[@]}" ]; do
  if ! wait "${_wave_pids[$_wave_i]}"; then
    echo "FAIL: reader wave job ${_wave_names[$_wave_i]}"
    _wave_rc=1
  fi
  _elapsed=0
  if [[ -f "$_wave_dir/${_wave_names[$_wave_i]}.ms" ]]; then
    _elapsed="$(cat "$_wave_dir/${_wave_names[$_wave_i]}.ms")"
  fi
  GATE_TIMING_WAVE="${GATE_TIMING_WAVE:+$GATE_TIMING_WAVE }${_wave_names[$_wave_i]}=${_elapsed}"
  _wave_i=$((_wave_i + 1))
done
_wave_i=0
while [ "$_wave_i" -lt "${#_wave_names[@]}" ]; do
  echo "=== wave: ${_wave_names[$_wave_i]} ==="
  cat "$_wave_dir/${_wave_names[$_wave_i]}.log"
  cat "$_wave_dir/${_wave_names[$_wave_i]}.log" >>"$_GATE_LOG" || true
  _wave_i=$((_wave_i + 1))
done
rm -rf "$_wave_dir"
if [[ "$_wave_rc" -ne 0 ]]; then
  echo "FAIL: reader wave had a failing job"
  exit 1
fi

# Sequential, after the wave: `make setup` may re-sync the environment the
# wave's pytest job is using, so the core phases never run beside it.
_core_t0="$(_now_ms)"
_core_rc=0
_gate_run_core_phases > >(tee -a "$_GATE_LOG") 2>&1 || _core_rc=$?
GATE_TIMING_WAVE="${GATE_TIMING_WAVE:+$GATE_TIMING_WAVE }core-phases=$(($(_now_ms) - _core_t0))"
if [[ "$_core_rc" -ge 128 ]]; then
  # The phases' process was ended by a signal (CIR-L9: SIGPIPE when the gate's
  # reader closed): they never finished, so nothing about the tree is known.
  _gate_interrupted="core phases ended by signal (exit ${_core_rc})"
  echo "INTERRUPTED: core phases ended by a signal (exit ${_core_rc}); not a verdict on the tree"
  exit "$_core_rc"
fi
if [[ "$_core_rc" -ne 0 ]]; then
  echo "FAIL: core phases failed — the same make phase fails CI; fix it before publishing"
  exit 1
fi

if [[ "$PR_MYPY_STRICT" = "1" ]]; then
  _mypy="$GOV_ROOT/.venv/bin/mypy"
  if [[ ! -x "$_mypy" && -n "${GOV_TOOLCHAIN_ROOT:-}" && -x "$GOV_TOOLCHAIN_ROOT/.venv/bin/mypy" ]]; then
    _mypy="$GOV_TOOLCHAIN_ROOT/.venv/bin/mypy"
  fi
  if [[ ! -x "$_mypy" ]]; then
    echo "FAIL: locked mypy missing at $GOV_ROOT/.venv/bin/mypy (run: make venv)"
    exit 1
  fi
  "$_mypy" . --show-error-codes --pretty --ignore-missing-imports
else
  echo "mypy: advisory on PR gate (set PR_MYPY_STRICT=1 to fail; full check is make lint / nightly)"
fi

if is_l9_isolate_workspace "$WS" && [[ -d "$WS/.venv" && "$_isolate_venv_existed" -eq 0 ]]; then
  echo "FAIL: isolate must not create $WS/.venv; use ${GOV_TOOLCHAIN_ROOT:-$HOME/.cursor-governance}"
  exit 1
fi

_scratch_hold_restore
if ! _scratch_hold_status; then
  echo "FAIL: open scratch hold(s) after gate — restore before shipping"
  exit 1
fi

if [[ -f "$_EXPECTED_RED" ]]; then
  # A3b expected-red: publication proceeds, but this tree is never recorded as a
  # pass (no PASS receipt to reuse, no STOP LOOPING latch: the red is intended).
  rm -f "$_GATE_RECEIPT" "$_GATE_FAILURE"
  _gate_failed=0
  echo "RESULT: EXPECTED-RED — the assigned auditor's contributed criteria fail on this head;" \
    "publishing them, nothing marked green, CI stays red (CA-Q3)"
  exit 0
fi

if [[ "$PR_SECURITY_ADVISORY" == "1" ]]; then
  _gate_write_receipt advisory
else
  _gate_write_receipt pass
fi
echo "RESULT: PASS — local PR gate clean (changed files only)"
