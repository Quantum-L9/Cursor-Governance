#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# L9 Claude Code — CLI surface caller (local machine, Docker container, executor host)
#
# THIN SURFACE CALLER, the CLI twin of web/setup.bootstrap.sh. The shared
# installer (../install.sh) "never clones governance — that is the surface
# caller's job", and until this file the CLI had no caller: `make claude-install`
# assumes the clone already exists, and the Web stub exits unless
# CLAUDE_CODE_REMOTE=true. A clean machine therefore had no governance, and every
# gate hook refused with "l9-gate: launcher missing ... BLOCKING (INV-1)"
# (docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/EVIDENCE.md section 3).
#
# Owns only what the CLI uniquely needs:
#   1. obtain $HOME/.cursor-governance when it is absent (staged, then one rename);
#   2. the one shared installer, identical to Web: install.sh --governance --workspace;
#   3. the Quantum-L9/.github authority checkout. Web gets it at SessionStart, but a
#      Program Execution worker skips SessionStart (L9_PE_WORKER=1), so a worker
#      host would otherwise never have it.
#
# An existing clone is NEVER fetched, reset or switched: that is the operator's
# working copy, and catching it up is /ff (rules/55). Same contract as the Cursor
# activator (ops/scripts/governance_activate_fresh.sh, C3).
#
# Usage (from a checkout of Cursor-Governance, or after copying this one file):
#   bash environment/agents/adapters/claude-code/cli/bootstrap.sh [--workspace DIR]
#
# Credentials: none are read, written or printed here. A private remote is
# fetched with the operator's own git credential helper, or gh's when gh exists.
# The Infisical machine identity, if any, is read later by the shared bootstrap.
# ---------------------------------------------------------------------------
set -uo pipefail

note() { printf 'L9 cli-bootstrap: %s\n' "$*"; }
fail() { printf 'L9 cli-bootstrap BLOCKED: %s\n' "$*" >&2; exit 1; }

WS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --workspace)
      if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
        fail "--workspace requires a directory"
      fi
      WS="$2"
      shift 2
      ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) fail "unknown argument: $1" ;;
  esac
done

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  note "Claude Code cloud session: the account Setup script (web/setup.bootstrap.sh) owns this surface; nothing to do"
  exit 0
fi

GOV_REMOTE="${L9_GOVERNANCE_REMOTE:-https://github.com/Quantum-L9/Cursor-Governance.git}"
GOV_BRANCH="${L9_GOVERNANCE_BRANCH:-main}"
GOV_DIR="$HOME/.cursor-governance"
STAGING="${GOV_DIR}.partial"
export L9_GOVERNANCE_DIR="$GOV_DIR"
export L9_GOVERNANCE_SURFACE=claude-code

# The files a usable governance tree must carry; the same list as the Web
# hand-off check (web/setup.sh governance_handoff_valid).
REQUIRED=(
  CANONICAL_LAW.md
  AGENTS.md
  ops/scripts/ensure_uv_environment.sh
  ops/scripts/claude_projection.py
  ops/scripts/reconcile_claude_settings.py
  environment/agents/adapters/claude-code/install.sh
)
tree_complete() {
  local f
  git -C "$1" rev-parse --git-dir >/dev/null 2>&1 || return 1
  for f in "${REQUIRED[@]}"; do [ -f "$1/$f" ] || return 1; done
}

# gh's credential is offered after any helper the operator configured, never
# instead of one (same transport as ops/scripts/ensure_authority_checkout.sh).
AUTH=()
if command -v gh >/dev/null 2>&1; then
  AUTH=(-c "credential.helper=!gh auth git-credential")
fi

# --- 1) Governance clone ----------------------------------------------------
if [ -e "$GOV_DIR" ]; then
  tree_complete "$GOV_DIR" \
    || fail "$GOV_DIR exists but is not a complete governance checkout; it was not touched. Move it aside, then re-run"
  note "governance present at $GOV_DIR @ $(git -C "$GOV_DIR" rev-parse --short HEAD 2>/dev/null || echo '?') — not fetched or reset (catch up with /ff)"
else
  [ -e "$STAGING" ] && fail "$STAGING exists from an earlier run; inspect it, remove it, then re-run"
  note "cloning governance ($GOV_BRANCH) -> $GOV_DIR"
  GIT_TERMINAL_PROMPT=0 git ${AUTH[@]+"${AUTH[@]}"} clone --quiet --depth 1 --branch "$GOV_BRANCH" "$GOV_REMOTE" "$STAGING" \
    || fail "governance clone failed (offline, or no GitHub credential for $GOV_REMOTE); $STAGING may need removing"
  tree_complete "$STAGING" || fail "cloned tree is incomplete; left at $STAGING for inspection"
  mv "$STAGING" "$GOV_DIR" || fail "could not move $STAGING into place"
  note "governance cloned @ $(git -C "$GOV_DIR" rev-parse --short HEAD)"
fi

# --- 2) Workspace -------------------------------------------------------------
if [ -z "$WS" ]; then
  WS="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
fi
[ -d "$WS" ] || fail "workspace '$WS' is not a directory"
WS="$(cd "$WS" && pwd)"

# --- 3) The shared installer (identical call to Web: web/setup.sh step 4) ----
note "installing adapter into $WS"
install_rc=0
bash "$GOV_DIR/environment/agents/adapters/claude-code/install.sh" \
  --governance "$GOV_DIR" --workspace "$WS" || install_rc=$?

# --- 4) Authority checkout (fail-open; prints one AUTHORITY: line) -----------
bash "$GOV_DIR/ops/scripts/ensure_authority_checkout.sh" || true

# --- 5) Verdict ----------------------------------------------------------------
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) note "add $HOME/.local/bin to PATH to use the 'l9' dispatcher" ;;
esac
if [ "$install_rc" -ne 0 ]; then
  fail "adapter install exited $install_rc — see $HOME/.l9/claude/bootstrap-state.json"
fi
note "done — receipt $HOME/.l9/claude/bootstrap-state.json; verify with: make -C $GOV_DIR claude-env"
