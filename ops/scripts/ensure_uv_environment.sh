#!/usr/bin/env bash
# Synchronize the locked governance environment only when its input fingerprint changes.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT_PATH="$SCRIPT_DIR/$(basename "$0")"
GOV_ROOT="${1:-$(cd "$SCRIPT_DIR/../.." && pwd)}"
STATE_FILE="$GOV_ROOT/.venv/.l9-uv-fingerprint"
MODE="${2:-apply}"

# Writer side of the venv readiness contract; the reader is
# ops/memory/venv_ready.py and names the same two paths.
#
# Claude Code starts every SessionStart hook at once, with no ordering. One
# hook ran this script (uv sync + the seal's force-reinstall of
# l9_graphite_memory) while another spawned l9-memory from the same .venv; the
# runtime imported a half-replaced package and died with ModuleNotFoundError
# (2026-09-24, 23:48:55Z hydrate vs 23:48:57Z reinstall). So:
#   LOCK_FILE    held EXCLUSIVE for the whole mutation; readers take it SHARED
#                and wait, so neither side runs under the other.
#   IN_PROGRESS  written before the mutation, removed only once the result is
#                verified importable. Present with the lock free means the
#                install died part-way: readers refuse it and the next apply
#                re-synchronizes from scratch.
#
# UV_STATE_DIR holds the lock, the marker and the detached run's logs. It is
# $GOV_ROOT/.l9 unless L9_UV_ENV_STATE_DIR names another (absolute) directory,
# so a run whose governance clone is mounted read-only keeps this state
# elsewhere; every reader resolves the same variable with the same default
# (ops/scripts/lib/venv_ready.sh, ops/memory/venv_ready.py,
# ops/memory/environment_heal.py, ops/scripts/uv_environment_lock.py).
# $PROTECTED below stays under $GOV_ROOT/.l9: it is only read here.
UV_STATE_DIR="${L9_UV_ENV_STATE_DIR:-$GOV_ROOT/.l9}"
case "$UV_STATE_DIR" in
  /*) ;;
  *)
    echo "UV: L9_UV_ENV_STATE_DIR must be an absolute path, got '$UV_STATE_DIR'" >&2
    exit 2
    ;;
esac
LOCK_FILE="$UV_STATE_DIR/uv-environment.lock"
IN_PROGRESS="$UV_STATE_DIR/uv-environment.installing"

if ! command -v uv >/dev/null 2>&1; then
  echo "UV: unavailable; locked governance environment not activated" >&2
  exit 2
fi
if [ ! -f "$GOV_ROOT/pyproject.toml" ] || [ ! -f "$GOV_ROOT/uv.lock" ]; then
  echo "UV: pyproject.toml or uv.lock missing under $GOV_ROOT" >&2
  exit 2
fi

# A protected root is verified, never mutated. Each running test session
# registers its controller pid as a file in $PROTECTED inside the checkout it
# executes from: tests drive the real installer, SessionStart hook and
# ensure_gov_python.sh against that checkout (directly, or through a temp HOME
# whose .cursor-governance links to it), and each of them reached `apply` on the
# .venv the other xdist workers were running from. The cached path still took
# the lock and wrote $IN_PROGRESS, so memory readers refused the venv
# (`L9_MEMORY_INTERPRETER unbound`); a sync that asked for a different
# interpreter rebuilt it, and workers died on a missing .venv/bin/python3.
# Files, not an environment variable: those tests scrub their child
# environments. One per session, so overlapping sessions never lift each
# other's protection; a registration whose pid is no longer alive is ignored.
PROTECTED="$GOV_ROOT/.l9/uv-environment.protected.d"
if [ "$MODE" != "check" ] && [ -d "$PROTECTED" ]; then
  for _entry in "$PROTECTED"/*; do
    _holder="${_entry##*/}"
    case "$_holder" in ''|*[!0-9]*) continue ;; esac
    if kill -0 "$_holder" 2>/dev/null; then
      echo "UV: $GOV_ROOT is protected by a running test session (pid $_holder); verifying without mutation" >&2
      MODE=check
      break
    fi
  done
fi

# One interpreter predicate for the whole script: the cached-environment guard,
# the post-sync check and the seal all name this binary. A venv that ships only
# a python3 shim (no python alias) passes the guard and must seal with it too.
VENV_PYTHON="$GOV_ROOT/.venv/bin/python3"
[ -x "$VENV_PYTHON" ] || VENV_PYTHON="$GOV_ROOT/.venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1

# The architecture the host can actually run wheels for. `uname -m` alone is not
# that answer: under Rosetta it reports the emulated architecture, and the venv
# this script builds would inherit the emulation. hw.optional.arm64 is the
# hardware, so an x86_64 shell on Apple silicon still resolves to arm64.
_host_native_machine() {
  if [ "$(uname -s)" = "Darwin" ] \
     && [ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = "1" ]; then
    printf '%s\n' arm64
  else
    uname -m
  fi
}
HOST_MACHINE="$(_host_native_machine)"

_venv_machine() {
  [ -x "$VENV_PYTHON" ] || return 1
  "$VENV_PYTHON" -B -I -c 'import platform; print(platform.machine())' 2>/dev/null
}

# The interpreter whose identity the fingerprint records: the venv's own, never
# the caller's `python3`. Callers inside the venv (pytest, the gate's reader
# wave) resolve `python3` to .venv/bin (3.12 here) while callers outside it
# resolve the system one (3.11): the same tree then fingerprinted two ways, so
# every crossing between the two ran `uv sync` and the seal's force-reinstall of
# the memory wheel — mid-pytest, under other xdist workers importing it. Before
# the first sync there is no venv, the fallback cannot match any stored value,
# and the post-sync fingerprint is recomputed with the venv interpreter.
_fingerprint_python() {
  if [ -x "$VENV_PYTHON" ]; then
    printf '%s\n' "$VENV_PYTHON"
  else
    printf '%s\n' python3
  fi
}

fingerprint() {
  "$(_fingerprint_python)" -B -I - "$GOV_ROOT" "$(uv --version 2>/dev/null || true)" \
    "$HOST_MACHINE" <<'PY'
import hashlib
import platform
import sys
from pathlib import Path

root = Path(sys.argv[1])
uv_version = sys.argv[2]
host_machine = sys.argv[3]
h = hashlib.sha256()
for name in ("pyproject.toml", "uv.lock"):
    path = root / name
    h.update(name.encode())
    h.update(b"\0")
    h.update(path.read_bytes())
    h.update(b"\0")
for value in (
    platform.python_version(),
    platform.python_implementation(),
    platform.system(),
    platform.machine(),
    host_machine,
    uv_version,
):
    h.update(value.encode())
    h.update(b"\0")
print(h.hexdigest())
PY
}

# Shared probe for the in-progress marker. util-linux flock when that binary
# is on PATH; otherwise the same fcntl.flock the memory reader uses. Missing
# the probe is not treated as a held lock.
_writer_lock_busy() {
  local rc=0
  [ -e "$LOCK_FILE" ] || return 1
  if command -v flock >/dev/null 2>&1; then
    # Filename-form flock opens with O_CREAT. Open the existing file for input
    # instead, in a subshell so the descriptor/lock is released on return.
    if ( exec 9<"$LOCK_FILE" && flock -n -s 9 ) 2>/dev/null; then
      return 1
    fi
    return 0
  fi
  python3 "$SCRIPT_DIR/uv_environment_lock.py" probe-shared --lock "$LOCK_FILE" \
    >/dev/null 2>&1 || rc=$?
  [ "$rc" -eq 1 ]
}

if [ "$MODE" = "check" ] && [ -e "$IN_PROGRESS" ]; then
  # A marker under a HELD lock is an install still running, not a dead one.
  if _writer_lock_busy; then
    echo "UV: install in progress ($LOCK_FILE held); synchronization required" >&2
  else
    echo "UV: previous install did not complete ($IN_PROGRESS); synchronization required" >&2
  fi
  exit 1
fi

# flock rejects a non-numeric timeout with its own exit 64 and no UV: reason.
_lock_wait="${L9_UV_ENV_LOCK_WAIT_S:-600}"
case "$_lock_wait" in
  ''|*[!0-9]*) _lock_wait=600 ;;
esac

# Apply runs under the lock, in its OWN session. A SessionStart hook that
# reaches its deadline tears down its whole process group (the installer's
# run_with_timeout, the governance hook's watchdog); a uv sync or pip
# force-reinstall killed there leaves site-packages half-written. setsid puts
# the mutation outside that group so it always finishes and releases the lock,
# and its output goes to a file, not the caller's pipes, so an outliving
# child can never hold the hook's stdout open. The caller waits for it and
# replays the log; if the caller is killed first, the work completes anyway.
#
# The lock is WAITED FOR here, by the caller, on fd 8, and only then handed to
# the detached child (which inherits fd 8, so the lock outlives the caller).
# Waiting inside the detached child instead let a caller killed mid-wait leave
# an orphan that mutated the venv minutes later, at no one's request.
#
# Linux flock has no writer preference: readers (ops/memory/venv_ready.py)
# overlapping continuously for the whole wait below would starve this writer
# into exit 75. Each reader holds the lock for one memory call, so that takes
# $_lock_wait seconds of back-to-back calls; accepted, and reported if it happens.
_have_util_linux_locking() {
  # Feature probes, not names: busybox ships both without --wait / -E / -w.
  setsid --wait true >/dev/null 2>&1 \
    && flock --version 2>&1 | grep -q 'util-linux'
}
if [ "$MODE" != "check" ] && [ -z "${_L9_UV_ENV_LOCKED:-}" ]; then
  if _have_util_linux_locking && mkdir -p "$UV_STATE_DIR" 2>/dev/null \
     && exec 8>>"$LOCK_FILE"; then
    # A caller killed before it could `rm` its log leaves it; sweep the logs of
    # callers that are gone.
    for _old in "$UV_STATE_DIR"/uv-environment.*.log; do
      [ -e "$_old" ] || continue
      _pid="${_old##*/uv-environment.}"
      _pid="${_pid%.log}"
      case "$_pid" in ''|*[!0-9]*) continue ;; esac
      kill -0 "$_pid" 2>/dev/null || rm -f "$_old"
    done
    if ! flock -w "$_lock_wait" 8; then
      echo "UV: $LOCK_FILE still held after ${_lock_wait}s; another sync owns this environment" >&2
      exit 75
    fi
    _log="$UV_STATE_DIR/uv-environment.$$.log"
    _rc=0
    _L9_UV_ENV_LOCKED=1 setsid --wait \
      bash "$SCRIPT_PATH" "$GOV_ROOT" "$MODE" </dev/null >"$_log" 2>&1 || _rc=$?
    cat "$_log" >&2 2>/dev/null || true
    rm -f "$_log"
    exit "$_rc"
  fi
  # Darwin and any other host without util-linux --wait/--version flock still
  # take this lock. The adapter is process control only: it acquires
  # uv-environment.lock, then re-executes this script in a new session with
  # the fd inherited. There is no unlocked sync.
  _rc=0
  python3 "$SCRIPT_DIR/uv_environment_lock.py" launch \
    --lock "$LOCK_FILE" \
    --wait "$_lock_wait" \
    --log-dir "$UV_STATE_DIR" \
    -- "$SCRIPT_PATH" "$GOV_ROOT" "$MODE" || _rc=$?
  exit "$_rc"
fi

_verify_environment() {
  # The venv is installed only when its interpreter imports what memory needs.
  local probe='import sys'
  if grep -q '^name = "l9-graphite-memory"$' "$GOV_ROOT/uv.lock" 2>/dev/null; then
    probe='import l9_graphite_memory'
  fi
  # -I: the caller's PYTHONPATH / cwd must not lend a broken venv a package.
  if [ -x "$VENV_PYTHON" ] && "$VENV_PYTHON" -B -I -c "$probe" >/dev/null 2>&1; then
    rm -f "$IN_PROGRESS"
    return 0
  fi
  echo "UV: environment verification failed ($probe); $IN_PROGRESS kept so memory refuses this .venv" >&2
  return 1
}

_begin_mutation() {
  mkdir -p "$(dirname "$IN_PROGRESS")"
  printf '%s %s\n' "$$" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$IN_PROGRESS"
}

if [ -e "$IN_PROGRESS" ]; then
  echo "UV: previous install did not complete ($(cat "$IN_PROGRESS" 2>/dev/null)); re-synchronizing" >&2
  rm -f "$STATE_FILE"
fi

# An environment built for another architecture is not this host's environment,
# however complete it looks. uv resolves an interpreter before it resolves
# wheels, and it prefers an active virtual environment -- an activated x86_64
# conda base on Apple silicon -- over its own host-native build. The venv that
# follows has no arm64 wheel for cryptography, so the wheels-only sync below
# fails while `uv sync` without --no-build silently compiles the sdist instead
# and hands back a Rosetta environment. Detect the mismatch and re-synchronize.
_arch_mismatch=""
if [ -x "$VENV_PYTHON" ]; then
  _venv_machine_value="$(_venv_machine || true)"
  if [ -n "$_venv_machine_value" ] && [ "$_venv_machine_value" != "$HOST_MACHINE" ]; then
    _arch_mismatch="$_venv_machine_value"
    echo "UV: .venv interpreter is $_venv_machine_value on a $HOST_MACHINE host; re-synchronizing" >&2
    [ "$MODE" = "check" ] || rm -f "$STATE_FILE"
  fi
fi

expected="$(fingerprint)"
current=""
[ -f "$STATE_FILE" ] && current="$(cat "$STATE_FILE")"

_seal_memory_artifact() {
  # Fail-open, never silent: an offline or unsealed venv stays
  # compatible/unproven rather than taking SessionStart down, and the binder
  # still reports the gap — but the reason is printed, not swallowed. The
  # module bounds its own subprocesses (timeouts, no prompts).
  if [ ! -f "$GOV_ROOT/ops/memory/seal_artifact_provenance.py" ]; then
    return 0
  fi
  local rc=0
  PYTHONPATH="$GOV_ROOT" "$VENV_PYTHON" \
    -m ops.memory.seal_artifact_provenance \
    --root "$GOV_ROOT" --interpreter "$VENV_PYTHON" >&2 || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "UV: memory artifact seal did not complete (rc=$rc); binding stays compatible/unproved" >&2
  fi
  return 0
}

_install_state_client() {
  # The private l9-state client wheel ops/config/state-binding.json pins, installed
  # after the locked sync because no index carries it (Core's release engine
  # publishes a GitHub Release asset only). Idempotent and fail-open, never silent:
  # without it the CTO State backend reports State unavailable, which fails closed.
  if [ ! -f "$GOV_ROOT/ops/scripts/install_state_client.py" ]; then
    return 0
  fi
  local rc=0
  "$VENV_PYTHON" -B "$GOV_ROOT/ops/scripts/install_state_client.py" \
    --interpreter "$VENV_PYTHON" >&2 || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "UV: State client install did not complete (rc=$rc)" >&2
  fi
  return 0
}

# The proof (`check`) must not call an environment applied while the memory
# distribution installed in it is not the release ops/config/memory-binding.json
# pins (#1906). The fingerprint covers pyproject.toml and uv.lock only, so a pin
# moved in the binding alone, or a venv that drifted under an unchanged
# fingerprint, was reported proven while runtime_binding reported it UNBOUND.
# Fail closed: an unreadable binding, an absent distribution or any probe error
# is unproven. Compared only where the lock carries the memory distribution and
# a binding exists; otherwise there is no pin to hold the venv to.
_memory_pin_installed() {
  local binding="$GOV_ROOT/ops/config/memory-binding.json" out="" rc=0
  [ -f "$binding" ] || return 0
  grep -q '^name = "l9-graphite-memory"$' "$GOV_ROOT/uv.lock" 2>/dev/null || return 0
  out="$("$VENV_PYTHON" -B -I - "$binding" 2>&1 <<'PY'
import json
import sys
from importlib import metadata

with open(sys.argv[1], encoding="utf-8") as handle:
    binding = json.load(handle)
name = binding["distribution"]
expected = binding["expected_package_version"]
try:
    installed = metadata.version(name)
except metadata.PackageNotFoundError:
    installed = "absent"
if installed != expected:
    print(f"{name} {installed} installed, binding pins {expected}")
    sys.exit(1)
PY
)" || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "UV: memory pin not applied (${out##*$'\n'}); synchronization required" >&2
    return 1
  fi
  return 0
}

# The same for the Gate SDK, the only package a State call needs: a venv that lost it
# under an unchanged fingerprint was reported cached, so `make venv`, the advice a session
# without it gets, installed nothing.
_gate_sdk_installed() {
  local pin="" found=""
  pin="$(sed -n 's/^ *"constellation-node-sdk==\([^"]*\)".*/\1/p' "$GOV_ROOT/pyproject.toml" 2>/dev/null)"
  [ -n "$pin" ] || return 0
  found="$("$VENV_PYTHON" -B -I -c \
    'from importlib import metadata; print(metadata.version("constellation-node-sdk"))' 2>/dev/null)"
  [ "$found" = "$pin" ] && return 0
  echo "UV: constellation-node-sdk ${found:-absent} installed, pyproject.toml pins $pin; synchronization required" >&2
  return 1
}

# The pin is part of the cache-hit proof itself, not a check-only add-on: in
# `check` a drifted venv falls through to "synchronization required", and in
# `apply` (runtime_binding's environment heal) it re-synchronizes instead of
# being reported cached and left unbound.
if [ "$current" = "$expected" ] && [ -x "$VENV_PYTHON" ] && [ -z "$_arch_mismatch" ] \
   && _memory_pin_installed && _gate_sdk_installed; then
  # Diagnostic, not a machine result: stdout in this chain is the sessionStart
  # JSON payload, so every human-readable line must go to stderr (F-08).
  echo "UV: cached locked environment" >&2
  if [ "$MODE" != "check" ]; then
    # The seal may force-reinstall the memory wheel: a mutation like any other.
    _begin_mutation
    _seal_memory_artifact
    _install_state_client
    _verify_environment
  fi
  exit 0
fi

if [ "$MODE" = "check" ]; then
  echo "UV: environment synchronization required" >&2
  exit 1
fi

_begin_mutation

# uv reuses the project environment it finds, so a mismatched .venv would keep
# its emulated interpreter no matter which one uv is told to prefer. Named
# explicitly, never a glob or an expansion that could be empty (rule 54).
if [ -n "$_arch_mismatch" ] && [ -n "$GOV_ROOT" ] && [ -d "$GOV_ROOT/.venv" ]; then
  rm -rf "$GOV_ROOT/.venv"
fi

# Local machines must get a host-native interpreter explicitly. uv's default
# preference accepts whichever environment is active, which on this fleet is an
# x86_64 conda base; --managed-python selects uv's own host-native build.
# Probed rather than assumed, like the flock/setsid probe above: the floor pin
# is uv >= 0.8.0 and the flag must not become a hard requirement of that floor.
# CI is excluded by design -- every workflow provisions its interpreter with
# actions/setup-python, and uv must sync against that one.
_managed_python_flag=""
if [ -z "${GITHUB_ACTIONS:-}" ] && [ -z "${CI:-}" ] \
   && uv sync --help 2>/dev/null | grep -q -- '--managed-python'; then
  _managed_python_flag="--managed-python"
fi

_sync_rc=0
(
  cd "$GOV_ROOT"
  # uv writes its resolution report to stdout; that stream is the machine
  # payload upstream, so hand its human output to stderr (F-08).
  #
  # --no-build refuses source distributions. Installing a dependency must not be
  # able to execute it: a sdist's setup.py runs arbitrary code at install time,
  # on every machine that bootstraps this governance environment. Every package
  # in uv.lock resolves to a wheel, so this costs nothing today and fails loudly
  # rather than silently building if that ever stops being true.
  #
  # --inexact keeps what the lock does not name. The l9-state client installed below is a
  # private release wheel that cannot be locked, so an exact sync uninstalled it and State was
  # unavailable until it was downloaded again (#1303 removed the same strip from the session
  # dependency hook). A package dropped from uv.lock stays until the venv is rebuilt.
  # shellcheck disable=SC2086 # empty flag must expand to no argument at all
  uv sync --locked --inexact --no-build $_managed_python_flag --extra dev >&2
) || _sync_rc=$?
if [ "$_sync_rc" -ne 0 ]; then
  # A refused sync (offline, lock mismatch) usually never touched the old
  # environment; clear the marker only if that environment still imports.
  echo "UV: uv sync failed (rc=$_sync_rc)" >&2
  _verify_environment || true
  exit "$_sync_rc"
fi

VENV_PYTHON="$GOV_ROOT/.venv/bin/python3"
[ -x "$VENV_PYTHON" ] || VENV_PYTHON="$GOV_ROOT/.venv/bin/python"
if [ ! -x "$VENV_PYTHON" ]; then
  echo "UV: sync completed without a usable .venv/bin/python3 or python" >&2
  exit 1
fi

# Recorded as the NEXT caller will compute it: with the venv interpreter the
# sync just produced, not the fallback that computed the pre-sync value.
expected="$(fingerprint)"
mkdir -p "$(dirname "$STATE_FILE")"
tmp="${STATE_FILE}.tmp.$$"
printf '%s\n' "$expected" > "$tmp"
mv "$tmp" "$STATE_FILE"
echo "UV: synchronized locked environment" >&2
_seal_memory_artifact
_install_state_client
_verify_environment
