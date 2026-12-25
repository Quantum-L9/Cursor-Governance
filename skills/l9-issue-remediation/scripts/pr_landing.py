#!/usr/bin/env python3
"""Decide where an issue fix lands: matching open PR, else a new PR on origin/main.

make_pr:true means the fix is on a GitHub PR — not always a fresh `make pr`.
Reads the repository's open pull requests and the issue itself over REST, and prints
the publish command for this session's registered role.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from ownership import bot_managed_item, keeps_open  # noqa: E402
from pack_io import gh_api, gh_pages, parse_json, read_json, refuse  # noqa: E402

_SESSION_ROLE = _HERE.parents[2] / "ops" / "autonomy" / "session_role.py"
#: Roles that publish with remediation on. An unreadable role record is no authority to
#: publish as an ordinary session, so it takes the child's command too.
_REMEDIATE_ROLES = frozenset({"swarm_child", "unknown"})
_ISSUE_ID = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+#[1-9][0-9]*")

FIXES_RE = re.compile(
    r"(?i)\b(?:fixes|closes|resolves)\s+(?:([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#)?(\d+)\b"
)


def _issue_number(issue_id: str) -> str:
    if "#" not in issue_id:
        return ""
    return issue_id.rsplit("#", 1)[-1]


def _repo(issue_id: str) -> str:
    if "#" not in issue_id:
        return ""
    return issue_id.rsplit("#", 1)[0]


def _pr_repo(pr: dict) -> str:
    for key in ("repo", "repository", "baseRepository"):
        value = pr.get(key)
        if isinstance(value, str) and value:
            return value
        if isinstance(value, dict):
            name = value.get("nameWithOwner") or value.get("full_name") or value.get("name")
            if name:
                return str(name)
    url = str(pr.get("url") or pr.get("html_url") or "")
    match = re.search(r"github\.com/([^/]+/[^/]+)/pull/", url)
    if match:
        return match.group(1)
    return ""


def _qualified_issue_identity(text: str, issue_id: str) -> bool:
    number = _issue_number(issue_id)
    repo = _repo(issue_id)
    if not number or not repo:
        return False
    patterns = [
        rf"(?i)\b(?:fixes|closes|resolves)\s+{re.escape(repo)}#{re.escape(number)}(?!\d)",
        rf"(?i)\b(?:fixes|closes|resolves)\s+https://github\.com/{re.escape(repo)}/issues/{re.escape(number)}(?!\d)",
    ]
    return any(re.search(pattern, text or "") for pattern in patterns)


def _exact_issue_identity(text: str, issue_id: str, *, repo_known: bool) -> bool:
    number = _issue_number(issue_id)
    if not number:
        return False
    if _qualified_issue_identity(text, issue_id):
        return True
    if not repo_known:
        return False
    return bool(
        re.search(
            rf"(?i)\b(?:fixes|closes|resolves)\s+#{re.escape(number)}(?!\d)",
            text or "",
        )
    )


def _closing_keyword_for_other(text: str, issue_id: str) -> bool:
    number = _issue_number(issue_id)
    repo = _repo(issue_id).lower()
    for match in FIXES_RE.finditer(text or ""):
        other_repo = (match.group(1) or "").lower()
        other_number = match.group(2)
        if other_number != number:
            return True
        if other_repo and other_repo != repo.lower():
            return True
    return False


def session_role() -> str | None:
    """The role this session registered (ops/autonomy/session_role.py), or None."""
    if not _SESSION_ROLE.is_file():
        return None
    spec = importlib.util.spec_from_file_location("l9_session_role", _SESSION_ROLE)
    if spec is None or spec.loader is None:
        return "unknown"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.role_of()


def publish_command(role: str | None, *, stacked: bool = False) -> str:
    """The sanctioned publish step for ``role`` (rules/48)."""
    remediate = 1 if role in _REMEDIATE_ROLES else 0
    return f"{'PR_STACK=auto ' if stacked else ''}PR_REMEDIATE={remediate} make pr"


def open_pull_requests(repo: str) -> list[dict]:
    """Open pull requests of one repository, over REST."""
    return [
        {
            "number": row.get("number"),
            "title": row.get("title") or "",
            "body": row.get("body") or "",
            "url": row.get("html_url") or "",
            "headRefName": (row.get("head") or {}).get("ref") or "",
            "head_sha": (row.get("head") or {}).get("sha") or "",
            "repo": repo,
        }
        for row in gh_pages(f"repos/{repo}/pulls?state=open")
    ]


def references_issue(pr: dict, issue_id: str) -> bool:
    """True when the PR carries ``Refs owner/repo#n``, the line of a bot-managed issue."""
    text = f"{pr.get('title') or ''}\n{pr.get('body') or ''}"
    return bool(re.search(rf"(?i)\brefs\s+{re.escape(issue_id)}(?!\d)", text))


def pr_matches_issue(pr: dict, issue_id: str, changed_paths: list[str] | None) -> bool:
    text = f"{pr.get('title') or ''}\n{pr.get('body') or ''}"
    number = _issue_number(issue_id)
    repo = _repo(issue_id)
    pr_repo = _pr_repo(pr)
    if pr_repo and repo and pr_repo.lower() != repo.lower():
        return False
    if not number:
        return False
    repo_known = bool(pr_repo)
    if not _exact_issue_identity(text, issue_id, repo_known=repo_known):
        return False
    closes_this = _exact_issue_identity(text, issue_id, repo_known=repo_known)
    if _closing_keyword_for_other(text, issue_id) and not closes_this:
        return False
    if _closing_keyword_for_other(text, issue_id) and not (
        re.search(
            rf"(?i)\b(?:fixes|closes|resolves)\s+#{re.escape(number)}(?!\d)",
            text,
        )
        or re.search(
            rf"(?i)\b(?:fixes|closes|resolves)\s+{re.escape(repo)}#{re.escape(number)}(?!\d)",
            text,
        )
    ):
        return False
    # File overlap may support an identity match and must not create one.
    _ = changed_paths
    return True


def decide_landing(
    issue_id: str,
    open_prs: list[dict],
    changed_paths: list[str] | None = None,
    depends_on: dict | None = None,
    *,
    bot_managed: bool = False,
) -> dict:
    """Return landing action for one issue in one owning repo."""
    matches = [
        pr
        for pr in open_prs
        if pr_matches_issue(pr, issue_id, changed_paths)
        or (bot_managed and references_issue(pr, issue_id))
    ]
    if matches:
        chosen = matches[0]
        return {
            "action": "push_existing",
            "pr": chosen.get("number"),
            "url": chosen.get("url") or chosen.get("html_url"),
            "head": chosen.get("headRefName") or chosen.get("head"),
            "make_pr": False,
            "reason": "fix belongs on existing open PR",
        }
    if depends_on and depends_on.get("unmerged", True):
        return {
            "action": "stack_new",
            "base_pr": depends_on.get("number") or depends_on.get("pr"),
            "base": (
                depends_on.get("headRefName") or depends_on.get("head") or depends_on.get("base")
            ),
            "pr_stack": "auto",
            "make_pr": True,
            "reason": "stack only because this fix depends on an unmerged parent",
        }
    return {
        "action": "first_pr",
        "base": "origin/main",
        "pr_stack": "",
        "make_pr": True,
        "reason": "no matching PR; open a new PR against origin/main",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue", required=True, help="owner/repo#number")
    parser.add_argument(
        "--open-prs-json",
        help=(
            "offline input instead of REST: a JSON list of open PRs, or a file holding one "
            "(number, title, body, url, headRefName, repo)"
        ),
    )
    parser.add_argument(
        "--bot-managed",
        action="store_true",
        help="the issue carries the remediation-item marker (read live unless offline)",
    )
    parser.add_argument("--changed-path", action="append", default=[])
    parser.add_argument(
        "--depends-on-json",
        default="",
        help="optional JSON object for an unmerged parent this fix depends on",
    )
    args = parser.parse_args()
    if not _ISSUE_ID.fullmatch(args.issue):
        raise refuse("INVALID_ISSUE", f"{args.issue!r} is not owner/repo#number")
    bot_managed = args.bot_managed
    stays_open = bot_managed
    if args.open_prs_json:
        given = args.open_prs_json.strip()
        inline = given.startswith(("[", "{"))
        label = "--open-prs-json"
        raw = parse_json(given, label) if inline else read_json(Path(given), label)
        if not isinstance(raw, list) or not all(isinstance(row, dict) for row in raw):
            raise refuse("INVALID_OPEN_PRS", f"{label} must be a JSON list of objects")
        open_prs = raw
    else:
        repo, number = args.issue.rsplit("#", 1)
        open_prs = open_pull_requests(repo)
        issue = gh_api(f"repos/{repo}/issues/{number}")
        issue = issue if isinstance(issue, dict) else {}
        creator = str((issue.get("user") or {}).get("login") or "")
        item = bot_managed_item(str(issue.get("body") or ""), creator, repo)
        bot_managed = bot_managed or item is not None
        # Only the reference line follows a tracker: its findings are unrelated, so
        # another pull request that references it is not where this fix lands.
        stays_open = bot_managed or keeps_open(issue, repo)
    depends_on = None
    if args.depends_on_json:
        depends_on = parse_json(args.depends_on_json, "--depends-on-json")
        if not isinstance(depends_on, dict):
            raise refuse("INVALID_DEPENDS_ON", "--depends-on-json must be a JSON object")
    decision = decide_landing(
        args.issue, open_prs, args.changed_path, depends_on, bot_managed=bot_managed
    )
    role = session_role()
    decision["issue_reference"] = f"{'Refs' if stays_open else 'Fixes'} {args.issue}"
    decision["session_role"] = role or "none"
    if decision["make_pr"]:
        decision["publish"] = publish_command(role, stacked=decision["action"] == "stack_new")
    decision["generated_at"] = datetime.now(UTC).isoformat()
    decision["issue"] = args.issue
    print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
