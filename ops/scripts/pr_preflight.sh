#!/usr/bin/env bash
# INTERNAL make pr-preflight — read-only publish predicates. No L4 mutation.
# Fail-fast: detached HEAD / main|master / no commits ahead / L4 check-remote denied.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=resolve_governance_paths.sh
source "$SCRIPT_DIR/resolve_governance_paths.sh"
resolve_governance_paths || true
GOV_ROOT="${GOV_ROOT:-$(cd "$SCRIPT_DIR/../.." && pwd)}"
WS="${WS:-${1:-$(pwd)}}"
WS="$(cd "$WS" && pwd)"
PR_BASE="${PR_BASE:-origin/main}"
# shellcheck source=lib/fetch_receipt.sh
source "$SCRIPT_DIR/lib/fetch_receipt.sh"
# shellcheck source=lib/resolve_pr_stack.sh
source "$SCRIPT_DIR/lib/resolve_pr_stack.sh"

cd "$WS"
pr_stack_apply_publish_base "$WS" || exit $?
export PR_BASE

if [[ -x "$GOV_ROOT/.venv/bin/python" ]]; then
  PY="$GOV_ROOT/.venv/bin/python"
  export PATH="$GOV_ROOT/.venv/bin:$PATH"
else
  PY="$(command -v python3)"
fi

# Route drift guard: a workspace whose origin declares a native publish route
# (ops/config/publish-authority.json) must never reach the governance gate,
# even if the parse-time resolver in publish.mk failed silently.
"$PY" "$SCRIPT_DIR/../autonomy/publish_authority.py" --workspace "$WS" --format json --expect governance >/dev/null || exit $?

echo "=== pr-preflight (INTERNAL; read-only) ==="

branch="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$branch" == "HEAD" ]]; then
  echo "FAIL: detached HEAD — create a feature branch at HEAD before make pr (run the line below as its own call):" >&2
  echo "  Run: git switch -c TASK_BRANCH" >&2
  exit 1
fi
if [[ "$branch" == "main" || "$branch" == "master" ]]; then
  echo "FAIL: on '$branch' — create a feature branch (git switch -c carries the commits and any dirty files)," >&2
  echo "      commit your work there, then publish; run each line below as its own call, in order:" >&2
  echo "  Run: git switch -c TASK_BRANCH" >&2
  echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
  echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
  echo "  Run: PR_REMEDIATE=0 make pr" >&2
  exit 1
fi

if ! git rev-parse --verify "$PR_BASE" >/dev/null 2>&1; then
  echo "FAIL: missing base ref $PR_BASE (fetch or set PR_BASE)" >&2
  exit 1
fi

ahead="$(git rev-list --count "${PR_BASE}..HEAD" 2>/dev/null || echo 0)"
if [[ "${ahead:-0}" -eq 0 ]]; then
  echo "FAIL: no commits on '$branch' ahead of $PR_BASE — commit first, then publish;" >&2
  echo "      run each line below as its own call, in order:" >&2
  echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
  echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
  echo "  Run: PR_REMEDIATE=0 make pr" >&2
  exit 1
fi

L4_CLI="$GOV_ROOT/ops/autonomy/l4_local.py"
if [[ -f "$L4_CLI" && "${L9_L4_LOCAL_AUTONOMY:-1}" != "0" ]]; then
  if ! "$PY" "$L4_CLI" --workspace "$WS" check-remote; then
    # Kernels are not an L4 phase (CANONICAL_LAW KERNEL_PRECOMMIT_HOOK_V1):
    # this failure is about authorization only. The tree-kernel latch fires
    # later, inside make pr, and prints its own runnable record command.
    echo "FAIL: L4 release not authorized for this tree — run each line below as its own call," >&2
    echo "      in order (begin only if no L4 phase exists):" >&2
    echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
    echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
    echo "  Run: PR_REMEDIATE=0 make pr" >&2
    exit 1
  fi
  _head="$(git rev-parse HEAD)"
  mkdir -p "$WS/.l9/pr"
  "$PY" - "$WS/.l9/pr/l4-preflight.json" "$_head" <<'PY'
import json, sys
from datetime import datetime, timezone

path, head = sys.argv[1], sys.argv[2]
doc = {
    "schema": "l9.l4_preflight.v1",
    "head": head,
    "result": "pass",
    "passed_at": datetime.now(timezone.utc)
    .replace(microsecond=0)
    .isoformat()
    .replace("+00:00", "Z"),
}
open(path, "w", encoding="utf-8").write(json.dumps(doc, indent=2) + "\n")
print(f"l4 preflight receipt written: {path}")
PY
fi

echo "OK: pr-preflight (branch=$branch ahead=$ahead base=$PR_BASE)"
