#!/usr/bin/env bash
# In-place catch-up for a named Cursor-Governance clone.
# Never deletes unique bytes. Step 0: if HEAD is not main, park dirt then
# `git switch` to main (feature ref stays). Then park unique main commits,
# dirty tracked, and untracked copies that origin now tracks. Then
# `git reset --keep`. Never stash -u. Never activate_fresh. Never reset
# --hard as the catch-up. Never reset a feature branch onto origin/main.
set -euo pipefail

# Inherit no host git dir — `git -C` is ignored when GIT_DIR is set.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_COMMON_DIR GIT_PREFIX

_FF_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
_FF_SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
# Bare /ff from a Cursor-Governance checkout: this tree + SSOT in parallel.
# /ff --clone and /ff --ssot: one target (other repos). L9_FF_ONE_CLONE=1
# stops the pair from recursing. Fixtures have no identity files → no pair.
_FF_WANT_CLONE=0
_FF_WANT_SSOT=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --clone) _FF_WANT_CLONE=1; shift ;;
    --ssot) _FF_WANT_SSOT=1; shift ;;
    *)
      echo "FAIL: unknown argument $1 (use --clone, --ssot, or neither)" >&2
      exit 2
      ;;
  esac
done
if [ "$_FF_WANT_CLONE" -eq 1 ] && [ "$_FF_WANT_SSOT" -eq 1 ]; then
  echo "FAIL: --clone and --ssot are mutually exclusive; bare /ff pairs both" >&2
  exit 2
fi
for _wkind_cand in \
  "${_FF_ROOT}/ops/scripts/lib/workspace_kind.sh" \
  "$HOME/.cursor-governance/ops/scripts/lib/workspace_kind.sh"; do
  if [ -f "$_wkind_cand" ]; then
    # shellcheck source=../../../ops/scripts/lib/workspace_kind.sh
    . "$_wkind_cand"
    break
  fi
done
unset _wkind_cand

_ff_ssot_path() {
  if [ -e "$HOME/.cursor-governance/.git" ]; then
    cd "$HOME/.cursor-governance" && pwd
    return 0
  fi
  return 1
}

_ff_working_clone() {
  local cand real ssot=""
  if [ -n "${CURSOR_GOVERNANCE_CLONE:-}" ]; then
    cd "${CURSOR_GOVERNANCE_CLONE}" && pwd
    return 0
  fi
  ssot="$(_ff_ssot_path)" || ssot=""
  cand="$(pwd)"
  if declare -F is_governance_identity_tree >/dev/null 2>&1 &&
    is_governance_identity_tree "$cand"; then
    real="$(cd "$cand" && pwd)"
    if [ "$real" != "$ssot" ]; then
      echo "$real"
      return 0
    fi
  fi
  cand="${HOME}/Cursor-Governance"
  if [ -e "$cand/.git" ] &&
    declare -F is_governance_identity_tree >/dev/null 2>&1 &&
    is_governance_identity_tree "$cand"; then
    real="$(cd "$cand" && pwd)"
    if [ "$real" != "$ssot" ]; then
      echo "$real"
      return 0
    fi
  fi
  echo "FAIL: --clone needs a Cursor-Governance working copy (set CURSOR_GOVERNANCE_CLONE)" >&2
  return 1
}

if [ "$_FF_WANT_CLONE" -eq 1 ]; then
  export L9_FF_ONE_CLONE=1
  CURSOR_GOVERNANCE_DIR="$(_ff_working_clone)" || exit 1
  export CURSOR_GOVERNANCE_DIR
elif [ "$_FF_WANT_SSOT" -eq 1 ]; then
  export L9_FF_ONE_CLONE=1
  CURSOR_GOVERNANCE_DIR="$(_ff_ssot_path)" || {
    echo "FAIL: $HOME/.cursor-governance is not a git clone." >&2
    exit 1
  }
  export CURSOR_GOVERNANCE_DIR
fi

_ff_here="${CURSOR_GOVERNANCE_DIR:-$(pwd)}"
_ff_here="$(cd "$_ff_here" && pwd)"
_ff_ssot="$(_ff_ssot_path)" || _ff_ssot=""
if [ -z "${L9_FF_ONE_CLONE:-}" ] &&
  declare -F is_governance_identity_tree >/dev/null 2>&1 &&
  is_governance_identity_tree "$_ff_here"; then
  if [ -z "$_ff_ssot" ]; then
    echo "FAIL: $HOME/.cursor-governance is not a git clone." >&2
    exit 1
  fi
  if [ "$_ff_here" != "$_ff_ssot" ]; then
    echo "ff: parallel this=$_ff_here ssot=$_ff_ssot"
    L9_FF_ONE_CLONE=1 CURSOR_GOVERNANCE_DIR="$_ff_here" bash "$_FF_SELF" &
    _ff_p1=$!
    L9_FF_ONE_CLONE=1 CURSOR_GOVERNANCE_DIR="$_ff_ssot" bash "$_FF_SELF" &
    _ff_p2=$!
    _ff_rc1=0
    _ff_rc2=0
    wait "$_ff_p1" || _ff_rc1=$?
    wait "$_ff_p2" || _ff_rc2=$?
    if [ "$_ff_rc1" -ne 0 ] || [ "$_ff_rc2" -ne 0 ]; then
      echo "FAIL: paired ff this_rc=$_ff_rc1 ssot_rc=$_ff_rc2" >&2
      exit 1
    fi
    exit 0
  fi
fi
unset _ff_here _ff_ssot _FF_SELF _FF_WANT_CLONE _FF_WANT_SSOT
if [ -n "${CURSOR_GOVERNANCE_DIR:-}" ]; then
  CLONE="$(cd "$CURSOR_GOVERNANCE_DIR" && pwd)"
else
  _pwd="$(pwd)"
  _kind="consumer"
  if declare -F classify_workspace_kind >/dev/null 2>&1; then
    _kind="$(classify_workspace_kind "$_pwd")"
  fi
  case "$_kind" in
    ssot|ssot_checkout) CLONE="$(cd "$_pwd" && pwd)" ;;
    *) CLONE="$(cd "$HOME/.cursor-governance" && pwd)" ;;
  esac
  unset _pwd _kind
fi
_SSOT_KEEP_LIB=""
for _ssot_keep_cand in \
  "${_FF_ROOT}/ops/scripts/lib/ssot_machine_local_keep.sh" \
  "${CLONE}/ops/scripts/lib/ssot_machine_local_keep.sh" \
  "$HOME/.cursor-governance/ops/scripts/lib/ssot_machine_local_keep.sh"; do
  if [ -f "$_ssot_keep_cand" ]; then
    _SSOT_KEEP_LIB="$_ssot_keep_cand"
    break
  fi
done
if [ -n "$_SSOT_KEEP_LIB" ]; then
  # shellcheck source=../../../ops/scripts/lib/ssot_machine_local_keep.sh
  . "$_SSOT_KEEP_LIB"
else
  ssot_is_ff_corpus_keep() {
    case "${1#./}" in
      TODO.md|docs/plans/*|reports/repo-index/*|reports/repo-index) return 0 ;;
    esac
    return 1
  }
  ssot_is_machine_local_keep() {
    case "${1#./}" in
      .venv|.venv/*|.env.local|env.local|.claude/settings.local.json|.env.*.local) return 0 ;;
    esac
    return 1
  }
fi
unset _ssot_keep_cand

# Plan files stay at their path. A plan that would block `reset --keep`
# (dirty tracked, or untracked where origin now tracks the same path) is
# copied aside for that reset only, then written back. It is not shelved
# and the catch-up checkout still excludes docs/plans.
_ff_is_plan_path() {
  case "${1#./}" in
    docs/plans|docs/plans/*) return 0 ;;
    *) return 1 ;;
  esac
}

TARGET_BRANCH="${GOVERNANCE_GITHUB_BRANCH:-main}"

export GOVERNANCE_SYNC_PUSH=0
export GOVERNANCE_SYNC_HARD_RESET=0

if [ ! -e "$CLONE/.git" ]; then
  echo "FAIL: $CLONE is not a git clone." >&2
  exit 1
fi

GITDIR_BEFORE="$(git -C "$CLONE" rev-parse --git-common-dir)"
BRANCH_BEFORE="$(git -C "$CLONE" rev-parse --abbrev-ref HEAD)"
HEAD_BEFORE="$(git -C "$CLONE" rev-parse HEAD)"

VENV_BEFORE=""
if [ -e "$CLONE/.venv" ]; then
  VENV_BEFORE="$(cd "$CLONE/.venv" && pwd -P)"
fi

KEEP_BEFORE=""
for _keep_rel in .venv .env.local env.local .claude/settings.local.json; do
  if [ -e "$CLONE/$_keep_rel" ] || [ -L "$CLONE/$_keep_rel" ]; then
    KEEP_BEFORE="${KEEP_BEFORE}${_keep_rel}"$'\n'
  fi
done
for _keep_f in "$CLONE"/.env.*.local; do
  [ -e "$_keep_f" ] || continue
  KEEP_BEFORE="${KEEP_BEFORE}$(basename "$_keep_f")"$'\n'
done
unset _keep_rel _keep_f

UNTRACKED_BEFORE="$(git -C "$CLONE" ls-files --others --exclude-standard | LC_ALL=C sort)"

echo "ff: clone=$CLONE branch=$BRANCH_BEFORE push=0 hard_reset=0 stash_u=0"
echo "ff: keeping .venv, env.local, and corpus (TODO.md, reports/repo-index); docs/plans stays in place; other dirty tracked get preserve refs"

# A bare `fetch origin main` can leave origin/main stale (FETCH_HEAD only)
# on some CI git/refspec layouts; then behind=0 and colliding untracked
# files are never overwritten.
git -C "$CLONE" fetch --quiet origin \
  "+refs/heads/${TARGET_BRANCH}:refs/remotes/origin/${TARGET_BRANCH}"
if ! git -C "$CLONE" rev-parse --verify "origin/$TARGET_BRANCH" >/dev/null 2>&1; then
  echo "FAIL: origin/${TARGET_BRANCH} missing after fetch." >&2
  exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
PRESERVE_BRANCH=""
DIRTY_REF=""
HOLD=""
OVERWRITE_UNTRACKED=""
PARKED_UNTRACKED=0
PLAN_ASIDE=""
CORPUS_KEPT=""
HISTORY_HELD=""
CLONE_KEY="$(printf '%s' "$CLONE" | shasum -a 256 | awk '{print substr($1,1,12)}')"
HOLD_ROOT="${HOME}/.cursor/l9-ff-hold/${CLONE_KEY}/${STAMP}"

if [ -n "$KEEP_BEFORE" ]; then
  mkdir -p "$HOLD_ROOT/machine-local"
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    [ "$rel" = ".venv" ] && continue
    dest="$HOLD_ROOT/machine-local/$rel"
    mkdir -p "$(dirname "$dest")"
    cp -a "$CLONE/$rel" "$dest"
  done <<<"$KEEP_BEFORE"
fi

_blob_at() {
  git -C "$CLONE" rev-parse "${1}:${2}" 2>/dev/null || true
}

_wt_blob() {
  local rel="$1"
  if [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
    git -C "$CLONE" hash-object -- "$rel" 2>/dev/null || true
  else
    printf ''
  fi
}

# Deletion state lives in hold metadata, never in the user filename namespace.
# `$HOLD_ROOT/tracked/<rel>` holds bytes only; a tracked path the worktree had
# deleted is recorded as one line of `$HOLD_ROOT/.l9-ff-deleted.list`. That
# file is a sibling of `tracked/`, so no repo-relative path can spell it and
# the restore walk over `tracked/` can never mistake user data for a marker.
# The retired `<rel>.deleted` stub collided with legitimate `*.deleted` files:
# restore then left them at HEAD and `rm -f`'d the unrelated sibling `<rel>`.
DELETED_LIST_NAME=".l9-ff-deleted.list"

_copy_hold_tracked() {
  local rel="$1"
  local dest="$HOLD_ROOT/tracked/$rel"
  if [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
    mkdir -p "$(dirname "$dest")"
    cp -a "$CLONE/$rel" "$dest"
  else
    mkdir -p "$HOLD_ROOT"
    printf '%s\n' "$rel" >>"$HOLD_ROOT/$DELETED_LIST_NAME"
  fi
}

# Copy a plan aside so `reset --keep` can move the index, then remember
# whether the worktree copy must be written back or the deletion kept.
_hold_plan_aside() {
  local rel="$1"
  local dest="$HOLD_ROOT/plans/$rel"
  mkdir -p "$HOLD_ROOT"
  HOLD="${HOLD:-$HOLD_ROOT}"
  if [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
    mkdir -p "$(dirname "$dest")"
    cp -a "$CLONE/$rel" "$dest"
    PLAN_ASIDE="${PLAN_ASIDE}keep ${rel}"$'\n'
  elif git -C "$CLONE" cat-file -e "HEAD:${rel}" 2>/dev/null; then
    PLAN_ASIDE="${PLAN_ASIDE}delete ${rel}"$'\n'
  fi
  if git -C "$CLONE" cat-file -e "HEAD:${rel}" 2>/dev/null; then
    git -C "$CLONE" restore --source=HEAD --staged --worktree -- "$rel"
  elif [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
    rm -f -- "$CLONE/$rel"
  fi
  echo "ff: plan path held aside for reset --keep: $rel"
}

_restore_plans_in_place() {
  local line action rel src
  [ -n "${PLAN_ASIDE:-}" ] || return 0
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    action="${line%% *}"
    rel="${line#* }"
    if [ "$action" = "delete" ]; then
      rm -f -- "$CLONE/$rel"
      echo "ff: plan path deletion left in place: $rel"
      continue
    fi
    src="$HOLD_ROOT/plans/$rel"
    [ -e "$src" ] || [ -L "$src" ] || continue
    mkdir -p "$(dirname "$CLONE/$rel")"
    cp -a "$src" "$CLONE/$rel"
    echo "ff: plan path restored in place: $rel"
  done <<<"$PLAN_ASIDE"
}

# Copy aside each preserved-history path that HEAD tracks and origin no longer
# does. Copy only: the worktree is not touched here, so a later failure cannot
# lose local edits (those are parked by _park_dirty_tracked as usual).
_hold_untracked_history() {
  local paths=() rel head_has origin_has
  declare -F ssot_untracked_history_paths >/dev/null 2>&1 || return 0
  while IFS= read -r rel; do
    [ -n "$rel" ] && paths+=("$rel")
  done < <(ssot_untracked_history_paths)
  [ "${#paths[@]}" -gt 0 ] || return 0
  head_has="$(git -C "$CLONE" ls-tree -r --name-only HEAD -- "${paths[@]}")"
  [ -n "$head_has" ] || return 0
  origin_has="$(git -C "$CLONE" ls-tree -r --name-only "origin/${TARGET_BRANCH}" -- "${paths[@]}")"
  while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ] || continue
    if printf '%s\n' "$origin_has" | grep -Fxq -- "$rel"; then
      continue
    fi
    mkdir -p "$(dirname "$HOLD_ROOT/history/$rel")"
    cp -a "$CLONE/$rel" "$HOLD_ROOT/history/$rel"
    HOLD="$HOLD_ROOT"
    HISTORY_HELD="${HISTORY_HELD}${rel}"$'\n'
    echo "ff: preserved history held before catch-up: $rel"
  done <<<"$head_has"
}

# Runs after the switch back, so a feature branch that still tracks a path keeps
# its own copy. Only a path the catch-up removed is written back.
_restore_untracked_history() {
  local rel
  [ -n "${HISTORY_HELD:-}" ] || return 0
  while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    if [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
      continue
    fi
    mkdir -p "$(dirname "$CLONE/$rel")"
    cp -a "$HOLD_ROOT/history/$rel" "$CLONE/$rel"
    echo "OK: preserved history restored in place (no longer tracked): $rel"
  done <<<"$HISTORY_HELD"
}

# mode=always: park even at tip (required before switching off a feature branch).
# mode=maybe_leave: leave unique dirt in the worktree when already on origin/main.
_park_dirty_tracked() {
  local mode="$1"
  local DIRTY_TRACKED
  DIRTY_TRACKED="$(git -C "$CLONE" diff --name-only HEAD | LC_ALL=C sort | sed '/^$/d' || true)"
  [ -n "$DIRTY_TRACKED" ] || return 0
  if [ "$mode" = "maybe_leave" ] && [ "${BEHIND:-1}" -eq 0 ] && [ "${AHEAD:-1}" -eq 0 ]; then
    echo "OK: already at origin/${TARGET_BRANCH}; leaving unique dirty tracked in the worktree"
    echo "$DIRTY_TRACKED" | while IFS= read -r rel; do
      [ -z "$rel" ] && continue
      echo "ff: classify path=${rel} class=leave_at_tip"
    done
    return 0
  fi
  mkdir -p "$HOLD_ROOT/tracked"
  HOLD="$HOLD_ROOT"
  local DIRTY_SHA
  DIRTY_SHA="$(git -C "$CLONE" stash create)"
  if [ -z "$DIRTY_SHA" ]; then
    echo "FAIL: dirty tracked files exist but stash create produced no object." >&2
    exit 1
  fi
  DIRTY_REF="refs/l9/preserved/ff-dirty/${STAMP}"
  git -C "$CLONE" update-ref "$DIRTY_REF" "$DIRTY_SHA"
  echo "OK: parked dirty-tracked at ${DIRTY_REF} (${DIRTY_SHA:0:12})"

  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    if _ff_is_plan_path "$rel"; then
      _hold_plan_aside "$rel"
      continue
    fi
    if declare -F ssot_is_ff_corpus_keep >/dev/null 2>&1 && ssot_is_ff_corpus_keep "$rel"; then
      echo "ff: classify path=${rel} class=corpus_keep (worktree bytes preserved; not reset to HEAD)"
      _copy_hold_tracked "$rel"
      CORPUS_KEPT="${CORPUS_KEPT}${rel}"$'\n'
      continue
    fi
    origin_blob="$(_blob_at "origin/${TARGET_BRANCH}" "$rel")"
    wt_blob="$(_wt_blob "$rel")"
    if [ -n "$origin_blob" ] && [ "$wt_blob" = "$origin_blob" ]; then
      class="already_at_origin"
    else
      class="unique"
    fi
    echo "ff: classify path=${rel} class=${class}"
    _copy_hold_tracked "$rel"
    if git -C "$CLONE" cat-file -e "HEAD:${rel}" 2>/dev/null; then
      git -C "$CLONE" restore --source=HEAD --staged --worktree -- "$rel"
    else
      git -C "$CLONE" restore --staged -- "$rel" 2>/dev/null || true
    fi
  done <<<"$DIRTY_TRACKED"
  echo "OK: dirty-tracked copies also at ${HOLD_ROOT}/tracked (never deleted)"
}

_park_overwrite_untracked() {
  local found=""
  local rel dest
  local _trk _org _only _rc
  # Index vs origin/main tree in a fixed two git processes. Do not spawn
  # `ls-files --error-unmatch` per origin path (O(n) process spawns).
  # Do not use `ls-files --others` (untracked-cache / excludesfile miss
  # ignored colliding paths on some CI images).
  _trk="$(mktemp "${TMPDIR:-/tmp}/l9-ff-trk.XXXXXX")"
  _org="$(mktemp "${TMPDIR:-/tmp}/l9-ff-org.XXXXXX")"
  _only="$(mktemp "${TMPDIR:-/tmp}/l9-ff-only.XXXXXX")"
  # One cleanup owner for every way out of this function: normal return, the
  # explicit failure below, and an errexit/signal abort in the parking loop.
  # Paths are expanded into the trap text now, so the handler does not depend
  # on locals that are gone by the time EXIT fires. The handler clears both
  # traps as its last act, so it is scoped to THIS function rather than firing
  # on every later function return and rather than sitting installed where a
  # future trap would silently replace it.
  trap "rm -f '$_trk' '$_org' '$_only'; trap - RETURN EXIT" RETURN EXIT
  # A failure in this computation must NEVER degrade to "nothing to park":
  # the caller runs a destructive `reset --keep` next, so an empty result
  # silently overwrites every ignored colliding copy. The set difference is
  # computed into a real file and its status checked BEFORE the loop; the
  # earlier `< <(comm ...)` form hid a non-zero comm behind an empty read,
  # which is precisely the failure mode that loses unique work.
  _rc=0
  git -C "$CLONE" ls-files | LC_ALL=C sort >"$_trk" || _rc=$?
  if [ "$_rc" -eq 0 ]; then
    git -C "$CLONE" ls-tree -r --name-only "origin/${TARGET_BRANCH}" \
      | LC_ALL=C sort >"$_org" || _rc=$?
  fi
  if [ "$_rc" -eq 0 ]; then
    # `comm` requires its inputs sorted in ITS OWN collation, and GNU comm
    # honours LC_COLLATE. Both inputs are byte-sorted under LC_ALL=C, so comm
    # must compare under LC_ALL=C as well: inheriting a developer's non-C
    # locale yields a silently incomplete origin-only set, and every path it
    # drops is an untracked copy that reset --keep then overwrites.
    LC_ALL=C comm -13 "$_trk" "$_org" >"$_only" || _rc=$?
  fi
  if [ "$_rc" -ne 0 ]; then
    echo "FAIL: /ff could not compute the origin-only path set (exit $_rc)." >&2
    echo "      Refusing to continue: reset --keep would overwrite untracked copies." >&2
    return 1
  fi
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    if _ff_is_plan_path "$rel"; then
      if [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
        _hold_plan_aside "$rel"
      fi
      continue
    fi
    if [ -e "$CLONE/$rel" ] || [ -L "$CLONE/$rel" ]; then
      found="${found}${rel}"$'\n'
    fi
  done <"$_only"
  OVERWRITE_UNTRACKED="$found"
  [ -n "$OVERWRITE_UNTRACKED" ] || return 0
  PARKED_UNTRACKED=1
  HOLD="${HOLD:-$HOLD_ROOT}"
  mkdir -p "$HOLD"
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    dest="$HOLD/untracked/$rel"
    mkdir -p "$(dirname "$dest")"
    mv "$CLONE/$rel" "$dest"
    echo "OK: parked untracked-that-main-tracks: $rel -> $dest"
  done <<<"$OVERWRITE_UNTRACKED"
}

_switch_to_target() {
  if git -C "$CLONE" show-ref --verify --quiet "refs/heads/${TARGET_BRANCH}"; then
    if ! git -C "$CLONE" switch --quiet "$TARGET_BRANCH"; then
      echo "FAIL: git switch ${TARGET_BRANCH} aborted after parking dirt." >&2
      echo "Feature ref ${BRANCH_BEFORE} is unchanged. Dirty park: ${DIRTY_REF:-none}. Hold: ${HOLD:-none}." >&2
      exit 1
    fi
  else
    if ! git -C "$CLONE" switch --quiet -c "$TARGET_BRANCH" --track "origin/${TARGET_BRANCH}"; then
      echo "FAIL: could not create local ${TARGET_BRANCH} tracking origin/${TARGET_BRANCH}." >&2
      echo "Feature ref ${BRANCH_BEFORE} is unchanged. Dirty park: ${DIRTY_REF:-none}. Hold: ${HOLD:-none}." >&2
      exit 1
    fi
  fi
  echo "OK: step 0 switched ${BRANCH_BEFORE} -> ${TARGET_BRANCH} (ref ${BRANCH_BEFORE} unchanged)"
}

_switch_back_to_prior() {
  if [ "$BRANCH_BEFORE" = "$TARGET_BRANCH" ]; then
    return 0
  fi
  if [ "$BRANCH_BEFORE" = "HEAD" ]; then
    echo "OK: started detached; staying on ${TARGET_BRANCH} after catch-up"
    return 0
  fi
  if ! git -C "$CLONE" switch --quiet "$BRANCH_BEFORE"; then
    echo "FAIL: git switch back to ${BRANCH_BEFORE} aborted after catch-up." >&2
    echo "main is at origin/${TARGET_BRANCH}. Dirty park: ${DIRTY_REF:-none}. Hold: ${HOLD_ROOT}." >&2
    exit 1
  fi
  echo "OK: restored HEAD to ${BRANCH_BEFORE} after catch-up (main ref unchanged)"
}

_restore_parked_homes() {
  local src rel dest
  RESTORED_TRACKED=""
  RESTORED_UNTRACKED=""
  HELD_UNTRACKED=""
  # Every entry under tracked/ is user bytes: restore it to its own path,
  # whatever its name. Deletions are applied from the manifest afterwards and
  # only for the paths it names, so no sibling is ever removed by inference.
  if [ -d "$HOLD_ROOT/tracked" ]; then
    while IFS= read -r -d '' src; do
      rel="${src#"$HOLD_ROOT/tracked/"}"
      [ -n "$rel" ] || continue
      dest="$CLONE/$rel"
      mkdir -p "$(dirname "$dest")"
      cp -a "$src" "$dest"
      RESTORED_TRACKED="${RESTORED_TRACKED}${rel}"$'\n'
      echo "OK: restored parked $rel to original home"
    done < <(find "$HOLD_ROOT/tracked" \( -type f -o -type l \) -print0)
  fi
  if [ -f "$HOLD_ROOT/$DELETED_LIST_NAME" ]; then
    while IFS= read -r rel; do
      [ -n "$rel" ] || continue
      rm -f "$CLONE/$rel" 2>/dev/null || true
      RESTORED_TRACKED="${RESTORED_TRACKED}${rel}"$'\n'
      echo "OK: restored parked deletion for $rel to original home"
    done <"$HOLD_ROOT/$DELETED_LIST_NAME"
  fi
  if [ -d "$HOLD_ROOT/untracked" ]; then
    while IFS= read -r -d '' src; do
      rel="${src#"$HOLD_ROOT/untracked/"}"
      [ -n "$rel" ] || continue
      if git -C "$CLONE" ls-files --error-unmatch -- "$rel" >/dev/null 2>&1; then
        HELD_UNTRACKED="${HELD_UNTRACKED}${rel}"$'\n'
        echo "OK: held colliding untracked $rel (now tracked; original copy remains in hold)"
        continue
      fi
      dest="$CLONE/$rel"
      mkdir -p "$(dirname "$dest")"
      cp -a "$src" "$dest"
      RESTORED_UNTRACKED="${RESTORED_UNTRACKED}${rel}"$'\n'
      echo "OK: restored parked untracked $rel to original home"
    done < <(find "$HOLD_ROOT/untracked" \( -type f -o -type l \) -print0)
  fi
}

_write_ff_restore_receipt() {
  local branch_after dest
  branch_after="$(git -C "$CLONE" rev-parse --abbrev-ref HEAD)"
  dest="$CLONE/.l9/ff-restore-receipt.json"
  mkdir -p "$CLONE/.l9"
  HOLD_ROOT="$HOLD_ROOT" CLONE="$CLONE" BRANCH_BEFORE="$BRANCH_BEFORE" \
    BRANCH_AFTER="$branch_after" TARGET_BRANCH="$TARGET_BRANCH" \
    RESTORED_TRACKED="${RESTORED_TRACKED:-}" RESTORED_UNTRACKED="${RESTORED_UNTRACKED:-}" \
    HELD_UNTRACKED="${HELD_UNTRACKED:-}" DIRTY_REF="${DIRTY_REF:-}" \
    dest="$dest" python3 - <<'PY'
import json
import os
from pathlib import Path

def lines(raw):
    return [item for item in (raw or "").splitlines() if item]

receipt = {
    "schema": "l9.ff-restore.v1",
    "branch_before": os.environ["BRANCH_BEFORE"],
    "branch_after": os.environ["BRANCH_AFTER"],
    "target_branch": os.environ["TARGET_BRANCH"],
    "hold": os.environ.get("HOLD_ROOT", ""),
    "dirty_ref": os.environ.get("DIRTY_REF", ""),
    "restored_tracked": lines(os.environ.get("RESTORED_TRACKED", "")),
    "restored_untracked": lines(os.environ.get("RESTORED_UNTRACKED", "")),
    "held_untracked_colliding": lines(os.environ.get("HELD_UNTRACKED", "")),
}
path = Path(os.environ["dest"])
path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"OK: wrote restore receipt {path}")
PY
}

# Before any switch or reset: both delete files the target does not track.
_hold_untracked_history

if [ "$BRANCH_BEFORE" != "$TARGET_BRANCH" ]; then
  echo "ff: step 0 — park then switch to ${TARGET_BRANCH} (do not reset ${BRANCH_BEFORE})"
  _park_dirty_tracked always
  _park_overwrite_untracked
  _switch_to_target
fi

_is_shallow_or_grafted() {
  if [ "$(git -C "$CLONE" rev-parse --is-shallow-repository 2>/dev/null || true)" = "true" ]; then
    return 0
  fi
  local _shallow _grafts
  _shallow="$(git -C "$CLONE" rev-parse --git-path shallow 2>/dev/null || true)"
  if [ -n "$_shallow" ] && [ -f "$_shallow" ]; then
    return 0
  fi
  _grafts="$(git -C "$CLONE" rev-parse --git-path info/grafts 2>/dev/null || true)"
  if [ -n "$_grafts" ] && [ -s "$_grafts" ]; then
    return 0
  fi
  return 1
}

# SHA-first tip compare. Shallow/grafted rev-list counts lie (missing parents
# look like unique commits). Never unshallow. Never merge --ff-only.
_HEAD_SHA="$(git -C "$CLONE" rev-parse HEAD)"
_ORIGIN_SHA="$(git -C "$CLONE" rev-parse "origin/${TARGET_BRANCH}")"
AHEAD=0
BEHIND=0
if [ "$_HEAD_SHA" = "$_ORIGIN_SHA" ]; then
  echo "ff: tip compare SHA-equal ${_HEAD_SHA} (at-tip)"
elif _is_shallow_or_grafted; then
  if git -C "$CLONE" merge-base --is-ancestor HEAD "origin/${TARGET_BRANCH}" 2>/dev/null; then
    BEHIND=1
    echo "ff: tip compare SHA-unequal shallow/grafted; HEAD ancestor of origin (no unique commits)"
  else
    AHEAD=1
    BEHIND=1
    echo "ff: tip compare SHA-unequal shallow/grafted; preserve unique HEAD"
  fi
else
  if git -C "$CLONE" merge-base --is-ancestor HEAD "origin/${TARGET_BRANCH}" 2>/dev/null; then
    BEHIND="$(git -C "$CLONE" rev-list --count "HEAD..origin/${TARGET_BRANCH}")"
  else
    AHEAD="$(git -C "$CLONE" rev-list --count "origin/${TARGET_BRANCH}..HEAD")"
    BEHIND="$(git -C "$CLONE" rev-list --count "HEAD..origin/${TARGET_BRANCH}")"
  fi
fi
unset _HEAD_SHA _ORIGIN_SHA

if [ "$AHEAD" -gt 0 ]; then
  PRESERVE_REF="refs/l9/preserved/ff/${STAMP}"
  PRESERVE_BRANCH="l9/ff-preserve-${STAMP}"
  git -C "$CLONE" update-ref "$PRESERVE_REF" HEAD
  git -C "$CLONE" branch "$PRESERVE_BRANCH" HEAD
  echo "OK: preserved ${AHEAD} unique commit(s) at ${PRESERVE_BRANCH} (${PRESERVE_REF})"
fi

# All dirty tracked paths block `reset --keep` ("not uptodate"), including
# files origin did not touch and clones with no merge-base. Do not use
# a triple-dot vs origin — that fails on unrelated history and misses
# non-overlapping dirt. leave_at_tip only applies when already on main.
_park_dirty_tracked maybe_leave

# origin/main may now track a path that is still untracked here. reset --keep
# may leave that worktree copy untouched. Intersect origin's tree with the
# index (`git ls-files`, not `--others`) via `comm -13`, then test worktree
# existence. That still sees gitignored colliding copies. High-velocity:
# two git processes, never one `ls-files --error-unmatch` per origin path.
_park_overwrite_untracked

if [ "$BEHIND" -eq 0 ] && [ "$AHEAD" -eq 0 ]; then
  echo "OK: already at origin/${TARGET_BRANCH} ($(git -C "$CLONE" rev-parse --short HEAD))"
else
  if ! git -C "$CLONE" reset --keep "origin/${TARGET_BRANCH}"; then
    _restore_plans_in_place
    echo "FAIL: git reset --keep aborted — a dirty tracked file would be overwritten." >&2
    echo "Work is still in the worktree. Unique commits: ${PRESERVE_BRANCH:-none}. Dirty park: ${DIRTY_REF:-none}. Hold: ${HOLD:-none}." >&2
    exit 1
  fi
fi

# Force origin blobs onto every colliding path and the rest of the tip.
# `reset --keep` plus an empty OVERWRITE list left CI with the local copy.
# docs/plans is excluded; plan bytes are written back after this checkout.
if [ "$BEHIND" -gt 0 ] || [ "$AHEAD" -gt 0 ] || [ -n "$OVERWRITE_UNTRACKED" ] || [ "$PARKED_UNTRACKED" -eq 1 ]; then
  if ! git -C "$CLONE" checkout -f "origin/${TARGET_BRANCH}" -- . ':(exclude)docs/plans'; then
    _restore_plans_in_place
    echo "FAIL: checkout of origin/${TARGET_BRANCH} aborted after reset --keep." >&2
    echo "Hold: ${HOLD:-none}." >&2
    exit 1
  fi
fi
_restore_plans_in_place

if [ -d "$HOLD_ROOT/machine-local" ] && [ -n "$KEEP_BEFORE" ]; then
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    [ "$rel" = ".venv" ] && continue
    src="$HOLD_ROOT/machine-local/$rel"
    [ -e "$src" ] || [ -L "$src" ] || continue
    mkdir -p "$(dirname "$CLONE/$rel")"
    cp -a "$src" "$CLONE/$rel"
    chmod go-rwx "$CLONE/$rel" 2>/dev/null || true
    echo "OK: restored machine-local $rel after catch-up"
  done <<<"$KEEP_BEFORE"
fi

_switch_back_to_prior
_restore_untracked_history
_restore_parked_homes
_write_ff_restore_receipt

GITDIR_AFTER="$(git -C "$CLONE" rev-parse --git-common-dir)"
BRANCH_AFTER="$(git -C "$CLONE" rev-parse --abbrev-ref HEAD)"
if [ "$GITDIR_BEFORE" != "$GITDIR_AFTER" ]; then
  echo "FAIL: gitdir changed (swap). This is not an in-place catch-up." >&2
  exit 2
fi
_MAIN_SHA="$(git -C "$CLONE" rev-parse "refs/heads/${TARGET_BRANCH}")"
_ORIGIN_SHA="$(git -C "$CLONE" rev-parse "origin/${TARGET_BRANCH}")"
if [ "$_MAIN_SHA" != "$_ORIGIN_SHA" ]; then
  echo "FAIL: ${TARGET_BRANCH} ref is not at origin/${TARGET_BRANCH} after catch-up." >&2
  exit 2
fi
unset _MAIN_SHA _ORIGIN_SHA
_EXPECTED_BRANCH="$BRANCH_BEFORE"
if [ "$BRANCH_BEFORE" = "HEAD" ]; then
  _EXPECTED_BRANCH="$TARGET_BRANCH"
fi
if [ "$BRANCH_AFTER" != "$_EXPECTED_BRANCH" ]; then
  echo "FAIL: expected HEAD on ${_EXPECTED_BRANCH} after restore, got ${BRANCH_AFTER}." >&2
  exit 2
fi
unset _EXPECTED_BRANCH

if [ -n "$VENV_BEFORE" ]; then
  if [ ! -e "$CLONE/.venv" ]; then
    echo "FAIL: .venv missing after catch-up — clone was clobbered." >&2
    exit 2
  fi
  VENV_AFTER="$(cd "$CLONE/.venv" && pwd -P)"
  if [ "$VENV_BEFORE" != "$VENV_AFTER" ]; then
    echo "FAIL: .venv path changed (${VENV_BEFORE} -> ${VENV_AFTER})." >&2
    exit 2
  fi
  echo "OK: .venv still at $CLONE/.venv"
fi

if [ -n "$KEEP_BEFORE" ]; then
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    if [ ! -e "$CLONE/$rel" ] && [ ! -L "$CLONE/$rel" ]; then
      echo "FAIL: machine-local keep path missing after catch-up: $rel" >&2
      exit 2
    fi
    echo "OK: kept $rel"
  done <<<"$KEEP_BEFORE"
fi

UNTRACKED_AFTER="$(git -C "$CLONE" ls-files --others --exclude-standard | LC_ALL=C sort)"
# Same collation contract as the origin-only scan: both lists are byte-sorted
# under LC_ALL=C above, so this comparison must run under LC_ALL=C too. This
# one guards the never-lose-unique-work verification itself, where an
# incomplete diff reads as "nothing went missing".
MISSING_UNTRACKED="$(LC_ALL=C comm -23 <(printf '%s\n' "$UNTRACKED_BEFORE") <(printf '%s\n' "$UNTRACKED_AFTER") | sed '/^$/d' || true)"
if [ -n "$MISSING_UNTRACKED" ]; then
  STILL_MISSING=""
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    if git -C "$CLONE" ls-files --error-unmatch -- "$rel" >/dev/null 2>&1; then
      continue
    fi
    if [ -n "$HOLD" ] && [ -e "$HOLD/untracked/$rel" ]; then
      continue
    fi
    STILL_MISSING="${STILL_MISSING}${rel}"$'\n'
  done <<<"$MISSING_UNTRACKED"
  if [ -n "$STILL_MISSING" ]; then
    echo "FAIL: untracked paths disappeared and are not tracked or held:" >&2
    printf '%s' "$STILL_MISSING" >&2
    exit 2
  fi
fi

echo "OK: in-place catch-up ($CLONE @ $(git -C "$CLONE" rev-parse --short HEAD); was ${HEAD_BEFORE:0:12}; behind_was=${BEHIND} ahead_was=${AHEAD})"
if [ -n "$RESTORED_TRACKED" ] || [ -n "$RESTORED_UNTRACKED" ]; then
  echo "OK: parked files restored to original homes (HEAD=${BRANCH_AFTER})"
fi
if [ -n "$DIRTY_REF" ]; then
  echo "OK: dirty-tracked also remains at ${DIRTY_REF} (never deleted)"
fi
if [ -n "$HOLD" ]; then
  echo "OK: parked copies remain at ${HOLD}"
fi
exit 0
