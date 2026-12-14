#!/usr/bin/env bash
# Consolidated read-only lint for the pre-commit catalog.
#
# One path for the checks that reject a pull request after publication:
#   ruff check          — Lint and Type Check
#   ruff format --check — Lint and Type Check
#   biome ci            — Analyze (central Core), when biome.json or biome.jsonc exists
#   actionlint          — workflow syntax, when .github/workflows has tracked files
#
# The hook is read-only. Changed-file autofix stays with the locked ruff writer
# in run_pr_precommit.sh. `biome ci .` is not used: Biome treats the directory
# argument as ignored and checks zero files. Tracked paths are passed instead.
#
# Tool overrides for tests and operators:
#   L9_BIOME_BIN, L9_ACTIONLINT_BIN, L9_PRECOMMIT_LINT_CACHE
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
GOV_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
CACHE="${L9_PRECOMMIT_LINT_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/l9-precommit-lint}"
BIOME_VERSION="2.5.8"
ACTIONLINT_VERSION="1.7.12"
fail=0

note() { printf '%s\n' "$*"; }
bad() { printf '%s\n' "$*" >&2; fail=1; }

_resolve_ruff() {
  if [[ -x "$ROOT/.venv/bin/ruff" ]]; then
    printf '%s\n' "$ROOT/.venv/bin/ruff"
    return 0
  fi
  if [[ -x "$GOV_ROOT/.venv/bin/ruff" ]]; then
    printf '%s\n' "$GOV_ROOT/.venv/bin/ruff"
    return 0
  fi
  if [[ -n "${GOV_TOOLCHAIN_ROOT:-}" && -x "$GOV_TOOLCHAIN_ROOT/.venv/bin/ruff" ]]; then
    printf '%s\n' "$GOV_TOOLCHAIN_ROOT/.venv/bin/ruff"
    return 0
  fi
  return 1
}

_runs() {
  local bin="$1"
  [[ -n "$bin" && -x "$bin" ]] || return 1
  "$bin" --version >/dev/null 2>&1 || "$bin" -version >/dev/null 2>&1
}

_version_has() {
  local bin="$1" want="$2" out=""
  out="$("$bin" --version 2>/dev/null || "$bin" -version 2>/dev/null || true)"
  [[ "$out" == *"$want"* ]]
}

_download() {
  local url="$1" dest="$2"
  command -v curl >/dev/null 2>&1 || return 1
  mkdir -p "$(dirname "$dest")"
  curl -fsSL --retry 2 --retry-delay 1 -o "$dest" "$url"
}

_biome_asset() {
  case "$(uname -s):$(uname -m)" in
    Darwin:arm64) printf '%s\n' biome-darwin-arm64 ;;
    Darwin:x86_64) printf '%s\n' biome-darwin-x64 ;;
    Linux:x86_64) printf '%s\n' biome-linux-x64 ;;
    Linux:aarch64 | Linux:arm64) printf '%s\n' biome-linux-arm64 ;;
    *) return 1 ;;
  esac
}

_actionlint_platform() {
  case "$(uname -s):$(uname -m)" in
    Darwin:arm64) printf '%s\n' darwin_arm64 ;;
    Darwin:x86_64) printf '%s\n' darwin_amd64 ;;
    Linux:x86_64) printf '%s\n' linux_amd64 ;;
    Linux:aarch64 | Linux:arm64) printf '%s\n' linux_arm64 ;;
    *) return 1 ;;
  esac
}

_resolve_biome() {
  local candidate asset cached
  if [[ -n "${L9_BIOME_BIN:-}" ]]; then
    _runs "$L9_BIOME_BIN" || return 1
    printf '%s\n' "$L9_BIOME_BIN"
    return 0
  fi
  cached="$CACHE/biome-$BIOME_VERSION"
  if _runs "$cached" && _version_has "$cached" "$BIOME_VERSION"; then
    printf '%s\n' "$cached"
    return 0
  fi
  if candidate="$(command -v biome 2>/dev/null)" && _runs "$candidate" && _version_has "$candidate" "$BIOME_VERSION"; then
    printf '%s\n' "$candidate"
    return 0
  fi
  asset="$(_biome_asset)" || return 1
  mkdir -p "$CACHE"
  if _download "https://github.com/biomejs/biome/releases/download/%40biomejs%2Fbiome%40${BIOME_VERSION}/${asset}" "$cached"; then
    chmod +x "$cached"
    if _runs "$cached" && _version_has "$cached" "$BIOME_VERSION"; then
      printf '%s\n' "$cached"
      return 0
    fi
  fi
  return 1
}

_resolve_actionlint() {
  local candidate cached platform archive tmp
  if [[ -n "${L9_ACTIONLINT_BIN:-}" ]]; then
    _runs "$L9_ACTIONLINT_BIN" || return 1
    printf '%s\n' "$L9_ACTIONLINT_BIN"
    return 0
  fi
  cached="$CACHE/actionlint-$ACTIONLINT_VERSION"
  if _runs "$cached" && _version_has "$cached" "$ACTIONLINT_VERSION"; then
    printf '%s\n' "$cached"
    return 0
  fi
  if candidate="$(command -v actionlint 2>/dev/null)" && _runs "$candidate"; then
    printf '%s\n' "$candidate"
    return 0
  fi
  platform="$(_actionlint_platform)" || return 1
  mkdir -p "$CACHE"
  archive="$CACHE/actionlint-${ACTIONLINT_VERSION}.tar.gz"
  if ! _download "https://github.com/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/actionlint_${ACTIONLINT_VERSION}_${platform}.tar.gz" "$archive"; then
    return 1
  fi
  tmp="$(mktemp -d "$CACHE/actionlint.XXXXXX")"
  if ! tar -xzf "$archive" -C "$tmp" actionlint; then
    rm -rf "$tmp"
    return 1
  fi
  mv "$tmp/actionlint" "$cached"
  rm -rf "$tmp" "$archive"
  chmod +x "$cached"
  if _runs "$cached"; then
    printf '%s\n' "$cached"
    return 0
  fi
  return 1
}

note "--- lint pipeline (read-only) ---"

if ! RUFF="$(_resolve_ruff)"; then
  bad "FAIL: locked ruff missing (run: make venv)"
else
  note "ruff: $RUFF $("$RUFF" --version 2>/dev/null | awk 'NR == 1 { print $2 }')"
  py_files=()
  while IFS= read -r -d '' path; do
    [[ -f "$path" ]] && py_files+=("$path")
  done < <(git ls-files -z -- '*.py' '*.pyi' || true)
  if [[ ${#py_files[@]} -eq 0 ]]; then
    note "OK: no tracked Python files for ruff"
  else
    if ! "$RUFF" check --force-exclude "${py_files[@]}"; then
      bad "FAIL: ruff check"
    fi
    if ! "$RUFF" format --check --force-exclude "${py_files[@]}"; then
      bad "FAIL: ruff format --check"
    fi
  fi
fi

if [[ -f biome.json || -f biome.jsonc ]]; then
  biome_files=()
  while IFS= read -r -d '' path; do
    [[ -f "$path" ]] && biome_files+=("$path")
  done < <(git ls-files -z -- '*.json' '*.js' '*.jsx' '*.ts' '*.tsx' '*.mjs' '*.cjs' || true)
  if [[ ${#biome_files[@]} -eq 0 ]]; then
    note "OK: no tracked Biome files"
  elif ! BIOME="$(_resolve_biome)"; then
    bad "FAIL: biome ${BIOME_VERSION} is required because biome.json is present, and no runnable host binary was found"
  else
    note "biome: $BIOME"
    biome_out="$(mktemp)"
    set +e
    "$BIOME" ci --colors=off "${biome_files[@]}" >"$biome_out" 2>&1
    biome_rc=$?
    set -e
    if [[ "$biome_rc" -ne 0 ]]; then
      if grep -q 'No files were processed' "$biome_out"; then
        note "OK: Biome processed no in-scope files"
      else
        cat "$biome_out" >&2
        bad "FAIL: biome ci"
      fi
    else
      cat "$biome_out"
    fi
    rm -f "$biome_out"
  fi
else
  note "OK: Biome not applicable (no biome.json or biome.jsonc)"
fi

workflow_files=()
while IFS= read -r -d '' path; do
  [[ -f "$path" ]] && workflow_files+=("$path")
done < <(git ls-files -z -- '.github/workflows/*.yml' '.github/workflows/*.yaml' || true)
if [[ ${#workflow_files[@]} -eq 0 ]]; then
  note "OK: no tracked workflow files for actionlint"
elif ! ACTIONLINT="$(_resolve_actionlint)"; then
  bad "FAIL: actionlint ${ACTIONLINT_VERSION} is required to check .github/workflows, and no runnable host binary was found"
else
  note "actionlint: $ACTIONLINT"
  if ! "$ACTIONLINT" "${workflow_files[@]}"; then
    bad "FAIL: actionlint"
  fi
fi

if [[ "$fail" -ne 0 ]]; then
  exit 1
fi
note "OK: lint pipeline clean"
