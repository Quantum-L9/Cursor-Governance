#!/usr/bin/env bash
# After a successful local PR gate: push, open/reuse PR, subscribe, emit remediation handoff.
# Invoked by `make pr` (any capitalization). Skip open: OPEN_PR=0. Skip remediate: PR_REMEDIATE=0.
# PUSH_ONLY=1: still run L4 + push (make pr checkers already ran); do not open a PR.
# Do not run a separate gate-only pass before `make pr`.
set -euo pipefail

WS="${1:-${WS:-$(pwd)}}"
WS="$(cd "$WS" && pwd)"
PR_BASE="${PR_BASE:-origin/main}"
BASE_REF="${PR_BASE#origin/}"
PR_REMEDIATE="${PR_REMEDIATE:-1}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=resolve_governance_paths.sh
source "$SCRIPT_DIR/resolve_governance_paths.sh"
if ! resolve_governance_paths; then
  GOV_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
fi
# shellcheck source=lib/fetch_receipt.sh
source "$SCRIPT_DIR/lib/fetch_receipt.sh"
# shellcheck source=lib/resolve_pr_stack.sh
source "$SCRIPT_DIR/lib/resolve_pr_stack.sh"
GOV_ROOT="${GOV_ROOT:-}"
if [[ -z "$GOV_ROOT" ]]; then
  GOV_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
fi
if is_l9_isolate_workspace "$WS"; then
  bind_isolate_toolchain "$WS" "$HOME/.cursor-governance"
fi

cd "$WS"

# Same reason as run_pr_gate.sh: l4_local.py and friends need the project
# interpreter (3.11+). Under the system 3.9 the L4 check dies on an import and
# is read as "release not authorized", blocking a PR that is in fact cleared.
if [[ -x "$GOV_ROOT/.venv/bin/python" ]]; then
  export PATH="$GOV_ROOT/.venv/bin:$PATH"
fi

# Never-lose restore + soft dirty WARN (reports/.l9 scratch do not force cleanup).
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
_meaningful_dirty() {
  # Paths that should still WARN — exclude scratch prefixes.
  git status --porcelain | while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    path="${line:3}"
    path="${path#\"}"
    path="${path%\"}"
    case "$path" in
      reports/*|current_work/*|C_GOV_FILES/*|.l9/*|.l9) ;;
      *) printf '%s\n' "$line" ;;
    esac
  done
}

_scratch_hold_restore

if ! command -v gh >/dev/null 2>&1; then
  echo "FAIL: gh CLI required to open a PR (https://cli.github.com/)"
  exit 1
fi

branch="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$branch" == "HEAD" ]]; then
  echo "FAIL: detached HEAD — create a feature branch at HEAD before opening a PR (run the line below as its own call):"
  echo "  Run: git switch -c TASK_BRANCH"
  exit 1
fi
if [[ "$branch" == "main" || "$branch" == "master" ]]; then
  echo "FAIL: on '$branch' — create a feature branch (git switch -c carries the commits and any dirty files),"
  echo "      commit your work there, then publish; run each line below as its own call, in order:"
  echo "  Run: git switch -c TASK_BRANCH"
  echo "  Run: python3 ops/autonomy/l4_local.py begin"
  echo "  Run: python3 ops/autonomy/l4_local.py authorize-release"
  echo "  Run: PR_REMEDIATE=0 make pr"
  exit 1
fi

# Bind the unique chain tip before fetch/overlap so the PR opens against the
# same base the local publication gate already validated. Receipt reuse skips a second gh round-trip.
pr_stack_apply_publish_base "$WS" || exit $?
export PR_BASE
BASE_REF="${PR_BASE#origin/}"

# Pre-publication base refresh (L9 Multi-Agent Main-Bound Execution Contract
# §11 / invariant E5). The branch must be evaluated against the CURRENT
# origin/main, not against the SHA the task started from — other agents merge
# while this one works. Fetch failure means the collision state cannot be
# determined, which denies publication (§14 / E6) without touching local work.
echo "--- refresh base ($PR_BASE) ---"
if fetch_receipt_reusable "$WS" "$BASE_REF"; then
  echo "OK: reuse fetch-receipt (age < ${FETCH_RECEIPT_TTL_S}s, sha matches origin/$BASE_REF)"
# fetch_origin_branch (lib/git_remote_head.sh, via resolve_pr_stack.sh) writes
# refs/remotes/origin/$BASE_REF itself: a bare `git fetch origin <base>` only
# fills FETCH_HEAD in a single-branch clone, so a stacked base stayed missing.
elif ! fetch_origin_branch "$WS" "$BASE_REF"; then
  echo "FAIL: cannot fetch origin/$BASE_REF — current-main collision state is"
  echo "      undeterminable, so publication is denied. Local work is unaffected."
  exit 1
else
  fetch_receipt_write "$WS" "$BASE_REF" "$(git rev-parse "origin/$BASE_REF")"
fi

if ! git rev-parse --verify "$PR_BASE" >/dev/null 2>&1; then
  echo "FAIL: missing base ref $PR_BASE (fetch or set PR_BASE)"
  exit 1
fi

# Main-bound execution gate (E2/E3/E4): ancestry, no direct main push, PR
# targets main unless an exception is explicitly authorized.
_MAIN_BOUND_GATE="$GOV_ROOT/ops/scripts/main_bound_check.py"
if [[ -f "$_MAIN_BOUND_GATE" ]]; then
  echo "--- main-bound execution gate ---"
  if ! python3 "$_MAIN_BOUND_GATE" --workspace "$WS" --base "$PR_BASE"; then
    echo "FAIL: main-bound execution gate blocked publication"
    exit 1
  fi
fi

ahead="$(git rev-list --count "${PR_BASE}..HEAD" 2>/dev/null || echo 0)"
if [[ "${ahead:-0}" -eq 0 ]]; then
  echo "FAIL: no commits on '$branch' ahead of $PR_BASE — commit your work first, then re-run make pr"
  exit 1
fi

# Generated-heal paths left dirty by deterministic preparation are committed
# before publication (#862): the gate validated the tree WITH them, so pushing
# without them publishes a tree nothing validated. The commit itself changes no
# bytes, but the heal that produced them ran AFTER authorize-release, so the
# attested tree is not this one; _rebind_l4_after_generated_heal below handles
# that (#1069). Any other dirt keeps the WARN. A classification or commit
# failure blocks publication.
# BEGIN generated-heal-commit
_commit_generated_heal() {
  local prefixes path prefix line
  local -a heal=()
  if ! prefixes="$(python3 "$GOV_ROOT/ops/scripts/sync_generated_artifacts.py" --print-generated-prefixes)"; then
    echo "FAIL: cannot list generated prefixes; refusing to publish a tree with unclassified dirt"
    return 1
  fi
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    path="${line:3}"
    path="${path#\"}"
    path="${path%\"}"
    while IFS= read -r prefix; do
      [[ -z "$prefix" ]] && continue
      if [[ "$path" == "$prefix"* ]]; then
        heal+=("$path")
        break
      fi
    done <<<"$prefixes"
  done <<<"$(_meaningful_dirty)"
  if [[ ${#heal[@]} -eq 0 ]]; then
    return 0
  fi
  echo "--- commit generated heal (${#heal[@]} path(s)) ---"
  printf '  %s\n' "${heal[@]}"
  if ! git add -- "${heal[@]}"; then
    echo "FAIL: could not stage generated-heal paths; nothing pushed"
    return 1
  fi
  if ! git diff --cached --quiet -- "${heal[@]}"; then
    if ! git commit --no-edit -q -m "chore(generated): commit generated heal before publish" -- "${heal[@]}"; then
      echo "FAIL: could not commit generated-heal paths; nothing pushed"
      return 1
    fi
  fi
  echo "OK: committed generated heal — publishing the tree the gate validated"
}
# END generated-heal-commit
# #1069 (CL12): a heal after authorize-release moves the tree past the attested
# subject. authorize-release now heals before it freezes, so this is the
# residual case. rebind-generated writes a NEW receipt for the new head, linked
# to the original's lineage, only when it independently verifies the delta is
# generated output of an unchanged generator over unchanged inputs; otherwise
# it refuses, and the L4 remote check below fails "L4 receipt stale" as before.
# Never fatal here: that remote check is the authority.
_rebind_l4_after_generated_heal() {
  local prior="$1" now
  now="$(git rev-parse HEAD)"
  [[ -n "$prior" && "$now" != "$prior" ]] || return 0
  [[ -f "$L4_CLI" && "${L9_L4_LOCAL_AUTONOMY:-1}" != "0" ]] || return 0
  echo "--- L4 re-attest generated heal (${prior:0:12} -> ${now:0:12}) ---"
  if python3 "$L4_CLI" --workspace "$WS" rebind-generated \
      --from-head "$prior" --generator-root "$GOV_ROOT" >/dev/null; then
    echo "OK: new L4 receipt for ${now:0:12} (generated-only delta, lineage to ${prior:0:12})"
  else
    echo "WARN: generated heal not re-attested — the L4 remote check below decides" >&2
  fi
}
L4_CLI="${GOV_ROOT}/ops/autonomy/l4_local.py"
_heal_prior_head="$(git rev-parse HEAD)"
if [[ -n "$(_meaningful_dirty)" ]]; then
  _commit_generated_heal || exit 1
fi
_rebind_l4_after_generated_heal "$_heal_prior_head"

meaningful="$(_meaningful_dirty || true)"
if [[ -n "$meaningful" ]]; then
  echo "WARN: working tree has non-scratch dirty paths — PR will only include committed changes on '$branch'"
  printf '%s\n' "$meaningful"
elif [[ -n "$(git status --porcelain)" ]]; then
  echo "OK: dirty tree is only reports/.l9 scratch — no cleanup needed for make pr"
fi

# L4 local autonomy — no mid-execution push; require release receipt.
# Reuse the preflight receipt when HEAD is unchanged (one check-remote per HEAD).
L4_CLI="${GOV_ROOT}/ops/autonomy/l4_local.py"
_L4_RECEIPT="$WS/.l9/pr/l4-preflight.json"
if [[ -f "$L4_CLI" && "${L9_L4_LOCAL_AUTONOMY:-1}" != "0" ]]; then
  _l4_head="$(git rev-parse HEAD)"
  _l4_reuse=0
  if [[ -f "$_L4_RECEIPT" ]]; then
    if python3 - "$_L4_RECEIPT" "$_l4_head" <<'PY'
import json, sys
path, head = sys.argv[1], sys.argv[2]
try:
    doc = json.loads(open(path, encoding="utf-8").read())
except (OSError, json.JSONDecodeError):
    raise SystemExit(1)
raise SystemExit(0 if doc.get("schema") == "l9.l4_preflight.v1" and doc.get("head") == head and doc.get("result") == "pass" else 1)
PY
    then
      echo "OK: L4 preflight receipt reused (HEAD unchanged)"
      _l4_reuse=1
    fi
  fi
  if [[ "$_l4_reuse" -eq 0 ]]; then
    echo "--- L4 local autonomy remote check ---"
    if ! python3 "$L4_CLI" --workspace "$WS" check-remote; then
      echo "FAIL: L4 blocks push/PR until authorize-release binds this tree."
      echo "      pr-preflight should have caught this — drift if you reached here via make pr."
      echo "      Run each line below as its own call, in order (begin only if no L4 phase exists):"
      echo "  Run: python3 ops/autonomy/l4_local.py begin"
      echo "  Run: python3 ops/autonomy/l4_local.py authorize-release"
      echo "  Run: PR_REMEDIATE=0 make pr"
      exit 1
    fi
  fi
fi

# PR overlap guardrail (PR_OVERLAP_GUARDRAIL_V1) — fail-closed pre-push check
# against already-open PRs, evaluated against the base just refreshed above.
# Absent on older governance tips (consumer repos): skip silently. Under
# autonomous publication an undeterminable collision state (gh/network loss)
# now DENIES rather than warning (§14 / E6); an interactive operator still gets
# the WARN. A detected non-generated textual conflict blocks. PR_STACK=auto
# re-resolves the base to the overlapping open PR's head (never main).
_OVERLAP_GATE="$GOV_ROOT/ops/scripts/pr_overlap_check.py"
_OVERLAP_RECEIPT="$WS/.l9/pr/overlap-receipt.json"
if [[ -f "$_OVERLAP_GATE" ]]; then
  echo "--- PR overlap gate (PR_OVERLAP=${PR_OVERLAP:-block}) ---"
  mkdir -p "$WS/.l9/pr"
  if ! _overlap_out="$(
    python3 "$_OVERLAP_GATE" --workspace "$WS" --base "$PR_BASE" \
      --reuse-receipt "$_OVERLAP_RECEIPT" --write-receipt "$_OVERLAP_RECEIPT" 2>&1
  )"; then
    printf '%s\n' "$_overlap_out"
    echo "FAIL: PR overlap gate blocked push (PR_OVERLAP=${PR_OVERLAP:-block})"
    exit 1
  fi
  printf '%s\n' "$_overlap_out"
  _stack_base="$(printf '%s\n' "$_overlap_out" | sed -n 's/^STACK_BASE=//p' | tail -1)"
  if [[ -n "$_stack_base" ]]; then
    PR_BASE="origin/$_stack_base"
    BASE_REF="$_stack_base"
    echo "NOTE: stacked base re-resolved to open PR head (PR_STACK=auto): $PR_BASE"
  fi
fi

echo "--- open PR (branch=$branch base=$BASE_REF; $ahead commit(s) ahead) ---"
# Re-attest a HEAD that push recovery moved (audit R3). The gate and the L4
# receipt above were checked against the tree that existed BEFORE the recovery
# merge; the merge (and any generated-artifact heal commit) produces a tree
# nothing has validated and a HEAD nothing has attested. Retrying the push on
# it published an unvalidated tree under a receipt for a different sha. So:
#   1. run_pr_gate.sh on the recovered tree (receipt reuse cannot match — the
#      content digest changed — so this is a real run);
#   2. l4_local.py extend-release, which re-binds the receipt only when the
#      attested sha is an ancestor of the new HEAD on the same branch;
#   3. check-remote once more, exactly as the first attempt did.
# Any step failing leaves the merge in the tree and pushes nothing: the operator
# re-runs authorize-release, then make pr, on a tree they can now see.
_reattest_recovered_head() {
  local prior="$1" now
  now="$(git rev-parse HEAD)"
  if [[ "$now" == "$prior" ]]; then
    return 0
  fi
  echo "--- re-attest recovered HEAD (${prior:0:12} -> ${now:0:12}) ---"
  if ! ( cd "$WS" && WS="$WS" PR_BASE="$PR_BASE" bash "$GOV_ROOT/ops/scripts/run_pr_gate.sh" ); then
    echo "FAIL: recovered tree failed the local PR gate; nothing pushed."
    echo "      Fix what the gate reported, then run each line below as its own call, in order:"
    echo "  Run: python3 ops/autonomy/l4_local.py authorize-release"
    echo "  Run: PR_REMEDIATE=0 make pr"
    return 1
  fi
  if [[ -f "$L4_CLI" && "${L9_L4_LOCAL_AUTONOMY:-1}" != "0" ]]; then
    if ! python3 "$L4_CLI" --workspace "$WS" extend-release \
        --from-head "$prior" --reason "push-recovery merge of origin/$BASE_REF"; then
      echo "FAIL: L4 receipt could not be extended to the recovered HEAD; nothing pushed."
      echo "      Run each line below as its own call, in order:"
      echo "  Run: python3 ops/autonomy/l4_local.py authorize-release"
      echo "  Run: PR_REMEDIATE=0 make pr"
      return 1
    fi
    if ! python3 "$L4_CLI" --workspace "$WS" check-remote; then
      echo "FAIL: L4 blocks push of the recovered HEAD; nothing pushed."
      return 1
    fi
  fi
  echo "OK: recovered HEAD re-attested (gate + L4)"
}

# T-CI019: bounded recover on a rejected push. Never rewrite history.
# Attempt, then at most one fetch + merge --no-edit + generated regen +
# re-attestation + retry (N<=2).
_push_with_bounded_recover() {
  local attempt=1 max=2 prior_head push_err pushed
  # MQ-e item 1 helpers are defined here, not at top level, so the push site
  # stays one self-contained function.
  # MQ-e item 1: is this repository's base a merge-queue base? Prints
  # queue | plain | missing:<file> | error:<why>. One parser, one verdict (R10):
  # the list is read by merge_gate.load_merge_queues, the loader the MQ-c gate
  # uses, so a list the gate rejects is rejected here too and the verdict cannot
  # diverge. ops/config/merge-queue.json ships with an empty list; a missing
  # file is a broken install, not "no queue" (R10-MISSING).
  # L9_MERGE_QUEUE_FILE overrides the path, as it does for the gate.
  _merge_queue_base_kind() {
    local file="${L9_MERGE_QUEUE_FILE:-${GOV_ROOT:-}/ops/config/merge-queue.json}"
    local py="python3"
    [ -x "${GOV_ROOT:-}/.venv/bin/python" ] && py="${GOV_ROOT}/.venv/bin/python"
    "$py" - "${GOV_ROOT:-}/ops/autonomy" "$file" "${owner:-}/${name:-}" "${BASE_REF:-}" <<'PY'
import sys
from pathlib import Path

autonomy, path, repo, base = sys.argv[1:5]
sys.path.insert(0, autonomy)
try:
    import merge_gate
except Exception as exc:  # the loader itself is unavailable: fail closed for this publish
    print(f"error:cannot import merge_gate from {autonomy}: {exc}"[:300])
    raise SystemExit(0) from None
if not Path(path).is_file():
    print(f"missing:{path}")
    raise SystemExit(0)
try:
    queues = merge_gate.load_merge_queues(Path(path))
except merge_gate.QueueConfigError as exc:
    print(f"error:{path}: {exc}"[:300])
    raise SystemExit(0) from None
print("queue" if (repo.lower(), base) in queues else "plain")
PY
  }

  # MQ-E-LIVE (supersedes R10-NOEVENTS): queue membership of an open PR from live
  # evidence, by the one command every pusher runs (ops/autonomy/queue_membership.py,
  # implemented by stack_safe_merge.queue_membership): the base's live merge_queue
  # rule, this PR's gh-readonly-queue/<base>/pr-<n>- refs, then its REST timeline.
  # Prints "<exit code>\t<one line>". Exit 0 not queued, 20 queued, 21-25 a read
  # failed; a failure to run it is reported as 1.
  _queue_membership() {
    local py="python3" out rc=0
    [ -x "${GOV_ROOT:-}/.venv/bin/python" ] && py="${GOV_ROOT}/.venv/bin/python"
    # The command from this script's own tree, so the guard and its read stay in lockstep
    # (a PR that changes them is published by its own copy, not by an older SSOT's).
    out="$("$py" "${SCRIPT_DIR:-${GOV_ROOT:-}/ops/scripts}/../autonomy/queue_membership.py" \
      --repo "${owner:-}/${name:-}" \
      --pr "${pr_number:-}" --base "${BASE_REF:-}" 2>&1)" || rc=$?
    printf '%s\t%s\n' "$rc" "${out##*$'\n'}"
  }

  # MQ-e item 1: refuse, before any push, to update a PR that sits in a merge queue
  # (a push ejects the entry). Only an open PR on a queue base is read; a plain base
  # and a confirmed first publication make no GitHub call and behave as before.
  # An unknown open-PR identity (every lookup failed, pr_identity=unknown) is not a
  # first publication: it refuses on every base (rule 96 E6; #1359 review 4765286854).
  _refuse_push_to_queued_pr() {
    local kind
    if [ -z "${pr_number:-}" ]; then
      if [ "${pr_identity:-}" = unknown ]; then
        echo "FAIL: PR_IDENTITY_UNKNOWN: the open pull request for ${owner:-?}/${name:-?}:${branch:-?} could not be looked up (GraphQL and the REST pulls?head= fallback both failed), so whether this push updates a possibly queued PR is unknown; nothing pushed." >&2
        echo "Re-run make pr once GitHub answers; a confirmed lookup with no open PR publishes as a first publication." >&2
        return 1
      fi
      return 0
    fi
    kind="$(_merge_queue_base_kind)"
    case "$kind" in
      plain) return 0 ;;
      queue) ;;
      missing:*)
        echo "FAIL: the merge-queue list ${kind#missing:} is missing, so whether ${owner:-}/${name:-}:${BASE_REF:-} is a merge-queue base is unknown; nothing pushed." >&2
        echo "ops/config/merge-queue.json ships with the governance checkout (an empty list means no queue). Restore it: git -C \"${GOV_ROOT:-<governance checkout>}\" checkout origin/main -- ops/config/merge-queue.json (or point L9_MERGE_QUEUE_FILE at a valid list), then re-run make pr." >&2
        return 1
        ;;
      *)
        echo "FAIL: cannot tell whether ${owner}/${name}:${BASE_REF} is a merge-queue base (${kind#error:}); nothing pushed." >&2
        return 1
        ;;
    esac
    # MQ-E-LIVE: decide by positive, live evidence; any failed read refuses.
    local membership code detail
    membership="$(_queue_membership)"
    code="${membership%%$'\t'*}"
    detail="${membership#*$'\t'}"
    case "$code" in
      0)
        case "$detail" in WARN:*) echo "$detail" >&2 ;; esac
        return 0
        ;;
      20)
        echo "FAIL: PR #${pr_number} is in the merge queue for ${owner}/${name}:${BASE_REF} (${detail}); a push would eject it. Nothing pushed." >&2
        echo "Dequeue it through stack_safe_merge.py first, then push, then re-audit at the new head." >&2
        return 1
        ;;
      *)
        echo "FAIL: ${detail:-the live merge-queue evidence could not be read}; refusing to push onto a possibly queued PR. Nothing pushed." >&2
        return 1
        ;;
    esac
  }
  # CANONICAL_LAW §6.2.10 item 2 / ADR-0052 (#1616): an update to an open PR is judged by
  # the same decision the raw-push plane applies (first_publication_gate
  # .open_pr_update_decision, via its `footprint` CLI), for every session. Outgoing
  # non-generated files outside the PR's footprint refuse and route to a stacked child PR;
  # a session holding an auditor assignment receipt is admitted only for what A3b's
  # contribution_admission admits (CA-Q3); an unreadable footprint refuses (E6). A first
  # publication (no open PR number) is not judged here. Called before every attempt, so a
  # retry after fetch + merge is judged on the new tree and the remote tip it read, and on
  # the PR's state as GitHub reports it then (merged or closed refuses); a decision is
  # never reused. Any non-zero exit refuses and nothing is pushed.
  _refuse_out_of_footprint_update() {
    [ -n "${pr_number:-}" ] || return 0
    local py="python3" out rc=0
    [ -x "${GOV_ROOT:-}/.venv/bin/python" ] && py="${GOV_ROOT}/.venv/bin/python"
    out="$("$py" "${SCRIPT_DIR:-${GOV_ROOT:-}/ops/scripts}/../autonomy/first_publication_gate.py" \
      footprint --root "$WS" --branch "$branch" --remote origin 2>&1)" || rc=$?
    if [ "$rc" -eq 0 ]; then
      echo "OK: update to PR #${pr_number} admitted (${out##*$'\n'})"
      return 0
    fi
    # The merged check, on every attempt: the `footprint` decision re-reads the PR's state
    # each time it is asked, because a PR can merge or close between the one read this
    # script makes before the push and a push, or between a rejected push and its retry. A
    # merged PR's branch is spent, and a stacked child is not the remedy for either.
    case "${out##*$'\n'}" in
      *'"kind": "merged"'*)
        echo "FAIL: update to PR #${pr_number} refused; nothing pushed: ${out##*$'\n'}" >&2
        echo "      Publish the new commits from a fresh branch. Run each line below as its own call, in order" >&2
        echo "      (git switch -c creates the branch at HEAD and carries the commits and any dirty files with it):" >&2
        echo "  Run: git switch -c ${branch}-followup" >&2
        echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
        echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
        echo "  Run: PR_REMEDIATE=0 make pr" >&2
        return 1
        ;;
      *'"kind": "closed"'*)
        echo "FAIL: update to PR #${pr_number} refused; nothing pushed: ${out##*$'\n'}" >&2
        echo "      Re-run make pr: with no open PR for ${branch} it publishes the commits as a new PR." >&2
        return 1
        ;;
    esac
    echo "FAIL: update to PR #${pr_number} refused by the §6.2.10 / ADR-0052 footprint check; nothing pushed: ${out##*$'\n'}" >&2
    echo "      Files outside the open PR's footprint publish as a stacked child PR. Run each line below as its own call, in order:" >&2
    echo "  Run: git switch -c ${branch}-stack" >&2
    echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
    echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
    echo "  Run: PR_STACK=auto PR_REMEDIATE=0 make pr" >&2
    return 1
  }
  # Outside the workspace so the tree stays clean; removed on every return.
  push_err="$(mktemp "${TMPDIR:-/tmp}/l9-push-err.XXXXXX")" || return 1
  # shellcheck disable=SC2064  # expand now: the path is fixed for this call
  trap "rm -f -- '$push_err'; trap - RETURN" RETURN
  while [ "$attempt" -le "$max" ]; do
    # Re-read membership before every attempt. A PR can enter the queue
    # between a rejected push and its retry (MQ-e item 1).
    _refuse_push_to_queued_pr || return 1
    _refuse_out_of_footprint_update || return 1
    # stderr is captured, then replayed unchanged, so a queue refusal can be
    # told apart from a non-fast-forward (MQ-e item 1).
    pushed=0
    { if git push -u origin HEAD; then pushed=1; fi; } 2>"$push_err"
    cat "$push_err" >&2
    if [ "$pushed" -eq 1 ]; then
      # Record what was pushed as refs/remotes/origin/$branch. `push -u` sets the
      # upstream config, but a single-branch clone maps no tracking ref for the
      # feature branch, so `@{u}` stayed unresolvable and every unpushed-commit
      # check (Stop hooks, session_debt) reported the published branch as
      # unpushed. Telemetry only: the push already succeeded.
      fetch_origin_branch "$WS" "$branch" >/dev/null 2>&1 ||
        echo "WARN: pushed, but could not record origin/$branch locally"
      return 0
    fi
    if grep -qiE 'queued for merg|merge queue' "$push_err"; then
      # Fallback classifier (the timeline read above is primary): GitHub refused
      # because the PR is queued. A base merge and retry cannot help: fail fast.
      echo "FAIL: push refused because PR ${pr_number:+#$pr_number }is in the merge queue — its branch cannot be updated while queued; nothing pushed, the branch is left as it was." >&2
      echo "Wait for the queue to merge or eject it, or dequeue it first; then re-run make pr." >&2
      return 1
    fi
    if [ "$attempt" -ge "$max" ]; then
      echo "FAIL: git push failed after $max attempts (no history rewrite)"
      return 1
    fi
    echo "WARN: push rejected — recover $((attempt + 1))/$max (fetch + merge --no-edit + regen + re-attest)"
    prior_head="$(git rev-parse HEAD)"
    fetch_origin_branch "$WS" "$BASE_REF" || return 1
    # Also fetch the remote feature branch tip: a concurrent publisher advancing the
    # same PR branch causes the rejection; merging only origin/$BASE_REF leaves those
    # commits absent and the next push is rejected again.
    fetch_origin_branch "$WS" "$branch" >/dev/null 2>&1 || true
    if ! git merge --no-edit "origin/$BASE_REF"; then
      if ! git merge --abort 2>/dev/null; then
        echo "WARN: git merge --abort failed — inspect the tree before retrying" >&2
      fi
      echo "FAIL: push recovery could not merge origin/$BASE_REF cleanly — merge aborted, tree restored" >&2
      return 1
    fi
    if git rev-parse "origin/$branch" >/dev/null 2>&1 && \
       ! git merge-base --is-ancestor "origin/$branch" HEAD 2>/dev/null; then
      # #935: merge the remote branch only when it is this PR's live head (a
      # concurrent publisher advanced it). With no open PR, origin/$branch is a
      # spent name -- typically a squash-merged PR whose branch was not deleted --
      # and merging it imports already-merged history into a new PR.
      if [[ -z "${pr_number:-}" ]]; then
        echo "FAIL: origin/$branch exists but has no open PR — the branch name is spent (reused_after_merge); not merging it, never forcing." >&2
        echo "Move the new commits to a fresh branch and publish from there; run each line below as its own call, in order" >&2
        echo "(git switch -c creates the branch at HEAD and carries the commits and any dirty files with it):" >&2
        echo "  Run: git switch -c ${branch}-followup" >&2
        echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
        echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
        echo "  Run: PR_REMEDIATE=0 make pr" >&2
        return 1
      fi
      if ! git merge --no-edit "origin/$branch"; then
        if ! git merge --abort 2>/dev/null; then
        echo "WARN: git merge --abort failed — inspect the tree before retrying" >&2
      fi
        echo "FAIL: push recovery could not merge origin/$branch (PR #${pr_number}) cleanly — merge aborted, tree restored" >&2
        return 1
      fi
    fi
    if [ -f "$GOV_ROOT/ops/scripts/sync_generated_artifacts.py" ]; then
      python3 "$GOV_ROOT/ops/scripts/sync_generated_artifacts.py" --force || return 1
      # Commit any generated-artifact rewrites from the merge before re-pushing;
      # leaving them unstaged means the retry push publishes an unvalidated tree.
      if ! git diff --quiet; then
        git add -- \
          "environment/generated/llm-rules/" \
          "rules/RULES-MANIFEST.json" "rules/RULES-MANIFEST.md" "rules/RULES-MANIFEST.yaml" \
          "ops/generated/skill-registry.json" \
          "environment/agents/adapters/claude-code/generated/" 2>/dev/null || true
        git diff --cached --quiet || \
          git commit --no-edit -m "chore(generated): heal artifacts after push-recovery merge" || return 1
      fi
    fi
    # The recovered HEAD is a new tree under an old attestation until this passes.
    _reattest_recovered_head "$prior_head" || return 1
    _prove_template || return 1
    attempt=$((attempt + 1))
  done
  return 1
}
# Everything the PR open below depends on is resolved BEFORE the push: owner and
# name, any PR already open for this branch, and -- when one will be created --
# the canonical org PR template. Composing that template used to be the first
# thing after a successful push, so a template the session could not read left
# a pushed branch with no PR and a message claiming nothing was sent (CG-06).
# Owner/name and the open-PR lookup need only the branch name and the remote.
# `gh pr view/create/repo view --json` go through GitHub's GraphQL endpoint,
# which some environments do not serve (restricted proxies, REST-scoped tokens).
# `make pr` is the ONLY sanctioned publish path, so it must not depend on an
# endpoint that can be switched off — every GraphQL call below keeps a REST
# fallback via `gh api repos/...`. GraphQL stays primary so behaviour is
# unchanged wherever it works.
# `|| true` between a failing gh call and a decision hides WHY the call failed
# (INV-7). The audited surface answers every GraphQL query with HTTP 403 — a
# fixed property of the session gateway, not a transient error — and the old
# form turned that into a silently empty variable. Classify it once, name it,
# and let the REST fallback take over deliberately rather than by accident.
# shellcheck source=lib/gh_graphql.sh
source "$GOV_ROOT/ops/scripts/lib/gh_graphql.sh"

resolve_repo_slug() {
  local slug url
  slug="$(gh_graphql repo view --json nameWithOwner -q .nameWithOwner || true)"
  if [[ -n "$slug" ]]; then
    printf '%s' "$slug"
    return 0
  fi
  url="$(git remote get-url origin 2>/dev/null || true)"
  url="${url%.git}"
  case "$url" in
    git@*:*) printf '%s' "${url#*:}" ;;
    http://*|https://*) printf '%s' "$url" | sed -E 's#^https?://[^/]+/##' ;;
    *) printf '' ;;
  esac
}

# Read a field out of a GitHub REST pull-request payload on stdin. `[]` (no
# open PR for this head) yields an empty string rather than an error.
_pr_field() {
  python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, ValueError):
    sys.exit(0)
if isinstance(data, list):
    data = data[0] if data else {}
value = data.get(sys.argv[1], "") if isinstance(data, dict) else ""
print(value if value is not None else "")
' "$1" 2>/dev/null || true
}

repo="$(resolve_repo_slug)"
owner="${repo%/*}"
name="${repo#*/}"

# The open PR for this branch, and how sure we are of it. Sets pr_url, pr_number and
# pr_identity: open (a PR was found), none (the REST lookup answered with an empty
# list: a confirmed first publication) or unknown (every lookup failed). GraphQL's
# `pr view` exits non-zero both for "no PR" and for a refused call, so only the REST
# answer can confirm none. Unknown fails closed at the push (#1359 review 4765286854).
_resolve_open_pr() {
  local existing
  pr_url="$(gh_graphql pr view --json url -q .url || true)"
  pr_number="$(gh_graphql pr view --json number -q .number || true)"
  pr_identity=unknown
  if [[ -n "$pr_url" && -n "$pr_number" ]]; then
    pr_identity=open
    return 0
  fi
  [[ -n "$owner" && -n "$name" ]] || return 0
  if ! existing="$(gh api "repos/${owner}/${name}/pulls?head=${owner}:${branch}&state=open" 2>/dev/null)"; then
    return 0
  fi
  if ! printf '%s' "$existing" |
    python3 -c 'import json, sys; sys.exit(0 if isinstance(json.load(sys.stdin), list) else 1)' 2>/dev/null; then
    return 0
  fi
  pr_url="$(printf '%s' "$existing" | _pr_field html_url)"
  pr_number="$(printf '%s' "$existing" | _pr_field number)"
  if [[ -n "$pr_url" && -n "$pr_number" ]]; then
    pr_identity=open
  else
    pr_url=""
    pr_number=""
    pr_identity=none
  fi
}
_resolve_open_pr

# The head-branch lookup above can surface a PR that already landed: once a
# PR is MERGED (or CLOSED) it can never carry new branch commits, so treating
# it as "already open" strands the work on the branch. Re-check the resolved
# PR state over REST (this gateway may refuse GraphQL). A merged PR means the
# branch name is spent (AGENTS.md §17: a branch name is never reused after its
# PR merges — reused_after_merge), so fail with move-to-a-new-branch
# instructions; only a closed-but-unmerged PR falls through to fresh creation.
if [[ -n "$pr_url" && -n "$pr_number" && -n "$owner" && -n "$name" ]]; then
  # REST returns the state lowercase ("open"/"closed") — match case-insensitively
  # so an actually-open PR is kept. merged_at distinguishes merged from closed.
  pr_state_row="$(gh api "repos/${owner}/${name}/pulls/${pr_number}" \
    --jq '[.state, (.merged_at // "")] | @tsv' 2>/dev/null || true)"
  pr_state="${pr_state_row%%$'\t'*}"
  pr_merged_at="${pr_state_row#*$'\t'}"
  case "$pr_state" in
    open | OPEN) ;; # genuinely open — keep it
    *)
      if [[ -n "$pr_state" && -n "$pr_merged_at" ]]; then
        echo "FAIL: PR #${pr_number} for branch ${branch} is MERGED — a branch name is never reused after its PR merges (reused_after_merge)." >&2
        echo "Move the new commits to a fresh branch and publish from there; run each line below as its own call, in order" >&2
        echo "(git switch -c creates the branch at HEAD and carries the commits and any dirty files with it):" >&2
        echo "  Run: git switch -c ${branch}-followup" >&2
        echo "  Run: python3 ops/autonomy/l4_local.py begin" >&2
        echo "  Run: python3 ops/autonomy/l4_local.py authorize-release" >&2
        echo "  Run: PR_REMEDIATE=0 make pr" >&2
        exit 1
      elif [[ -n "$pr_state" ]]; then
        echo "NOTE: PR #${pr_number} for this branch is ${pr_state} (closed, not merged) — opening a new PR"
        pr_url=""
        pr_number=""
        pr_identity=none
      fi
      ;;
  esac
fi

# Proven before the first push and again before any retry push: a recovery
# merge moves HEAD, and in <owner>/.github itself the template is read from
# that HEAD, so a merge can change or break it after the first proof.
_template_required=0
_prove_template() {
  [[ "$_template_required" -eq 1 ]] || return 0
  local python="$GOV_ROOT/.venv/bin/python" proof
  [[ -x "$python" ]] || python="python3"
  # Same resolver the body is composed with, through the same gh transport.
  if ! proof="$("$python" "$SCRIPT_DIR/compose_pr_body.py" \
      --workspace "$WS" --check-template --org-owner "$owner" --repo-name "$name")"; then
    echo "FAIL: org PR template ${owner}/.github is unreadable (see the composer error above) — branch NOT pushed" >&2
    return 1
  fi
  echo "OK: $proof"
}

if [[ "${PUSH_ONLY:-0}" != "1" && ( -z "$pr_url" || -z "$pr_number" ) ]]; then
  if [[ -z "$owner" || -z "$name" ]]; then
    echo "FAIL: cannot resolve owner/repo, so the org PR template has no source — branch NOT pushed" >&2
    exit 1
  fi
  _template_required=1
  _prove_template || exit 1
fi

# Repair guard (PREPUB-PARITY, 2026-12-12): publishing onto an open PR whose
# latest CI'd head is red is a repair publish. Before the SECOND such publish on
# one PR the author states a causal diagnosis (pr-intent.json
# "causal_diagnosis", bound to this HEAD); a repeated repair without one is the
# probe-CI loop the remediation laws forbid. Unreadable telemetry fails closed,
# like the overlap gate (E6). Nothing is pushed on a refusal.
if [[ "$pr_identity" == "open" && -n "$pr_number" && -n "$owner" && -n "$name" ]]; then
  _guard_py="$GOV_ROOT/.venv/bin/python"
  [[ -x "$_guard_py" ]] || _guard_py="python3"
  _guard_rc=0
  # The board that ships beside this script, never $GOV_ROOT's: GOV_ROOT can be
  # an older SSOT clone whose pr_board.py has no --repair-guard (exit 2 refused
  # the first publish that carried this guard).
  "$_guard_py" "$SCRIPT_DIR/../autonomy/pr_board.py" --repo "${owner}/${name}" \
    --pr "$pr_number" --repair-guard --head "$(git rev-parse HEAD)" \
    --intent "$WS/.l9/pr/pr-intent.json" || _guard_rc=$?
  if [[ "$_guard_rc" -ne 0 ]]; then
    echo "FAIL: repair guard refused the publish (exit $_guard_rc) — branch NOT pushed" >&2
    exit 1
  fi
fi

_push_with_bounded_recover

if [[ "${PUSH_ONLY:-0}" == "1" ]]; then
  echo "PUSH_ONLY=1 — pushed '$branch'; skipped GitHub PR open"
  exit 0
fi


# Sets title, body, compose_python, compose_handoff, _touched_additive. Used
# both to open a PR and, with --refresh, to recompose the machine-owned regions
# of the open PR's body (read into .l9/pr/open-pr-body.md): the regions are a
# function of the range, and the range moves with every push.
_compose_title_and_body() {
  # Refresh runs AFTER the push: nothing on that path may abort make pr. A
  # failure there is a WARN and leaves the open PR's body as it was; the
  # create path still fails closed before anything is opened.
  _compose_refresh=0
  _refresh_blocked=""
  [[ "${1:-}" == "--refresh" ]] && _compose_refresh=1
  # The composer owns the range rule (no merges, nothing already on origin/main).
  # A bare `git log base..HEAD | head -1` here titled PR #602 with a main commit
  # the stack parent had merely not caught up to yet.
  _title_python="$GOV_ROOT/.venv/bin/python"
  [[ -x "$_title_python" ]] || _title_python="python3"
  # The author's prose for title, Problem and Reviewer focus, bound to HEAD by
  # the composer (an intent for another head is ignored with a WARN). The
  # `[@]+` form keeps an empty array legal under `set -u` on bash 3.2.
  _intent_args=()
  [[ -f "$WS/.l9/pr/pr-intent.json" ]] && _intent_args=(--intent-file "$WS/.l9/pr/pr-intent.json")
  title="$("$_title_python" "$SCRIPT_DIR/compose_pr_body.py" \
    --workspace "$WS" --pr-base "$PR_BASE" ${_intent_args[@]+"${_intent_args[@]}"} --print-title 2>/dev/null || true)"
  if [[ -z "$title" ]]; then
    title="$branch"
  fi
  campaign_body=""
  _root_protect_py="$GOV_ROOT/ops/scripts/validate_root_file_protection.py"
  _gov_python="${GOV_ROOT}/.venv/bin/python"
  [[ -x "$_gov_python" ]] || _gov_python="python3"
  _touched_additive=""
  # An empty list here becomes a written claim in the PR body ("no additive_only
  # root files"), so a swallowed measurement failure published a confident
  # negative about a range nobody measured. Separate the two states: measured
  # and empty is an answer, unmeasured is not.
  #
  # Consumer workspaces do not ship ops/config/root-file-protection.json (that
  # file is governance-only). run_pr_gate.sh already skips in that case; this
  # composer must match or a successful push dies while writing the PR body.
  # No policy file means this workspace has no additive_only contract, so the
  # empty list is a measured answer — not an unmeasured range.
  _additive_measured=0
  _root_protect_cfg="$WS/ops/config/root-file-protection.json"
  if [[ -f "$_root_protect_py" && -f "$_root_protect_cfg" ]]; then
    mkdir -p "$WS/.l9/pr"
    _additive_err="$WS/.l9/pr/additive-only.err"
    if _touched_additive="$(
      "$_gov_python" "$_root_protect_py" \
        --list-touched-additive-only --base "$PR_BASE" --head HEAD --repo "$WS" \
        2>"$_additive_err"
    )"; then
      _additive_measured=1
      rm -f "$_additive_err"
    else
      if [[ "$_compose_refresh" -eq 1 ]]; then
        _refresh_blocked="the additive_only root files could not be measured (see $_additive_err)"
        return 0
      fi
      echo "ERROR: could not measure additive_only root files in ${PR_BASE}..HEAD." >&2
      [[ -s "$_additive_err" ]] && sed 's/^/       /' "$_additive_err" >&2
      echo "       Refusing to compose a PR body that would claim there are none." >&2
      echo "       Fix the range or the policy file, then re-run." >&2
      exit 1
    fi
  elif [[ -f "$_root_protect_py" ]]; then
    echo "OK: skip additive_only measurement (no ops/config/root-file-protection.json in this workspace)"
    _additive_measured=1
    _touched_additive=""
  fi
  # The body is composed from ONE template at an exact commit, resolved by
  # compose_pr_body.py resolve_template (operator directive 2026-11-17): the
  # repository's own committed .github/pull_request_template.md when it passes
  # validation, else the org's <owner>/.github template read live, else the copy
  # pinned in this governance tree while it matches its receipt. Nothing usable
  # is an error. Org-managed sync (continuous-sync.yml) seeds the local copies.
  if [[ -z "${owner:-}" || -z "${name:-}" ]]; then
    echo "ERROR: cannot resolve owner/repo, so the org PR template has no source" >&2
    exit 1
  fi
  if [[ -n "$_touched_additive" ]]; then
    echo "NOTE: additive_only root files in this PR — composer fills Protected-root:"
    printf '%s\n' "$_touched_additive"
  fi
  compose_py="$SCRIPT_DIR/compose_pr_body.py"
  if [[ -x "$GOV_ROOT/.venv/bin/python" ]]; then
    compose_python="$GOV_ROOT/.venv/bin/python"
  else
    compose_python="python3"
  fi
  mkdir -p "$WS/.l9/pr"
  compose_handoff="$WS/.l9/pr/pr-body-completion.json"
  compose_args=(--workspace "$WS" --pr-base "$PR_BASE" --handoff "$compose_handoff"
    --org-owner "$owner" --repo-name "$name" ${_intent_args[@]+"${_intent_args[@]}"})
  if [[ -n "$_touched_additive" ]]; then
    printf '%s\n' "$_touched_additive" > "$WS/.l9/pr/additive-only.txt"
    compose_args+=(--additive-only-file "$WS/.l9/pr/additive-only.txt")
  elif [[ "$_additive_measured" -eq 0 ]]; then
    compose_args+=(--additive-only-unmeasured)
  fi
  if [[ -n "${campaign_body:-}" ]]; then
    printf '%s\n' "$campaign_body" > "$WS/.l9/pr/campaign-body.md"
    compose_args+=(--campaign-body-file "$WS/.l9/pr/campaign-body.md")
  fi
  if [[ "$_compose_refresh" -eq 1 ]]; then
    # Regions only: the open PR's body is read, its machine-owned regions are
    # recomposed, and everything outside them -- reviewer prose, ticked gates,
    # a human-edited title -- is left exactly as it is.
    compose_args+=(--refresh-body "$WS/.l9/pr/open-pr-body.md"
      --status-file "$WS/.l9/pr/pr-body-refresh.json")
    rm -f "$WS/.l9/pr/pr-body-refresh.json"
  fi
  if ! body="$("$compose_python" "$compose_py" "${compose_args[@]}")"; then
    if [[ "$_compose_refresh" -eq 1 ]]; then
      _refresh_blocked="the composer could not refresh it (see the error above)"
      return 0
    fi
    echo "FAIL: could not compose the PR body (see the composer error above); the branch is pushed but no PR was opened — re-run make pr" >&2
    exit 1
  fi
  if [[ "$_compose_refresh" -eq 1 ]] && grep -q '"status": "unmanaged"' "$WS/.l9/pr/pr-body-refresh.json" 2>/dev/null; then
    # Not ours to edit or to judge; the advisory WARN below covers it.
    return 0
  fi
  # Prove the body satisfies the protected-root contract BEFORE the PR exists.
  # The stamp check is CI-enforced (`--require-pr-body` / GITHUB_ACTIONS), so a
  # body missing it used to be discovered only after the PR was open — a red
  # check on a PR that had to be edited or republished. Checking the body we
  # are about to send costs nothing and keeps the failure local.
  if [[ -n "$_touched_additive" && -f "$_root_protect_py" ]]; then
    printf '%s' "$body" > "$WS/.l9/pr/pr-body.md"
    if ! "$_gov_python" "$_root_protect_py" \
        --base "$PR_BASE" --head HEAD --repo "$WS" \
        --pr-body-file "$WS/.l9/pr/pr-body.md" --require-pr-body; then
      if [[ "$_compose_refresh" -eq 1 ]]; then
        _refresh_blocked="the refreshed body does not satisfy the protected-root contract (draft: $WS/.l9/pr/pr-body.md)"
        return 0
      fi
      echo "FAIL: composed PR body does not satisfy the protected-root contract" >&2
      echo "      body draft: $WS/.l9/pr/pr-body.md" >&2
      echo "      nothing was opened; fix the body or the template, then re-run make pr" >&2
      exit 1
    fi
  fi
}

if [[ -z "$pr_url" || -z "$pr_number" ]]; then
  _compose_title_and_body
  # Explicit --head: gh otherwise aborts with "must first push the current
  # branch" in worktree/CI contexts where upstream tracking is not visible
  # (2026-08-15 factory repair).
  head_branch="$(git rev-parse --abbrev-ref HEAD)"
  if pr_url="$(gh pr create --head "$head_branch" --base "$BASE_REF" \
      --title "$title" --body "$body" 2>/dev/null)" && [[ -n "$pr_url" ]]; then
    pr_number="$(gh_graphql pr view --json number -q .number || true)"
    if [[ -z "$pr_number" && -n "$owner" && -n "$name" ]]; then
      pr_number="$(gh api "repos/${owner}/${name}/pulls?head=${owner}:${head_branch}&state=open" \
        2>/dev/null | _pr_field number)"
    fi
  else
    # GraphQL unavailable — open the PR over REST instead of failing the gate.
    if [[ -z "$owner" || -z "$name" ]]; then
      echo "ERROR: cannot resolve owner/repo to open a PR over REST" >&2
      exit 1
    fi
    echo "NOTE: gh pr create unavailable; opening via REST repos/${owner}/${name}/pulls"
    _created="$(gh api -X POST "repos/${owner}/${name}/pulls" \
      -f title="$title" -f head="$head_branch" -f base="$BASE_REF" -f body="$body" \
      2>/dev/null || true)"
    pr_url="$(printf '%s' "$_created" | _pr_field html_url)"
    pr_number="$(printf '%s' "$_created" | _pr_field number)"
    if [[ -z "$pr_url" ]]; then
      echo "ERROR: PR creation failed over both GraphQL and REST" >&2
      exit 1
    fi
  fi
  echo "Opened: $pr_url"
  if [[ -f "${compose_handoff:-}" ]]; then
    "$compose_python" - "$compose_handoff" "${pr_number:-0}" <<'PY'
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
doc = json.loads(path.read_text(encoding="utf-8"))
number = int(sys.argv[2] or 0)
doc["pr_number"] = number or None
path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
needs = doc.get("needs_completion") or []
if needs:
    print("PR body requires completion: " + "; ".join(needs))
print(f"Handoff: {path}")
PY
  fi
else
  echo "PR already open: $pr_url"
  # The machine-owned regions of the body (Changes by intent paths, Files
  # touched, Evidence, Protected-root paths) are a function of the range, and
  # the range just moved. Recompose those regions only; reviewer text, ticked
  # gates and the title are theirs and are never rewritten. A body with no
  # regions that this script did not compose is left alone (the composer
  # reports it "unmanaged"), and an unchanged body is not PATCHed at all, so a
  # re-run fires no `edited` event.
  _refreshed=0
  if [[ -n "${owner:-}" && -n "${name:-}" ]]; then
    mkdir -p "$WS/.l9/pr"
    if gh api "repos/${owner}/${name}/pulls/${pr_number}" --jq .body \
        >"$WS/.l9/pr/open-pr-body.md" 2>/dev/null; then
      _compose_title_and_body --refresh
      _refresh_status="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' \
        "$WS/.l9/pr/pr-body-refresh.json" 2>/dev/null || echo unknown)"
      if [[ -n "$_refresh_blocked" ]]; then
        _refresh_status="blocked"
      else
        printf '%s' "$body" > "$WS/.l9/pr/pr-body.md"
      fi
      case "$_refresh_status" in
        blocked)
          echo "WARN: the PR body was not refreshed: $_refresh_blocked; the open PR keeps its previous text"
          ;;
        unchanged)
          _refreshed=1
          echo "Unchanged: the PR body's machine-owned regions already match this range"
          ;;
        unmanaged)
          echo "NOTE: the open PR body has no machine-owned regions and was not composed here; left as written"
          ;;
        updated|migrated)
          # REST PATCH, not `gh pr edit` (GraphQL-backed; it silently no-opped on
          # a gateway that refuses GraphQL). Body only: the title may be a
          # reviewer's.
          _edit_json="$WS/.l9/pr/pr-edit.json"
          _edit_ok=0
          if python3 - "$WS/.l9/pr/pr-body.md" "$_edit_json" <<'PY'
import json
import sys

body_path, out_path = sys.argv[1], sys.argv[2]
with open(body_path, encoding="utf-8") as handle:
    body = handle.read()
with open(out_path, "w", encoding="utf-8") as handle:
    json.dump({"body": body}, handle)
PY
          then
            if gh api --method PATCH "repos/${owner}/${name}/pulls/${pr_number}" \
                --input "$_edit_json" >/dev/null 2>&1; then
              _edit_ok=1
            fi
          fi
          if [[ "$_edit_ok" -eq 1 ]]; then
            _refreshed=1
            echo "Refreshed ($_refresh_status): machine-owned body regions recomposed for the current range"
          else
            echo "WARN: could not refresh the PR body (REST PATCH failed); the open PR keeps its previous text"
          fi
          ;;
        *)
          echo "WARN: PR body refresh status unreadable ($_refresh_status); the open PR keeps its previous text"
          ;;
      esac
    else
      echo "WARN: could not read the open PR body; it was not refreshed"
    fi
  fi
  # The protected-root contract is proven when the PR is CREATED, from the diff
  # as it stood then. A later push can add an additive_only root file to a PR
  # whose body was composed from the default template, and nothing re-checks it
  # -- the Root-file append-only gate then fails on a body no one was told to
  # update. Re-check here and name the remedy, rather than letting CI discover it.
  #
  # A warning, not a failure: the body of an open PR may be human-authored, and
  # refusing to push someone's work over a template stamp would be worse than
  # the red check this prevents. A body we just recomposed was re-proven by
  # _compose_title_and_body and needs no second look.
  _reopen_protect_py="$GOV_ROOT/ops/scripts/validate_root_file_protection.py"
  _reopen_python="${GOV_ROOT}/.venv/bin/python"
  [[ -x "$_reopen_python" ]] || _reopen_python="python3"
  if [[ "$_refreshed" -eq 0 && -f "$_reopen_protect_py" && -f "$WS/ops/config/root-file-protection.json" && -n "${owner:-}" && -n "${name:-}" ]]; then
    # `if !` rather than `|| true`: an advisory path must not abort the publish,
    # but erasing the failure would also hide it from the swallowed-failure
    # ratchet. Handling it explicitly keeps both properties.
    if ! _reopen_touched="$(
      "$_reopen_python" "$_reopen_protect_py" \
        --list-touched-additive-only --base "$PR_BASE" --head HEAD --repo "$WS" \
        2>/dev/null
    )"; then
      _reopen_touched=""
    fi
    if [[ -n "$_reopen_touched" ]]; then
      if ! _reopen_body="$(gh api "repos/${owner}/${name}/pulls/${pr_number}" --jq .body 2>/dev/null)"; then
        _reopen_body=""
      fi
      if [[ "$_reopen_body" != *"<!-- L9_PROTECTED_ROOT_PR -->"* ]]; then
        echo "WARN: this PR now touches additive_only root file(s):"
        printf '  %s\n' $_reopen_touched
        echo "      but its body predates them and lacks <!-- L9_PROTECTED_ROOT_PR -->."
        echo "      The Root-file append-only gate WILL fail until the body uses"
        echo "      .github/pull_request_template.md (stamp <!-- L9_PROTECTED_ROOT_PR -->)."
        echo "      A rewrite (not append-only) additionally needs a commit line:"
        echo "        ALLOW-ROOT-DELETION: <path> — <reason>"
      fi
    fi
  fi
  # Retitle only from the author's intent for this head, never from a commit
  # subject: a title a reviewer edited stays theirs unless the author restates it.
  _intent_file="$WS/.l9/pr/pr-intent.json"
  if [[ -f "$_intent_file" && -n "${owner:-}" && -n "${name:-}" ]]; then
    _intent_python="$GOV_ROOT/.venv/bin/python"
    [[ -x "$_intent_python" ]] || _intent_python="python3"
    _intent_title="$("$_intent_python" "$SCRIPT_DIR/compose_pr_body.py" \
      --workspace "$WS" --pr-base "$PR_BASE" --intent-file "$_intent_file" \
      --print-intent-title 2>/dev/null || true)"
    if ! _open_title="$(gh api "repos/${owner}/${name}/pulls/${pr_number}" --jq .title 2>/dev/null)"; then
      _open_title=""
    fi
    if [[ -n "$_intent_title" && "$_intent_title" != "$_open_title" ]]; then
      if gh api --method PATCH "repos/${owner}/${name}/pulls/${pr_number}" \
          -f title="$_intent_title" >/dev/null 2>&1; then
        echo "Retitled from $_intent_file: $_intent_title"
      else
        echo "WARN: could not retitle the PR from $_intent_file (REST PATCH failed)"
      fi
    fi
  fi
fi

# owner/name already resolved above via resolve_repo_slug (GraphQL, then remote).
if [[ -z "$owner" || -z "$name" ]]; then
  echo "WARN: could not resolve owner/repo — skipping PR subscription"
  exit 0
fi

# Neither GraphQL nor REST produced a PR number. Continuing would build
# `repos/o/n/issues//subscription` and report a warning that reads like a minor
# notification problem, when in fact the publish path never established what it
# opened (INV-7).
if [[ -z "$pr_number" ]]; then
  echo "ERROR: PR number unresolved after GraphQL and REST" >&2
  if [[ "$GH_GRAPHQL_UNSUPPORTED" == "1" ]]; then
    echo "ERROR:   classification=$GH_GRAPHQL_CLASSIFICATION (gateway refuses GitHub GraphQL)" >&2
    echo "ERROR:   the REST fallback also failed — this is not a GraphQL-only outage" >&2
  fi
  echo "ERROR:   PR URL was: ${pr_url:-<none>}" >&2
  exit 1
fi

# Record what this publish shipped. Placed after the pr_number guard because
# both paths — freshly opened and already open — converge here, so one call
# covers `make pr`, `l9 pr`, and every `make -C "$GOV" pr WS=…` spelling. Never
# fails the publish: a missing summary is a reporting gap, not a bad PR.
# Located from SCRIPT_DIR, not GOV_ROOT: the emitter is this script's sibling
# and ships with it, so it must be found in the same checkout that is running.
# GOV_ROOT is resolved separately and can name a different clone (rules/06 binds
# it to $HOME/.cursor-governance), which would look for the emitter beside a
# copy of this script that is not the one executing.
_pr_summary_py="$SCRIPT_DIR/write_pr_summary.py"
_pr_head_sha="$(git -C "$WS" rev-parse HEAD 2>/dev/null || echo '')"
if [[ -f "$_pr_summary_py" ]]; then
  "${compose_python:-python3}" "$_pr_summary_py" \
    --workspace "$WS" \
    --repo "${owner}/${name}" \
    --number "$pr_number" \
    --base "$PR_BASE" \
    --branch "$branch" \
    --url "$pr_url" \
    --head-sha "$_pr_head_sha" ||
    echo "WARN: pr summary receipt not written (continuing)"
fi

# Write both post-publish handoffs (.l9/memory/handoff.json and
# governance-handoff.json) here, at the one place that knows which PR was just
# opened or updated. The Claude Stop hooks (memory_writeback.py,
# governance_handoff_writeback.py) load each file with pr_number = the number in
# pr-summary.json and reject any other number, so a handoff written for the
# previous PR was demanded again after every publish. The generator is
# session_debt.py handoff (rules/42); its contracts are unchanged. Objective and
# status come from pr-intent.json (only when it names this HEAD) and
# pr-summary.json. Never fails the publish: a handoff that cannot be written is
# printed and the Stop hook asks for it as before.
_publish_handoffs() {
  local py="$1" ws="$2" number="$3"
  local gen="$SCRIPT_DIR/../autonomy/session_debt.py"
  local fields out
  if [[ ! -f "$gen" ]]; then
    echo "WARN: post-publish handoffs not written: generator missing at $gen"
    return 0
  fi
  if ! fields="$("$py" - "$ws" "$number" 2>&1 <<'PY'
import json, sys
from pathlib import Path
ws, number = Path(sys.argv[1]), int(sys.argv[2])
summary = json.loads((ws / ".l9/pr/pr-summary.json").read_text(encoding="utf-8"))
if int(summary["number"]) != number:
    raise SystemExit(f"pr-summary.json names #{summary['number']}, not #{number}")
head = str(summary.get("head_sha") or "")
intent = {}
try:
    raw = json.loads((ws / ".l9/pr/pr-intent.json").read_text(encoding="utf-8"))
    tag = str(raw.get("head") or "")
    if len(tag) >= 7 and head.startswith(tag):
        intent = raw
except (OSError, ValueError, AttributeError):
    pass
def line(text):
    return " ".join(str(text).split())[:400]
label = f"{summary['repo']}#{number}"
objective = intent.get("title") or summary.get("title") or f"Publish {label}"
status = (
    f"{label} published at {head[:12] or 'unknown head'} against "
    f"{summary.get('base') or 'its base'}; next: CI and review on that head."
)
print(line(objective))
print(line(status))
PY
)"; then
    echo "WARN: post-publish handoffs not written: ${fields//$'\n'/ }"
    return 0
  fi
  local objective status
  objective="$(sed -n 1p <<<"$fields")"
  status="$(sed -n 2p <<<"$fields")"
  if out="$("$py" "$gen" --root "$ws" handoff --pr "$number" --workspace "$ws" \
      --objective "$objective" --status "$status" 2>&1)"; then
    echo "Handoffs written for PR #$number (.l9/memory/handoff.json, governance-handoff.json)"
  else
    echo "WARN: post-publish handoffs not written (continuing): ${out//$'\n'/ }"
  fi
  return 0
}
_publish_handoffs "${compose_python:-python3}" "$WS" "$pr_number"

# A registered /lcto swarm child owns the PR it publishes until it is ready to merge
# (governance/cto-mode/MODE.yaml OWN YOUR PR, protocol v2). It subscribes and remediates
# in its own session, so no remediation handoff marker is written for a subagent to pick
# up, and the CTO never remediates. ops/autonomy/session_role.py `status` exits 0
# only for a session that registered itself as a child; every other session,
# or a probe that cannot run, keeps the solo behaviour.
_swarm_child=0
_role_py="$GOV_ROOT/.venv/bin/python"
[[ -x "$_role_py" ]] || _role_py="$(command -v python3)"
if [[ -f "$GOV_ROOT/ops/autonomy/session_role.py" ]] &&
  "$_role_py" "$GOV_ROOT/ops/autonomy/session_role.py" status >/dev/null 2>&1; then
  _swarm_child=1
  PR_REMEDIATE=0
fi

echo "--- subscribe (GitHub notifications for PR #$pr_number) ---"
{
  # PUT repos/.../issues/{n}/subscription 404s. GraphQL updateSubscription is
  # the live path (ops/scripts/lib/gh_subscribe_pr.sh).
  # shellcheck source=lib/gh_subscribe_pr.sh
  source "$SCRIPT_DIR/lib/gh_subscribe_pr.sh"
  if ! gh_subscribe_pr "$owner" "$name" "$pr_number"; then
    echo "WARN: could not subscribe to PR #$pr_number (continuing)"
  fi
}

handoff_dir="$WS/.l9/pr"
mkdir -p "$handoff_dir"

# Patch C: typed PRRemediationAssignment via runtime_paths (authoritative); .l9/pr remains pointer/handoff.
l9_emit_pr_assignment() {
  local root py aid
  # GOV_ROOT is absolutized at the top of this file. Re-deriving the root from a
  # relative BASH_SOURCE broke whenever the caller invoked this script by a
  # relative path from another working directory -- every `make -C "$GOV" pr
  # WS=<consumer>` run -- so the cd failed and this receipt was silently lost to
  # the `|| true`.
  root="$GOV_ROOT"
  if [ -x "$root/.venv/bin/python3" ]; then py="$root/.venv/bin/python3"; else py="$(command -v python3)"; fi
  aid="pr-${pr_number:-0}-${packet_id:-local}"
  ( cd "$root" && ASSIGNMENT_ID="$aid" PR_NUMBER="${pr_number:-0}" BRANCH="${head_branch:-}" PACKET_ID="${packet_id:-local}"       "$py" -c "import os,sys; sys.path.insert(0,'.'); from environment.agents.lifecycle import receipts; receipts.write_pr_remediation_assignment({'assignment_id':os.environ['ASSIGNMENT_ID'],'pr_number':int(os.environ.get('PR_NUMBER') or 0),'branch':os.environ.get('BRANCH',''),'packet_id':os.environ.get('PACKET_ID',''),'max_cycles':3})" ) || true
}


handoff_path="$handoff_dir/pr-remediation-handoff.json"
packet_id="make-pr-${pr_number}-$(date -u +%Y%m%dT%H%M%SZ)"
created_by="${USER:-agent}"

python3 - "$handoff_path" <<PY
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
doc = {
    "schema": "l9.pr_remediation_handoff.v1",
    "packet_id": "${packet_id}",
    "authority": "A4_CAMPAIGN_BOUNDED_EXTERNAL_WRITE",
    "profile": "pr-convergence",
    "autonomous_merge": False,
    "skill": "l9-pr-remediation",
    "max_cycles": 3,
    "pr_number": int("${pr_number}"),
    "pr_url": "${pr_url}",
    "branch": "${branch}",
    "repo": "${repo}",
    "base": "${BASE_REF}",
    "workspace": "${WS}",
    "governance_root": "${GOV_ROOT}",
    "created_by": "${created_by}",
    "agent_action": "spawn_background_poll_remediate",
    "prompt_template": "skills/l9-bounded-autonomy/references/prompt-templates.md#poll_worker",
}
path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
print(f"Handoff written: {path}")
PY
l9_emit_pr_assignment || true

if [[ "$PR_REMEDIATE" == "1" ]]; then
  cat <<EOF

=== L9_AGENT_REQUIRED ===
ACTION: spawn_background_task
SKILL: l9-pr-remediation (+ babysit / poll_worker)
PR: ${pr_number}
URL: ${pr_url}
BRANCH: ${branch}
REPO: ${repo}
HANDOFF: ${handoff_path}
PACKET_ID: ${packet_id}
INSTRUCTIONS:
  1. Read skills/l9-pr-remediation/SKILL.md and skills/l9-bounded-autonomy/references/pr-poll-subagent.md
  2. Spawn Task(run_in_background=true, subagent_type=generalPurpose, description="PR #${pr_number} poll/remediate")
     using poll_worker template with packet fields from the handoff JSON
  3. Main agent MUST continue (do not AwaitShell / block on CI for this PR)
  4. Cap 3 fix-push cycles; never merge; never force-push
=== END L9_AGENT_REQUIRED ===

EOF
  echo "RESULT: PASS — PR open + subscribed; agent must spawn l9-pr-remediation"
elif [[ "$_swarm_child" == "1" ]]; then
  echo "swarm child — you own PR #$pr_number until it is ready to merge: subscribe to its activity,"
  echo "  fix CI and review findings, resolve every thread, then write CTO-STATUS: ready-to-merge"
  echo "RESULT: PASS — PR open; lane published, owner remediates"
else
  echo "PR_REMEDIATE=0 — skipped remediation handoff marker (PR still open/subscribed)"
  echo "RESULT: PASS — PR open + subscribed"
fi

# Last publish step: durable memory handoff for the next agent (hydrate/search).
# Operator CLI write — fail-open inside the hook (always exit 0). A refused
# or unbound memory plane must not convert an opened PR into a failed publish.
_pr_mem_py="$(cd "$SCRIPT_DIR/../hooks" && pwd)/pr_publish_memory_write.py"
if [[ -f "$_pr_mem_py" ]]; then
  _pr_mem_py_bin="${compose_python:-}"
  if [[ -z "$_pr_mem_py_bin" ]]; then
    if [[ -x "$GOV_ROOT/.venv/bin/python" ]]; then
      _pr_mem_py_bin="$GOV_ROOT/.venv/bin/python"
    else
      _pr_mem_py_bin="$(command -v python3)"
    fi
  fi
  "$_pr_mem_py_bin" "$_pr_mem_py" \
    --workspace "$WS" \
    --gov-root "$GOV_ROOT" \
    --pr-remediate "$PR_REMEDIATE" \
    --repo "${owner}/${name}" \
    --number "$pr_number" \
    --url "$pr_url" \
    --base "$BASE_REF" \
    --head "$branch" \
    --head-sha "${_pr_head_sha:-}"
fi

_scratch_hold_restore
if ! _scratch_hold_status; then
  echo "FAIL: open scratch hold(s) after open-pr — restore before finishing"
  exit 1
fi
