#!/usr/bin/env python3
"""Close a GitHub issue that is already resolved — evidence-gated.

Posts the canonical unblock comment (status=fixed), then closes the issue over REST.
An issue a merge already closed still gets the comment. A standing tracker, a bot-managed
issue and a pull request are refused whatever the evidence says. ``--dry-run`` reads and
refuses exactly as the live run does; only the comment and the close are left out.
HUMAN/EXTERNAL require superseded|duplicate|already-fixed|not-reproducible|does-not-exist
plus proof that names the issue.
Never prints tokens. Stdlib + gh CLI.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import post_issue_comment as comment  # noqa: E402
from ownership import bot_managed_item, is_standing_surface  # noqa: E402
from pack_io import gh_api, gh_pages, refuse  # noqa: E402

HUMANISH = frozenset({"HUMAN", "EXTERNAL"})
ALLOWED_HUMAN_REASONS = frozenset(
    {"superseded", "duplicate", "already-fixed", "not-reproducible", "does-not-exist"}
)
PROOF_REASONS = frozenset(
    {"superseded", "duplicate", "already-fixed", "not-reproducible", "does-not-exist"}
)
CLOSE_NOW_REASONS = frozenset(
    {"already-fixed", "duplicate", "superseded", "not-reproducible", "does-not-exist"}
)
_PR_URL = re.compile(
    r"(?:https://github\.com/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pull/(\d+)",
    re.IGNORECASE,
)
_SHA = re.compile(r"\b([0-9a-f]{7,40})\b", re.IGNORECASE)
_COMMIT_REF = re.compile(
    r"^(?:https://github\.com/"
    r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/commit/)?"
    r"([0-9a-f]{7,40})$",
    re.IGNORECASE,
)
_OTHER_ISSUE = re.compile(
    r"(?:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#(\d+)\b|issues/(\d+)\b",
    re.IGNORECASE,
)


def _issue_number(issue_id: str) -> str:
    if "#" not in (issue_id or ""):
        return ""
    return issue_id.rsplit("#", 1)[-1]


def _issue_repo(issue_id: str) -> str:
    if "#" not in (issue_id or ""):
        return ""
    return issue_id.rsplit("#", 1)[0]


def _foreign_observation(issue_id: str, observed_repo: str | None) -> bool:
    """True when the observed pull request belongs to another repository."""
    repo = _issue_repo(issue_id)
    if not observed_repo or not repo:
        return False
    return observed_repo.lower() != repo.lower()


def _short_name(repo: str) -> str:
    """``name`` of ``owner/name``, optional before ``#n``.

    Text of the issue's own repository says ``#n`` or ``name#n``. Elsewhere either form
    may mean another issue, so only the full id counts there.
    """
    name = repo.rpartition("/")[2]
    return f"(?:{re.escape(name)})?" if name else ""


def evidence_names_issue(evidence: str, issue_id: str, observed_repo: str | None = None) -> bool:
    """True when evidence text names this issue with a number boundary."""
    number = _issue_number(issue_id)
    if not number or not evidence:
        return False
    repo = _issue_repo(issue_id)
    patterns = [rf"(?<!\d){re.escape(issue_id)}(?!\d)"]
    if repo:
        patterns.append(rf"{re.escape(repo)}#{re.escape(number)}(?!\d)")
        patterns.append(rf"https://github\.com/{re.escape(repo)}/issues/{re.escape(number)}(?!\d)")
    if not _foreign_observation(issue_id, observed_repo):
        patterns.extend(
            [
                rf"(?<![\w./-]){_short_name(repo)}#{re.escape(number)}(?!\d)",
                rf"(?<![\w./-])issues/{re.escape(number)}(?!\d)",
            ]
        )
    return any(re.search(pattern, evidence, flags=re.IGNORECASE) for pattern in patterns)


def evidence_addresses_issue(
    evidence: str, issue_id: str, observed_repo: str | None = None
) -> bool:
    """True when evidence binds a closing keyword to this issue."""
    number = _issue_number(issue_id)
    if not number or not evidence:
        return False
    repo = _issue_repo(issue_id)
    patterns = [
        rf"(?i)\b(?:fixes|closes|resolves)\s+{re.escape(issue_id)}(?!\d)",
    ]
    if repo:
        patterns.append(
            rf"(?i)\b(?:fixes|closes|resolves)\s+{re.escape(repo)}#{re.escape(number)}(?!\d)"
        )
        patterns.append(
            rf"(?i)\b(?:fixes|closes|resolves)\s+https://github\.com/"
            rf"{re.escape(repo)}/issues/{re.escape(number)}(?!\d)"
        )
    if not _foreign_observation(issue_id, observed_repo):
        patterns.append(
            rf"(?i)\b(?:fixes|closes|resolves)\s+{_short_name(repo)}#{re.escape(number)}(?!\d)"
        )
    return any(re.search(pattern, evidence) for pattern in patterns)


def evidence_names_other_target(evidence: str, issue_id: str) -> bool:
    """True when duplicate or superseded proof names another issue or a revision."""
    number = _issue_number(issue_id)
    if _SHA.search(evidence or ""):
        return True
    if re.search(r"(?i)/pull/\d+", evidence or ""):
        return True
    for match in _OTHER_ISSUE.finditer(evidence or ""):
        other = match.group(1) or match.group(2) or ""
        if other and other != number:
            return True
    return False


def _gh_json(args: list[str]) -> object:
    """One REST read; ``args`` is ``["api", path]``."""
    return gh_api(args[1])


def observe_merged_pr(merged_pr: str, issue_id: str) -> dict:
    """Read pull-request state. Caller flags are not merge evidence."""
    match = _PR_URL.search(merged_pr or "")
    if not match:
        raise SystemExit("BLOCKED: merged PR evidence must name a pull request URL")
    repo, number = match.group(1), match.group(2)
    payload = _gh_json(["api", f"repos/{repo}/pulls/{number}"])
    if not isinstance(payload, dict):
        raise SystemExit("BLOCKED: merged PR lookup returned no pull request")
    merged = bool(payload.get("merged_at"))
    parts: list[str] = [str(payload.get("title") or ""), str(payload.get("body") or "")]
    # GitHub lists at most 250 commits of a pull request.
    for page in range(1, 4):
        rows = _gh_json(["api", f"repos/{repo}/pulls/{number}/commits?per_page=100&page={page}"])
        if not isinstance(rows, list):
            raise SystemExit("BLOCKED: merged PR commits returned a non-list page")
        parts += [str((row.get("commit") or {}).get("message") or "") for row in rows]
        if len(rows) < 100:
            break
    text = "\n".join(parts)
    return {
        "merged": merged,
        "text": text,
        "names": evidence_names_issue(text, issue_id, observed_repo=repo),
        "addresses": evidence_addresses_issue(text, issue_id, observed_repo=repo),
        "repo": repo,
        "merge_commit_sha": str(payload.get("merge_commit_sha") or ""),
        "merged_at": str(payload.get("merged_at") or ""),
    }


def observe_default_branch_commit(commit: str, issue_id: str) -> dict:
    """Read whether a commit is on the default branch and addresses the issue."""
    ref = _COMMIT_REF.fullmatch((commit or "").strip())
    if not ref:
        raise SystemExit("BLOCKED: commit evidence must name a commit SHA")
    named_repo, sha = ref.group(1), ref.group(2)
    if "#" not in (issue_id or ""):
        raise SystemExit("BLOCKED: commit evidence requires an issue identity")
    repo = issue_id.rsplit("#", 1)[0]
    if named_repo and named_repo.lower() != repo.lower():
        raise SystemExit("BLOCKED: commit evidence belongs to a different repository")
    meta = _gh_json(["api", f"repos/{repo}"])
    if not isinstance(meta, dict) or not meta.get("default_branch"):
        raise SystemExit("BLOCKED: default branch could not be read")
    default_branch = str(meta["default_branch"])
    commit_payload = _gh_json(["api", f"repos/{repo}/commits/{quote(sha, safe='')}"])
    if not isinstance(commit_payload, dict):
        raise SystemExit("BLOCKED: commit lookup returned no commit")
    resolved = str(commit_payload.get("sha") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", resolved, flags=re.IGNORECASE):
        raise SystemExit("BLOCKED: commit lookup returned no immutable identity")
    observed_url = str(commit_payload.get("html_url") or commit_payload.get("url") or "")
    observed_repo = ""
    url_match = re.search(
        r"(?:github\.com/|repos/)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/commits?/",
        observed_url,
    )
    if url_match:
        observed_repo = url_match.group(1)
    if observed_repo and observed_repo.lower() != repo.lower():
        raise SystemExit("BLOCKED: commit evidence belongs to a different repository")
    message = str((commit_payload.get("commit") or {}).get("message") or "")
    comparison = _gh_json(
        [
            "api",
            f"repos/{repo}/compare/{quote(resolved, safe='')}...{quote(default_branch, safe='')}",
        ]
    )
    status = str((comparison or {}).get("status") or "") if isinstance(comparison, dict) else ""
    on_default = status in {"ahead", "identical"}
    text = message
    committer = (commit_payload.get("commit") or {}).get("committer") or {}
    return {
        "committed_at": str(committer.get("date") or ""),
        "on_default_branch": on_default,
        "sha": resolved,
        "text": text,
        "names": evidence_names_issue(text, issue_id),
        "addresses": evidence_addresses_issue(text, issue_id),
    }


def classify_reproduction(
    *,
    reproduced: bool,
    missing_condition: str | None = None,
    path_absent: bool = False,
    path_inaccessible: bool = False,
    intermittent: bool = False,
    disproved: bool = False,
) -> str:
    """Distinguish disproved defects from failures that cannot currently be reproduced."""
    if missing_condition or path_inaccessible or intermittent:
        return "unresolved"
    if reproduced:
        return "exists"
    if disproved and path_absent:
        return "does-not-exist"
    if disproved:
        return "not-reproducible"
    return "unresolved"


def _confirmation_object(raw: object) -> dict | None:
    if raw is None or raw is False:
        return None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SystemExit("BLOCKED: current-code confirmation must be a JSON object") from exc
        if isinstance(loaded, dict):
            return loaded
    raise SystemExit("BLOCKED: current-code confirmation must be a JSON object")


def validate_current_code_confirmation(
    confirmation: object,
    issue_id: str,
    observed_default_branch_sha: str | None,
    *,
    current_code_confirmed: bool | None = None,
) -> dict:
    """Require confirmation bound to the current default-branch tip."""
    if current_code_confirmed is True and not isinstance(confirmation, dict):
        raise SystemExit("BLOCKED: a bare confirmation flag is not current-code confirmation")
    payload = _confirmation_object(confirmation)
    if payload is None:
        raise SystemExit("BLOCKED: already-fixed close requires current-code confirmation")
    named = str(payload.get("issue") or "").strip()
    if named != issue_id:
        raise SystemExit("BLOCKED: current-code confirmation must name the issue")
    paths = payload.get("inspected_paths")
    if not isinstance(paths, list) or not [path for path in paths if str(path).strip()]:
        raise SystemExit("BLOCKED: current-code confirmation requires inspected paths")
    if payload.get("defect_gone") is not True:
        raise SystemExit("BLOCKED: current-code confirmation must show the defect is gone")
    observed = payload.get("observed")
    if not isinstance(observed, dict) or not observed:
        raise SystemExit("BLOCKED: current-code confirmation requires observed facts")
    tip = str(observed_default_branch_sha or "").strip().lower()
    claimed = str(payload.get("default_branch_sha") or "").strip().lower()
    if not tip or not claimed or claimed != tip:
        raise SystemExit(
            "BLOCKED: current-code confirmation must match the current default-branch tip"
        )
    return payload


def observe_default_branch_tip(issue_id: str) -> str:
    """Read the current default-branch tip SHA for the issue repository."""
    if "#" not in (issue_id or ""):
        raise SystemExit("BLOCKED: default-branch tip requires an issue identity")
    repo = issue_id.rsplit("#", 1)[0]
    meta = _gh_json(["api", f"repos/{repo}"])
    if not isinstance(meta, dict) or not meta.get("default_branch"):
        raise SystemExit("BLOCKED: default branch could not be read")
    branch = str(meta["default_branch"])
    payload = _gh_json(["api", f"repos/{repo}/commits/{quote(branch, safe='')}"])
    if not isinstance(payload, dict):
        raise SystemExit("BLOCKED: default-branch tip lookup returned no commit")
    sha = str(payload.get("sha") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", sha, flags=re.IGNORECASE):
        raise SystemExit("BLOCKED: default-branch tip lookup returned no immutable identity")
    return sha.lower()


def _hold_required(issue_text: str | None) -> bool:
    blob = (issue_text or "").lower()
    return "stays open until" in blob or "stay open until" in blob or "remains open until" in blob


def validate_done_criteria(confirmation: object, issue_text: str | None) -> None:
    """Require satisfied done criteria when the issue names a hold condition."""
    payload = confirmation if isinstance(confirmation, dict) else _confirmation_object(confirmation)
    if not _hold_required(issue_text) and not (
        isinstance(payload, dict) and payload.get("hold_until")
    ):
        return
    criteria = payload.get("done_criteria") if isinstance(payload, dict) else None
    if not isinstance(criteria, dict):
        raise SystemExit("BLOCKED: hold condition requires satisfied done criteria")
    if criteria.get("satisfied") is not True:
        raise SystemExit("BLOCKED: done criteria are not satisfied")
    if not str(criteria.get("condition") or "").strip():
        raise SystemExit("BLOCKED: done criteria must name the condition")
    if not str(criteria.get("evidence") or "").strip():
        raise SystemExit("BLOCKED: done criteria must name the evidence")


def require_inspected_paths(paths: list, existing: set[str] | None) -> None:
    """Refuse a close when an inspected path is missing at the tip."""
    if existing is None:
        return
    missing = [str(path) for path in paths if str(path).strip() and str(path) not in existing]
    if missing:
        raise SystemExit("BLOCKED: inspected path is missing at the default-branch tip")


def confirmation_evidence(evidence_ref: str, confirmation: object) -> str:
    """Return close-comment evidence with tip, paths, and observed facts."""
    payload = confirmation if isinstance(confirmation, dict) else None
    if payload is None and confirmation:
        try:
            payload = _confirmation_object(confirmation)
        except SystemExit:
            payload = None
    if not isinstance(payload, dict):
        return evidence_ref
    paths = ",".join(str(path) for path in (payload.get("inspected_paths") or []))
    observed = payload.get("observed") if isinstance(payload.get("observed"), dict) else {}
    facts = ",".join(f"{key}={observed[key]}" for key in sorted(observed))
    tip = str(payload.get("default_branch_sha") or "")
    text = f"{evidence_ref} tip {tip} paths {paths} observed {facts}".strip()
    return text.replace("@", "").replace("<", "").replace(">", "").replace("\n", " ")


def observe_inspected_paths(issue_id: str, paths: list, tip: str) -> set[str]:
    """Read inspected paths at the current default-branch tip."""
    repo = issue_id.rsplit("#", 1)[0]
    found: set[str] = set()
    for path in paths:
        name = str(path).strip()
        if not name:
            continue
        try:
            payload = _gh_json(
                ["api", f"repos/{repo}/contents/{quote(name, safe='/')}?ref={quote(tip, safe='')}"]
            )
        except SystemExit:
            continue
        if isinstance(payload, dict) and (payload.get("path") or payload.get("name")):
            found.add(name)
    return found


def validate_close(
    *,
    ownership: str,
    status: str,
    reason: str | None,
    merged_pr: str | None,
    commit: str | None,
    proof: str | None,
    on_pr: str | None,
    issue: str | None = None,
    merged: bool | None = None,
    on_default_branch: bool | None = None,
    addresses_issue: bool | None = None,
    names_issue: bool | None = None,
    observed_repo: str | None = None,
    missing_condition: str | None = None,
    disproof_verified: bool | None = None,
    current_code_confirmation: object = None,
    observed_default_branch_sha: str | None = None,
    current_code_confirmed: bool | None = None,
    issue_text: str | None = None,
    bound_repo: str | None = None,
    existing_paths: set[str] | None = None,
) -> str:
    """Return the resolved reason or raise SystemExit."""
    if status != "fixed":
        raise SystemExit("BLOCKED: close requires --status fixed")
    if on_pr and not merged_pr and not commit:
        raise SystemExit("BLOCKED: an open PR is not closure evidence")
    if missing_condition and (reason in {"not-reproducible", "does-not-exist"} or not reason):
        raise SystemExit("BLOCKED: failure to reproduce under missing conditions stays unresolved")

    evidence = merged_pr or commit or proof
    if not evidence:
        raise SystemExit("BLOCKED: close requires evidence (--merged-pr, --commit, or --proof)")

    issue_id = issue or ""
    # Caller flags cannot substitute for evidence that names the issue.
    del names_issue
    named = bool(issue_id) and evidence_names_issue(
        str(evidence), issue_id, observed_repo=observed_repo
    )
    if not named:
        way = f'; put "Fixes {issue_id}" on this run\'s pull request, record it as landed_pr '
        way += "with already_fixed, and post_merge.py closes the issue after the merge"
        fixed = (reason or "already-fixed") == "already-fixed"
        raise SystemExit(f"BLOCKED: closure evidence must name the issue{way if fixed else ''}")

    resolved = reason or "already-fixed"
    if resolved not in PROOF_REASONS and reason:
        raise SystemExit(
            "BLOCKED: --reason must be superseded|duplicate|already-fixed|"
            "not-reproducible|does-not-exist"
        )

    if merged_pr:
        if merged is not True:
            raise SystemExit("BLOCKED: merged PR evidence requires a merged pull request")
        if resolved == "already-fixed":
            if not named:
                raise SystemExit("BLOCKED: merged PR must name this issue")
        elif addresses_issue is False or not evidence_addresses_issue(
            str(evidence), issue_id, observed_repo=observed_repo
        ):
            raise SystemExit("BLOCKED: merged PR must name and address this issue")
    if commit:
        if on_default_branch is not True:
            raise SystemExit("BLOCKED: commit evidence must be on the default branch")
        if resolved == "already-fixed":
            if not named:
                raise SystemExit("BLOCKED: commit evidence must name this issue")
        elif addresses_issue is not True and not evidence_addresses_issue(
            str(evidence), issue_id, observed_repo=observed_repo
        ):
            raise SystemExit("BLOCKED: commit evidence must address this issue")
    if resolved == "already-fixed" and (merged_pr or commit):
        confirmed = validate_current_code_confirmation(
            current_code_confirmation,
            issue_id,
            observed_default_branch_sha,
            current_code_confirmed=current_code_confirmed,
        )
        validate_done_criteria(confirmed, issue_text)
        require_inspected_paths(list(confirmed.get("inspected_paths") or []), existing_paths)
        issue_repo = _issue_repo(issue_id)
        if bound_repo and issue_repo and bound_repo.lower() != issue_repo.lower():
            if confirmed.get("owning_repo_verified") is not True:
                raise SystemExit(
                    "BLOCKED: linked issue close requires verification in its owning repository"
                )
    else:
        # A named hold binds every close reason, not only a repair: a duplicate or
        # disproof close of an issue that "stays open until …" still needs the
        # condition shown satisfied.
        validate_done_criteria(_confirmation_object(current_code_confirmation) or {}, issue_text)
    if proof and not merged_pr and not commit:
        if resolved in {"not-reproducible", "does-not-exist"}:
            if disproof_verified is not True:
                raise SystemExit("BLOCKED: disproof evidence is required")
            if missing_condition:
                raise SystemExit(
                    "BLOCKED: failure to reproduce under missing conditions stays unresolved"
                )
        elif resolved == "already-fixed":
            raise SystemExit(
                "BLOCKED: a repaired issue closes only with a merged PR or default-branch commit"
            )
        elif resolved in {"duplicate", "superseded"}:
            if disproof_verified is not True:
                raise SystemExit("BLOCKED: nonempty proof text is not closure evidence")
            if not evidence_names_other_target(str(proof), issue_id):
                raise SystemExit(
                    "BLOCKED: duplicate or superseded proof must name the owning revision"
                )
        else:
            raise SystemExit("BLOCKED: nonempty proof text is not closure evidence")

    own = (ownership or "").upper()
    if own in HUMANISH:
        if reason not in ALLOWED_HUMAN_REASONS:
            raise SystemExit(
                "BLOCKED: HUMAN/EXTERNAL close requires --reason "
                "superseded|duplicate|already-fixed|not-reproducible|does-not-exist plus proof"
            )
    if reason and reason not in PROOF_REASONS:
        raise SystemExit(
            "BLOCKED: --reason must be superseded|duplicate|already-fixed|"
            "not-reproducible|does-not-exist"
        )
    return resolved


def diagnose_may_close(**kwargs: object) -> bool:
    """Diagnose closes only when the corrected evidence rules pass."""
    try:
        validate_close(**kwargs)  # type: ignore[arg-type]
    except SystemExit:
        return False
    return True


_LIVE_COMMENT_PAGE = 100
_LIVE_COMMENT_PAGES = 50


def observe_issue_text(owner: str, repo: str, number: int) -> str:
    """Return the live issue body and every comment, read from GitHub.

    Hold conditions ("stays open until …") live in the body and comments. The
    caller's copy may be stale or absent, so closure reads them itself. A comment
    listing that cannot be read to its end refuses rather than closing on a part.
    """
    issue = _gh_json(["api", f"repos/{owner}/{repo}/issues/{number}"])
    if not isinstance(issue, dict):
        raise SystemExit("BLOCKED: live issue read returned no issue")
    parts = [str(issue.get("title") or ""), str(issue.get("body") or "")]
    for page in range(1, _LIVE_COMMENT_PAGES + 1):
        rows = _gh_json(
            [
                "api",
                f"repos/{owner}/{repo}/issues/{number}/comments"
                f"?per_page={_LIVE_COMMENT_PAGE}&page={page}",
            ]
        )
        if not isinstance(rows, list):
            raise SystemExit("BLOCKED: live issue comments returned a non-list page")
        parts.extend(str(row.get("body") or "") for row in rows if isinstance(row, dict))
        if len(rows) < _LIVE_COMMENT_PAGE:
            return "\n".join(parts)
    raise SystemExit("BLOCKED: live issue comments exceed the readable page bound")


def _gh_close(owner: str, repo: str, number: int) -> None:
    gh_api(
        f"repos/{owner}/{repo}/issues/{number}",
        method="PATCH",
        body={"state": "closed", "state_reason": "completed"},
    )


def _reread_issue(owner: str, repo: str, number: int) -> dict:
    payload = _gh_json(["api", f"repos/{owner}/{repo}/issues/{number}"])
    return payload if isinstance(payload, dict) else {}


def refuse_unclosable(issue_id: str, live: dict, fixed_at: str = "") -> None:
    """Raise when the live record is one this pack never closes, whatever names it.

    The only place that refuses for what an issue is; both closing scripts call it.
    ``fixed_at`` is when the fix landed. An issue reopened after that, or with either
    time unknown, says the fix did not hold, and stays as its reader left it.
    """
    state = str(live.get("state") or "").lower()
    why = str(live.get("state_reason") or "").lower()
    if not state:
        raise refuse("ISSUE_UNREADABLE", issue_id)
    if live.get("pull_request"):
        raise refuse("NOT_AN_ISSUE", f"{issue_id} is a pull request")
    if is_standing_surface(live):
        raise refuse("STANDING_TRACKER", f"{issue_id} tracks other work and stays open")
    repo, _, number = issue_id.rpartition("#")
    creator = str((live.get("user") or {}).get("login") or "")
    if bot_managed_item(str(live.get("body") or ""), creator, repo):
        raise refuse("BOT_MANAGED", f"the publisher of {issue_id} closes it")
    if state == "closed" and why in {"not_planned", "duplicate"}:
        raise refuse(f"CLOSED_AS_{why.upper()}", f"{issue_id} was closed for another reason")
    if state == "open" and why == "reopened":
        times = [
            str(event.get("created_at") or "")
            for event in gh_pages(f"repos/{repo}/issues/{number}/events")
            if event.get("event") == "reopened"
        ]
        if not (times and all(times) and fixed_at > max(times)):
            raise refuse("REOPENED_AFTER_MERGE", f"{issue_id} was reopened after the fix landed")


def close_comment(fields: dict[str, str], *, evidence: str, cycle: int, reason: str) -> str:
    """The closing comment. ``fields``: cluster-id, ownership, owning-repo, change, …"""
    safe = {key: comment._require_safe(key, value) for key, value in fields.items()}
    marker = (
        f"<!-- l9-issue-remediation: cluster={safe['cluster-id']}; "
        f"cycle={cycle}; status=fixed; close={reason} -->"
    )
    return f"""## l9-issue-remediation unblock

**Cluster:** {safe["cluster-id"]}
**Ownership:** {safe["ownership"]}
**Owning repo:** {safe["owning-repo"]}
**Change:** {safe["change"]}
**Evidence:** {comment._clean(evidence)}
**Unblocked for resume:** {safe["resume"]}
**Remaining:** {safe["remaining"]}

{marker}
"""


def close_with_evidence(owner: str, repo: str, number: int, body: str, fixed_at: str = "") -> dict:
    """Post the evidence, close the issue if it is still open, and read the state back."""
    live = _reread_issue(owner, repo, number)
    refuse_unclosable(f"{owner}/{repo}#{number}", live, fixed_at)
    state = str(live["state"]).upper()
    posted = comment.post_once(owner, repo, number, body)
    if state == "CLOSED":
        return {"state_after": state, "idempotent": True, "comment": posted}
    _gh_close(owner, repo, number)
    after = str(_reread_issue(owner, repo, number).get("state") or "").upper()
    if after != "CLOSED":
        raise SystemExit("BLOCKED: issue remained open after close")
    return {"state_after": after, "comment": posted}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue", required=True, help="owner/repo#number")
    parser.add_argument("--cluster-id", required=True)
    parser.add_argument("--ownership", required=True)
    parser.add_argument("--owning-repo", required=True)
    parser.add_argument("--change", required=True)
    parser.add_argument("--resume", required=True)
    parser.add_argument("--remaining", default="none")
    parser.add_argument("--cycle", type=int, default=1)
    parser.add_argument("--status", choices=["fixed", "partial", "blocked"], default="fixed")
    parser.add_argument(
        "--reason",
        choices=sorted(PROOF_REASONS),
        help="required for HUMAN/EXTERNAL",
    )
    parser.add_argument("--merged-pr", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--on-pr", default="", help="open PR URL; never sufficient alone")
    parser.add_argument("--proof", default="")
    parser.add_argument("--merged", action="store_true")
    parser.add_argument("--on-default-branch", action="store_true")
    parser.add_argument("--addresses-issue", action="store_true")
    parser.add_argument("--names-issue", action="store_true")
    parser.add_argument("--disproof-verified", action="store_true")
    parser.add_argument("--missing-condition", default="")
    parser.add_argument("--intent", choices=["converge", "diagnose"], default="converge")
    parser.add_argument("--current-code-confirmation", default="")
    parser.add_argument("--current-code-confirmed", action="store_true")
    parser.add_argument("--issue-text", default="")
    parser.add_argument("--bound-repo", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    owner, repo, number = comment._parse_issue(args.issue)
    ownership = comment._require_safe("ownership", args.ownership)
    issue_id = f"{owner}/{repo}#{number}"
    merged_pr = args.merged_pr or None
    commit_ref = args.commit or None
    merged_state: bool | None = None
    default_branch_state: bool | None = None
    addresses_state: bool | None = True if args.addresses_issue else None
    observed_repo: str | None = None
    fixed_at = ""
    if merged_pr:
        observed = observe_merged_pr(merged_pr, issue_id)
        if not observed["merged"]:
            raise SystemExit("BLOCKED: merged PR evidence requires a merged pull request")
        merged_pr = f"{merged_pr}\n{observed['text']}"
        merged_state = True
        addresses_state = bool(observed["addresses"])
        fixed_at = observed["merged_at"]
        observed_repo = str(observed["repo"])
    if commit_ref:
        observed_commit = observe_default_branch_commit(commit_ref, issue_id)
        if not observed_commit["on_default_branch"]:
            raise SystemExit("BLOCKED: commit evidence must be on the default branch")
        commit_ref = str(observed_commit["text"])
        default_branch_state = True
        addresses_state = bool(observed_commit["addresses"])
        fixed_at = fixed_at or observed_commit["committed_at"]
    observed_tip = None
    if (args.reason or "already-fixed") == "already-fixed" and (merged_pr or commit_ref):
        observed_tip = observe_default_branch_tip(issue_id)
    kwargs = dict(
        ownership=ownership,
        status=args.status,
        reason=args.reason,
        merged_pr=merged_pr,
        commit=commit_ref,
        proof=args.proof or None,
        on_pr=args.on_pr or None,
        issue=issue_id,
        merged=merged_state,
        on_default_branch=default_branch_state,
        addresses_issue=addresses_state,
        names_issue=None,
        observed_repo=observed_repo,
        missing_condition=args.missing_condition or None,
        disproof_verified=True if args.disproof_verified else None,
        current_code_confirmation=args.current_code_confirmation or None,
        observed_default_branch_sha=observed_tip,
        current_code_confirmed=True if args.current_code_confirmed else None,
        issue_text=args.issue_text or None,
        bound_repo=args.bound_repo or None,
    )
    # The hold conditions are read live. Caller text may add a hold, never remove one.
    live_text = observe_issue_text(owner, repo, number)
    kwargs["issue_text"] = "\n".join(part for part in (live_text, args.issue_text) if part)
    if args.intent == "diagnose" and not diagnose_may_close(**kwargs):
        raise SystemExit("BLOCKED: Diagnose refuses a weak close")
    if (
        (args.reason or "already-fixed") == "already-fixed"
        and (merged_pr or commit_ref)
        and observed_tip
    ):
        confirmed = _confirmation_object(args.current_code_confirmation or None) or {}
        kwargs["existing_paths"] = observe_inspected_paths(
            issue_id,
            list(confirmed.get("inspected_paths") or []),
            observed_tip,
        )
    resolved_reason = validate_close(**kwargs)
    refuse_unclosable(issue_id, _reread_issue(owner, repo, number), fixed_at)

    body = close_comment(
        {
            "cluster-id": args.cluster_id,
            "ownership": ownership,
            "owning-repo": args.owning_repo,
            "change": args.change,
            "resume": args.resume,
            "remaining": args.remaining,
        },
        evidence=confirmation_evidence(
            args.merged_pr or args.commit or args.proof or "",
            args.current_code_confirmation or None,
        ),
        cycle=args.cycle,
        reason=resolved_reason,
    )
    payload = {
        "ok": True,
        "issue": issue_id,
        "action": "close",
        "reason": resolved_reason,
        "dry_run": args.dry_run,
    }
    issue_repo = f"{owner}/{repo}"
    if args.bound_repo and args.bound_repo.lower() != issue_repo.lower():
        payload["linked_close"] = True
    if args.dry_run:
        print(body)
        print(json.dumps(payload))
        return 0

    print(json.dumps({**payload, **close_with_evidence(owner, repo, number, body, fixed_at)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
