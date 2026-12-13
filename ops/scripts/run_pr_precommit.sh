#!/usr/bin/env bash
# INTERNAL hook catalog invoked by `run_pr_gate.sh`.
# Runs the hook catalog in .pre-commit-config.yaml on changed files only.
# This is not a public gate and not a git commit hook. Full-tree of the same
# catalog is INTERNAL `make precommit` (nightly / make pr-full).
#
# PR_PRECOMMIT_STAGE:
#   unset     — standalone make precommit-repo: writers, dirty-stop, readers
#   writers   — writer hooks + locked ruff --fix/format + dirty-stop
#   readers   — read-only hooks only (no ruff)
# Each hook id runs at most once per invocation. Complementary SKIP lists.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=resolve_governance_paths.sh
source "$SCRIPT_DIR/resolve_governance_paths.sh"
# Bind the authoritative clone before GOV_ROOT is used below (rules/06).
resolve_governance_paths || true
# Staged mode: invoked from a git commit hook rather than from the publication gate.
# Same catalog, same SKIP list — the single reason `pre-commit install` is
# forbidden is that a RAW shim runs the catalog WITHOUT that list, so
# symlinks-check rejects every commit on a non-cursor surface. Delegating here
# keeps the list, which is what makes a commit hook safe on every surface.
PR_STAGED="${PR_STAGED:-0}"
if [[ "${1:-}" == "--staged" ]]; then
  PR_STAGED=1
  shift
fi

WS="${1:-${WS:-$(pwd)}}"
WS="$(cd "$WS" && pwd)"
PR_BASE="${PR_BASE:-}"
STAGE="${PR_PRECOMMIT_STAGE:-}"
# shellcheck source=lib/fetch_receipt.sh
source "$SCRIPT_DIR/lib/fetch_receipt.sh"
# shellcheck source=lib/resolve_pr_stack.sh
source "$SCRIPT_DIR/lib/resolve_pr_stack.sh"

# Standalone make precommit-repo has no PR_CHANGED_FILE. Bind the unique chain
# tip before resolve_changed_files so the hooks do not see parent-stack
# fixtures. The gate already resolved and passes PR_CHANGED_FILE — skip.
# Remediator local verify must not rewrite PR_BASE onto a sibling stack tip.
_REMEDIATOR="$(printf '%s' "${L9_REMEDIATOR:-}" | tr '[:upper:]' '[:lower:]')"
if [[ "$_REMEDIATOR" == "1" || "$_REMEDIATOR" == "true" || "$_REMEDIATOR" == "yes" ]]; then
  PR_BASE="${PR_BASE:-origin/main}"
  export PR_BASE
elif [[ -z "${PR_CHANGED_FILE:-}" || ! -f "${PR_CHANGED_FILE:-}" ]]; then
  PR_BASE="${PR_BASE:-origin/main}"
  pr_stack_apply_publish_base "$WS" || exit $?
  export PR_BASE
fi

# CI-008 governance-always: the publish gate runs the GOVERNANCE pre-commit
# config as its authority, named explicitly rather than picked up from the
# workspace cwd. Resolve the governance clone root now (this script lives in
# $GOV/ops/scripts) and pass it as `--config` below. When the workspace IS the
# governance clone (WS == GOV_ROOT) the named config is byte-identical to the
# cwd config, so this is a strict no-op and the governance repo's own `make pr`
# is unchanged.
#
# The governance-only-local-hook skip subset (_GOV_ONLY_SKIP below) is one half
# of the follow-up this note used to defer, now implemented: a hook whose
# `entry: ops/scripts/...` resolves against the WORKSPACE cannot run in a
# consumer checkout, where that script does not exist. Validated against a real
# consumer checkout (Quantum-L9/l9-repo-template), where the gate died with
#   can't open file '<consumer>/ops/scripts/validate_commit_verification_contract.py'
# on a hook that had checked nothing — a false FAIL blocking `make pr` for every
# consumer repository.
#
# NOTE (still deferred): cwd=$GOV_ROOT with absolute --files paths. That changes
# how every hook resolves its inputs; skipping the unresolvable hooks is the
# narrower fix for the failure actually observed.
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
GOV_PRECOMMIT_CONFIG="$GOV_ROOT/.pre-commit-config.yaml"

# Resolve first. An empty list is PASS without the pre-commit CLI — CI Test
# Suite does not install it, and this repo does not use a git commit hook.
if [[ "$PR_STAGED" == "1" ]]; then
  tmp="$(mktemp)"
  trap 'rm -f "$tmp"' EXIT
  git -C "$WS" diff --cached --name-only --diff-filter=ACMR >"$tmp"
elif [[ -n "${PR_CHANGED_FILE:-}" && -f "$PR_CHANGED_FILE" ]]; then
  tmp="$PR_CHANGED_FILE"
else
  tmp="$(mktemp)"
  trap 'rm -f "$tmp"' EXIT
  PR_BASE="$PR_BASE" WS="$WS" bash "$SCRIPT_DIR/resolve_changed_files.sh" \
    >"$tmp" 2> >(grep -E '^(SOURCE:|ERROR:)' >&2 || true)
fi

if [[ ! -s "$tmp" ]]; then
  echo "OK: no changed files for pre-commit"
  exit 0
fi

command -v pre-commit >/dev/null 2>&1 || {
  echo "FAIL: pre-commit CLI missing (INTERNAL publication-gate hook catalog)." >&2
  echo "      Install the framework: pipx install pre-commit" >&2
  echo "      Do not run 'pre-commit install' — this repo has no git commit hook." >&2
  echo "      Gate-only diagnosis: OPEN_PR=0 make pr" >&2
  exit 1
}

files=()
while IFS= read -r f; do
  [[ -n "$f" ]] && files+=("$f")
done <"$tmp"
echo "pre-commit (changed files: ${#files[@]})"
if [[ ${#files[@]} -eq 0 ]]; then
  echo "OK: no in-scope files for pre-commit (scratch-only or empty after filter)"
  exit 0
fi
cd "$WS"

# Generated heal stays with run_pr_gate.sh. Desktop wiring stays with
# check_governance_wiring.sh: a raw catalog run of symlinks-check rejects
# commits on a non-cursor surface. Pre-commit ruff/ruff-format stay skipped
# because locked-venv ruff is the one writer. lint-pipeline is the read-only
# full check and is not skipped. Corpus validators that pass on the current
# tree run here so make pr executes them through this catalog.
_CORPUS_SKIP="sync-generated-artifacts,symlinks-check,ruff,ruff-format"
# Pass membership and locality are declared once per hook, in
# ops/config/precommit-hook-contract.json (mode: read_only|writer, locality:
# governance|any), and validate_precommit_hook_contract.py keeps that contract
# in lockstep with .pre-commit-config.yaml. Read them; never re-list them here.
# A hand-kept list left cursor-skill-projection, max-velocity and adr-identity
# in neither pass list, so each ran in both passes, and left two
# governance-local hooks out of the consumer skip. Unreadable contract: stop,
# because an empty list would silently gate nothing.
HOOK_CONTRACT="$GOV_ROOT/ops/config/precommit-hook-contract.json"
if ! _hook_lists="$(python3 - "$HOOK_CONTRACT" <<'PY'
import json
import sys

hooks = json.load(open(sys.argv[1], encoding="utf-8"))["hooks"]
for want in (("mode", "read_only"), ("mode", "writer"), ("locality", "governance")):
    print(",".join(sorted(h for h, e in hooks.items() if e.get(want[0]) == want[1])))
PY
)"; then
  echo "FAIL: cannot read the hook contract at $HOOK_CONTRACT" >&2
  exit 1
fi
{
  IFS= read -r _READER_HOOKS
  IFS= read -r _WRITER_HOOKS
  IFS= read -r _GOV_ONLY_SKIP
} <<<"$_hook_lists"
if [[ -z "$_READER_HOOKS" || -z "$_WRITER_HOOKS" ]]; then
  echo "FAIL: hook contract at $HOOK_CONTRACT declares no reader or no writer hooks" >&2
  exit 1
fi
# Writer pass skips every reader. Reader pass skips every writer. Disjoint.
_WRITER_SKIP="${_CORPUS_SKIP},${_READER_HOOKS}"
_READER_SKIP="${_CORPUS_SKIP},${_WRITER_HOOKS}"

# Governance-local hooks. Their `entry:` is a governance-tree path, so in a
# consumer workspace it resolves to `<consumer>/ops/scripts/...`, which does not
# exist, and the hook dies on a missing file rather than on anything it checked
# — a false FAIL blocking `make pr` for every consumer repository.
# `commit-verification-contract` runs on this path and on
# `make precommit` / `make pr-full` (`--all-files`).
#
# A `files:` guard does not save a hook from this: `gh-package-deps-preflight`
# has one (`package.json|package-lock.json`), which is exactly what fired it in
# Quantum-L9/SEO-Bot on a change that added test-group scripts:
#   can't open file '<consumer>/ops/scripts/validate_gh_package_deps.py'
# The guard decides WHETHER it runs; the entry path decides whether it CAN. Any
# hook whose entry lives here belongs in this list, guarded or not.
#
# This skips the hook where it cannot run. It does not excuse what the hook
# would have found: `validate_gh_package_deps.py` judges vendored `file:` deps
# as local deps (tests/ops/scripts/test_validate_gh_package_deps.py), so running
# it by hand against a consumer is clean rather than eight phantom findings.
#
# `max-velocity` is the same class and strictly worse: it carries no `files:`
# guard and `pass_filenames: false`, so it fires on EVERY consumer `make pr`,
# not only on a matching path, and dies as
#   can't open file '<consumer>/ops/scripts/validate_max_velocity.py'
# What it validates — the committed execution profiles in
# `ops/autonomy/claude-execution-profiles.json` and `surface_profile.yaml` —
# exists only in the governance tree, so there is nothing for it to check in a
# consumer. It stays enforced on the governance configuration, which is the
# authority the invariant is about (INVARIANTS.md; rules/07-max-velocity-research.mdc).
#
# `adr-identity` (#688) has the same shape as `max-velocity`: no `files:` guard,
# `pass_filenames: false`, so it fires on every consumer `make pr` and dies as
#   can't open file '<consumer>/ops/scripts/validate_adr_identity.py'
# Observed on Quantum-L9/.github. What it checks is this repository's ADR
# convention — `# ADR-NNNN:` headings and the generated `docs/decisions/README.md`
# index. A consumer owns its own ADR convention: run by hand against
# Quantum-L9/.github it rejects that repository's accepted ADR-012..014 headings
# and demands an index that repository does not have, so there is nothing for it
# to check there. It stays enforced on the governance configuration.
#
# The list itself is every hook the contract declares `locality: governance`
# (read above), which now also covers cursor-skill-projection (entry
# environment/agents/adapters/cursor/validate_skill_projection.py, `files:`
# matching any consumer `skills/` change) and no-hardcoded-paths.
if [[ -n "$_GOV_ONLY_SKIP" && "$WS" != "$GOV_ROOT" ]]; then
  _WRITER_SKIP="${_WRITER_SKIP},${_GOV_ONLY_SKIP}"
  _READER_SKIP="${_READER_SKIP},${_GOV_ONLY_SKIP}"
fi

_run_hooks() {
  local skip="$1" rc=0
  # System hooks in .pre-commit-config.yaml call `python3`. On a governance
  # checkout that must be the locked interpreter (`make gov-python`), not the
  # host that installed the pre-commit CLI. Cursor-Governance#567: uv-tool
  # pre-commit + host python3 without PyYAML failed max-velocity after
  # gov-python had already passed.
  local _saved_path=""
  if [[ "$WS" == "$GOV_ROOT" ]]; then
    local _locked_bin="$GOV_ROOT/.venv/bin"
    if [[ ! -x "$_locked_bin/python3" ]]; then
      echo "FAIL: locked interpreter missing at $_locked_bin/python3 (run: make venv)" >&2
      return 1
    fi
    _saved_path="$PATH"
    PATH="$_locked_bin:${PATH}"
    export PATH
  fi
  set +e
  L9_PRECOMMIT_CHANGED_FILE="$tmp" SKIP="$skip" pre-commit run --config "$GOV_PRECOMMIT_CONFIG" --files "${files[@]}"
  rc=$?
  set -e
  if [[ -n "$_saved_path" ]]; then
    PATH="$_saved_path"
    export PATH
  fi
  return "$rc"
}

_run_locked_ruff_writer() {
  echo "--- ruff (locked writer) ---"
  py_list="$(mktemp)"
  if [[ -n "${PR_CHANGED_FILE:-}" && "$tmp" == "$PR_CHANGED_FILE" ]]; then
    trap 'rm -f "$py_list"' EXIT
  else
    trap 'rm -f "$tmp" "$py_list"' EXIT
  fi
  grep -E '\.(py|pyi)$' "$tmp" >"$py_list" || true
  if [[ ! -s "$py_list" ]]; then
    echo "OK: no changed Python files for ruff"
    return 0
  fi
  echo "ruff (changed): $(grep -c . "$py_list") file(s)"
  if [[ ${#RUFF_CMD[@]} -eq 0 ]]; then
    _resolve_ruff || return $?
  fi
  # --force-exclude (#904): ruff ignores exclude/extend-exclude for paths named
  # on the command line unless told otherwise, so the gate rewrote consumer
  # fixtures their own ruff config protects.
  # Null-delimit so a path with spaces (campaign folders) is one ruff argument.
  tr '\n' '\0' <"$py_list" | xargs -0 "${RUFF_CMD[@]}" check --fix --force-exclude
  local fmt_list
  fmt_list="$(mktemp)"
  _ruff_format_scope "$py_list" "$fmt_list"
  if [[ -s "$fmt_list" ]]; then
    tr '\n' '\0' <"$fmt_list" | xargs -0 "${RUFF_CMD[@]}" format --force-exclude
  else
    echo "OK: no changed Python file in ruff format scope"
  fi
  rm -f "$fmt_list"
}

# #890: `ruff format` rewrites whole files. A file its owner never formatted
# would come back fully reformatted, burying the authored hunk under churn the
# PR did not intend. Format only files that were already clean at the merge
# base (checked on the base blob through stdin) or are new to this branch.
# A base blob ruff cannot judge (parse error, exit 2), or no resolvable merge
# base (PR_STAGED, no PR_BASE), keeps the previous behaviour: format it.
_ruff_format_scope() {
  local in="$1" out="$2" mb="" path rc
  if [[ -n "${PR_BASE:-}" ]]; then
    mb="$(git -C "$WS" merge-base HEAD "$PR_BASE" 2>/dev/null || true)"
  fi
  if [[ -z "$mb" ]]; then
    cp "$in" "$out"
    return 0
  fi
  : >"$out"
  while IFS= read -r path; do
    [[ -n "$path" ]] || continue
    if ! git -C "$WS" cat-file -e "${mb}:${path}" 2>/dev/null; then
      printf '%s\n' "$path" >>"$out"
      continue
    fi
    git -C "$WS" show "${mb}:${path}" 2>/dev/null \
      | "${RUFF_CMD[@]}" format --check --force-exclude --stdin-filename "$path" - \
        >/dev/null 2>&1 && rc=0 || rc=$?
    if [[ "$rc" -eq 1 ]]; then
      echo "NOTE: ruff format skipped for $path (unformatted at merge base ${mb:0:12}; #890)"
    else
      printf '%s\n' "$path" >>"$out"
    fi
  done <"$in"
}

# The ruff that formats a workspace is the one that workspace pins. Governance's
# own .venv ruff is not a compatible fallback merely because it exists: run
# against a consumer pinning 0.16.0 it applied 0.16.1, so the gate rewrote files
# the consumer's CI then disagreed with. An exact pin (`ruff==X` in
# requirements*.txt, or [tool.ruff] required-version "==X") is satisfied by the
# workspace .venv when its version matches, else by `uv tool run --from
# ruff==X`; otherwise the gate stops BEFORE any writer, naming the missing
# prerequisite. A workspace that pins nothing keeps the existing order.
RUFF_CMD=()
_consumer_ruff_pin() {
  local f pin
  for f in "$WS"/requirements*.txt; do
    [[ -f "$f" ]] || continue
    pin="$(sed -nE 's/^[[:space:]]*ruff[[:space:]]*==[[:space:]]*([^[:space:];#,]+).*/\1/p' "$f" | head -1)"
    if [[ -n "$pin" ]]; then
      printf '%s\n' "$pin"
      return 0
    fi
  done
  [[ -f "$WS/pyproject.toml" ]] || return 0
  # macOS /usr/bin/python3 is 3.9 and has no tomllib. A failed import used to
  # be swallowed, so a pyproject pin was treated as "no pin" and the gate ran
  # pre-commit with governance ruff. Parse with the governance interpreter.
  local _py="python3"
  if [[ -x "$GOV_ROOT/.venv/bin/python" ]]; then
    _py="$GOV_ROOT/.venv/bin/python"
  fi
  "$_py" - "$WS/pyproject.toml" <<'PY' 2>/dev/null || true
import re
import sys
import tomllib

with open(sys.argv[1], "rb") as handle:
    data = tomllib.load(handle)
spec = str(data.get("tool", {}).get("ruff", {}).get("required-version", ""))
if spec.startswith("==") and "," not in spec and "*" not in spec:
    print(spec[2:].strip())
    raise SystemExit(0)
# An exact pin declared as a dependency: PEP 621 dependencies and extras, and
# PEP 735 dependency groups (a group's {include-group} entries are not
# requirements and are skipped).
project = data.get("project", {})
requirements = list(project.get("dependencies", []))
for group in (project.get("optional-dependencies", {}), data.get("dependency-groups", {})):
    for entries in group.values():
        requirements.extend(entry for entry in entries if isinstance(entry, str))
pin = re.compile(r"^\s*ruff\s*==\s*([^\s;,]+)\s*(;.*)?$", re.IGNORECASE)
for requirement in requirements:
    match = pin.match(requirement)
    if match and "*" not in match.group(1):
        print(match.group(1))
        break
PY
}

_ruff_version() {
  "$@" --version 2>/dev/null | awk 'NR == 1 {print $2}'
}

_resolve_ruff() {
  local pin=""
  if [[ "$WS" != "$GOV_ROOT" ]]; then
    pin="$(_consumer_ruff_pin)"
  fi
  if [[ -n "$pin" ]]; then
    if [[ -x "$WS/.venv/bin/ruff" && "$(_ruff_version "$WS/.venv/bin/ruff")" == "$pin" ]]; then
      RUFF_CMD=("$WS/.venv/bin/ruff")
    elif command -v uv >/dev/null 2>&1 \
      && [[ "$(_ruff_version uv tool run --from "ruff==$pin" ruff)" == "$pin" ]]; then
      RUFF_CMD=(uv tool run --from "ruff==$pin" ruff)
    else
      echo "FAIL: TOOLCHAIN_UNAVAILABLE ruff==$pin — $WS pins ruff $pin; neither" >&2
      echo "      $WS/.venv/bin/ruff nor 'uv tool run --from ruff==$pin' provides it." >&2
      echo "      Governance's ruff is never substituted. Provision the workspace .venv," >&2
      echo "      or let uv fetch ruff (allowlist pypi.org / files.pythonhosted.org)." >&2
      return 1
    fi
    echo "ruff: ${RUFF_CMD[*]} (workspace pin ruff==$pin)"
    return 0
  fi
  local _ruff="$WS/.venv/bin/ruff"
  if [[ ! -x "$_ruff" ]]; then
    _ruff="$GOV_ROOT/.venv/bin/ruff"
  fi
  if [[ ! -x "$_ruff" && -n "${GOV_TOOLCHAIN_ROOT:-}" && -x "$GOV_TOOLCHAIN_ROOT/.venv/bin/ruff" ]]; then
    _ruff="$GOV_TOOLCHAIN_ROOT/.venv/bin/ruff"
  fi
  if [[ ! -x "$_ruff" ]]; then
    echo "FAIL: locked ruff missing at $GOV_ROOT/.venv/bin/ruff (run: make venv)" >&2
    return 1
  fi
  RUFF_CMD=("$_ruff")
  if [[ "$WS" != "$GOV_ROOT" ]]; then
    echo "NOTE: $WS pins no ruff; using $_ruff $(_ruff_version "$_ruff")"
  fi
}

_hard_stop_tracked_dirt() {
  # Staged mode is a commit IN PROGRESS: its staged changes are tracked files
  # that `git status --porcelain` reports as dirty by definition. Applying the
  # clean-tree assertion there rejects every commit, which is precisely what the
  # governed shim installed by ops/scripts/install_commit_hook.sh would do.
  #
  # The guard was inline before this check became a function and was dropped in
  # the extraction (e3f7065, #347). tests/ops/autonomy/test_verification_bypass_gate.py
  # ::test_runner_supports_staged_mode has been failing on main ever since.
  if [[ "$PR_STAGED" != "1" ]] && git status --porcelain | grep -qvE '^\?\?'; then
    echo "FAIL: tracked files dirty after precommit-repo — commit the rewrite, then re-run."
    echo "      Do not auto-stage. Paths:"
    git status --porcelain | grep -vE '^\?\?'
    return 1
  fi
  return 0
}

if [[ "$STAGE" == "readers" ]]; then
  echo "--- pre-commit readers (once) ---"
  _run_hooks "$_READER_SKIP" && pc_rc=0 || pc_rc=$?
  if [[ "$pc_rc" -ne 0 ]]; then
    echo "FAIL: pre-commit readers exited ${pc_rc}" >&2
    exit "$pc_rc"
  fi
  echo "OK: precommit readers clean"
  exit 0
fi

# writers or unset (standalone): run deterministic writer hooks before readers.

# Resolve the pinned ruff before any writer touches the tree, so a missing
# toolchain fails on a clean worktree instead of after the writer pass.
if grep -qE '\.(py|pyi)$' "$tmp"; then
  _resolve_ruff || exit $?
fi

echo "--- pre-commit writers (once) ---"
_run_hooks "$_WRITER_SKIP" && pc_rc=0 || pc_rc=$?

_run_locked_ruff_writer || exit $?
if [[ "${PR_PRECOMMIT_DEFER_DIRTY_STOP:-0}" == "1" && "$STAGE" == "writers" ]]; then
  echo "OK: defer dirty-stop to generated heal (gate writers)"
else
  _hard_stop_tracked_dirt || exit $?
fi

if [[ "$pc_rc" -ne 0 ]]; then
  echo "FAIL: pre-commit writers exited ${pc_rc}" >&2
  exit "$pc_rc"
fi

if [[ "$STAGE" == "writers" ]]; then
  if [[ "${PR_PRECOMMIT_DEFER_DIRTY_STOP:-0}" == "1" ]]; then
    echo "OK: precommit writers clean (writers + locked ruff; dirty-stop deferred)"
  else
    echo "OK: precommit writers clean (writers + locked ruff, no tracked dirt)"
  fi
  exit 0
fi

echo "--- pre-commit readers (once) ---"
_run_hooks "$_READER_SKIP" && pc_rc=0 || pc_rc=$?
if [[ "$pc_rc" -ne 0 ]]; then
  echo "FAIL: pre-commit readers exited ${pc_rc}" >&2
  exit "$pc_rc"
fi

echo "OK: precommit-repo clean (hooks + locked ruff, no tracked dirt)"
