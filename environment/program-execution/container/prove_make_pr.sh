#!/usr/bin/env bash
# Prove the governed `make pr` gate runs inside the PEC image (lane D2-ENV).
#
# Host side: resolve Core-locked gh and gitleaks (ops/scripts/core_binary_lock.py),
# mount them read-only at /opt/l9-tools/bin exactly as pec_container.py plans them,
# and run this script's inner half in the PEC image. Inner side: clone the governance
# SSOT at GitHub main and the branch under test as the workspace, build the locked venv
# in-container, verify both tools against Core's locks, L4-release the exact workspace
# tree, then run `OPEN_PR=0 PR_REMEDIATE=0 make -C <SSOT> pr WS=<workspace>`.
# OPEN_PR=0 is the dry-run publication: the whole gate runs and nothing is pushed.
#
# Usage (host):  prove_make_pr.sh --image <ref> --repo <git dir> --branch <name>
# GH_TOKEN / GITHUB_TOKEN are forwarded by NAME only, as pec-container.yaml does for a
# `pr` run; without them the gate refuses publication (E6), which is itself the proof
# that the refusal fails closed.
# Exit: make pr's own exit code; 10+ for a missing prerequisite (named on stderr).
set -uo pipefail

TOOLS_BIN=/opt/l9-tools/bin

if [ "${1:-}" = "--inner" ]; then
  export PATH="$TOOLS_BIN:$PATH"
  remote=https://github.com/Quantum-L9/Cursor-Governance.git
  # The real topology: the governance SSOT is GitHub main (what cli/bootstrap.sh clones);
  # the branch under test is the workspace `make -C <SSOT> pr WS=<workspace>` publishes.
  gov="$HOME/.cursor-governance"
  ws="$HOME/workspace"
  git clone -q --branch main "$remote" "$gov" || { echo "SSOT clone failed" >&2; exit 11; }
  git clone -q --branch "$PEC_PROOF_BRANCH" /src.git "$ws" || { echo "clone failed" >&2; exit 11; }
  git -C "$ws" remote set-url origin "$remote"
  git -C "$ws" fetch -q origin main || { echo "fetch origin/main failed" >&2; exit 12; }
  echo "PEC-PROOF ssot $(git -C "$gov" rev-parse HEAD) ws $(git -C "$ws" rev-parse HEAD)"
  (cd "$gov" && uv sync --locked --extra dev -q) || { echo "uv sync --locked failed" >&2; exit 13; }
  py="$gov/.venv/bin/python"
  for tool in gh gitleaks; do
    "$py" "$ws/ops/scripts/core_binary_lock.py" check "$tool" --bin-dir "$TOOLS_BIN" || exit 14
  done
  "$py" "$gov/ops/autonomy/l4_local.py" --workspace "$ws" begin \
    --contract-id pec-make-pr-proof >/dev/null || exit 15
  "$py" "$gov/ops/autonomy/l4_local.py" --workspace "$ws" authorize-release >/dev/null || exit 15
  echo "PEC-PROOF make pr (OPEN_PR=0)"
  OPEN_PR=0 PR_REMEDIATE=0 make -C "$gov" pr WS="$ws"
  rc=$?
  echo "PEC-PROOF make pr exit $rc"
  exit "$rc"
fi

image="" repo="" branch=""
while [ $# -gt 0 ]; do
  case "$1" in
    --image) image="${2:?}"; shift 2 ;;
    --repo) repo="${2:?}"; shift 2 ;;
    --branch) branch="${2:?}"; shift 2 ;;
    *) echo "unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$image" ] && [ -n "$repo" ] && [ -n "$branch" ] || { echo "usage: $0 --image R --repo D --branch B" >&2; exit 2; }
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
gov="$(cd "$here/../../.." && pwd)"
mounts=()
for tool in gh gitleaks; do
  ok="$(python3 "$gov/ops/scripts/core_binary_lock.py" check "$tool")" \
    || { echo "missing prerequisite: $tool at Core's lock on the host" >&2; exit 10; }
  host="$(readlink -f "${ok##* at }")"
  mounts+=(--volume "$host:$TOOLS_BIN/$tool:ro")
done
ca="${SSL_CERT_FILE:-}"
ca_args=()
if [ -n "$ca" ] && [ -f "$ca" ]; then
  ca_args=(--volume "$ca:/etc/l9/ca-bundle.crt:ro")
  for name in SSL_CERT_FILE REQUESTS_CA_BUNDLE GIT_SSL_CAINFO; do
    ca_args+=(--env "$name=/etc/l9/ca-bundle.crt")
  done
fi
exec docker run --rm --network host \
  --env HTTPS_PROXY --env HTTP_PROXY --env NO_PROXY --env UV_NATIVE_TLS=1 \
  --env GH_TOKEN --env GITHUB_TOKEN \
  --env PEC_PROOF_BRANCH="$branch" --env L9_GOVERNANCE_SURFACE=claude-code \
  --env GIT_AUTHOR_NAME=pec --env GIT_AUTHOR_EMAIL=pec@example.invalid \
  --env GIT_COMMITTER_NAME=pec --env GIT_COMMITTER_EMAIL=pec@example.invalid \
  "${ca_args[@]}" "${mounts[@]}" \
  --volume "$repo:/src.git:ro" --volume "$here/prove_make_pr.sh:/opt/prove_make_pr.sh:ro" \
  "$image" bash /opt/prove_make_pr.sh --inner
