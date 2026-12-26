#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# L9 Claude Code — cloud-only SessionStart dependency helper.
#
# Owns the per-session, per-repository work that used to live in web/setup.sh:
# each REPOSITORY's own language toolchain (uv.lock / pip / node) and the
# pre-commit warm for CANONICAL_LAW §12. The account Setup script is
# environment provisioning — Anthropic caches it and does not re-run it on
# every session — so this helper is invoked from the committed SessionStart
# hook (session_start_claude_governance.sh), which runs on every session and
# resume.
#
# PER REPOSITORY, not per workspace. A cloud container puts several
# repositories side by side and `--workspace` then names the CONTAINER. This
# helper used to fingerprint manifests at that path, find none, install
# nothing, and still report `toolchain ready` — while `toolchain_present()`
# tested `<container>/.venv/bin/python`, which cannot exist, so the cache
# branch was unreachable too. Repository environments consequently never
# received a lock refreshed in the same session. Roots now come from
# ops/scripts/lib/workspace_roots.py, the one place that answers
# container-vs-checkout for the whole bootstrap.
#
# Contract:
#   * Cloud-only: acts only when CLAUDE_CODE_REMOTE=true (CLI/Desktop manage
#     their own toolchains via the repo's normal dev workflow).
#   * Idempotent + fingerprint-cached PER REPOSITORY: a stamp under ~/.l9/claude/
#     records the hash of that repository's dependency manifests; an unchanged
#     fingerprint with a proven toolchain does not reinstall the toolchain.
#     Declared pre-push and commit-msg hooks are not part of that fingerprint.
#     A cached SessionStart still reconciles them when the pre-commit hook
#     file is missing, and only after `pre-commit install-hooks` succeeds.
#   * Proof-gated: the stamp records APPLIED state, not attempted state. A
#     repository is only reported ready when its lock is proven applied.
#   * Fail-open: always exits 0; a dependency failure degrades the session,
#     it never blocks it.
#   * Bounded: a synchronous run stays within L9_SESSION_DEPS_BUDGET seconds
#     (default 20) ACROSS ALL REPOSITORIES; if the budget expires the helper
#     re-launches itself detached to finish in the background.
#   * Foreground repair: `--budget 0` is the mid-session repair a container
#     restart needs. A restart can delete a repository's .venv while the
#     fingerprint stamp under ~/.l9/claude/ survives, and the next SessionStart
#     is the only other repair. With `--budget 0` the helper repairs every
#     unproven repository NOW, in the foreground, waits for any background
#     worker still holding that repository, and exits non-zero when a
#     repository remains unproven. It is the one mode that is not fail-open:
#     its caller asked for a repair and must learn that it did not happen.
#
# Usage: bash session_deps_cloud.sh [--workspace <dir>] [--budget <seconds>]
#        bash session_deps_cloud.sh --workspace <repo> --budget 0   # repair now
# ---------------------------------------------------------------------------
set -uo pipefail

BUDGET="${L9_SESSION_DEPS_BUDGET:-20}"
# Registered as its own SessionStart hook, so it is invoked with NO arguments
# and must resolve the project itself. CLAUDE_PROJECT_DIR is the harness's own
# answer and outranks $PWD, which is only incidentally the project directory.
WORKSPACE="${CLAUDE_PROJECT_DIR:-$PWD}"

while [ $# -gt 0 ]; do
  case "$1" in
    --workspace) WORKSPACE="${2:?--workspace needs a path}"; shift 2 ;;
    --budget)    BUDGET="${2:?--budget needs seconds}"; shift 2 ;;
    *) echo "session_deps_cloud.sh: unknown argument '$1'" >&2; exit 0 ;;
  esac
done

# `--budget 0` selects the foreground repair (see the header). Every refusal
# below then exits 2: nothing was repaired, and the caller asked for a repair.
FOREGROUND=0
[ "$BUDGET" = "0" ] && FOREGROUND=1

# Cloud-only by construction: the local CLI/Desktop path never needs an
# account-environment dependency install, and this helper must never mutate
# a developer checkout's toolchain as a session side effect.
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  echo "session-deps: not a cloud session (CLAUDE_CODE_REMOTE != true) — skipping"
  [ "$FOREGROUND" -eq 1 ] && exit 2
  exit 0
fi

if [ ! -d "$WORKSPACE" ]; then
  echo "session-deps: workspace '$WORKSPACE' does not exist — skipping"
  [ "$FOREGROUND" -eq 1 ] && exit 2
  exit 0
fi

have() { command -v "$1" >/dev/null 2>&1; }

STAMP_DIR="$HOME/.l9/claude"
mkdir -p "$STAMP_DIR"

# --- Repository roots ------------------------------------------------------
# The shared resolver is authoritative. If it cannot be reached the helper
# degrades to the workspace itself, which is exactly the pre-fix behaviour —
# never worse, and still fail-open.
resolve_roots() {
  local lib script
  script="$(cd "$(dirname "$0")" && pwd)"
  while [ "$script" != "/" ]; do
    lib="$script/ops/scripts/lib/workspace_roots.py"
    if [ -f "$lib" ]; then
      python3 -c "
import sys
sys.path.insert(0, '$script/ops/scripts/lib')
from pathlib import Path
from workspace_roots import UNCAPPED, workspace_roots
# Every repository, not a capped prefix. A root costs real work only the first
# time it is seen (the per-repo fingerprint stamp), and this helper already
# re-launches itself detached when L9_SESSION_DEPS_BUDGET expires — so the long
# tail moves to the background worker instead of starving a repository of its
# toolchain forever. Memory hydration keeps its cap and rotates instead; the
# two planes do not pay the same price per root.
for root in workspace_roots(Path('$WORKSPACE'), cap=UNCAPPED):
    print(root)
" 2>/dev/null && return 0
      break
    fi
    script="$(dirname "$script")"
  done
  printf '%s\n' "$WORKSPACE"
}

# --- Fingerprint: one repository's own manifests, plus tool presence --------
file_hash() {
  shasum -a 256 "$1" 2>/dev/null | awk '{print $1}' \
    || md5sum "$1" 2>/dev/null | awk '{print $1}'
}

fingerprint() {
  local repo="$1" stamp_input="" f
  # ops/config/memory-binding.json pins the memory release (expected version
  # and wheel digest) that the governance venv owner seals in. A pin that moves
  # there must invalidate the stamp like a lock change (#1906); absent in a
  # repository that does not bind memory, so it costs nothing there.
  for f in uv.lock pyproject.toml .python-version requirements.txt requirements.lock constraints.txt package.json pnpm-lock.yaml package-lock.json .pre-commit-config.yaml ops/config/memory-binding.json; do
    if [ -f "$repo/$f" ]; then
      stamp_input="$stamp_input|$f:$(file_hash "$repo/$f")"
    fi
  done
  # Every split pin set (requirements-dev.txt, -ci, -test, ...) decides what a
  # pip repo's environment holds, so a change to any of them must invalidate
  # the stamp. The glob expands in sorted order.
  for f in "$repo"/requirements-*.txt; do
    [ -f "$f" ] || continue
    stamp_input="$stamp_input|${f##*/}:$(file_hash "$f")"
  done
  stamp_input="$stamp_input|uv:$(uv --version 2>/dev/null || echo none)"
  stamp_input="$stamp_input|node:$(node --version 2>/dev/null || echo none)"
  stamp_input="$stamp_input|pnpm:$(pnpm --version 2>/dev/null || echo none)"
  stamp_input="$stamp_input|npm:$(npm --version 2>/dev/null || echo none)"
  printf '%s' "$stamp_input" | shasum -a 256 | awk '{print $1}'
}

# --- Interpreter liveness ---------------------------------------------------
# `-x .venv/bin/python` proves a file, not an environment. A container restart
# can leave a venv whose interpreter no longer starts (its base interpreter
# moved or the tree was half removed); the old test still passed it, so a
# cached stamp kept reporting a broken venv ready. Proof now runs it.
venv_runs() {
  local py="$1/.venv/bin/python"
  [ -x "$py" ] || return 1
  "$py" -c '' >/dev/null 2>&1
}

# --- Applied-state proof (T4) ----------------------------------------------
# The old stamp recorded that an install was ATTEMPTED. That is why a pass which
# installed nothing at all could still report `toolchain ready`. This proves the
# lock is APPLIED, so the readiness claim is falsifiable. A repository with no
# recognised manifest is vacuously proven — there is nothing to apply.
toolchain_proven() {
  local repo="$1" rc
  if [ -f "$repo/uv.lock" ] && [ -f "$repo/ops/scripts/ensure_uv_environment.sh" ]; then
    # A governance checkout's .venv has one owner, and install_repo already
    # applies through it. Its proof must come from the same owner: the memory
    # seal it runs force-reinstalls the bound wheel with a PEP 610 direct URL,
    # so a raw `uv sync --check` reports that venv outdated on every pass and
    # the checkout could never be proven. `check` exits 0 only when the lock,
    # pyproject, interpreter and uv fingerprint match and no install is in
    # progress; every other code (1 outdated or interrupted, 2 uv/lock missing)
    # is unproven — none may fall through to another resolution.
    venv_runs "$repo" || return 1
    bash "$repo/ops/scripts/ensure_uv_environment.sh" "$repo" check >/dev/null 2>&1 \
      || return 1
  elif [ -f "$repo/uv.lock" ]; then
    venv_runs "$repo" || return 1
    have uv || return 1
    # `--check` exit codes carry different meanings and must not be collapsed:
    #   0  environment matches the lock under this resolution — proven
    #   1  environment is OUTDATED — NOT proven, and no other resolution may
    #      overrule that. A blanket `|| plain-check` fallback would let the
    #      narrower non-dev resolution pass an environment the dev resolution
    #      just rejected, re-creating the false readiness this proof exists to
    #      prevent.
    #   2  usage error, in practice "extra `dev` is not defined" — the dev
    #      resolution does not apply here, so fall through to the plain one.
    #      This is the ONLY case that may fall through.
    # `--inexact` (#1303): packages a session added beside the lock (pytest,
    # ruff, …) are not drift. An exact check would report them OUTDATED and the
    # exact install below would then strip them on every resume.
    ( cd "$repo" && uv sync --locked --inexact --extra dev --check >/dev/null 2>&1 )
    rc=$?
    if [ "$rc" -eq 2 ]; then
      ( cd "$repo" && uv sync --locked --inexact --check >/dev/null 2>&1 ) || return 1
    elif [ "$rc" -ne 0 ]; then
      return 1
    fi
  fi
  if [ -f "$repo/package.json" ] && [ ! -d "$repo/node_modules" ]; then
    return 1
  fi
  # Pip-managed repos have no uv.lock for `uv sync --check`. Proven only when
  # provision_pip_venv recorded the current fingerprint after a complete
  # install, and the installed set is consistent. An owner-managed venv has no
  # fingerprint of ours to match: it is the owner's, and only its consistency
  # is reported.
  if is_pip_repo "$repo"; then
    venv_runs "$repo" || return 1
    if ! pip_venv_owner_managed "$repo"; then
      [ "$(cat "$repo/.venv/$PIP_APPLIED_MARKER" 2>/dev/null)" = "$(fingerprint "$repo")" ] \
        || return 1
      # A helper-owned venv on the wrong minor (built before the pin guard, or
      # before the pin changed) is not proven, whatever its marker says.
      host_python_satisfies_pin "$repo" "$repo/.venv/bin/python" >/dev/null 2>&1 || return 1
    fi
    if have uv; then
      uv pip check --python "$repo/.venv/bin/python" >/dev/null 2>&1 || return 1
    fi
  fi
  return 0
}

# A pip-managed repository is Python when it declares a manifest or ships
# top-level modules. Its environment lives in <repo>/.venv like every other.
is_pip_repo() {
  local repo="$1" f
  [ -f "$repo/uv.lock" ] && return 1
  [ -f "$repo/pyproject.toml" ] && return 0
  for f in "$repo"/requirements.txt "$repo"/requirements-*.txt "$repo"/*.py; do
    [ -f "$f" ] && return 0
  done
  return 1
}

# Marker written into <repo>/.venv only after every declared pin set
# installed, holding the fingerprint it installed. A fresh venv whose install
# then failed exists but has no matching marker, so it is not proven.
PIP_APPLIED_MARKER=".l9-pip-applied"

# Marker written into <repo>/.venv when this helper creates (or adopts) it.
# A .venv with neither marker was built by someone else — an agent's
# `pip install -e .[dev]` in a worktree, a developer's own bootstrap — and is
# left exactly as it is: installing pin sets on top of it overlays packages the
# owner never chose, and installs only add, so a pin dropped later lingers.
PIP_OWNER_MARKER=".l9-pip-owner"

# True when <repo>/.venv exists and this helper neither built nor provisioned
# it. A venv carrying the applied marker predates the owner marker and is
# adopted rather than abandoned.
pip_venv_owner_managed() {
  local venv="$1/.venv"
  [ -x "$venv/bin/python" ] || return 1
  [ -f "$venv/$PIP_OWNER_MARKER" ] && return 1
  [ -f "$venv/$PIP_APPLIED_MARKER" ] && return 1
  return 0
}

# True when pyproject declares a `dev` optional-dependency extra. A pyproject
# this host cannot parse answers True: installing a missing extra is a warning,
# while skipping a declared one would install without its pins.
pyproject_declares_dev_extra() {
  local answer
  answer="$(python3 - "$1" <<'PY' 2>/dev/null
import sys
import tomllib

with open(sys.argv[1], "rb") as handle:
    extras = tomllib.load(handle).get("project", {}).get("optional-dependencies", {})
print("yes" if "dev" in extras else "no")
PY
)"
  [ "$answer" != "no" ]
}

# The `python3 -m venv` fallback builds on whatever python3 the host has. uv
# honours .python-version and requires-python; this fallback did not, so a
# repository pinned to 3.12 got a 3.13 venv. Refuse unless the host satisfies
# every pin the repository declares. An unreadable pin is a refusal too: an
# unknown pin is not a satisfied one. Prints the reason on refusal. The second
# argument names the interpreter judged (default: the host python3), so the
# same rule also rejects an existing helper-owned venv built on the wrong minor.
host_python_satisfies_pin() {
  "${2:-python3}" - "$1" <<'PY'
import platform
import re
import sys
from pathlib import Path

repo = Path(sys.argv[1])
host = tuple(int(part) for part in platform.python_version_tuple()[:3] if part.isdigit())
host_text = ".".join(str(part) for part in host)


def refuse(reason: str) -> None:
    print(reason)
    raise SystemExit(1)


pin_file = repo / ".python-version"
if pin_file.is_file():
    lines = [
        line.strip()
        for line in pin_file.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    match = re.fullmatch(r"(?:cpython-|python)?(\d+)\.(\d+)(?:[.\-+]\S*)?", lines[0] if lines else "")
    if match is None:
        refuse(f".python-version {lines[0] if lines else '(empty)'!r} is unreadable")
    pinned = (int(match.group(1)), int(match.group(2)))
    if pinned != host[:2]:
        refuse(f"host python {host_text} != .python-version {pinned[0]}.{pinned[1]}")

pyproject = repo / "pyproject.toml"
if pyproject.is_file():
    text = pyproject.read_text(encoding="utf-8", errors="replace")
    spec = None
    try:
        import tomllib

        spec = tomllib.loads(text).get("project", {}).get("requires-python")
    except Exception:
        found = re.search(r"^\s*requires-python\s*=\s*[\"']([^\"']*)[\"']", text, re.MULTILINE)
        spec = found.group(1) if found else None
    if spec is not None:
        if not isinstance(spec, str):
            refuse(f"requires-python {spec!r} is unreadable")
        clause_re = re.compile(r"(~=|===|==|!=|<=|>=|<|>)\s*(\d+(?:\.\d+)*)(\.\*)?")

        def pad(version: tuple[int, ...]) -> tuple[int, ...]:
            return (version + (0, 0, 0))[:3]

        def holds(op: str, version: tuple[int, ...], star: bool) -> bool:
            if star:
                prefix = host[: len(version)]
                return (prefix == version) if op == "==" else (prefix != version)
            left, right = pad(host), pad(version)
            if op in ("==", "==="):
                return left == right
            if op == "!=":
                return left != right
            if op == ">=":
                return left >= right
            if op == "<=":
                return left <= right
            if op == ">":
                return left > right
            if op == "<":
                return left < right
            # ~=X.Y means >=X.Y and ==X.*; ~=X.Y.Z means >=X.Y.Z and ==X.Y.*
            if len(version) < 2:
                raise ValueError("~= needs at least two components")
            return left >= right and host[: len(version) - 1] == version[:-1]

        for clause in [part.strip() for part in spec.split(",") if part.strip()]:
            matched = clause_re.fullmatch(clause)
            if matched is None:
                refuse(f"requires-python {spec!r} is unreadable")
            version = tuple(int(part) for part in matched.group(2).split("."))
            try:
                ok = holds(matched.group(1), version, bool(matched.group(3)))
            except ValueError:
                refuse(f"requires-python {spec!r} is unreadable")
            if not ok:
                refuse(f"host python {host_text} does not satisfy requires-python {spec!r}")
PY
}

# A consumer `language: system` hook runs whatever `python` is first on PATH,
# not the repository's .venv, so its result depends on the container. Warn,
# naming each such hook; the fix (`entry: .venv/bin/python …` or
# `language: python`) is the consumer's. A governance checkout is exempt: its
# system hooks are stdlib validators run on purpose by the host python3.
warn_bare_system_hooks() {
  local repo="$1"
  [ -f "$repo/.pre-commit-config.yaml" ] || return 0
  [ -f "$repo/ops/scripts/ensure_uv_environment.sh" ] && return 0
  python3 - "$repo/.pre-commit-config.yaml" <<'PY' >&2 || true
import re
import sys

BARE = {"python", "python3", "pytest", "mypy"}
path = sys.argv[1]
text = open(path, encoding="utf-8", errors="replace").read()
hooks = []
try:
    import yaml

    document = yaml.safe_load(text) or {}
    for repo in document.get("repos") or []:
        for hook in (repo or {}).get("hooks") or []:
            if isinstance(hook, dict):
                hooks.append(hook)
except Exception:
    # No PyYAML on this host, or a document it cannot read: scan hook blocks.
    hooks = []
    current = None
    for line in text.splitlines():
        started = re.match(r"^\s*-\s+id:\s*(\S+)", line)
        if started:
            current = {"id": started.group(1).strip("'\"")}
            hooks.append(current)
            continue
        field = re.match(r"^\s*(entry|language):\s*(.+?)\s*$", line)
        if field and current is not None:
            current[field.group(1)] = field.group(2).strip("'\"")
for hook in hooks:
    if str(hook.get("language", "")).strip() != "system":
        continue
    entry = str(hook.get("entry", "")).strip().strip("'\"")
    first = entry.split()[0] if entry.split() else ""
    if first in BARE:
        print(
            f"WARN: {path} hook {hook.get('id', '?')!r} is language: system with bare "
            f"{first!r} — it runs the PATH interpreter, not .venv; use "
            f"'entry: .venv/bin/{first} …' or 'language: python'"
        )
PY
}

# Provision <repo>/.venv for a pip-managed repository.
# The repository's own bootstrap wins: a Makefile `venv:` target is how that
# repository says its environment is built. Otherwise build an isolated venv
# and install each declared pin set into it, never into the system interpreter.
provision_pip_venv() {
  local repo="$1" made_venv=0 rc=0
  if pip_venv_owner_managed "$repo"; then
    echo "session-deps: $repo/.venv was built outside this helper — owner-managed, left as is" >&2
    return 0
  fi
  if [ -f "$repo/Makefile" ] && grep -qE '^venv:' "$repo/Makefile"; then
    [ -x "$repo/.venv/bin/python" ] || made_venv=1
    ( cd "$repo" && make venv ) || rc=1
    # Claim a venv this run created even when its install then failed, so the
    # next session repairs it instead of mistaking it for the owner's.
    if [ "$made_venv" -eq 1 ] && [ -x "$repo/.venv/bin/python" ]; then
      : >"$repo/.venv/$PIP_OWNER_MARKER"
    fi
    [ "$rc" -eq 0 ] || return 1
  else
    # Everything below runs FROM the repository: uv discovers project and uv.toml
    # configuration from its cwd, and the detached worker's cwd is the caller's
    # (the workspace container, or a sibling repository whose `required-version`
    # or index settings then decided this repository's install).
    (
      cd "$repo" || exit 1
      installed=0
      # A venv this helper owns is rebuilt when its interpreter no longer
      # starts, or does not satisfy the repository's pin; the owner marker is
      # the proof it is ours to remove. A venv without our markers never
      # reaches here (pip_venv_owner_managed).
      if [ -d .venv ] && { [ -f ".venv/$PIP_OWNER_MARKER" ] || [ -f ".venv/$PIP_APPLIED_MARKER" ]; }; then
        if ! venv_runs "$PWD"; then
          echo "session-deps: $repo/.venv interpreter does not start — rebuilding the helper-owned venv" >&2
          rm -rf -- "$PWD/.venv" || exit 1
        elif ! pin_reason="$(host_python_satisfies_pin "$PWD" "$PWD/.venv/bin/python")"; then
          echo "session-deps: $repo/.venv does not satisfy the pin ($pin_reason) — rebuilding the helper-owned venv" >&2
          rm -rf -- "$PWD/.venv" || exit 1
        fi
      fi
      if ! venv_runs "$PWD"; then
        if have uv; then
          uv venv .venv >/dev/null || exit 1
        else
          if ! pin_reason="$(host_python_satisfies_pin "$PWD")"; then
            echo "session-deps: REFUSED python3 -m venv for $repo — $pin_reason; install uv (it honours the pin) or provide the pinned python" >&2
            printf '%s REFUSED %s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || echo unknown)" "$repo" "$pin_reason" \
              >>"$STAMP_DIR/deps-refusals.log" 2>/dev/null || true
            exit 1
          fi
          python3 -m venv .venv || exit 1
        fi
        : >".venv/$PIP_OWNER_MARKER"
      fi
      py="$PWD/.venv/bin/python"
      for req in requirements.txt requirements-*.txt; do
        [ -f "$req" ] || continue
        if have uv; then
          uv pip install --python "$py" -r "$req" || exit 1
        else
          "$py" -m pip install -r "$req" || exit 1
        fi
        installed=1
      done
      if [ -f pyproject.toml ] && grep -q '^\[project\]' pyproject.toml; then
        # Install the dev extra exactly when it is declared. A failed declared
        # extra is a failed install: retrying without it once succeeded with
        # the test and lint pins absent and still stamped the repository ready.
        target="."
        if pyproject_declares_dev_extra pyproject.toml; then
          target=".[dev]"
        fi
        if have uv; then
          uv pip install --python "$py" -e "$target" || exit 1
        else
          "$py" -m pip install -e "$target" || exit 1
        fi
        installed=1
      fi
      [ "$installed" -eq 1 ] || echo "session-deps: $repo declares no pin set; empty .venv" >&2
    ) || return 1
  fi
  [ -x "$repo/.venv/bin/python" ] || return 1
  # Adopt a venv an earlier helper version provisioned (applied marker only).
  : >"$repo/.venv/$PIP_OWNER_MARKER"
  fingerprint "$repo" >"$repo/.venv/$PIP_APPLIED_MARKER"
}

# Import smoke on the resolved interpreter. toolchain_proven says the lock is
# applied; this says the interpreter can actually import the session extras.
import_smoke() {
  local repo="$1" py out rc=0
  py=""
  if [ -x "$repo/.venv/bin/python" ]; then
    py="$repo/.venv/bin/python"
  elif command -v python3 >/dev/null 2>&1; then
    py="$(command -v python3)"
  else
    echo "import-smoke: no interpreter for $repo" >&2
    return 1
  fi
  out="$("$py" -c 'import json,sys; print(sys.executable); print(sys.version.split()[0])' 2>&1)" || rc=$?
  echo "import-smoke: interpreter=$py rc=$rc"
  echo "$out" | sed 's/^/import-smoke: /'
  return "$rc"
}

write_deps_stamp() {
  local stamp="$1" repo="$2" rc="$3" py=""
  if [ -x "$repo/.venv/bin/python" ]; then
    py="$repo/.venv/bin/python"
  fi
  {
    echo "exit=$rc"
    echo "ts=$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || echo unknown)"
    echo "interpreter=${py:-none}"
    if [ -n "$py" ]; then
      echo "version=$("$py" --version 2>/dev/null || echo unknown)"
    fi
  } >"$stamp"
}

# --- Consumer-declared git hooks -------------------------------------------
# Commit-stage hooks stay forbidden: a raw `.git/hooks/pre-commit` runs the
# catalog without the surface-aware SKIP list. A repository whose
# publish-authority entry declares required_git_hook_types gets exactly those
# hooks (pre-push or commit-msg), and only after `pre-commit install-hooks`
# has succeeded. Anything else is a WARN named with the repo; the session
# stays up.
publish_authority_root() {
  local dir
  dir="$(cd "$(dirname "$0")" && pwd)"
  while [ "$dir" != "/" ]; do
    if [ -f "$dir/ops/config/publish-authority.json" ]; then
      printf '%s\n' "$dir"
      return 0
    fi
    dir="$(dirname "$dir")"
  done
  if [ -n "${L9_GOVERNANCE_DIR:-}" ] \
    && [ -f "${L9_GOVERNANCE_DIR}/ops/config/publish-authority.json" ]; then
    printf '%s\n' "$L9_GOVERNANCE_DIR"
    return 0
  fi
  if [ -f "${HOME}/.cursor-governance/ops/config/publish-authority.json" ]; then
    printf '%s\n' "${HOME}/.cursor-governance"
    return 0
  fi
  return 1
}

declared_hook_types() {
  local repo="$1" registry="$2"
  python3 - "$repo" "$registry" <<'PY'
import sys
from pathlib import Path

repo, registry = sys.argv[1], sys.argv[2]
gov = str(Path(registry).resolve().parents[2])
sys.path.insert(0, gov)
from ops.autonomy.publish_authority import load_registry, origin_of

try:
    document = load_registry(Path(registry))
except Exception as exc:
    print(f"lookup failed: {exc}", file=sys.stderr)
    raise SystemExit(1)
origin = origin_of(Path(repo))
entry = (document.get("repositories") or {}).get(origin or "")
if not isinstance(entry, dict):
    raise SystemExit(0)
types = entry.get("required_git_hook_types") or []
if not isinstance(types, list):
    print("required_git_hook_types is not a list", file=sys.stderr)
    raise SystemExit(1)
for hook_type in types:
    if isinstance(hook_type, str) and hook_type.strip():
        print(hook_type.strip())
PY
}

install_declared_consumer_hooks() {
  local repo="$1" gov types hook_type hook_rc
  gov="$(publish_authority_root)" || {
    echo "WARN: $repo declared git hook install skipped — publish-authority.json not found" >&2
    return 0
  }
  types="$(declared_hook_types "$repo" "$gov/ops/config/publish-authority.json")" || {
    echo "WARN: $repo declared git hook lookup failed" >&2
    return 0
  }
  [ -n "$types" ] || return 0
  while IFS= read -r hook_type; do
    [ -n "$hook_type" ] || continue
    case "$hook_type" in
      pre-push|commit-msg)
        (
          cd "$repo" || exit 1
          pre-commit install --hook-type "$hook_type"
        )
        hook_rc=$?
        if [ "$hook_rc" -ne 0 ]; then
          echo "WARN: $repo pre-commit install --hook-type $hook_type failed" >&2
        fi
        ;;
      *)
        echo "WARN: $repo refused git hook type '$hook_type' (allowed: pre-push, commit-msg)" >&2
        ;;
    esac
  done <<EOF
$types
EOF
  return 0
}

# True when every declared pre-push or commit-msg hook is the pre-commit
# generated hook for that type. No declaration means there is nothing to
# install, so the repository is current.
declared_hooks_current() {
  local repo="$1" gov types hook_type hook missing=0
  gov="$(publish_authority_root)" || return 0
  types="$(declared_hook_types "$repo" "$gov/ops/config/publish-authority.json")" || return 0
  [ -n "$types" ] || return 0
  while IFS= read -r hook_type; do
    [ -n "$hook_type" ] || continue
    case "$hook_type" in
      pre-push|commit-msg)
        hook="$repo/.git/hooks/$hook_type"
        if [ ! -f "$hook" ] || [ ! -x "$hook" ] \
          || ! grep -q "File generated by pre-commit" "$hook" \
          || ! grep -q -- "--hook-type=${hook_type}" "$hook"; then
          missing=1
        fi
        ;;
    esac
  done <<EOF
$types
EOF
  [ "$missing" -eq 0 ]
}

# A dependency stamp does not record hook presence. A checkout proven before
# required_git_hook_types existed, or one whose hook install failed after the
# stamp was written, would otherwise stay hookless until a manifest changed.
# Warm the hook environments first; a failed warm-up does not write the hook.
reconcile_declared_hooks() {
  local repo="$1"
  declared_hooks_current "$repo" && return 0
  echo "session-deps: $repo declared git hooks missing on a cached toolchain — reconciling" >&2
  if [ ! -f "$repo/.pre-commit-config.yaml" ]; then
    echo "WARN: $repo declared git hook reconcile skipped — .pre-commit-config.yaml is absent" >&2
    return 0
  fi
  if ! have pre-commit; then
    echo "WARN: $repo declared git hook reconcile skipped — pre-commit is not installed" >&2
    return 0
  fi
  if ! ( cd "$repo" && pre-commit install-hooks >/dev/null 2>&1 ); then
    echo "WARN: $repo declared git hook reconcile skipped — pre-commit install-hooks failed" >&2
    return 0
  fi
  install_declared_consumer_hooks "$repo"
}

reconcile_cached_declared_hooks() {
  local repo
  while IFS= read -r repo; do
    [ -n "$repo" ] || continue
    if [ -f "$STAMP_DIR/deps-$(fingerprint "$repo").stamp" ] && toolchain_proven "$repo"; then
      reconcile_declared_hooks "$repo"
    fi
  done <<EOF
$ROOTS
EOF
}

# --- Node dependencies (#1183) ---------------------------------------------
# The lockfile names the package manager. pnpm used to run whatever lock the
# repository shipped: on a package-lock.json repository it ignored the npm lock,
# copied `file:` packages without their build, and left native modules (e.g.
# better-sqlite3) without a binding.
#
# The install stays script-free (`--ignore-scripts`), as it always was here:
# nothing in this hook establishes that running every dependency's lifecycle
# scripts during an unattended SessionStart is safe. The lock's own rebuild
# step then builds the packages that need it (native addons, `file:` packages).
# A frozen install is never retried unfrozen: that would rewrite the lockfile
# and dirty the checkout. Failures stay best-effort; readiness is proven later
# from node_modules, never from the attempt.
install_node_deps() {
  local repo="$1"
  (
    cd "$repo" || exit 0
    if [ -f package-lock.json ]; then
      if have npm; then
        npm ci --ignore-scripts && npm rebuild
      else
        echo "WARN: $repo has package-lock.json but npm is not on PATH" >&2
      fi
    elif [ -f pnpm-lock.yaml ]; then
      if have pnpm; then
        pnpm install --frozen-lockfile --ignore-scripts && pnpm rebuild
      else
        echo "WARN: $repo has pnpm-lock.yaml but pnpm is not on PATH" >&2
      fi
    elif have pnpm; then
      pnpm install --ignore-scripts && pnpm rebuild
    elif have npm; then
      npm install --ignore-scripts && npm rebuild
    fi
  ) || echo "WARN: $repo node dependency install failed" >&2
}

# --- Per-repository install -------------------------------------------------
install_repo() {
  local repo="$1" failed=0
  echo "session-deps: installing toolchain for $repo" >&2
  if [ -f "$repo/uv.lock" ] && have uv && [ -f "$repo/ops/scripts/ensure_uv_environment.sh" ]; then
    # A governance checkout's .venv has a locked writer: go through it, so this
    # sync takes the environment lock and marker readers wait on, instead of
    # replacing packages under a memory runtime or gate importing them.
    if ! bash "$repo/ops/scripts/ensure_uv_environment.sh" "$repo" apply; then
      failed=1
      echo "WARN: $repo ensure_uv_environment.sh apply failed" >&2
    fi
  elif [ -f "$repo/uv.lock" ] && have uv; then
    # `--inexact` (#1303): install the lock without removing packages it does
    # not name, so session tools survive a resume.
    # uv's own words are kept: discarding them reported a uv version mismatch only
    # as "uv sync --locked failed" (#1869). The narrower resolution is
    # tried second, for repositories that declare no `dev` extra.
    local uv_said
    if ! uv_said="$( cd "$repo" && { uv sync --locked --inexact --extra dev \
        || uv sync --locked --inexact; } 2>&1 )"; then
      failed=1
      printf '%s\n' "$uv_said" >&2
      echo "WARN: $repo uv sync --locked failed: $(printf '%s\n' "$uv_said" \
        | grep -m1 -i '^ *error' || printf '%s\n' "$uv_said" | tail -n 1)" >&2
    fi
  elif is_pip_repo "$repo"; then
    if ! provision_pip_venv "$repo"; then
      failed=1
      echo "WARN: $repo pip environment provisioning failed — .venv not proven" >&2
    fi
  fi
  if [ -f "$repo/package.json" ]; then
    install_node_deps "$repo"
  fi

  # pre-commit — REQUIRED by CANONICAL_LAW §12 (mandatory `make pr` gate).
  # Warm the hook environments so the first `make pr` does not pay cold-start.
  if [ -f "$repo/.pre-commit-config.yaml" ]; then
    warn_bare_system_hooks "$repo"
    if ! have pre-commit; then
      pip install --only-binary :all: pre-commit 2>/dev/null \
        || python3 -m pip install pre-commit 2>/dev/null \
        || { failed=1; echo "WARN: installing the pre-commit PACKAGE failed — 'make pr' will fail until it is present (allowlist pypi.org). This is pip, not 'pre-commit install', which stays forbidden here." >&2; }
    fi
    if have pre-commit; then
      # Warm hook environments first. A bare `pre-commit install` stays forbidden:
      # it writes the commit-stage hook, which runs the catalog without the
      # surface-aware SKIP list. After a successful warm-up, install only the
      # hook types this repository declares in publish-authority.json.
      if ! ( cd "$repo" && pre-commit install-hooks 2>/dev/null ); then
        failed=1
        echo "WARN: $repo pre-commit hook warm-up failed — first 'make pr' will fetch hook repos (allowlist github.com)" >&2
      else
        install_declared_consumer_hooks "$repo"
      fi
    fi
  fi
  return "$failed"
}

# --- One repository: install under its lock, then prove ----------------------
# A per-repository lock serialises the detached worker and a foreground repair,
# which can otherwise install into the same .venv at once. The lock is waited
# for (L9_SESSION_DEPS_LOCK_WAIT seconds, default 900): after the holder
# finishes, a repository it already proved is not installed again.
repo_lock_file() {
  printf '%s/deps-lock-%s.lock' "$STAMP_DIR" "$(printf '%s' "$1" | shasum -a 256 | awk '{print $1}')"
}

# The hosted image's uv can be older than a repository requires. The bootstrap
# installer runs beside this worker, not before it, so the pin is ensured here
# too (one lock; whoever is second finds it done). L9_UV_PIN=0 skips it.
ensure_pinned_uv() {
  local installer="${L9_GOVERNANCE_DIR:-$HOME/.cursor-governance}/ops/scripts/install_pinned_uv.py"
  [ "${L9_UV_PIN:-1}" != "0" ] && [ -f "$installer" ] || return 0
  python3 "$installer" || echo "WARN: pinned uv not in place — see the reason above" >&2
}

# What the readiness receipt reads. Names come from proof, never from the fact
# that a pass ran; RUNNING carries the worker's pid so a worker that died is not
# read as one still working. $1 state, $2 proven names, $3 unproven names.
write_deps_status() {
  local file="$STAMP_DIR/deps-status.json"
  python3 - "$file" "$1" "$$" "${2:-}" "${3:-}" <<'PY' || echo "WARN: deps status not recorded" >&2
import json
import os
import sys
import time

path, state, pid, proven, unproven = sys.argv[1:]
record = {
    "schema": "l9.session-deps-status/v1",
    "status": state,
    "pid": int(pid),
    "proven": proven.split(),
    "unproven": unproven.split(),
    "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
}
scratch = f"{path}.{pid}.tmp"
with open(scratch, "w", encoding="utf-8") as sink:
    json.dump(record, sink, indent=2)
os.replace(scratch, path)
PY
}

record_deps_proof() {
  local repo proven="" unproven=""
  while IFS= read -r repo; do
    [ -n "$repo" ] || continue
    if toolchain_proven "$repo"; then
      proven="$proven $(basename "$repo")"
    else
      unproven="$unproven $(basename "$repo")"
    fi
  done < <(resolve_roots)
  if [ -n "$unproven" ]; then
    write_deps_status UNPROVEN "$proven" "$unproven"
  else
    write_deps_status PROVEN "$proven" ""
  fi
}

install_and_prove() {
  local repo="$1" skip_if_proven="${2:-0}" lock_fd="" rc=0
  if have flock; then
    exec {lock_fd}>"$(repo_lock_file "$repo")" || lock_fd=""
    if [ -n "$lock_fd" ] && ! flock -w "${L9_SESSION_DEPS_LOCK_WAIT:-900}" "$lock_fd"; then
      echo "WARN: $repo another provisioning pass still holds its lock — not installed" >&2
      exec {lock_fd}>&-
      return 1
    fi
  fi
  if [ "$skip_if_proven" = "1" ] && [ -f "$STAMP_DIR/deps-$(fingerprint "$repo").stamp" ] \
    && toolchain_proven "$repo"; then
    echo "session-deps: $repo already proven (a concurrent pass finished it)" >&2
  else
    install_repo "$repo" || rc=1
    # Stamp ONLY on proven applied state. Stamping an attempted install is what
    # cached a no-op as success for a whole fingerprint generation.
    if toolchain_proven "$repo"; then
      if import_smoke "$repo"; then
        write_deps_stamp "$STAMP_DIR/deps-$(fingerprint "$repo").stamp" "$repo" 0
        echo "session-deps: $repo proven applied" >&2
      else
        rc=1
        echo "WARN: $repo import smoke failed — no stamp written" >&2
      fi
    else
      rc=1
      echo "WARN: $repo toolchain not proven applied — no stamp written" >&2
    fi
  fi
  [ -n "$lock_fd" ] && exec {lock_fd}>&-
  return "$rc"
}

# --- Detached run: install every repository that is not already proven ------
if [ "${SESSION_DEPS_DETACHED:-}" = "1" ]; then
  # The synchronous side watches for this file rather than for a pid: the worker
  # now runs in its OWN session (setsid), so its pid is not a child of the
  # waiter and `kill -0` on `$!` would report the wrong process. Written on any
  # exit, so an install that dies still ends the wait instead of pinning it to
  # the full budget.
  if [ -n "${L9_DEPS_DONE_FILE:-}" ]; then
    # shellcheck disable=SC2064  # expand the path now, not at trap time
    trap "printf '%s\n' \"\$?\" > '$L9_DEPS_DONE_FILE' 2>/dev/null || true" EXIT
  fi
  write_deps_status RUNNING
  ensure_pinned_uv
  DEPS_FAILED=0
  while IFS= read -r repo; do
    [ -n "$repo" ] || continue
    # Recheck proof under the lock: a worker queued behind another must accept
    # what that worker proved, not install the repository a second time.
    install_and_prove "$repo" 1 || DEPS_FAILED=1
  done < <(resolve_roots)
  record_deps_proof
  echo "session-deps: install pass complete" >&2
  exit "$DEPS_FAILED"
fi

# --- Foreground repair (--budget 0) -----------------------------------------
# Repair every repository that is not cached-and-proven, in this process, and
# report from proof. No background worker, no CI-parity or sandbox warm-up:
# those are SessionStart concerns, and a repair must finish before it reports.
if [ "$FOREGROUND" -eq 1 ]; then
  ensure_pinned_uv
  FG_FAILED=0
  FG_READY=""
  FG_UNPROVEN=""
  while IFS= read -r repo; do
    [ -n "$repo" ] || continue
    warn_bare_system_hooks "$repo"
    if [ -f "$STAMP_DIR/deps-$(fingerprint "$repo").stamp" ] && toolchain_proven "$repo"; then
      FG_READY="$FG_READY $(basename "$repo")"
      continue
    fi
    if install_and_prove "$repo" 1 && toolchain_proven "$repo"; then
      FG_READY="$FG_READY $(basename "$repo")"
    else
      FG_FAILED=1
      FG_UNPROVEN="$FG_UNPROVEN $(basename "$repo")"
    fi
  done < <(resolve_roots)
  record_deps_proof
  if [ "$FG_FAILED" -ne 0 ]; then
    echo "session-deps: foreground repair FAILED — proven[$FG_READY ] UNPROVEN[$FG_UNPROVEN ]"
    exit 1
  fi
  echo "session-deps: foreground repair complete — proven[$FG_READY ]"
  exit 0
fi

# --- CI-parity tools (ops/ci_parity/tools.yaml) -----------------------------
# The Setup script installs them into the cached environment snapshot. A
# snapshot built before they existed, or before a manifest bump, lacks them:
# install the missing ones in a detached worker so SessionStart never waits.
# install.py is flock single-flight and a no-op when every pin is satisfied.
_CI_PARITY_GOV="${L9_GOVERNANCE_DIR:-$HOME/.cursor-governance}"
_CI_PARITY_INSTALL="$_CI_PARITY_GOV/ops/ci_parity/install.py"
if [ "${L9_CI_PARITY:-1}" != "0" ] && [ -f "$_CI_PARITY_INSTALL" ] && have setsid; then
  _CI_PARITY_PY="$_CI_PARITY_GOV/.venv/bin/python"
  [ -x "$_CI_PARITY_PY" ] || _CI_PARITY_PY="python3"
  if ! "$_CI_PARITY_PY" "$_CI_PARITY_INSTALL" --check >/dev/null 2>&1; then
    setsid "$_CI_PARITY_PY" "$_CI_PARITY_INSTALL" \
      >"$STAMP_DIR/ci-parity-install.log" 2>&1 </dev/null &
    echo "session-deps: ci-parity tools missing or off-pin — installing in background (see $STAMP_DIR/ci-parity-install.log)"
  fi
  # The LSP's defense pack: one line on the last result, then a detached
  # refresh when that result is stale. Fail-open; never waits on the network.
  "$_CI_PARITY_PY" "$_CI_PARITY_GOV/ops/ci_parity/defense_pack.py" start 2>/dev/null || true
fi

# --- Disposable Docker sandbox (ops/scripts/docker_sandbox.py) ---------------
# Skills that test inside disposable containers (l9-pr-integration-testing)
# need a daemon, a non-root runner and the Core-locked toolchain image. A cold
# build takes about a minute, so it warms in a detached worker; a skill that
# finds no READY receipt runs the same idempotent, single-flight ensure itself.
# `status` reads the receipt only. Opt out with L9_DOCKER_SANDBOX=0.
_SANDBOX_GOV="${L9_GOVERNANCE_DIR:-$HOME/.cursor-governance}"
_SANDBOX="$_SANDBOX_GOV/ops/scripts/docker_sandbox.py"
if [ "${L9_DOCKER_SANDBOX:-1}" != "0" ] && [ -f "$_SANDBOX" ] && have docker && have setsid; then
  _SANDBOX_PY="$_SANDBOX_GOV/.venv/bin/python"
  [ -x "$_SANDBOX_PY" ] || _SANDBOX_PY="python3"
  if ! "$_SANDBOX_PY" "$_SANDBOX" status >/dev/null 2>&1; then
    setsid "$_SANDBOX_PY" "$_SANDBOX" ensure \
      >"$STAMP_DIR/docker-sandbox.log" 2>&1 </dev/null &
    echo "session-deps: docker sandbox not ready — warming in background (see $STAMP_DIR/docker-sandbox.log)"
  fi
fi

# --- Synchronous entry: report per repository, work only where needed -------
ROOTS="$(resolve_roots)"
PENDING=""
CACHED=0
TOTAL=0
while IFS= read -r repo; do
  [ -n "$repo" ] || continue
  TOTAL=$((TOTAL + 1))
  fp="$(fingerprint "$repo")"
  if [ -f "$STAMP_DIR/deps-$fp.stamp" ] && toolchain_proven "$repo"; then
    CACHED=$((CACHED + 1))
  else
    PENDING="$PENDING $(basename "$repo")"
  fi
done <<EOF
$ROOTS
EOF

if [ -z "$PENDING" ]; then
  # Toolchain cache hits never enter install_repo. Declared hooks are reconciled
  # here so a pre-existing stamp cannot leave the pre-push hook absent.
  reconcile_cached_declared_hooks
  record_deps_proof
  echo "session-deps: $CACHED/$TOTAL repositories cached and proven — nothing to install"
  exit 0
fi

_DEPS_STAMP="$(date +%s)"
LOG="$STAMP_DIR/deps-session-$_DEPS_STAMP.log"
DONE_FILE="$STAMP_DIR/deps-session-$_DEPS_STAMP.done"
rm -f "$DONE_FILE"

# setsid puts the worker in its OWN session, so it outlives this hook. It used
# to be a plain background subshell — a member of the hook's process group — and
# the harness reaps that group when the hook hits its timeout. So the worker was
# killed by the very timeout the "continues in background" message was written
# to survive: an observed run left no process at all and a log that stops
# mid-download. The message was true only when it was not needed.
if have setsid; then
  setsid env SESSION_DEPS_DETACHED=1 L9_DEPS_DONE_FILE="$DONE_FILE" \
    "$BASH" "$0" --workspace "$WORKSPACE" --budget "$BUDGET" \
    >"$LOG" 2>&1 </dev/null &
else
  # No setsid (non-Linux): keep the previous behaviour rather than nothing. The
  # worker still dies with the hook, which the report below states honestly.
  (
    SESSION_DEPS_DETACHED=1 L9_DEPS_DONE_FILE="$DONE_FILE" \
      "$BASH" "$0" --workspace "$WORKSPACE" --budget "$BUDGET" \
      >"$LOG" 2>&1
  ) &
fi

END=$(( $(date +%s) + BUDGET ))
while [ ! -f "$DONE_FILE" ] && [ "$(date +%s)" -lt "$END" ]; do
  sleep 1
done

if [ ! -f "$DONE_FILE" ]; then
  if have setsid; then
    echo "session-deps: provisioning$PENDING continues in background (budget ${BUDGET}s exceeded) — see $LOG"
  else
    echo "session-deps: provisioning$PENDING INCOMPLETE (budget ${BUDGET}s exceeded, no setsid — worker ends with this hook) — see $LOG"
  fi
  exit 0
fi

# install_repo stamps a proven toolchain even when the hook step failed.
# Retry that step once the worker has finished, without another toolchain install.
reconcile_cached_declared_hooks

# Re-report from proof, never from the fact that a pass ran.
READY=""
UNPROVEN=""
while IFS= read -r repo; do
  [ -n "$repo" ] || continue
  if toolchain_proven "$repo"; then
    READY="$READY $(basename "$repo")"
  else
    UNPROVEN="$UNPROVEN $(basename "$repo")"
  fi
done <<EOF
$ROOTS
EOF

if [ -n "$UNPROVEN" ]; then
  echo "session-deps: proven[$READY ] UNPROVEN[$UNPROVEN ] — those repositories run degraded (see $LOG)"
else
  echo "session-deps: all $TOTAL repositories proven applied[$READY ]"
fi
exit 0
