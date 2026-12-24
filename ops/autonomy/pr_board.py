#!/usr/bin/env python3
"""Decide what happens to a pull request: merge | fix | wait | leftover.

This exists because a remediator kept reporting blockers it had never verified.
It read `statusCheckRollup`, which lists *every* check, and treated any red one
as a merge blocker -- so an optional scanner failing on an empty API key was
indistinguishable from a required gate. On the next run the same PRs merged on
the first attempt. The missing datum was never severity or ownership; it was
*which checks are required*.

Two axes, and only one of them belongs in prose:

  edit  -- may I patch this file? (CODEBASE / CI_PIPELINE / ENVIRONMENT /
           HUMAN / FALSE_POSITIVE) stays a judgement in the skill pack.
  board -- what happens to this PR? is computed here, from required-check
           identity and conflicted paths, and never inferred from
           `mergeStateStatus` alone, from a check conclusion without the
           required set, or from an issue body asserting "do not merge".

Required checks are the union of two sources, because a repository can be
protected entirely by a ruleset and carry no branch-protection object at all:

  GET /repos/{owner}/{repo}/branches/{branch}/protection   (contexts)
  GET /repos/{owner}/{repo}/rules/branches/{branch}        (required_status_checks)

Reading only the first is the bug that matters: it reports zero required checks
on a ruleset-protected repository, and zero required checks reads as "nothing
is blocking, merge it".

Ruleset rules of `type: workflows` (org required workflows, e.g. the L9
canonical org-ci gate) name a workflow file rather than a status-check
context. They are collected as `required_workflows`, matched to rollup jobs by
workflow display name when resolvable, and an unmatched required workflow on a
not-merge-ready PR reads as pending -- never as an unprotected base. A workflow
whose name lookup *failed* is not pending: it is named "cannot resolve required
workflow: <reason>" (MQ-e item 5). Under a merge queue (a `merge_queue` rule on
the base, read live) a BEHIND head waits for the queue instead of catching up.

`leftover` is never inferred. It is an *input*: the caller declares a named
HUMAN decision (--human-decision) or a required check it cannot fix without
editing CI (--unfixable-check), both of which are evidence the caller already
holds. Everything else resolves to work (`fix`), waiting (`wait`), or merge.

Unresolved review threads are read over REST `ccr/review_threads` on a surface
that refuses GraphQL, and over GraphQL elsewhere, each with the other transport
as its fallback. A count neither can give is unknown telemetry (`wait`), never
zero. `--prs a,b,c` answers a batch: one line and one receipt per PR, with the
base-branch facts (rules, classic protection, required-workflow names) fetched
once per base.

This helper is read-only advice. It never merges. `stack_safe_merge.py --run`
remains the only sanctioned merge executor, and it alone chooses the method.

Probe: L9_PR_BOARD_PROBE_FILE (tests / offline) or live `gh`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
for _path in (str(_HERE), str(_ROOT / "ops" / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import fix_first_checks  # noqa: E402
import up_to_date_rule  # noqa: E402
from merge_gate import _gh_json  # noqa: E402
from sync_generated_artifacts import is_generated_path  # noqa: E402

MERGE = "merge"
FIX = "fix"
WAIT = "wait"
LEFTOVER = "leftover"
BOARD_VALUES = (MERGE, FIX, WAIT, LEFTOVER)
#: The one owner of a branch that is behind its base (l9-pr-remediation 6.2.0).
CATCH_UP_OWNER = "skills/l9-pr-remediation/scripts/catch_up.py"

# A required check in one of these states is failing, not pending.
FAILING_STATES = frozenset(
    {
        "FAILURE",
        "ERROR",
        "CANCELLED",
        "TIMED_OUT",
        "ACTION_REQUIRED",
        "STARTUP_FAILURE",
        "STALE",
    }
)
# EXPECTED means the branch requires a context that has not reported at all.
PENDING_STATES = frozenset({"PENDING", "QUEUED", "IN_PROGRESS", "WAITING", "EXPECTED", "REQUESTED"})

PR_VIEW_FIELDS = (
    "number,headRefName,baseRefName,mergeable,mergeStateStatus,reviewDecision,"
    "statusCheckRollup,headRefOid,isDraft,state,merged"
)
RECEIPT_TTL_SECONDS = 60
RECEIPT_SOURCE = "live_pr_board"

# A state outside this set is never a merge. CLEAN is green; UNSTABLE is green
# required checks with a red optional one; HAS_HOOKS is CLEAN with hooks.
MERGE_READY_STATES = frozenset({"CLEAN", "UNSTABLE", "HAS_HOOKS"})

# reviewThreads is GraphQL-only -- it is not a `gh pr view --json` field, and
# naming it there fails the whole call, which is how every live verdict came
# back as "telemetry unavailable" the first time this ran.
THREADS_QUERY = """
query($owner:String!, $name:String!, $pr:Int!, $cursor:String) {
  repository(owner:$owner, name:$name) {
    pullRequest(number:$pr) {
      reviewThreads(first:100, after:$cursor) {
        nodes { isResolved }
        pageInfo { hasNextPage endCursor }
      }
    }
  }
}
"""
#: Page size of both review-thread transports.
THREADS_PAGE_SIZE = 100


class BoardError(RuntimeError):
    """Telemetry could not be resolved. Callers degrade to WAIT, never MERGE."""


def _probe_entry(repo: str, pr: str) -> dict[str, Any] | None:
    """Injected telemetry, so the verdict is deterministic offline and in tests."""
    override = os.environ.get("L9_PR_BOARD_PROBE_FILE", "").strip()
    if not override:
        return None
    try:
        payload = json.loads(Path(override).expanduser().read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise BoardError(f"unreadable L9_PR_BOARD_PROBE_FILE ({exc})") from exc
    if not isinstance(payload, dict):
        raise BoardError("L9_PR_BOARD_PROBE_FILE is not a JSON object")
    entry = payload.get(f"{repo}#{pr}", payload.get(f"#{pr}", payload.get("default")))
    if entry is None:
        raise BoardError(f"L9_PR_BOARD_PROBE_FILE has no entry for {repo}#{pr}")
    if not isinstance(entry, dict):
        raise BoardError("L9_PR_BOARD_PROBE_FILE entry is not a JSON object")
    return entry


def _rest_mergeable(value: Any) -> str:
    """REST's tri-state `mergeable` in the GraphQL enum's vocabulary."""
    if value is True:
        return "MERGEABLE"
    if value is False:
        return "CONFLICTING"
    return "UNKNOWN"


def _rest_review_decision(repo: str, pr: str) -> str:
    """Latest decisive review per reviewer, folded into `reviewDecision`.

    Only CHANGES_REQUESTED moves a verdict, so an unreadable review list
    degrades to "" rather than inventing REVIEW_REQUIRED and parking the PR.
    A DISMISSED review is the reviewer's latest word and clears their block.
    """
    try:
        reviews = _gh_json(["api", f"repos/{repo}/pulls/{pr}/reviews?per_page=100"])
    except RuntimeError:
        return ""
    if not isinstance(reviews, list):
        return ""
    latest: dict[str, str] = {}
    for review in reviews:
        if not isinstance(review, dict):
            continue
        state = str(review.get("state") or "").upper()
        if state not in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            continue
        login = str((review.get("user") or {}).get("login") or "").strip()
        if login:
            latest[login] = state
    if "CHANGES_REQUESTED" in latest.values():
        return "CHANGES_REQUESTED"
    if "APPROVED" in latest.values():
        return "APPROVED"
    return ""


def _rest_workflow_names(repo: str, sha: str) -> dict[str, str]:
    """check-suite id -> workflow display name, for `workflowName` parity.

    Required-workflow rules name a workflow *file*; rollup nodes carry the
    workflow's display name. REST check runs carry neither, only the suite id,
    so the runs listing is what bridges them. An unmatched workflow stays
    pending rather than inventing a state.

    The map is also how the board tells two workflows' same-named checks apart
    (fix-first), so an unreadable listing raises BoardError: without it a green
    run of one workflow could hide a red run of another, and an undecidable
    board is a wait, never a merge.
    """
    names: dict[str, str] = {}
    page = 1
    while True:
        path = f"repos/{repo}/actions/runs?head_sha={sha}&per_page=100"
        if page > 1:
            path += f"&page={page}"
        try:
            payload = _gh_json(["api", path])
        except RuntimeError as exc:
            raise BoardError(f"actions/runs probe failed: {exc}") from exc
        runs = (payload or {}).get("workflow_runs") or []
        for run in runs:
            if not isinstance(run, dict):
                continue
            suite = run.get("check_suite_id")
            name = str(run.get("name") or "").strip()
            if suite is not None and name:
                names.setdefault(str(suite), name)
        if len(runs) < 100:
            return names
        page += 1


def _is_actions_app(app: Any) -> bool:
    return isinstance(app, dict) and (
        app.get("slug") == "github-actions" or str(app.get("id")) == "15368"
    )


def _check_run_rank(run: dict[str, Any]) -> tuple[int, str, int]:
    """Order check runs oldest -> newest: started_at, then id.

    A run not yet started (queued re-run) ranks newest: it can only make the
    check pending, never green, so treating it as latest fails safe.
    """
    started = run.get("started_at")
    run_id = run.get("id")
    return (
        0 if started else 1,
        str(started or ""),
        run_id if isinstance(run_id, int) else -1,
    )


def _latest_check_runs(
    runs: list[Any], workflow_of: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """Keep only the latest run per (name, app id, workflow) (#797).

    Every workflow run is its own check suite, so the endpoint's default
    `filter=latest` does not merge a concurrency-cancelled run with the run that
    superseded it. Branch protection judges each check by its latest run; so
    does the board. ``workflow_of`` maps a check-suite id to its workflow: two
    workflows of one app that report the same check name are two checks, and a
    green run of one never hides a red run of the other (fix-first).
    """
    workflows = workflow_of or {}
    latest: dict[tuple[str, str, str], dict[str, Any]] = {}
    for run in runs:
        if not isinstance(run, dict):
            continue
        name = str(run.get("name") or "").strip()
        if not name:
            continue
        app = run.get("app")
        app_id = str(app.get("id")) if isinstance(app, dict) and app.get("id") is not None else ""
        suite = run.get("check_suite")
        suite_id = suite.get("id") if isinstance(suite, dict) else None
        workflow = ""
        if suite_id is not None:
            # A suite the map does not name stays its own check: collapsing it
            # into another workflow's could hide a red run (fail safe).
            # Only Actions runs have a workflow; another app's re-run in a new
            # suite still supersedes its older run. A supplied map (even an
            # empty one) that does not name an Actions suite keeps it apart.
            workflow = workflows.get(str(suite_id)) or (
                f"suite:{suite_id}" if workflow_of is not None and _is_actions_app(app) else ""
            )
        key = (name, app_id, workflow)
        prior = latest.get(key)
        if prior is None or _check_run_rank(run) >= _check_run_rank(prior):
            latest[key] = run
    return list(latest.values())


def _rest_check_runs(repo: str, sha: str) -> list[Any]:
    """Every check run on ``sha``, paged explicitly (100 per page).

    A head can carry more than 100 check runs (l9-ci-core heads carry 102-125);
    a single page left a required check on page 2 unseen, so the board waited on
    a check that had long passed. A failed page raises BoardError: a partial
    listing is undecidable, and an undecidable board is a wait, never a merge.
    """
    runs: list[Any] = []
    page = 1
    while True:
        path = f"repos/{repo}/commits/{sha}/check-runs?per_page=100"
        if page > 1:
            path += f"&page={page}"
        try:
            payload = _gh_json(["api", path])
        except RuntimeError as exc:
            raise BoardError(f"check-runs probe failed (page {page}): {exc}") from exc
        batch = (payload or {}).get("check_runs") or []
        runs.extend(batch)
        if len(batch) < 100:
            return runs
        page += 1


def _rest_statuses(repo: str, sha: str) -> list[Any]:
    """Legacy commit statuses on ``sha``, every page.

    The combined-status endpoint pages too (30 by default). When its
    ``total_count`` says the first answer is short, the listing is re-read at
    100 per page until a short page. An unreadable first answer keeps the
    historical tolerance (no statuses: a required context then never reports
    and waits); an unreadable later page raises BoardError, because a partial
    listing could hide a red context.
    """
    try:
        status = _gh_json(["api", f"repos/{repo}/commits/{sha}/status"])
    except RuntimeError:
        return []
    statuses = list((status or {}).get("statuses") or [])
    total = (status or {}).get("total_count")
    if not isinstance(total, int) or total <= len(statuses):
        return statuses
    statuses = []
    page = 1
    while True:
        path = f"repos/{repo}/commits/{sha}/status?per_page=100&page={page}"
        try:
            payload = _gh_json(["api", path])
        except RuntimeError as exc:
            raise BoardError(f"commit status probe failed (page {page}): {exc}") from exc
        batch = (payload or {}).get("statuses") or []
        statuses.extend(batch)
        if len(batch) < 100:
            return statuses
        page += 1


def _rest_rollup(repo: str, sha: str) -> list[dict[str, Any]]:
    """`statusCheckRollup` parity: REST check runs plus legacy commit statuses."""
    workflow_names = _rest_workflow_names(repo, sha)
    check_runs = _rest_check_runs(repo, sha)
    # Fix-first tells two workflows' same-named checks apart by workflow. An
    # Actions run whose suite the listing does not name (empty, or not yet
    # consistent with the check runs) is undecidable: wait, never merge.
    for run in check_runs:
        if not isinstance(run, dict) or not _is_actions_app(run.get("app")):
            continue
        suite = run.get("check_suite")
        suite_id = suite.get("id") if isinstance(suite, dict) else None
        if suite_id is not None and str(suite_id) not in workflow_names:
            raise BoardError(
                f"workflow of check suite {suite_id} ({run.get('name')}) is not in "
                "actions/runs yet; cannot tell same-named checks apart"
            )
    nodes: list[dict[str, Any]] = []
    for run in _latest_check_runs(check_runs, workflow_names):
        name = str(run.get("name") or "").strip()
        if not name:
            continue
        # A running check run has no conclusion; `status` is what ranks it
        # pending, so leave the key absent rather than writing an empty one.
        node: dict[str, Any] = {"name": name, "status": str(run.get("status") or "")}
        conclusion = run.get("conclusion")
        if conclusion:
            node["conclusion"] = str(conclusion)
        app = run.get("app")
        if isinstance(app, dict) and app.get("id") is not None:
            node["app"] = {"databaseId": app.get("id")}
        suite = run.get("check_suite")
        suite_id = suite.get("id") if isinstance(suite, dict) else None
        workflow = workflow_names.get(str(suite_id)) if suite_id is not None else None
        if workflow:
            node["workflowName"] = workflow
        nodes.append(node)
    for context in _rest_statuses(repo, sha):
        if not isinstance(context, dict):
            continue
        name = str(context.get("context") or "").strip()
        if name:
            nodes.append({"context": name, "state": str(context.get("state") or "")})
    return nodes


def _pr_view_rest(repo: str, pr: str) -> dict[str, Any]:
    """`gh pr view --json` parity built from REST alone.

    Model-controlled surfaces serve REST while refusing GraphQL entirely, which
    made every verdict on those surfaces "telemetry unavailable" -> WAIT. The
    board is the merge authority, so a board that can never answer there is a
    gate no correct action clears -- and an unclearable gate teaches bypassing.
    Every field the ladder reads has a REST source, so the verdict stays
    computed from evidence instead of degrading to a hunch.
    """
    payload = _gh_json(["api", f"repos/{repo}/pulls/{pr}"])
    if not isinstance(payload, dict):
        raise BoardError("REST pull probe emitted no object")
    head = payload.get("head") or {}
    base = payload.get("base") or {}
    sha = str((head or {}).get("sha") or "").strip()
    if not sha:
        raise BoardError("REST pull probe reported no head sha")
    return {
        "number": payload.get("number"),
        "headRefName": str((head or {}).get("ref") or ""),
        "baseRefName": str((base or {}).get("ref") or ""),
        "headRefOid": sha,
        "isDraft": bool(payload.get("draft")),
        "mergeable": _rest_mergeable(payload.get("mergeable")),
        "mergeStateStatus": str(payload.get("mergeable_state") or "").upper(),
        "reviewDecision": _rest_review_decision(repo, pr),
        "statusCheckRollup": _rest_rollup(repo, sha),
        "state": str(payload.get("state") or "").upper(),
        "merged": bool(payload.get("merged")),
    }


def _pr_view(repo: str, pr: str) -> dict[str, Any]:
    try:
        view = _gh_json(["pr", "view", pr, "--repo", repo, "--json", PR_VIEW_FIELDS])
    except RuntimeError as graphql_exc:
        try:
            return _pr_view_rest(repo, pr)
        except RuntimeError as rest_exc:
            raise BoardError(
                f"gh pr view failed: {graphql_exc}; REST fallback failed: {rest_exc}"
            ) from graphql_exc
    if not isinstance(view, dict):
        return _pr_view_rest(repo, pr)
    return view


def _branch_rules(repo: str, branch: str) -> list[Any]:
    """All effective rules for a branch, or BoardError when the probe fails.

    A missing or unreadable ruleset is not zero required checks -- it is
    unknown, and the branch-protection source still gets a turn. Only an empty
    successful answer means "this source requires nothing".
    """
    try:
        rules = _gh_json(["api", f"repos/{repo}/rules/branches/{branch}"])
    except RuntimeError as exc:
        raise BoardError(f"ruleset probe failed: {exc}") from exc
    if not isinstance(rules, list):
        raise BoardError("ruleset probe returned a non-list payload; treat as unknown telemetry")
    return rules


def _ruleset_contexts(rules: list[Any]) -> tuple[list[str], bool]:
    contexts: list[str] = []
    strict = False
    for rule in rules or []:
        if not isinstance(rule, dict) or rule.get("type") != "required_status_checks":
            continue
        params = rule.get("parameters") or {}
        strict = strict or up_to_date_rule.rule_requires(rule)
        for check in params.get("required_status_checks") or []:
            context = str((check or {}).get("context") or "").strip()
            if context:
                contexts.append(context)
    return contexts, strict


def ruleset_required(repo: str, branch: str) -> tuple[list[str], bool]:
    """Required contexts and the strict flag from repository rulesets."""
    return _ruleset_contexts(_branch_rules(repo, branch))


def ruleset_required_workflows(rules: list[Any]) -> list[dict[str, str]]:
    """Required workflows from `type: workflows` ruleset rules.

    An org "required workflow" ruleset (the L9 canonical-CI shape) names a
    workflow *file* in another repository, never a status-check context. It is
    just as merge-blocking as a required context, but it is invisible to
    `required_status_checks` parsing -- which is how an org-gated PR reported
    `required_checks: []` and the BLOCKED reason blamed reviews instead of the
    unrun org-ci workflow.
    """
    out: list[dict[str, str]] = []
    for rule in rules or []:
        if not isinstance(rule, dict) or rule.get("type") != "workflows":
            continue
        for workflow in (rule.get("parameters") or {}).get("workflows") or []:
            path = str((workflow or {}).get("path") or "").strip()
            if not path:
                continue
            repo_id = (workflow or {}).get("repository_id")
            out.append({"path": path, "repository_id": "" if repo_id is None else str(repo_id)})
    return out


def workflow_display_names(repo: str, workflows: list[dict[str, str]]) -> dict[str, str]:
    """Map required workflow path -> its display name, best effort.

    Rollup check runs carry `workflowName` (the workflow's `name:`), not the
    file path the ruleset names, so matching needs this lookup. A failed
    lookup leaves the workflow unmatched; `resolve_workflow_names` also says
    why, and `collect` hands that reason to `decide`.
    """
    return resolve_workflow_names(repo, workflows)[0]


def _run_names_by_file(repo: str, sha: str) -> dict[str, str]:
    """Workflow file name -> display name, from the runs on ``sha`` in ``repo`` itself.

    A required workflow runs in the pull request's own repository, so its run there carries
    both the file path and the display name, read by name without the numeric route and
    without the Core repository attached. A file name two runs give different names is
    left out (fail closed: it falls back to the id route and its recorded refusal).
    """
    if not sha:
        return {}
    try:
        payload = _gh_json(["api", f"repos/{repo}/actions/runs?head_sha={sha}&per_page=100"])
    except RuntimeError:
        return {}
    seen: dict[str, set[str]] = {}
    for run in (payload or {}).get("workflow_runs") or []:
        if not isinstance(run, dict):
            continue
        path = str(run.get("path") or "").split("@", 1)[0]
        filename = path.rsplit("/", 1)[-1]
        name = str(run.get("name") or "").strip()
        if filename and name:
            seen.setdefault(filename, set()).add(name)
    return {filename: next(iter(names)) for filename, names in seen.items() if len(names) == 1}


def resolve_workflow_names(
    repo: str, workflows: list[dict[str, str]], sha: str = ""
) -> tuple[dict[str, str], dict[str, str]]:
    """(path -> display name, path -> why the name could not be resolved).

    MQ-e item 5 (F-BOARD-WORKFLOW-WAIT): the agent proxy refuses the numeric
    `repositories/{id}/...` route (403), and that refusal used to vanish into an
    unmatched workflow that `decide` reported as pending -- a false wait. The
    reason is now kept, so the verdict can name it.
    """
    names: dict[str, str] = {}
    unresolved: dict[str, str] = {}
    owners: dict[str, str] = {}
    by_run: dict[str, str] | None = None
    for workflow in workflows:
        path = workflow.get("path") or ""
        filename = path.rsplit("/", 1)[-1]
        if not filename:
            continue
        repo_id = workflow.get("repository_id") or ""
        if repo_id and repo_id not in owners:
            owners[repo_id] = _repository_for_id(repo, repo_id)
        owner = owners.get(repo_id, "") if repo_id else repo
        if not owner:
            # The id names no repository this session can read by name (Core not attached).
            # Read the name from the pull request's own runs before the numeric route the
            # session proxy refuses (witness: master CTO session_01FYrDGZqNxLcMEnYvoD6VhW,
            # master-pr-board-numeric-repo-route: every queue entry read MERGE_PENDING).
            if by_run is None:
                by_run = _run_names_by_file(repo, sha)
            if filename in by_run:
                names[path] = by_run[filename]
                continue
        endpoint = (
            f"repos/{owner}/actions/workflows/{filename}"
            if owner
            else f"repositories/{repo_id}/actions/workflows/{filename}"
        )
        try:
            payload = _gh_json(["api", endpoint])
        except RuntimeError as exc:
            unresolved[path] = f"{endpoint}: {exc}".strip()[:300]
            continue
        name = str((payload or {}).get("name") or "").strip()
        if name:
            names[path] = name
        else:
            unresolved[path] = f"{endpoint}: response carried no workflow name"
    return names, unresolved


#: Names the central CI repository (Quantum-L9/l9-ci-core), whose org-ci.yml an
#: organization ruleset requires by numeric repository id.
CORE_SOURCE_RECORD = _ROOT / "ops" / "config" / "core-org-runtime-contract.source.json"


def _core_repository() -> str:
    try:
        record = json.loads(CORE_SOURCE_RECORD.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str((record or {}).get("repository") or "").strip()


def _repository_for_id(repo: str, repo_id: str) -> str:
    """owner/name of the repository whose numeric id a ruleset names, or "".

    A session's GitHub proxy refuses the numeric `repositories/{id}/...` route
    but serves `repos/{owner}/{name}/...`, and it refuses an organization
    listing. So the id is matched against the repositories a required workflow
    can live in: the pull request's own and Core's. No match keeps the numeric
    route, and its refusal stays the recorded reason.
    """
    for candidate in dict.fromkeys(c for c in (repo, _core_repository()) if c):
        try:
            payload = _gh_json(["api", f"repos/{candidate}"])
        except RuntimeError:
            continue
        if str((payload or {}).get("id") or "") == repo_id:
            return candidate
    return ""


def base_has_merge_queue(rules: list[Any]) -> bool:
    """Whether the base branch's rules enable a merge queue (read live, per base)."""
    return any(isinstance(rule, dict) and rule.get("type") == "merge_queue" for rule in rules or [])


def _required_app_ids(rules: list[Any]) -> dict[str, str]:
    """Context -> integration/app id when a ruleset or protection pins a producer."""
    pinned: dict[str, str] = {}
    for rule in rules or []:
        if not isinstance(rule, dict) or rule.get("type") != "required_status_checks":
            continue
        for check in (rule.get("parameters") or {}).get("required_status_checks") or []:
            context = str((check or {}).get("context") or "").strip()
            app_id = (check or {}).get("integration_id")
            if context and app_id is not None:
                pinned[context] = str(app_id)
    return pinned


def _protection_source_is_silent(detail: str) -> bool:
    """Does this probe failure mean "this source names nothing" rather than "broken"?

    404 is the normal answer on a ruleset-only repository. 403 "Resource not
    accessible by integration" is the App-token answer: classic protection is
    outside the token's scope, so this source cannot speak -- which is not the
    same as telemetry being unknown. Rulesets still answer, and GitHub's own
    ``mergeStateStatus`` already folds in every gate it enforces, so a real
    classic-protection wall still arrives as BLOCKED/BEHIND and the ladder
    refuses it (``test_blocked_with_no_required_is_still_not_a_merge``).
    Failing the whole verdict closed here instead parks every PR on a token
    scope, which is an unclearable gate rather than a safe one.
    """
    lowered = detail.lower()
    if "404" in detail or "not found" in lowered or "branch not protected" in lowered:
        return True
    return "403" in detail and "not accessible" in lowered


def protection_required(repo: str, branch: str) -> tuple[list[str], bool]:
    """Required contexts and the strict flag from classic branch protection."""
    try:
        payload = _gh_json(["api", f"repos/{repo}/branches/{branch}/protection"])
    except RuntimeError as exc:
        if _protection_source_is_silent(str(exc)):
            return [], False
        raise BoardError(f"branch protection probe failed: {exc}") from exc
    checks = (payload or {}).get("required_status_checks") or {}
    contexts = [str(c).strip() for c in (checks.get("contexts") or []) if str(c).strip()]
    for check in checks.get("checks") or []:
        context = str((check or {}).get("context") or "").strip()
        if context and context not in contexts:
            contexts.append(context)
    return contexts, bool(checks.get("strict"))


def required_checks(repo: str, branch: str) -> tuple[list[str], bool]:
    """Union both protection sources. Strict if either source is strict."""
    ruleset_contexts, ruleset_strict = ruleset_required(repo, branch)
    protection_contexts, protection_strict = protection_required(repo, branch)
    merged = list(dict.fromkeys([*ruleset_contexts, *protection_contexts]))
    return merged, ruleset_strict or protection_strict


def _rollup_app_id(node: dict[str, Any]) -> str:
    app = node.get("app") or node.get("checkSuite") or {}
    if isinstance(app, dict):
        nested = app.get("app") if isinstance(app.get("app"), dict) else app
        for key in ("databaseId", "id", "integration_id", "slug"):
            value = nested.get(key)
            if value is not None and str(value).strip():
                return str(value).strip()
    for key in ("integration_id", "app_id"):
        value = node.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _rollup_states(
    view: dict[str, Any], required_apps: dict[str, str] | None = None
) -> dict[str, str]:
    """Map check name -> state, over both check runs and legacy statuses.

    When a required context is pinned to an integration, prefer the rollup
    node whose app identity matches. Name-only fallback stays for telemetry
    that does not carry an app id.
    """
    pinned = required_apps or {}
    states: dict[str, str] = {}
    pinned_hit: set[str] = set()
    for node in view.get("statusCheckRollup") or []:
        if not isinstance(node, dict):
            continue
        name = str(node.get("name") or node.get("context") or "").strip()
        if not name:
            continue
        state = str(node.get("conclusion") or node.get("state") or node.get("status") or "").upper()
        # A check run that is still running reports an empty conclusion.
        if not state:
            state = "PENDING"
        app_id = _rollup_app_id(node)
        want = pinned.get(name)
        if want:
            if app_id and app_id != want:
                continue
            if app_id and app_id == want:
                states[name] = state
                pinned_hit.add(name)
                continue
        if name not in pinned_hit:
            states[name] = state
    return states


def _fix_first_states(view: dict[str, Any], required_names: set[str]) -> dict[str, str]:
    """Map each non-required check, keyed by (workflow, name), to its state.

    ``_rollup_states`` keys by name alone, so a green run in workflow B would
    overwrite a red run of the same name in workflow A. Fix-first counts every
    check on the head, so each workflow's check keeps its own state; the label
    names the workflow when one is known.
    """
    states: dict[str, str] = {}
    for node in view.get("statusCheckRollup") or []:
        if not isinstance(node, dict):
            continue
        name = str(node.get("name") or node.get("context") or "").strip()
        if not name or name in required_names:
            continue
        state = str(node.get("conclusion") or node.get("state") or node.get("status") or "").upper()
        if not state:
            state = "PENDING"
        workflow = str(node.get("workflowName") or "").strip()
        states[f"{workflow} / {name}" if workflow else name] = state
    return states


def _workflow_state_rank(state: str) -> int:
    """Prefer evidence that a required workflow job passed over a same-named miss.

    Rollup matching is by free-form ``workflowName``. An optional workflow that
    reuses the required org workflow's display name can appear as a second
    failing job next to the required SUCCESS. Preferring the better state keeps
    that collision as GitHub's own UNSTABLE (mergeable) instead of inventing a
    FIX. Real failures still win when every same-named node is red.
    """
    upper = state.upper()
    if upper in ("SUCCESS", "NEUTRAL", "SKIPPED"):
        return 3
    if upper in PENDING_STATES:
        return 2
    if upper in FAILING_STATES:
        return 1
    return 0


def _workflow_job_states(view: dict[str, Any], workflow_name: str) -> dict[str, str]:
    """Job name -> state for rollup check runs produced by one named workflow.

    When several rollup nodes share ``workflowName`` + job name (required org
    workflow vs an optional clone with the same display name), keep the best
    observed state so a green required job is not overwritten by a red twin.
    """
    states: dict[str, str] = {}
    for node in view.get("statusCheckRollup") or []:
        if not isinstance(node, dict):
            continue
        if str(node.get("workflowName") or "").strip() != workflow_name:
            continue
        name = str(node.get("name") or node.get("context") or "").strip()
        if not name:
            continue
        state = str(node.get("conclusion") or node.get("state") or node.get("status") or "").upper()
        state = state or "PENDING"
        prior = states.get(name)
        if prior is None or _workflow_state_rank(state) > _workflow_state_rank(prior):
            states[name] = state
    return states


def conflicted_paths(base: str, head: str) -> list[str]:
    """Conflicted paths for the merge, or [] when git cannot answer.

    Path-level truth matters: a PR whose only conflict is a regenerated
    manifest is work, not a wall, and `mergeStateStatus: CONFLICTING` cannot
    tell those apart.
    """
    return conflict_facts(base, head)[0]


def conflict_facts(base: str, head: str) -> tuple[list[str], list[str]]:
    """(conflicted paths, their generated subset) of GitHub's own merge, or ([], []).

    The merge runs without the local ``l9-generated`` keep-ours driver
    (github_merge_probe), because GitHub never runs it. A clone-configured
    merge-tree reported no paths for exactly the PRs GitHub called CONFLICTING
    (#1573 and #1585, 2026-12-07), so the board fell through to "resolve against
    the base" instead of naming a generated-only conflict.
    """
    import github_merge_probe  # noqa: PLC0415

    try:
        result = github_merge_probe.probe(Path.cwd(), base, head)
    except github_merge_probe.ProbeError:
        return [], []
    return result.conflicts, result.generated


def _unresolved_threads(view: dict[str, Any]) -> int:
    threads = view.get("reviewThreads")
    nodes = threads.get("nodes") if isinstance(threads, dict) else threads
    if not isinstance(nodes, list):
        return 0
    return sum(1 for node in nodes if isinstance(node, dict) and node.get("isResolved") is False)


def _rest_only() -> bool:
    """The skill's one definition of a REST-only surface (no duplicate copy here)."""
    scripts = _ROOT / "skills" / "l9-pr-remediation" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import importlib  # noqa: PLC0415

    # Resolved from the skill's scripts directory at runtime, not from site-packages.
    protocol = importlib.import_module("protocol")
    return bool(protocol.rest_only())


def _rest_review_threads(repo: str, pr: str) -> dict[str, Any]:
    """Every review thread from REST ``ccr/review_threads``, in the GraphQL node shape.

    ``{"resolved": false}`` becomes ``{"isResolved": False}``, the shape
    ``_unresolved_threads`` counts. Only an explicit ``resolved: true`` reads as
    resolved. Paged at 100; a server that ignores ``page`` and repeats a full
    page ends the listing instead of looping. Raises RuntimeError when a page
    is unreadable or malformed: a partial listing is undecidable.
    """
    nodes: list[dict[str, Any]] = []
    previous: list[Any] | None = None
    page = 1
    while True:
        path = f"repos/{repo}/pulls/{int(pr)}/ccr/review_threads?per_page={THREADS_PAGE_SIZE}"
        if page > 1:
            path += f"&page={page}"
        batch = _gh_json(["api", path])
        if not isinstance(batch, list):
            raise RuntimeError(
                f"ccr/review_threads returned {type(batch).__name__} (page {page}), expected a list"
            )
        if page > 1 and batch and batch == previous:
            return {"nodes": nodes}
        for thread in batch:
            if not isinstance(thread, dict):
                raise RuntimeError(f"ccr/review_threads entry is not an object (page {page})")
            nodes.append({"isResolved": thread.get("resolved") is True})
        if len(batch) < THREADS_PAGE_SIZE:
            return {"nodes": nodes}
        previous = batch
        page += 1


def _graphql_review_threads(repo: str, pr: str) -> dict[str, Any]:
    """Every review thread over GraphQL, following ``pageInfo`` past 100.

    Raises RuntimeError when a page is unreadable or malformed. A page without
    ``pageInfo`` is the last one.
    """
    owner, _, name = repo.partition("/")
    if not owner or not name:
        raise RuntimeError(f"repository {repo!r} is not owner/name")
    nodes: list[Any] = []
    cursor = ""
    while True:
        args = [
            "api",
            "graphql",
            "-f",
            f"query={THREADS_QUERY}",
            "-F",
            f"owner={owner}",
            "-F",
            f"name={name}",
            "-F",
            f"pr={int(pr)}",
        ]
        if cursor:
            args += ["-f", f"cursor={cursor}"]
        payload = _gh_json(args)
        data = payload.get("data") if isinstance(payload, dict) else None
        pull = ((data or {}).get("repository") or {}).get("pullRequest") or {}
        threads = pull.get("reviewThreads")
        batch = threads.get("nodes") if isinstance(threads, dict) else None
        if not isinstance(batch, list):
            raise RuntimeError("GraphQL reviewThreads answer carried no nodes list")
        nodes.extend(batch)
        info = threads.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return {"nodes": nodes}
        cursor = str(info.get("endCursor") or "")
        if not cursor:
            raise RuntimeError("reviewThreads page has no cursor")


def fetch_review_threads(repo: str, pr: str) -> dict[str, Any]:
    """Every review-thread node (``{"nodes": [{"isResolved": ...}]}``), or BoardError.

    "A conversation must be resolved" is a real merge blocker (this repo's own
    ruleset sets required_review_thread_resolution), so the board needs it. A
    REST-only surface (``protocol.rest_only()``) reads REST ``ccr/review_threads``
    first and GraphQL as the fallback; any other surface reads GraphQL first and
    REST as the fallback. When both transports fail the count is unknown, and
    unknown is never zero: a REST-only surface used to count 0 unresolved
    threads and say ``merge`` while threads were open. BoardError makes
    ``board_for`` answer ``wait`` ("telemetry unavailable") instead.
    """
    readers = (
        ("REST", _rest_review_threads),
        ("GraphQL", _graphql_review_threads),
    )
    if not _rest_only():
        readers = readers[::-1]
    failures: list[str] = []
    for label, reader in readers:
        try:
            return reader(repo, pr)
        except (RuntimeError, ValueError) as exc:
            failures.append(f"{label}: {exc}")
    raise BoardError("review threads unreadable (" + "; ".join(failures) + ")")


class BaseFactsCache:
    """Base-branch facts fetched once per ``(repo, base)`` and reused across PRs.

    A batch of PRs on one base asks GitHub the same three questions per PR: the
    branch rules, classic protection, and the display names of the required
    workflows. None of them depends on the PR. One cache per batch (``--prs``,
    ``pr_fleet.plan``) answers each once. Failures are never cached: a probe
    that raised is retried by the next PR. A workflow name that could not be
    resolved is not cached either, because the next PR's own runs may name it.
    Safe to share across the threads of one batch.
    """

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._locks: dict[tuple[str, str, str], threading.Lock] = {}
        self._rules: dict[tuple[str, str], list[Any]] = {}
        self._protection: dict[tuple[str, str], tuple[list[str], bool]] = {}
        self._workflow_names: dict[tuple[str, str], dict[str, str]] = {}

    def _lock(self, kind: str, repo: str, base: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault((kind, repo, base), threading.Lock())

    def branch_rules(self, repo: str, base: str) -> list[Any]:
        """``_branch_rules(repo, base)``, fetched once."""
        with self._lock("rules", repo, base):
            if (repo, base) not in self._rules:
                self._rules[(repo, base)] = _branch_rules(repo, base)
            return self._rules[(repo, base)]

    def protection_required(self, repo: str, base: str) -> tuple[list[str], bool]:
        """``protection_required(repo, base)``, fetched once."""
        with self._lock("protection", repo, base):
            if (repo, base) not in self._protection:
                self._protection[(repo, base)] = protection_required(repo, base)
            contexts, strict = self._protection[(repo, base)]
            return list(contexts), strict

    def workflow_names(
        self, repo: str, base: str, workflows: list[dict[str, str]], sha: str = ""
    ) -> tuple[dict[str, str], dict[str, str]]:
        """``resolve_workflow_names`` with every resolved name reused for the base."""
        with self._lock("workflows", repo, base):
            known = self._workflow_names.setdefault((repo, base), {})
            missing = [w for w in workflows if (w.get("path") or "") not in known]
            unresolved: dict[str, str] = {}
            if missing:
                names, unresolved = resolve_workflow_names(repo, missing, sha)
                known.update(names)
            paths = [w.get("path") or "" for w in workflows]
            return {path: known[path] for path in paths if path in known}, unresolved


def collect(repo: str, pr: str, cache: BaseFactsCache | None = None) -> dict[str, Any]:
    """Gather every input the verdict needs. Raises BoardError when unknown.

    ``cache`` carries the base-branch facts across the PRs of one batch; without
    one, this PR fetches its own.
    """
    injected = _probe_entry(repo, pr)
    if injected is not None:
        view = injected.get("pr") or {}
        if not isinstance(view, dict):
            raise BoardError("probe 'pr' is not a JSON object")
        contexts = [str(c) for c in injected.get("required_checks") or []]
        strict = bool(injected.get("strict"))
        conflicts = [str(p) for p in injected.get("conflicted_paths") or []]
        apps = {str(k): str(v) for k, v in (injected.get("required_apps") or {}).items()}
        return {
            "view": view,
            "required": contexts,
            "strict": strict,
            "conflicted_paths": conflicts,
            "required_apps": apps,
            "required_workflows": [str(w) for w in injected.get("required_workflows") or []],
            "required_workflow_names": {
                str(k): str(v) for k, v in (injected.get("required_workflow_names") or {}).items()
            },
            "unresolved_workflow_names": {
                str(k): str(v) for k, v in (injected.get("unresolved_workflow_names") or {}).items()
            },
            "merge_queue": bool(injected.get("merge_queue")),
        }

    view = _pr_view(repo, pr)
    base = str(view.get("baseRefName") or "")
    if not base:
        raise BoardError("gh pr view reported no base branch")
    view["reviewThreads"] = fetch_review_threads(repo, pr)
    facts = cache if cache is not None else BaseFactsCache()
    rules = facts.branch_rules(repo, base)
    ruleset_contexts, ruleset_strict = _ruleset_contexts(rules)
    protection_contexts, protection_strict = facts.protection_required(repo, base)
    contexts = list(dict.fromkeys([*ruleset_contexts, *protection_contexts]))
    strict = ruleset_strict or protection_strict
    apps = _required_app_ids(rules)
    workflow_rules = ruleset_required_workflows(rules)
    conflicts: list[str] = []
    generated: list[str] = []
    if str(view.get("mergeable") or "").upper() == "CONFLICTING":
        conflicts, generated = conflict_facts(f"origin/{base}", str(view.get("headRefOid") or ""))
    workflow_names, unresolved_names = facts.workflow_names(
        repo, base, workflow_rules, str(view.get("headRefOid") or "")
    )
    return {
        "view": view,
        "required": contexts,
        "strict": strict,
        "conflicted_paths": conflicts,
        "generated_conflicts": generated,
        "required_apps": apps,
        "required_workflows": [w["path"] for w in workflow_rules],
        "required_workflow_names": workflow_names,
        "unresolved_workflow_names": unresolved_names,
        "merge_queue": base_has_merge_queue(rules),
    }


def decide(
    facts: dict[str, Any],
    *,
    human_decision: str = "",
    unfixable_checks: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Compute the board verdict. Declared leftovers win; nothing else is inferred."""
    view = facts["view"]
    required = list(facts["required"])
    strict = bool(facts["strict"])
    conflicts = list(facts["conflicted_paths"])
    states = _rollup_states(view, facts.get("required_apps") or {})
    merge_state = str(view.get("mergeStateStatus") or "").upper()
    mergeable = str(view.get("mergeable") or "").upper()
    review_decision = str(view.get("reviewDecision") or "").upper()

    failing = [name for name in required if states.get(name, "EXPECTED") in FAILING_STATES]
    pending = [name for name in required if states.get(name, "EXPECTED") in PENDING_STATES]
    unresolved = _unresolved_threads(view)
    declared = {str(name).strip() for name in unfixable_checks if str(name).strip()}
    declared_unfixable = [name for name in failing if name in declared]
    fixable_failing = [name for name in failing if name not in declared]

    # `type: workflows` ruleset rules (org required workflows) never appear as
    # named contexts. Match their rollup jobs by workflow display name when we
    # have one; an unmatched required workflow while GitHub is not merge-ready
    # is pending, never invisible.
    required_workflows = [str(w) for w in facts.get("required_workflows") or []]
    workflow_names = {
        str(k): str(v) for k, v in (facts.get("required_workflow_names") or {}).items()
    }
    unresolved_names = {
        str(k): str(v) for k, v in (facts.get("unresolved_workflow_names") or {}).items()
    }
    merge_queue = bool(facts.get("merge_queue"))
    failing_workflow_jobs: dict[str, list[str]] = {}
    pending_workflows: list[str] = []
    unresolvable_workflows: dict[str, str] = {}
    matched_satisfied_workflows: list[str] = []
    for path in required_workflows:
        name = workflow_names.get(path, "")
        if name:
            jobs = _workflow_job_states(view, name)
            if not jobs:
                pending_workflows.append(path)
                continue
            bad = sorted(job for job, state in jobs.items() if state in FAILING_STATES)
            if bad:
                failing_workflow_jobs[path] = bad
            elif any(state in PENDING_STATES for state in jobs.values()):
                pending_workflows.append(path)
            else:
                matched_satisfied_workflows.append(path)
        elif path in unresolved_names:
            # MQ-e item 5: a name we could not resolve is its own state, never
            # pending. On a merge-ready non-queue base GitHub has already
            # cleared the gate, so it does not block (today's behaviour).
            if merge_queue or merge_state not in MERGE_READY_STATES:
                unresolvable_workflows[path] = unresolved_names[path]
        elif merge_state not in MERGE_READY_STATES:
            pending_workflows.append(path)

    def _workflow_declared_unfixable(path: str, jobs: list[str]) -> bool:
        """--unfixable-check may name a workflow path, a job, or 'path (job)'."""
        if path in declared:
            return True
        for job in jobs:
            if job in declared or f"{path} ({job})" in declared:
                return True
        return False

    unfixable_workflow_jobs = {
        path: jobs
        for path, jobs in failing_workflow_jobs.items()
        if _workflow_declared_unfixable(path, jobs)
    }
    fixable_workflow_jobs = {
        path: jobs
        for path, jobs in failing_workflow_jobs.items()
        if path not in unfixable_workflow_jobs
    }

    verdict = {
        "board": WAIT,
        "reason": "",
        "required_checks": required,
        "failing_required": failing,
        "pending_required": pending,
        "required_workflows": required_workflows,
        "failing_workflow_jobs": failing_workflow_jobs,
        "pending_workflows": pending_workflows,
        "conflicted_paths": conflicts,
        "strict_required_status_checks_policy": strict,
        "merge_state_status": merge_state,
        "mergeable": mergeable,
        "unresolved_threads": unresolved,
    }
    if merge_queue:
        verdict["merge_queue"] = True
    if unresolvable_workflows:
        verdict["unresolvable_workflows"] = unresolvable_workflows

    if conflicts:
        declared = set(facts.get("generated_conflicts") or [])
        generated_only = all(path in declared or is_generated_path(path) for path in conflicts)
        verdict["board"] = FIX
        verdict["reason"] = (
            "conflicted paths are all generated; regenerate and commit, then merge"
            if generated_only
            else "conflicted paths need resolution: " + ", ".join(conflicts[:5])
        )
        verdict["generated_only_conflict"] = generated_only
        return verdict

    if mergeable == "CONFLICTING":
        verdict["board"] = FIX
        verdict["reason"] = "GitHub reports a conflict; resolve against the base"
        return verdict

    if fixable_failing:
        verdict["board"] = FIX
        verdict["reason"] = "required check(s) failing: " + ", ".join(fixable_failing)
        return verdict

    if fixable_workflow_jobs:
        detail = "; ".join(
            f"{path} ({', '.join(jobs)})" for path, jobs in fixable_workflow_jobs.items()
        )
        verdict["board"] = FIX
        verdict["reason"] = f"required workflow job(s) failing: {detail}"
        return verdict

    # MQ-e item 3: under a merge queue, BEHIND alone is not fixable (the queue rebuilds the
    # merge group on the current base), so it waits -- but only once every fixable blocker
    # below has had its say (audit D1). Without a queue the order is unchanged.
    queue_behind = merge_state == "BEHIND" and bool(merge_queue)

    if merge_state == "BEHIND" and not queue_behind:
        # The catch-up has one owner (l9-pr-remediation 6.2.0): catch_up.py merges the
        # base into the head through GitHub's update-branch, parent before child. It
        # never merges the PR; a squash-orphaned child keeps the rebase --onto rule.
        # The owner travels in the machine fields only: the reason text is pinned
        # byte-for-byte by test_pr_board_queue.test_non_queue_board_is_byte_identical.
        verdict["board"] = FIX
        verdict["catch_up"] = True
        verdict["owner"] = CATCH_UP_OWNER
        verdict["reason"] = (
            "strict required-status-checks policy: head is behind the base; catch up "
            "(merge from base for a sibling, rebase --onto after a parent squash)"
            if strict
            else "head is behind the base; catch up before merge"
        )
        return verdict

    if unresolved:
        verdict["board"] = FIX
        verdict["reason"] = (
            f"{unresolved} unresolved review thread(s) block merge; reply and resolve"
        )
        return verdict

    if review_decision == "CHANGES_REQUESTED":
        verdict["board"] = FIX
        verdict["reason"] = "review decision is CHANGES_REQUESTED"
        return verdict

    if unresolvable_workflows:
        # Neither wait (nothing is running that will clear it) nor merge (the gate
        # is unverified): fix, so the owner resolves the workflow identity or reads
        # it by hand. MQ-e item 5 (F-BOARD-WORKFLOW-WAIT).
        verdict["board"] = FIX
        verdict["reason"] = "; ".join(
            f"cannot resolve required workflow: {path}: {why}"
            for path, why in unresolvable_workflows.items()
        )
        return verdict

    if queue_behind:
        if view.get("isDraft"):
            verdict["board"] = FIX
            verdict["reason"] = "pull request is a draft; mark it ready for review"
            return verdict
        verdict["board"] = WAIT
        verdict["reason"] = (
            "head is behind the base under a merge queue; the queue rebuilds the merge "
            "group, do not catch up by hand"
        )
        return verdict

    if pending or pending_workflows:
        parts = []
        if pending:
            parts.append("required check(s) still running: " + ", ".join(pending))
        if pending_workflows:
            parts.append("required workflow(s) not yet successful: " + ", ".join(pending_workflows))
        verdict["board"] = WAIT
        verdict["reason"] = "; ".join(parts)
        return verdict

    if view.get("isDraft"):
        verdict["board"] = FIX
        verdict["reason"] = "pull request is a draft; mark it ready for review"
        return verdict

    if human_decision:
        verdict["board"] = LEFTOVER
        verdict["reason"] = f"named HUMAN decision outstanding: {human_decision}"
        return verdict

    if declared_unfixable or unfixable_workflow_jobs:
        names = list(declared_unfixable)
        for path, jobs in unfixable_workflow_jobs.items():
            names.append(f"{path} ({', '.join(jobs)})")
        verdict["board"] = LEFTOVER
        verdict["reason"] = (
            "required check(s) " + ", ".join(names) + " declared unfixable without editing CI"
        )
        return verdict

    if review_decision == "REVIEW_REQUIRED":
        verdict["board"] = LEFTOVER
        verdict["reason"] = (
            "required approval is missing; wait for review — no source edit can supply it"
        )
        return verdict

    # Everything this helper can name is green, and GitHub still will not merge.
    # Whatever is left (an approval, a thread, a protection rule this probe did
    # not see) is unnamed -- so say that, rather than calling it a merge.
    # UNKNOWN is an epistemic state, not a verdict: green required checks do not
    # stand in for a mergeability word GitHub has not computed yet. Fail closed
    # to WAIT and let the watch loop re-poll; polling, not conversion, resolves
    # the missing fact. BLOCKED stays FIX.
    if merge_state and merge_state not in MERGE_READY_STATES:
        verdict["board"] = FIX if merge_state == "BLOCKED" else WAIT
        verdict["reason"] = (
            f"every required check this probe can name is green but GitHub reports "
            f"{merge_state}"
            + (
                "; expect an unresolved conversation or a missing approval"
                if merge_state == "BLOCKED"
                else "; GitHub has not finished computing mergeability"
            )
        )
        return verdict

    # An empty required set here is an *answer*, not a gap: a failed protection
    # probe raises BoardError upstream and degrades to WAIT. A stacked PR based
    # on an unprotected agent branch really does require nothing, and calling
    # that "wait" would invent the very blocker this module exists to delete.
    if not merge_state and not required:
        verdict["board"] = WAIT
        verdict["reason"] = (
            "no required context and no merge state; there is no evidence this PR "
            "is mergeable — never merge on unknown"
        )
        return verdict

    # FIX-FIRST (operator directive, verbatim, 2026-12-08: "fix-first is the default - update
    # cto protocol and fix l9-ci-core#444"). Every check on the head counts, required or not,
    # and one red at base is red here too: it is a fix, never a merge with a known failure.
    # A check still running is a wait. A declared leftover (human decision) is decided above.
    # One classification with the merge tool (ops/autonomy/fix_first_checks.py, lane
    # SAFE-MERGE-FIX-FIRST): success/skipped/neutral pass, running waits, anything else
    # (an unknown state included) fails, so the board and stack_safe_merge never disagree.
    other = _fix_first_states(view, set(required))
    red_other = sorted(
        label
        for label, state in other.items()
        if fix_first_checks.classify(state) == fix_first_checks.FAIL
    )
    pending_other = sorted(
        label
        for label, state in other.items()
        if fix_first_checks.classify(state) == fix_first_checks.RUNNING_VERDICT
    )
    verdict["failing_other"] = red_other
    verdict["pending_other"] = pending_other
    if red_other:
        verdict["board"] = FIX
        verdict["reason"] = (
            "fix-first: non-required check(s) red: "
            + ", ".join(red_other)
            + "; fix them first (red at base is still red), never merge over a known failure"
        )
        return verdict
    if pending_other:
        # GitHub reports UNSTABLE while a non-required check is still running too: that
        # is a wait (the executor refuses it MERGE_PENDING), not a fix.
        verdict["board"] = WAIT
        verdict["reason"] = "fix-first: non-required check(s) still running: " + ", ".join(
            pending_other
        )
        return verdict
    if merge_state == "UNSTABLE":
        # Not mergeable, and no check this probe can name is running or red: GitHub says
        # UNSTABLE for the seconds between a new head and the listing of its checks. That
        # is unknown, not a failure, so it waits and is polled again. Calling it red sent a
        # lane to fix nothing and stopped a merge run (l9-semantic-compiler-engine #231,
        # 2026-12-24). A red check, once listed, is named above and is a fix.
        verdict["board"] = WAIT
        verdict["checks_unlisted"] = True
        verdict["reason"] = (
            f"GitHub reports {merge_state} and lists no running or failing check; "
            "its checks are not listed yet"
        )
        return verdict

    if required:
        base_reason = "every required check passed"
    elif matched_satisfied_workflows:
        # Only claim "satisfied" when rollup jobs were matched and green.
        base_reason = "required workflow(s) satisfied: " + ", ".join(matched_satisfied_workflows)
    elif required_workflows:
        # A workflows rule is present, so this base is *not* unprotected --
        # never report it as "no required check on this base". Unmatched paths
        # on a merge-ready state mean GitHub already cleared the gate; do not
        # invent satisfaction evidence we do not have.
        base_reason = (
            "required workflow rule(s) present (rollup unmatched; GitHub merge-ready): "
            + ", ".join(required_workflows)
        )
    else:
        base_reason = "no required check on this base and GitHub reports it mergeable"
    verdict["board"] = MERGE
    verdict["reason"] = base_reason + "; attempt via stack_safe_merge.py --run"
    return verdict


#: What a verdict without telemetry reports as null.
UNREAD_FIELDS = (
    "required_workflows",
    "failing_workflow_jobs",
    "pending_workflows",
    "strict_required_status_checks_policy",
    "merge_state_status",
    "mergeable",
    "unresolved_threads",
    "failing_other",
    "pending_other",
    "head",
    "base",
    "head_sha",
)


def board_for(
    repo: str,
    pr: str,
    *,
    human_decision: str = "",
    unfixable_checks: tuple[str, ...] = (),
    cache: BaseFactsCache | None = None,
) -> dict[str, Any]:
    """Full verdict for one PR. Unknown telemetry degrades to WAIT.

    Pass one ``BaseFactsCache`` to every call of a batch so the base-branch
    facts are fetched once per base.
    """
    try:
        facts = collect(repo, pr, cache)
    except BoardError as exc:
        verdict = {
            "repo": repo,
            "pr": int(pr) if str(pr).isdigit() else pr,
            "board": WAIT,
            "reason": f"telemetry unavailable ({exc}); never merge on unknown",
            # Every field a normal verdict carries, null where nobody could read it: a
            # reader must never mistake a missing answer for an empty one.
            **dict.fromkeys(UNREAD_FIELDS),
            "required_checks": [],
            "failing_required": [],
            "pending_required": [],
            "conflicted_paths": [],
        }
        stamp_receipt(verdict)
        return verdict
    verdict = decide(facts, human_decision=human_decision, unfixable_checks=unfixable_checks)
    verdict["repo"] = repo
    verdict["pr"] = int(pr) if str(pr).isdigit() else pr
    verdict["head"] = str(facts["view"].get("headRefName") or "")
    verdict["base"] = str(facts["view"].get("baseRefName") or "")
    stamp_receipt(verdict, facts)
    return verdict


def boards_for(
    repo: str,
    prs: list[str],
    *,
    human_decision: str = "",
    unfixable_checks: tuple[str, ...] = (),
    cache: BaseFactsCache | None = None,
) -> list[dict[str, Any]]:
    """One verdict per PR, in order, sharing one base-facts cache across the batch."""
    shared = cache if cache is not None else BaseFactsCache()
    return [
        board_for(
            repo,
            pr,
            human_decision=human_decision,
            unfixable_checks=unfixable_checks,
            cache=shared,
        )
        for pr in prs
    ]


# --- First-pass yield (PREPUB-PARITY, 2026-12-12) -----------------------------
# Measured, never estimated: of the PRs whose FIRST CI'd head has a completed
# result for every required check, how many passed all of them. A head that
# reports no required check is not a CI'd head (a commit pushed together with a
# later one gets no CI of its own). Every CI'd head after the first is a repair
# publish. The required set is read live from the base's protection (current
# rules, not the rules at the time); a PR whose initial required CI is
# incomplete (a required check missing or still running) is reported and left
# out of the denominator.
PASSING_STATES = frozenset({"SUCCESS", "NEUTRAL", "SKIPPED"})
# A cancelled or stale run was superseded (a newer push won the concurrency
# group): that head's CI never completed, so it is neither a pass nor a fail.
SUPERSEDED_STATES = frozenset({"CANCELLED", "STALE"})
RED_STATES = FAILING_STATES - SUPERSEDED_STATES


def _red(states: dict[str, str]) -> list[str]:
    return sorted(name for name, state in states.items() if state in RED_STATES)


def _pr_commit_shas(repo: str, pr: str) -> list[str]:
    """The PR's commits in push order, every page (100 per page)."""
    shas: list[str] = []
    page = 1
    while True:
        path = f"repos/{repo}/pulls/{pr}/commits?per_page=100&page={page}"
        try:
            batch = _gh_json(["api", path]) or []
        except RuntimeError as exc:
            raise BoardError(f"commits probe failed (page {page}): {exc}") from exc
        shas.extend(str(c.get("sha") or "") for c in batch if isinstance(c, dict))
        if len(batch) < 100:
            return [sha for sha in shas if sha]
        page += 1


def _required_states_at(repo: str, sha: str, required: list[str]) -> dict[str, str]:
    """Required check name -> state on ``sha`` (latest run per check)."""
    wanted = set(required)
    states: dict[str, str] = {}
    for run in _latest_check_runs(_rest_check_runs(repo, sha)):
        name = str(run.get("name") or "").strip()
        if name not in wanted:
            continue
        state = str(run.get("conclusion") or "").upper() or "PENDING"
        # Two runs of one required name (two apps): the worse one is the state.
        if states.get(name) not in (None, *PASSING_STATES):
            continue
        states[name] = state
    return states


def _ci_heads(repo: str, pr: str) -> tuple[str, str, list[str], list[tuple[str, dict[str, str]]]]:
    """(base, rules_from, required, CI'd heads in push order) of one PR.

    Raises BoardError or RuntimeError when telemetry is unreadable.
    """
    view = _gh_json(["api", f"repos/{repo}/pulls/{pr}"]) or {}
    base_doc = view.get("base") or {}
    base = str(base_doc.get("ref") or "")
    required, _strict = required_checks(repo, base)
    rules_from = base
    default = str((base_doc.get("repo") or {}).get("default_branch") or "")
    if not required and default and default != base:
        # A stacked PR's base branch carries no protection; its CI is the
        # same CI, so the default branch's required set is the yardstick.
        required, _strict = required_checks(repo, default)
        rules_from = default
    ci_heads: list[tuple[str, dict[str, str]]] = []
    for sha in _pr_commit_shas(repo, pr):
        states = _required_states_at(repo, sha, required)
        if states:
            ci_heads.append((sha, states))
    return base, rules_from, required, ci_heads


def _repairs(ci_heads: list[tuple[str, dict[str, str]]]) -> int:
    """CI'd heads pushed after a CI'd head with a red required check.

    A base merge onto a green head is not a repair publish.
    """
    return sum(1 for (_prev, prev_states) in ci_heads[:-1] if _red(prev_states))


def pr_first_pass(repo: str, pr: str) -> dict[str, Any]:
    """Initial required-CI outcome and repair publishes of one PR."""
    try:
        base, rules_from, required, ci_heads = _ci_heads(repo, pr)
    except (BoardError, RuntimeError) as exc:
        return {"pr": int(pr), "initial": "unknown", "reason": str(exc)}
    repairs = _repairs(ci_heads)
    record: dict[str, Any] = {
        "pr": int(pr),
        "base": base,
        "required_from": rules_from,
        "ci_heads": len(ci_heads),
        "repair_publishes": repairs,
    }
    if not required:
        record.update(initial="unknown", reason=f"no required checks resolved on {base!r}")
        return record
    if not ci_heads:
        record.update(initial="none", reason="no head reported a required check")
        return record
    sha, states = ci_heads[0]
    record["initial_head"] = sha
    missing = sorted(set(required) - set(states))
    pending = sorted(
        name
        for name, state in states.items()
        if state in PENDING_STATES or state in SUPERSEDED_STATES
    )
    failing = _red(states)
    if missing or pending:
        # The denominator is PRs whose initial required CI COMPLETED: a missing,
        # running or superseded required check leaves it incomplete even when
        # another one is already red.
        record.update(initial="incomplete", missing=missing, pending=pending, failing=failing)
    elif failing:
        record.update(initial="fail", failing=failing)
    else:
        record["initial"] = "pass"
    return record


# Repair guard (PREPUB-PARITY): before a SECOND repair publish on one PR, the
# author states a causal diagnosis. The diagnosis travels in the existing
# l9.pr_intent.v1 file (.l9/pr/pr-intent.json, head-bound like its other
# fields) as the optional key ``causal_diagnosis``; no new receipt is written.
INTENT_SCHEMA = "l9.pr_intent.v1"
DIAGNOSIS_MIN_CHARS = 40
GUARD_OK = 0
GUARD_TELEMETRY = 2
GUARD_REFUSE = 3


def _diagnosis(intent_path: Path, head: str) -> str:
    """The head-bound ``causal_diagnosis`` of the intent file, or ""."""
    try:
        doc = json.loads(intent_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if not isinstance(doc, dict) or doc.get("schema") != INTENT_SCHEMA:
        return ""
    named = str(doc.get("head") or "").strip().lower()
    if len(named) < 7 or not head.lower().startswith(named):
        return ""
    value = doc.get("causal_diagnosis")
    return value.strip() if isinstance(value, str) else ""


def repair_guard(repo: str, pr: str, head: str, intent_path: Path) -> tuple[int, str]:
    """Refuse a second-or-later repair publish that names no causal diagnosis.

    The publish is a repair when the PR's latest CI'd head has a red required
    check; it is the second (or later) repair when a repair publish already
    happened. Then ``causal_diagnosis`` in the head-bound intent must be at
    least DIAGNOSIS_MIN_CHARS long and name at least one red required check, so
    it speaks to the failure CI reported. Unreadable telemetry fails closed:
    whether this is a repeated repair is undeterminable.
    """
    try:
        _base, _rules, _required, ci_heads = _ci_heads(repo, pr)
    except (BoardError, RuntimeError) as exc:
        return GUARD_TELEMETRY, f"repair guard telemetry unavailable ({exc})"
    if not ci_heads:
        return GUARD_OK, "no CI'd head yet; not a repair publish"
    red_now = _red(ci_heads[-1][1])
    prior = _repairs(ci_heads)
    if not red_now:
        return GUARD_OK, "the PR's latest CI'd head is not red; not a repair publish"
    if prior < 1:
        return GUARD_OK, f"first repair publish (red: {', '.join(red_now)})"
    text = _diagnosis(intent_path, head)
    if len(text) >= DIAGNOSIS_MIN_CHARS and any(name in text for name in red_now):
        return GUARD_OK, f"repair publish #{prior + 1}: causal diagnosis recorded"
    return GUARD_REFUSE, (
        f"repair publish #{prior + 1} on PR #{pr}: the latest CI'd head "
        f"{ci_heads[-1][0][:12]} is red ({', '.join(red_now)}) after {prior} repair "
        f'publish(es). State the causal diagnosis first: add "causal_diagnosis" to '
        f'{intent_path} (schema {INTENT_SCHEMA}, "head" = this HEAD), at least '
        f"{DIAGNOSIS_MIN_CHARS} characters, naming the red check and the root cause "
        "the evidence shows, then re-run make pr."
    )


def recent_closed_prs(repo: str, count: int) -> list[str]:
    """The ``count`` most recently updated closed PRs (merged or not)."""
    numbers: list[str] = []
    page = 1
    while len(numbers) < count:
        path = (
            f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page=100&page={page}"
        )
        batch = _gh_json(["api", path]) or []
        numbers.extend(str(p["number"]) for p in batch if isinstance(p, dict) and "number" in p)
        if len(batch) < 100:
            break
        page += 1
    return numbers[:count]


def _gate_timing(workspace: Path) -> dict[str, Any] | None:
    """The last local gate's measured durations (.l9/pr/gate-timing.json)."""
    path = workspace / ".l9" / "pr" / "gate-timing.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(doc, dict):
        return None
    wave = doc.get("wave") if isinstance(doc.get("wave"), dict) else {}
    return {
        "total_ms": doc.get("total_ms"),
        "core_phases_ms": wave.get("core-phases"),
        "written_at": doc.get("written_at"),
        "skipped": doc.get("skipped"),
    }


def first_pass_yield(repo: str, prs: list[str], workspace: Path | None = None) -> dict[str, Any]:
    """First-pass yield over ``prs``, repair publishes per PR, local gate duration."""
    records = [pr_first_pass(repo, pr) for pr in prs]
    completed = [r for r in records if r.get("initial") in {"pass", "fail"}]
    passed = [r for r in completed if r["initial"] == "pass"]
    repairs = [int(r["repair_publishes"]) for r in records if "repair_publishes" in r]
    report: dict[str, Any] = {
        "repo": repo,
        "prs": records,
        "completed_initial_required_ci": len(completed),
        "passed_initial_required_ci": len(passed),
        "first_pass_yield": round(len(passed) / len(completed), 4) if completed else None,
        "repair_publishes_total": sum(repairs),
        "repair_publishes_per_pr": round(sum(repairs) / len(repairs), 4) if repairs else None,
    }
    if workspace is not None:
        report["local_verification"] = _gate_timing(workspace)
    return report


def stamp_receipt(verdict: dict[str, Any], facts: dict[str, Any] | None = None) -> dict[str, Any]:
    """Mark a board verdict as a live observation with head and time."""
    view = (facts or {}).get("view") if isinstance(facts, dict) else None
    if isinstance(view, dict):
        sha = str(view.get("headRefOid") or "").strip()
        if sha:
            verdict["head_sha"] = sha
        state = str(view.get("state") or "").strip()
        if state:
            verdict["pr_state"] = state.upper()
        if "merged" in view:
            verdict["merged"] = bool(view.get("merged"))
    verdict["observed_at"] = datetime.now(UTC).isoformat()
    verdict["source"] = RECEIPT_SOURCE
    return verdict


def receipt_is_current(
    receipt: dict[str, Any],
    live_head_sha: str,
    *,
    now: datetime | None = None,
    ttl_seconds: int = RECEIPT_TTL_SECONDS,
) -> bool:
    """A receipt is live GitHub only when source, head SHA, and TTL all match."""
    if str(receipt.get("source") or "") != RECEIPT_SOURCE:
        return False
    if str(receipt.get("head_sha") or "") != str(live_head_sha or ""):
        return False
    raw = str(receipt.get("observed_at") or "").strip()
    if not raw:
        return False
    try:
        observed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return False
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=UTC)
    current = now or datetime.now(UTC)
    return (current - observed).total_seconds() <= ttl_seconds


def receipt_path(pr: str | int, root: Path | None = None) -> Path:
    """Where a live board snapshot for one PR is persisted."""
    base = root or Path.cwd()
    return base / ".l9" / "pr" / f"board-{pr}.json"


def load_receipt(
    pr: str | int,
    live_head_sha: str,
    *,
    root: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Read a board receipt only when it is still live GitHub.

    A missing file, a mismatched ``head_sha``, a non-live source, or an age
    past ``RECEIPT_TTL_SECONDS`` is ``wait`` / Unknown. Callers must re-probe
    with ``board_for``; a stale ``pending_required`` is not a current wait.
    """
    path = receipt_path(pr, root)
    stale = {
        "pr": int(pr) if str(pr).isdigit() else pr,
        "board": WAIT,
        "reason": "stale or missing board receipt; re-probe live GitHub",
        "receipt": str(path),
        "head_sha": str(live_head_sha or ""),
    }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return stale
    if not isinstance(payload, dict) or not receipt_is_current(payload, live_head_sha, now=now):
        return stale
    return payload


def write_receipt(verdict: dict[str, Any], root: Path | None = None) -> Path:
    """Persist the verdict so a status quotes machine output, not prose."""
    if str(verdict.get("source") or "") != RECEIPT_SOURCE or not verdict.get("observed_at"):
        stamp_receipt(verdict)
    path = receipt_path(verdict["pr"], root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(verdict, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument(
        "--pr",
        help="pull request number (one of --pr / --prs is required unless --first-pass-yield)",
    )
    parser.add_argument(
        "--first-pass-yield",
        action="store_true",
        help=(
            "report first-pass yield (PRs passing initial required CI / PRs with "
            "completed initial required CI), repair publishes per PR and the last "
            "local gate duration, as JSON on stdout; never writes a receipt"
        ),
    )
    parser.add_argument(
        "--prs",
        default="",
        help=(
            "comma-separated PR numbers: a batch of board verdicts (one line and one "
            "receipt per PR, base-branch facts fetched once per base; not with --pr), "
            "or the PRs for --first-pass-yield"
        ),
    )
    parser.add_argument(
        "--recent",
        type=int,
        default=0,
        help="with --first-pass-yield: the N most recently updated closed PRs",
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=None,
        help="with --first-pass-yield: read the last local gate timing from this checkout",
    )
    parser.add_argument(
        "--repair-guard",
        action="store_true",
        help=(
            "exit 3 when this publish is a second-or-later repair of --pr and the "
            "head-bound pr-intent.json names no causal_diagnosis; exit 2 on "
            "unreadable telemetry"
        ),
    )
    parser.add_argument("--head", default="", help="with --repair-guard: the HEAD to publish")
    parser.add_argument(
        "--intent",
        type=Path,
        default=None,
        help="with --repair-guard: the intent file (default .l9/pr/pr-intent.json)",
    )
    parser.add_argument(
        "--human-decision",
        default="",
        help="name the outstanding human decision; makes this PR leftover",
    )
    parser.add_argument(
        "--unfixable-check",
        action="append",
        default=[],
        metavar="NAME",
        help="required check that cannot be fixed without editing CI (repeatable)",
    )
    parser.add_argument("--json", action="store_true", help="print the verdict as JSON")
    parser.add_argument(
        "--no-receipt", action="store_true", help="do not write .l9/pr/board-<pr>.json"
    )
    args = parser.parse_args(argv)
    batch = list(dict.fromkeys(p.strip() for p in args.prs.split(",") if p.strip()))

    if args.pr and batch:
        parser.error("--pr and --prs are mutually exclusive")
    if args.repair_guard:
        if not args.pr or not args.head:
            parser.error("--repair-guard needs --pr and --head")
        intent = args.intent or Path(".l9") / "pr" / "pr-intent.json"
        rc, message = repair_guard(args.repo, args.pr, args.head, intent)
        print(("OK: " if rc == GUARD_OK else "FAIL: ") + message)
        return rc
    if args.first_pass_yield:
        prs = [p.strip() for p in args.prs.split(",") if p.strip()]
        if args.recent > 0:
            prs += recent_closed_prs(args.repo, args.recent)
        if not prs:
            parser.error("--first-pass-yield needs --prs or --recent")
        report = first_pass_yield(args.repo, list(dict.fromkeys(prs)), args.workspace)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    if batch:
        malformed = [p for p in batch if not p.isdigit()]
        if malformed:
            parser.error("--prs takes comma-separated PR numbers; got " + ", ".join(malformed))
        verdicts = boards_for(
            args.repo,
            batch,
            human_decision=args.human_decision,
            unfixable_checks=tuple(args.unfixable_check),
        )
        for verdict in verdicts:
            if not args.no_receipt:
                verdict["receipt"] = str(write_receipt(verdict))
            if args.json:
                print(json.dumps(verdict, sort_keys=True))
            else:
                print(f"board={verdict['board']} pr={verdict['pr']} reason={verdict['reason']}")
        return 0
    if not args.pr:
        parser.error("--pr or --prs is required")

    verdict = board_for(
        args.repo,
        args.pr,
        human_decision=args.human_decision,
        unfixable_checks=tuple(args.unfixable_check),
    )
    if not args.no_receipt:
        verdict["receipt"] = str(write_receipt(verdict))

    if args.json:
        print(json.dumps(verdict, indent=2, sort_keys=True))
    else:
        print(f"board={verdict['board']} pr={verdict['pr']} reason={verdict['reason']}")
        if verdict.get("required_checks"):
            print("required=" + ", ".join(verdict["required_checks"]))
        if verdict.get("conflicted_paths"):
            print("conflicted=" + ", ".join(verdict["conflicted_paths"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
