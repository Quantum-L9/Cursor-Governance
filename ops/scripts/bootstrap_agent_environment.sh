#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Canonical agent environment bootstrap — SHARED BY EVERY SURFACE.
#
# Claude Code, Codex, Gemini, Manus, the generic adapter, Cursor and CI all call
# this identical script. It owns everything an L9 agent session needs that is
# NOT specific to one vendor's config format:
#
#   1. locked toolchain from uv.lock          (ensure_uv_environment.sh)
#   2. canonical checker binaries             (gh + gitleaks from Core locks / uvx / pre-commit)
#   3. capability plane                       RETIRED — never call bootstrap_agent_env.sh here
#   4. repository-scoped identity             (Graphiti group, Sonar project)
#   5. shared local git excludes
#   6. readiness preflight                    (gate imports, kernels, L4, holds)
#
#   <any adapter installer>  ->  THIS SCRIPT  ->  ops/*
#
# An adapter is then only responsible for its own vendor wiring — for Claude
# Code that is the settings triad, skill discovery and .mcp.json; for Codex its
# AGENTS block; and so on. If you are about to add something here that names one
# vendor, it belongs in that adapter. If you are about to add something to an
# adapter that every agent would need, it belongs HERE.
#
# Contract: FAIL-OPEN for optional components — a degraded component never
# blocks the session. Locked-interpreter imports (pydantic / yaml) are
# FAIL-CLOSED: a missing .venv must not silently degrade into system python3.
#
# Exit codes are three-valued, so "usable but degraded" is machine-detectable
# without being mistaken for a hard failure:
#   0  every component satisfied
#   6  session usable, one or more components DEGRADED (never the ready banner)
#   1  arguments invalid, or the locked venv cannot import the gate modules
#   2  unknown argument
#
# Usage:
#   bootstrap_agent_environment.sh --surface <id> [--governance <dir>]
#                                  [--workspace <dir>] [--check] [--quiet]
# ---------------------------------------------------------------------------
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GOV_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
WORKSPACE="$PWD"
SURFACE="${L9_GOVERNANCE_SURFACE:-unknown}"
CHECK=0
QUIET=0

while [ $# -gt 0 ]; do
  case "$1" in
    --governance) GOV_DIR="${2:?--governance needs a path}"; shift 2 ;;
    --workspace)  WORKSPACE="${2:?--workspace needs a path}"; shift 2 ;;
    --surface)    SURFACE="${2:?--surface needs an id}"; shift 2 ;;
    --check)      CHECK=1; shift ;;
    --quiet)      QUIET=1; shift ;;
    -h|--help)    sed -n '2,31p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "bootstrap_agent_environment: unknown argument '$1'" >&2; exit 2 ;;
  esac
done

export L9_GOVERNANCE_SURFACE="$SURFACE"
export PYTHONDONTWRITEBYTECODE=1
if [ "$CHECK" = "1" ]; then
  export GIT_OPTIONAL_LOCKS=0
fi

# Every one of these is a HUMAN diagnostic, so all three write to stderr. This
# script's stdout belongs to whatever machine payload the caller is composing —
# for sessionStart that is a single JSON document (F-08). Making the channel
# structural rather than conditional means a caller that forgets --quiet cannot
# corrupt the payload; --quiet now controls verbosity only, not correctness.
log()  { [ "$QUIET" = "1" ] || printf '\n=== %s ===\n' "$*" >&2; }
say()  { [ "$QUIET" = "1" ] || printf '%s\n' "$*" >&2; }
warn() { printf 'agent-bootstrap WARN: %s\n' "$*" >&2; }

# An unexpanded literal '$HOME' arrives from .env-format environment fields on
# hosted surfaces, which perform no shell expansion. Refuse it rather than
# creating a directory with that name.
case "$GOV_DIR" in
  *'$HOME'*|*'${HOME}'*)
    warn "governance path '$GOV_DIR' contains an unexpanded \$HOME; using \$HOME/.cursor-governance"
    GOV_DIR="$HOME/.cursor-governance"
    ;;
esac

if [ ! -f "$GOV_DIR/CANONICAL_LAW.md" ]; then
  warn "no governance SSOT at $GOV_DIR — the surface caller must materialize it first"
  exit 1
fi

# A $HOME workspace is a harness artifact, never a repository: a receipt
# stamped `workspace: $HOME` was later reported as another session's bootstrap
# state (see WIP/9-2-26/cursor-remediation/TECH_DEBT.md). Refuse it for every
# surface — the caller must pass the repository root it actually operates on.
_ws_real="$(cd "$WORKSPACE" 2>/dev/null && pwd -P || printf '%s' "$WORKSPACE")"
_home_real="$(cd "$HOME" 2>/dev/null && pwd -P || printf '%s' "$HOME")"
if [ "$_ws_real" = "$_home_real" ]; then
  warn "refusing --workspace \$HOME ($WORKSPACE) — a home-directory workspace writes receipts no session owns; pass a repository root"
  exit 1
fi
say "agent bootstrap: surface=$SURFACE governance=$GOV_DIR workspace=$WORKSPACE"

DEGRADED=0
#: Publish-path diagnostic: ENFORCED | NOT_ENFORCED | PROBE_ERROR (F-09).
PUBLISH_PATH_STATE="PROBE_ERROR"

# Resolve the executing bootstrap owner independently of the governance input.
# A known mixed revision is unsafe even before provisioning: do not mutate either
# clone. A copied/unversioned source is UNKNOWN, never borrowed from governance.
_exact_root_git_sha() {
  local root top tracked_path="${2:-}"
  root="$(cd "$1" 2>/dev/null && pwd -P)" || return 1
  top="$(git -C "$root" rev-parse --show-toplevel 2>/dev/null)" || return 1
  top="$(cd "$top" 2>/dev/null && pwd -P)" || return 1
  [ "$top" = "$root" ] || return 1
  if [ -n "$tracked_path" ]; then
    git -C "$root" ls-files --error-unmatch -- "$tracked_path" >/dev/null 2>&1 || return 1
  fi
  git -C "$root" rev-parse HEAD 2>/dev/null
}
SOURCE_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd -P)"
SOURCE_FILE="$(cd "$SCRIPT_DIR" && pwd -P)/$(basename "${BASH_SOURCE[0]}")"
SOURCE_SHA="UNKNOWN"
if [ "$SOURCE_FILE" = "$SOURCE_ROOT/ops/scripts/bootstrap_agent_environment.sh" ] \
   && [ ! -L "$SOURCE_FILE" ]; then
  SOURCE_SHA="$(_exact_root_git_sha "$SOURCE_ROOT" ops/scripts/bootstrap_agent_environment.sh)" \
    || SOURCE_SHA="UNKNOWN"
fi
GOVERNANCE_SHA="$(_exact_root_git_sha "$GOV_DIR")" || GOVERNANCE_SHA="UNKNOWN"
SOURCE_SHA="${SOURCE_SHA:-UNKNOWN}"
GOVERNANCE_SHA="${GOVERNANCE_SHA:-UNKNOWN}"
if [ "$SOURCE_SHA" != "UNKNOWN" ] && [ "$GOVERNANCE_SHA" != "UNKNOWN" ] \
   && [ "$SOURCE_SHA" != "$GOVERNANCE_SHA" ]; then
  warn "REVISION_MISMATCH: bootstrap source and governance differ — refusing before apply mutations"
  exit 1
fi
if [ "$SOURCE_SHA" = "UNKNOWN" ] || [ "$GOVERNANCE_SHA" = "UNKNOWN" ]; then
  warn "source/governance revision UNKNOWN — readiness remains DEGRADED"
  DEGRADED=$((DEGRADED + 1))
fi

# --- 1) Locked toolchain ----------------------------------------------------
# uv.lock is the SSOT for interpreter and dependency versions;
# ensure_uv_environment.sh is the wrapper that applies it, fingerprint-cached so
# a re-run is a no-op. It yields $GOV_DIR/.venv/bin/python3 — the interpreter
# ops/graphiti, ops/autonomy and the memory bridges already resolve to. Without
# it those imports fall back to whatever system python3 exists, memory gates
# cannot load, and governed writes are denied. Never install a pin by name here.
log "Locked governance toolchain (uv.lock)"
# Before the first sync: the hosted image's uv is older than some repositories require
# (l9-state needs ==0.13.8). Hosted containers only; it no-ops everywhere else, and a failure
# keeps the uv that is there.
UV_PIN_INSTALLER="$GOV_DIR/ops/scripts/install_pinned_uv.py"
if [ -f "$UV_PIN_INSTALLER" ] && [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  uv_pin_args=()
  [ "$CHECK" = "1" ] && uv_pin_args=(--check)
  python3 "$UV_PIN_INSTALLER" "${uv_pin_args[@]}" >&2 || {
    warn "pinned uv not in place — repositories requiring it stay unprovisioned"
    DEGRADED=$((DEGRADED + 1))
  }
fi
if ! command -v uv >/dev/null 2>&1 && [ "$CHECK" != "1" ]; then
  say "uv not present — installing from PyPI (no new network host required)"
  python3 -m pip install --quiet uv 2>/dev/null || pip install --quiet uv 2>/dev/null \
    || warn "could not install uv — allowlist pypi.org"
fi
if command -v uv >/dev/null 2>&1; then
  ENSURE="$GOV_DIR/ops/scripts/ensure_uv_environment.sh"
  if [ -f "$ENSURE" ]; then
    if [ "$CHECK" = "1" ]; then
      bash "$ENSURE" "$GOV_DIR" check >&2 || {
        warn "locked environment out of sync with uv.lock"
        DEGRADED=$((DEGRADED + 1))
      }
    else
      bash "$ENSURE" "$GOV_DIR" apply >&2 || {
        warn "uv sync --locked failed — governed writes will be denied"
        DEGRADED=$((DEGRADED + 1))
      }
    fi
  else
    warn "missing ops/scripts/ensure_uv_environment.sh"
    DEGRADED=$((DEGRADED + 1))
  fi
else
  warn "uv unavailable — cannot apply uv.lock; gates will run degraded"
  DEGRADED=$((DEGRADED + 1))
fi

# The locked interpreter is verified, not assumed. This used to fall through to
# whatever system python3 existed with no warning — on the audited runtime that
# was 3.11.15 against a .python-version pin of 3.12, and the .venv was absent
# entirely, so every hook's interpreter guard tripped in silence (B-03, B-22).
GOV_PY="$GOV_DIR/.venv/bin/python3"
[ -x "$GOV_PY" ] || GOV_PY="$GOV_DIR/.venv/bin/python"
if [ ! -x "$GOV_PY" ]; then
  warn "locked interpreter ABSENT under $GOV_DIR/.venv — every governed gate will fail closed"
  warn "  repair: uv sync --locked in $GOV_DIR (needs pypi.org and astral.sh egress)"
  exit 1
fi
if ! "$GOV_PY" -B -I -c '
import sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
pin = (root / ".python-version").read_text().strip()
pinned = tuple(int(part) for part in pin.split("."))
assert 2 <= len(pinned) <= 3, "invalid Python pin"
assert Path(sys.prefix).resolve() == (root / ".venv").resolve(), "wrong venv prefix"
assert sys.prefix != sys.base_prefix, "not a virtual environment"
assert tuple(sys.version_info[:len(pinned)]) == pinned, "wrong pinned Python version"
import pydantic, yaml
' "$GOV_DIR" 2>/dev/null; then
  warn "locked .venv prefix/version/pydantic/yaml verification failed — fail-closed before consumers"
  _declared_pin="$(head -n 1 "$GOV_DIR/.python-version" 2>/dev/null)" || _declared_pin="UNKNOWN"
  [[ "$_declared_pin" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]] || _declared_pin="UNKNOWN"
  warn "  declared Python pin: $_declared_pin; repair: uv sync --locked in $GOV_DIR (needs pypi.org and astral.sh egress)"
  exit 1
fi
say "locked interpreter: $GOV_PY ($("$GOV_PY" -B -I --version 2>&1))"
"$GOV_PY" -B -I -c 'import jsonschema' 2>/dev/null \
  && say "gates importable: pydantic + pyyaml + jsonschema (locked env)" \
  || { warn "jsonschema import FAILING — governed writes will be denied"
       DEGRADED=$((DEGRADED + 1)); }

# --- 2) Canonical checker toolchain -----------------------------------------
# No surface reimplements a check. ops/scripts/run_pr_security.sh owns
# gitleaks/bandit/semgrep/pip-audit policy; we only guarantee the binaries it
# reaches for exist. Its policy is to SKIP a checker whose binary is absent,
# which reads as a pass — so provision here and report what is still missing.
log "Canonical checker toolchain"
if ! command -v uvx >/dev/null 2>&1 && ! command -v uv >/dev/null 2>&1; then
  warn "neither uvx nor uv on PATH — bandit/semgrep/pip-audit will SKIP"
  DEGRADED=$((DEGRADED + 1))
fi

# gh and gitleaks at Core's locked versions (#1389). Core owns the pins
# (l9-ci-core #438 binary locks, vendored byte for byte with a source record);
# ops/scripts/core_binary_lock.py installs only an asset whose sha256 is the
# lock's, refuses a mismatch with nothing installed, and keeps a verified asset
# cached, so the cached cloud environment downloads once and later sessions
# install offline. A binary on PATH at any other version is not accepted. The
# lock-managed bin dir goes first on PATH so it shadows an image-provided copy.
CBL="$GOV_DIR/ops/scripts/core_binary_lock.py"
cbl_bin="$HOME/.local/bin"
case ":$PATH:" in *":$cbl_bin:"*) : ;; *) PATH="$cbl_bin:$PATH"; export PATH ;; esac
if [ -f "$CBL" ]; then
  for cbl_tool in gitleaks gh; do
    if cbl_ok=$("$GOV_PY" -B "$CBL" check "$cbl_tool" 2>&1); then
      say "${cbl_ok#OK: }"
      continue
    fi
    if [ "$CHECK" != "1" ]; then
      say "installing $cbl_tool from Core's binary lock (digest-verified)"
      if cbl_out=$("$GOV_PY" -B "$CBL" install "$cbl_tool" 2>&1); then
        say "$(printf '%s\n' "$cbl_out" | tail -n 1 | sed 's/^OK: //')"
        continue
      fi
      warn "$cbl_tool NOT installed from Core's lock: ${cbl_out#ERROR: }"
    else
      warn "${cbl_ok#ERROR: }"
    fi
    [ "$cbl_tool" = gitleaks ] && warn "  the canonical gate will SKIP secret scanning (reported, not hidden)"
    DEGRADED=$((DEGRADED + 1))
  done
elif command -v gitleaks >/dev/null 2>&1; then
  warn "core_binary_lock.py missing — gitleaks present but its Core lock cannot be verified"
else
  warn "gitleaks ABSENT — the canonical gate will SKIP secret scanning (reported, not hidden)"
  DEGRADED=$((DEGRADED + 1))
fi

# l9-semantic-compiler at the consumer pin (#931). The pin is the producer revision
# every committed bundle lock records (ops/scripts/semantic_compiler_pin.py); nothing
# here writes or chooses one. The compiler repository is private, so the source is a
# session-attached checkout of Quantum-L9/l9-semantic-compiler-engine (beside the
# workspace, inside it, or L9_SEMANTIC_COMPILER_SRC). An absent compiler with no
# source is reported, not counted: most sessions never produce a projection bundle.
# An install that fails, or a compiler that is installed but off the pin, is DEGRADED.
SC_PIN="$GOV_DIR/ops/scripts/semantic_compiler_pin.py"
if [ -f "$SC_PIN" ]; then
  if sc_ok=$("$GOV_PY" -B "$SC_PIN" check 2>&1); then
    say "${sc_ok#OK: }"
  else
    sc_src=""
    for sc_try in "${L9_SEMANTIC_COMPILER_SRC:-}" \
      "$(dirname "$WORKSPACE")/l9-semantic-compiler-engine" \
      "$WORKSPACE/l9-semantic-compiler-engine"; do
      [ -n "$sc_try" ] && [ -e "$sc_try/.git" ] && { sc_src="$sc_try"; break; }
    done
    if [ "$CHECK" != "1" ] && [ -n "$sc_src" ]; then
      if sc_out=$("$GOV_PY" -B "$SC_PIN" install --source "$sc_src" 2>&1); then
        say "$(printf '%s\n' "$sc_out" | tail -n 1 | sed 's/^OK: //')"
      else
        warn "l9-semantic-compiler install from $sc_src FAILED: $sc_out"
        DEGRADED=$((DEGRADED + 1))
      fi
    elif printf '%s' "$sc_ok" | grep -q "ABSENT"; then
      say "${sc_ok#ERROR: } — attach Quantum-L9/l9-semantic-compiler-engine to install it"
    else
      warn "l9-semantic-compiler is off the consumer pin: ${sc_ok#ERROR: }"
      DEGRADED=$((DEGRADED + 1))
    fi
  fi
fi

# pre-commit is the CANONICAL_LAW §12 `make pr` gate, on every surface.
# `make pr` is the ONLY sanctioned route to GitHub and ops/scripts/run_pr_precommit.sh
# hard-exits when the binary is absent, so a surface without pre-commit cannot publish
# at all. That makes this the one checker whose absence is never quietly tolerable:
# retry it (activation runs seconds after container boot, before egress is warm),
# report the real installer error instead of discarding it, and count DEGRADED loudly.
#
# CI-008 governance-always: the publish gate binds the GOVERNANCE pre-commit
# config ($GOV_DIR/.pre-commit-config.yaml), not the workspace's own, so
# pre-commit is required whenever the governance config exists — independent of
# whether the consumer workspace ships a .pre-commit-config.yaml. The workspace
# copy is no longer consulted for the gate.
if [ -f "$GOV_DIR/.pre-commit-config.yaml" ]; then
  if ! command -v pre-commit >/dev/null 2>&1 && [ "$CHECK" != "1" ]; then
    say "installing pre-commit (make pr gate)"
    pc_dest="$HOME/.local/bin"
    mkdir -p "$pc_dest"
    case ":$PATH:" in *":$pc_dest:"*) : ;; *) PATH="$pc_dest:$PATH"; export PATH ;; esac
    pc_err=""
    for pc_attempt in 1 2 3; do
      # uv is guaranteed by section 1 and installs into an isolated tool env, which
      # sidesteps PEP 668 externally-managed interpreters; pip --user is the fallback.
      if command -v uv >/dev/null 2>&1 && pc_err="$(uv tool install pre-commit 2>&1)"; then
        break
      fi
      pc_err="$(python3 -m pip install --user pre-commit 2>&1)" && break
      [ "$pc_attempt" = "3" ] || sleep $((pc_attempt * 3))
    done
    hash -r 2>/dev/null || true
  fi
  if command -v pre-commit >/dev/null 2>&1; then
    say "pre-commit: $(pre-commit --version 2>/dev/null | awk '{print $NF}') (make pr gate)"
  else
    warn "pre-commit ABSENT — 'make pr' WILL FAIL, so this surface cannot reach GitHub at all"
    warn "  run_pr_precommit.sh hard-exits without it; allowlist pypi.org, then re-run this bootstrap"
    [ -n "${pc_err:-}" ] && warn "  installer said: $(printf '%s' "$pc_err" | tail -3 | tr '\n' ' ')"
    DEGRADED=$((DEGRADED + 1))
  fi
fi

# --- 2.5) Publish-path enforcement (verified, not assumed) ------------------
# Campaign first publish is `make pr`. Remediator publish of an already-open
# PR is `git push` (CANONICAL_LAW §6.2.4). Both the Claude PreToolUse hook
# and the Cursor beforeShellExecution hook resolve the same
# ops/autonomy/local_execution_gate.py via resolve_execution_gate.py.
#
# Two distinct gates can deny a command, and only one of them is this probe:
#
#   PATH rule  (local_execution_gate) — `make push` / MCP writes skip checkers
#   EFFECT     (git_guardrails)       — force-push / hard-reset / etc.
#   PHASE gate (l4_local)             — `make pr` before authorize-release
#
# `git push` is workflow-exempt. Probing it for a path-rule deny reports
# NOT_ENFORCED on a healthy remediator surface. Probe `make push` instead.
log "Publish-path enforcement"
GATE="$GOV_DIR/ops/autonomy/local_execution_gate.py"
if [ -f "$GATE" ]; then
  # Three states, never two. The old probe read "no deny text" as ALLOW, so a
  # crashed probe was indistinguishable from a disabled gate and reported the
  # gate OFF while it was on (F-09). Absence of a denial is not permission.
  #
  #   DENY        gate returned a valid denial       -> ENFORCED
  #   ALLOW       gate returned cleanly, no denial   -> NOT_ENFORCED
  #   PROBE_ERROR probe could not reach a verdict    -> PROBE_ERROR (never ALLOW)
  #
  # The synthetic event carries `cwd`, because the gate resolves a workspace
  # before evaluating policy. Without it the gate falls back to process cwd and
  # a non-repository cwd made every probe crash — the probe was accidentally
  # testing malformed-input handling instead of policy (F-09/§10).
  _gate_probe() {
    _gp_out=""
    _gp_rc=0
    _gp_out="$(
      if [ "$CHECK" = "1" ]; then
        # The full CLI can record L4 breakglass even for a synthetic event.
        # Invoke only the existing stateless path rule, not host enforcement.
        "$GOV_PY" -B -I -c '
import json, sys
sys.path.insert(0, sys.argv[1])
from local_execution_gate import publish_path_workflow_deny
reason = publish_path_workflow_deny(sys.argv[2])
if reason is not None:
    print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": reason}))
' "$(dirname "$GATE")" "$1" 2>/dev/null
      else
        printf '{"tool_name":"Bash","tool_input":{"command":"%s"},"cwd":"%s"}' "$1" "$WORKSPACE" \
          | "$GOV_PY" -B "$GATE" claude 2>/dev/null
      fi
    )" || _gp_rc=$?

    if [ "$_gp_rc" -ne 0 ]; then
      printf 'PROBE_ERROR:gate exited %s\n' "$_gp_rc"
      return 0
    fi
    if [ -z "$_gp_out" ]; then
      # Clean exit, no payload: the gate's documented "allowed" encoding.
      printf 'ALLOW:\n'
      return 0
    fi
    case "$_gp_out" in
      *'"permissionDecision"'*'"deny"'*)
        printf 'DENY:%s\n' "$(printf '%s' "$_gp_out" \
          | grep -o '"permissionDecisionReason": *"[^"]*"' | head -1)"
        ;;
      *)
        printf 'PROBE_ERROR:gate returned a response with no decision\n'
        ;;
    esac
  }

  # ops/autonomy/local_execution_gate.py — the path-rule denial marker.
  PATH_RULE_MARKER='Publish path'
  [ "$CHECK" != "1" ] || say "publish-path check: path-rule-only diagnostic; NOT host enforcement verification"
  raw_probe="$(_gate_probe 'make push')"
  make_probe="$(_gate_probe 'make pr')"
  raw_state="${raw_probe%%:*}"
  make_state="${make_probe%%:*}"

  # A probe failure on EITHER call means the diagnostic is unusable. Reporting
  # ENFORCED or NOT_ENFORCED from it would be a fabricated verdict.
  if [ "$raw_state" = "PROBE_ERROR" ] || [ "$make_state" = "PROBE_ERROR" ]; then
    PUBLISH_PATH_STATE="PROBE_ERROR"
    warn "publish path PROBE_ERROR: the enforcement self-test could not reach a verdict"
    [ "$raw_state" = "PROBE_ERROR" ] && warn "  raw push probe: ${raw_probe#PROBE_ERROR:}"
    [ "$make_state" = "PROBE_ERROR" ] && warn "  make pr probe: ${make_probe#PROBE_ERROR:}"
    warn "  this is NOT a statement that the gate is off — enforcement is unverified"
    DEGRADED=$((DEGRADED + 1))
  else
    raw_blocked_by_path=0
    case "$raw_probe" in *"$PATH_RULE_MARKER"*) raw_blocked_by_path=1 ;; esac
    make_blocked_by_path=0
    case "$make_probe" in *"$PATH_RULE_MARKER"*) make_blocked_by_path=1 ;; esac

    if [ "$raw_blocked_by_path" = "1" ] && [ "$make_blocked_by_path" = "0" ]; then
      PUBLISH_PATH_STATE="ENFORCED"
      if [ "$make_state" = "DENY" ]; then
        say "publish path ENFORCED: 'make push' denied; 'make pr' is the campaign open route"
        say "  (currently phase-gated by L4 until authorize-release — expected, not a fault)"
      else
        say "publish path ENFORCED: 'make push' denied, 'make pr' allowed"
      fi
    else
      PUBLISH_PATH_STATE="NOT_ENFORCED"
      if [ "$raw_blocked_by_path" = "0" ]; then
        warn "publish path NOT ENFORCED: 'make push' is not denied by the path rule"
        warn "  agents on surface '$SURFACE' could skip the Makefile checkers"
      fi
      if [ "$make_blocked_by_path" = "1" ]; then
        warn "publish path BROKEN: 'make pr' is denied by the path rule itself"
        warn "  the only sanctioned route to GitHub is closed on surface '$SURFACE'"
      fi
      DEGRADED=$((DEGRADED + 1))
    fi
  fi
  say "publish_path_gate=$PUBLISH_PATH_STATE"
  if [ -n "${L9_PUBLISH_PATH_OVERRIDE:-}" ]; then
    warn "L9_PUBLISH_PATH_OVERRIDE is set — publish-path enforcement is BYPASSED"
    warn "  this is a human/ops breakglass; it must not be set in a surface environment"
  fi
else
  PUBLISH_PATH_STATE="PROBE_ERROR"
  warn "missing ops/autonomy/local_execution_gate.py — publish path UNVERIFIABLE"
  say "publish_path_gate=$PUBLISH_PATH_STATE"
  DEGRADED=$((DEGRADED + 1))
fi

# --- 3) SessionStart secrets plane ------------------------------------------
# One owner. The capability broker stays retired. Values are never exported.
# This is not a Makefile ceremony (no secrets-bind target). No AWS step exists.
# Always use the governance owner whose provenance was checked above, never a
# workspace copy. Receipt path is required --receipt-out (cwd may be $GOV_DIR).
log "SessionStart secrets plane"
SECRETS_RECEIPT="$WORKSPACE/.l9/session/secrets-plane.json"
if [ "$CHECK" != "1" ]; then
  rm -f "$SECRETS_RECEIPT"
fi
SECRETS_PY=""
if [ -f "$GOV_DIR/ops/secrets/session_start_secrets.py" ]; then
  SECRETS_PY="$GOV_DIR/ops/secrets/session_start_secrets.py"
fi
if [ "$CHECK" = "1" ]; then
  # Presence is configuration shape only. Do not login, bind, seed, write or
  # remove a receipt, and never promote a cached ready receipt to auth proof.
  if [ -n "${L9_INFISICAL_CLIENT_ID:-}" ] && [ -n "${L9_INFISICAL_CLIENT_SECRET:-}" ]; then
    say "secrets plane: machine identity configuration present (shape only)"
  else
    say "secrets plane: machine identity configuration absent/incomplete (shape only)"
  fi
  warn "secrets plane: observed auth UNKNOWN in observational check (cached receipts are not proof)"
  DEGRADED=$((DEGRADED + 1))
elif [ -n "$SECRETS_PY" ]; then
  say "secrets plane: session_start_secrets.py"
  mkdir -p "$(dirname "$SECRETS_RECEIPT")"
  # Infisical is the only secret plane and every surface binds it through its
  # machine identity (L9_INFISICAL_CLIENT_ID + L9_INFISICAL_CLIENT_SECRET, or an
  # operator's ~/.infisical/l9-machine.json). No surface is exempt: a missing or
  # refused identity exits 1 and the reporter shows ### FAILED with the fix.
  if "$GOV_PY" "$SECRETS_PY" --receipt-out "$SECRETS_RECEIPT" >&2; then
    say "secrets plane: Infisical machine identity logged in"
  else
    warn "session_start_secrets failed — reporter will show ### FAILED"
    DEGRADED=$((DEGRADED + 1))
  fi
else
  warn "missing ops/secrets/session_start_secrets.py"
  DEGRADED=$((DEGRADED + 1))
fi

# A surface that still carries raw downstream secrets has not been migrated.
# Report it loudly here: this is the check that would have caught the old
# posture, and it must fail visibly rather than be quietly tolerated.
# The platform injects the literal string `proxy-injected` for credentials it
# proxies on the session's behalf (GH_TOKEN, and on some runtimes the AWS names
# too). That sentinel is the ABSENCE of credential material, not the presence of
# it — `gh api user` succeeds through the proxy while the variable holds no
# secret. Counting it as a leak produces a false DEGRADED, which is the same
# class of lie as a false READY and just as expensive to chase. setup.sh already
# made this exact carve-out for GH_TOKEN; the other names never got it.
PROXY_SENTINEL="proxy-injected"
# L9_INFISICAL_CLIENT_SECRET is deliberately NOT in this list: it is the one
# sanctioned bootstrap secret (the surface's Infisical machine identity), the
# only credential a surface holds. Every other secret is bound from Infisical.
for leaked in SONAR_TOKEN SONARCLOUD_TOKEN SEMGREP_APP_TOKEN INFISICAL_CLIENT_SECRET \
              INFISICAL_TOKEN INFISICAL_PASSWORD GRAPHITI_MCP_TOKEN AWS_SECRET_ACCESS_KEY \
              AWS_ACCESS_KEY_ID; do
  leaked_value="${!leaked:-}"
  [ -n "$leaked_value" ] || continue
  if [ "$leaked_value" = "$PROXY_SENTINEL" ]; then
    say "$leaked holds the platform proxy sentinel (no credential material) — not a leak"
    continue
  fi
  warn "$leaked is present in this model-controlled surface — PROHIBITED (contract S2/S3)"
  warn "  remove it from the surface environment; capabilities replace it"
  DEGRADED=$((DEGRADED + 1))
done

# --- 4) Repository-scoped identity ------------------------------------------
# An agent environment is reused across consumer repositories, so anything that
# names ONE repository is resolved from the active workspace and cleared when
# that workspace does not declare it. Credentials are environment-level;
# identities are not.
log "Repository-scoped identity"
for pinned in L9_MEMORY_NAMESPACE_REQUEST GRAPHITI_GROUP_ID; do
  if [ -n "${!pinned:-}" ]; then
    warn "$pinned='${!pinned}' is set — it outranks repo-aware"
    warn "  resolution for every repository. Remove it from the surface environment."
  fi
done
# The namespace context (ops/memory/namespace_context.py) is the sole identity
# producer since stage C2; it hints, memory authorizes. No provider is called.
# A namespace identifies a REPOSITORY. A cloud container root holds several
# checkouts side by side and is correctly ambiguous for ONE write hint, so it is
# resolved per repository root with the same selector, cap and predicate the
# SessionStart prefetch hydrates under (resolve_workspace_namespaces).
NAMESPACE_REPORT=$(cd "$WORKSPACE" && PYTHONPATH="$GOV_DIR${PYTHONPATH:+:$PYTHONPATH}" "$GOV_PY" -c '
import sys
from pathlib import Path
from ops.memory.namespace_context import resolve_namespace_context, resolve_workspace_namespaces
ws = Path(sys.argv[1])
found = resolve_workspace_namespaces(ws)
if not found.multi_repo:
    c = resolve_namespace_context(ws)
    print("single\t" + (c.write_namespace_hint or "") + "\t" + c.method)
else:
    names = ", ".join(ns for _, ns in found.namespaces)
    excluded = ", ".join(f"{Path(p).name} ({why})" for p, why in found.excluded)
    print(f"multi\t{names}\t{len(found.namespaces)}\t{excluded}")
' "$WORKSPACE" 2>/dev/null)
NS_KIND=$(printf '%s' "$NAMESPACE_REPORT" | cut -f1)
if [ "$NS_KIND" = "multi" ]; then
  NS_NAMES=$(printf '%s' "$NAMESPACE_REPORT" | cut -f2)
  NS_COUNT=$(printf '%s' "$NAMESPACE_REPORT" | cut -f3)
  NS_EXCLUDED=$(printf '%s' "$NAMESPACE_REPORT" | cut -f4)
  say "memory namespaces for multi-repo workspace $WORKSPACE ($NS_COUNT, one per repository): $NS_NAMES"
  if [ -n "$NS_EXCLUDED" ]; then say "  not in scope this session: $NS_EXCLUDED"; fi
  say "  writes name one repository: --group-id <namespace> or run from that checkout"
else
  GROUP_RESOLVED=$(printf '%s' "$NAMESPACE_REPORT" | cut -f2)
  GROUP_METHOD=$(printf '%s' "$NAMESPACE_REPORT" | cut -f3)
  if [ -n "$GROUP_RESOLVED" ]; then
    say "memory namespace hint for this workspace: $GROUP_RESOLVED (via ${GROUP_METHOD:-unknown})"
  else
    warn "memory namespace unresolved for $WORKSPACE — memory hydrate/close will report NAMESPACE_UNRESOLVED"
  fi
fi

# Sonar project identity. The canonical consumer
# (skills/l9-pr-remediation/scripts/sonar_fetch.py) takes --project/--organization
# as required arguments, so nothing should inherit these from the environment.
if [ -f "$WORKSPACE/sonar-project.properties" ]; then
  sonar_key=$(sed -n 's/^sonar\.projectKey=//p' "$WORKSPACE/sonar-project.properties" | head -1)
  sonar_org=$(sed -n 's/^sonar\.organization=//p' "$WORKSPACE/sonar-project.properties" | head -1)
  if [ -n "${SONAR_PROJECT_KEY:-}" ] && [ -n "$sonar_key" ] && [ "$SONAR_PROJECT_KEY" != "$sonar_key" ]; then
    warn "inherited SONAR_PROJECT_KEY='$SONAR_PROJECT_KEY' replaced by workspace value '$sonar_key'"
  fi
  export SONAR_PROJECT_KEY="$sonar_key" SONAR_ORG_KEY="$sonar_org"
  say "sonar identity from workspace: project=${sonar_key:-<none>} org=${sonar_org:-<none>}"
else
  if [ -n "${SONAR_PROJECT_KEY:-}" ] || [ -n "${SONAR_ORG_KEY:-}" ]; then
    warn "clearing inherited Sonar identity (project='${SONAR_PROJECT_KEY:-}' org='${SONAR_ORG_KEY:-}')"
    warn "  — this workspace declares no sonar-project.properties"
  fi
  unset SONAR_PROJECT_KEY SONAR_ORG_KEY
  say "sonar identity: none (workspace declares no sonar-project.properties)"
fi

# --- 5) Shared local git excludes -------------------------------------------
# Option B (Cursor-Governance#281): session-injected paths go in
# .git/info/exclude (local, uncommitted). Never mutate a consumer's tracked
# .gitignore (Option A). Claude generated mirrors belong HERE so every
# surface — not only Claude install.sh — hides them. A blanket `.claude/`
# is forbidden; see ops/scripts/lib/session_git_excludes.sh.
# shellcheck source=lib/session_git_excludes.sh
source "$SCRIPT_DIR/lib/session_git_excludes.sh"
# shellcheck source=lib/git_remote_head.sh
source "$SCRIPT_DIR/lib/git_remote_head.sh"
if [ "$CHECK" != "1" ] && git -C "$WORKSPACE" rev-parse --git-dir >/dev/null 2>&1; then
  log "Shared local git excludes"
  if apply_session_git_excludes "$WORKSPACE"; then
    say "excluded shared + Claude-mirror activation artifacts via $(session_exclude_file "$WORKSPACE") (local, uncommitted)"
  else
    warn "could not write session git excludes for $WORKSPACE"
  fi

  # Stale remote-tracking refs make every "unpushed commits" count wrong, in
  # both directions. A branch deleted upstream on merge leaves refs/remotes/
  # origin/<branch> behind, so a checker that resolves origin/$current_branch
  # finds a dead ref and counts <last-pushed-tip>..HEAD -- every commit that
  # landed on main since the merge, reported as this branch's unpushed work.
  # Measured: 16 reported where 2 were real.
  #
  # Pruning alone converts that overcount into silence: the fallback is
  # origin/HEAD, which a fetch-only checkout never sets, so rev-list fails and
  # the count reads 0 with genuinely unpushed commits in the tree. A false
  # negative on a real condition is worse than an inflated one, so the two
  # halves ship together and neither is optional.
  #
  # Both are fail-soft: they need the remote, and a session with no network is
  # not a reason to abort activation.
  if git -C "$WORKSPACE" remote get-url origin >/dev/null 2>&1; then
    if git -C "$WORKSPACE" remote prune origin >/dev/null 2>&1; then
      say "pruned remote-tracking refs for branches deleted upstream"
    else
      warn "could not prune stale remote-tracking refs (remote unreachable) — unpushed counts may overcount"
    fi
    if git -C "$WORKSPACE" symbolic-ref --quiet refs/remotes/origin/HEAD >/dev/null 2>&1; then
      say "origin/HEAD -> $(git -C "$WORKSPACE" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)"
    elif bind_origin_head "$WORKSPACE"; then
      say "set origin/HEAD -> $(git -C "$WORKSPACE" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)"
    else
      warn "origin/HEAD unset and could not be resolved ($GIT_REMOTE_HEAD_ERROR) — a deleted branch leaves unpushed counts unreportable"
    fi
  fi
fi

# --- 6) Readiness preflight (report only; never blocks) ---------------------
log "Readiness preflight"

if [ "${USER_ID:-}" = "cursor_agent" ] && [ "$SURFACE" != "cursor" ]; then
  warn "memory identity 'cursor_agent' is reserved — surface '$SURFACE' must use its own USER_ID"
fi
for retired in L9_MEMORY_HTTP_URL L9_MEMORY_CLIENT_TOKEN L9_MEMORY_HTTP_TOKEN; do
  [ -n "${!retired:-}" ] && warn "$retired set — retired ADR-0006 side door; remove it"
done
# Memory front door. A provider bearer or URL in this process is a contract
# violation since stage C9: memory is the canonical l9-graphite-memory
# control plane, bound per checkout, and its runtime resolves its own
# credentials (memory ADR-016) — not a capability broker (retired
# 2026-08-29, never shipped) and not a provider URL this surface reaches.
if [ -n "${GRAPHITI_MCP_TOKEN:-}" ]; then
  warn "GRAPHITI_MCP_TOKEN present in a model-controlled surface — PROHIBITED (contract S3)"
  warn "  remove it; memory is the bound control-plane runtime (ops/memory), never a bearer here"
elif [ -n "${GRAPHITI_MCP_URL:-}" ]; then
  warn "GRAPHITI_MCP_URL present — retired provider transport (stage C9); remove it from the surface environment"
else
  say "memory front door: canonical control plane (l9-graphite-memory; no provider URL or bearer in this process)"
fi

for kernel in "Recursive Alignment.md" "Validate & Repair.md"; do
  [ -f "$GOV_DIR/kernels/$kernel" ] || warn "missing required L4 kernel: kernels/$kernel"
done

# L4 phase is read-only here: never begin a phase or authorize a release from a
# bootstrap. Mid-execution push/PR stay denied until kernels are recorded.
if [ -f "$GOV_DIR/ops/autonomy/l4_local.py" ] && git -C "$WORKSPACE" rev-parse --git-dir >/dev/null 2>&1; then
  # Both of these print their own report on stdout — l4_local emits a whole JSON
  # document, which would make the chain's stdout TWO JSON documents and break
  # the renderer just as surely as a warning line would (F-08). Neither is a
  # machine result for this chain, so both go to stderr.
  ( cd "$WORKSPACE" && "$GOV_PY" "$GOV_DIR/ops/autonomy/l4_local.py" status >&2 2>/dev/null ) \
    || say "L4 phase: not begun (push/PR denied until authorize-release)"
  if [ "$CHECK" != "1" ] && [ -f "$GOV_DIR/ops/scripts/scratch_hold.py" ]; then
    ( cd "$WORKSPACE" && "$GOV_PY" "$GOV_DIR/ops/scripts/scratch_hold.py" restore --all \
        >&2 2>/dev/null ) || true
  fi
fi

# Exit code contract (three states, not two):
#
#   0  every component satisfied            -> "Agent environment ready"
#   6  session usable, components degraded  -> never the ready banner
#   1  arguments invalid, or the locked venv cannot import the gate modules
#
# 6 exists so a usable session with real degradations (leaked secrets, missing
# jsonschema, broken publish-path probe) is machine-detectable without being
# mistaken for a hard failure. The retired capability broker is not one of
# those degradations.
# Runtime readiness receipt — last-write-wins; never prints secret values.
if [ "$CHECK" != "1" ] && [ -f "$GOV_DIR/ops/scripts/write_runtime_readiness_receipt.py" ]; then
  "$GOV_PY" "$GOV_DIR/ops/scripts/write_runtime_readiness_receipt.py" \
    --surface "$SURFACE" \
    --workspace "$WORKSPACE" \
    --governance "$GOV_DIR" \
    --governance-revision "$GOVERNANCE_SHA" \
    --runtime-script-revision "$SOURCE_SHA" \
    --degraded-count "$DEGRADED" \
    >/dev/null 2>&1 || {
      warn "runtime readiness receipt write failed"
      DEGRADED=$((DEGRADED + 1))
    }
fi
BOOTSTRAP_EXIT=0
if [ "$DEGRADED" -gt 0 ]; then
  warn "agent bootstrap completed with $DEGRADED degraded component(s) on surface '$SURFACE'"
  BOOTSTRAP_EXIT=6
elif [ "$CHECK" != "1" ]; then
  log "Agent environment ready — surface=$SURFACE governance=$GOV_DIR"
fi
exit "$BOOTSTRAP_EXIT"
