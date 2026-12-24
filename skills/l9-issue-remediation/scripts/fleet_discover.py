#!/usr/bin/env python3
"""Discover non-archived GitHub org repos via gh (stdlib + gh CLI).

Read-only. Pages until a short or empty following page. A result whose
length equals the requested page size is incomplete until a following page
is empty or short.

Where the organization listing is refused (a cloud session bound to its
configured repositories answers HTTP 403), the fleet is derived from issue
search instead: every non-archived repository with at least one open issue.
``source`` names the route used.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

_GH_OWNER_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
PAGE_GUARD = 50
SEARCH_PAGE = 100
_SEARCH_REPO_RE = re.compile(
    r"https://api\.github\.com/repos/([A-Za-z0-9-]+)/([A-Za-z0-9._-]*[A-Za-z0-9_-])"
)
#: GitHub search never returns more than this many results for one query.
SEARCH_CAP = 1000


def _validated_owner(value: str) -> str:
    """Return ``value`` once proven to be a GitHub owner slug."""
    if not _GH_OWNER_RE.fullmatch(value):
        raise SystemExit(f"BLOCKED: not a valid GitHub owner: {value!r}")
    return value


def _validated_output(value: str) -> Path:
    base = Path.cwd().resolve()
    resolved = (base / value).resolve()
    if resolved != base and base not in resolved.parents:
        raise SystemExit("BLOCKED: --output must stay within the working directory")
    return resolved


def _gh_json(args: list[str]) -> object:
    if not shutil.which("gh"):
        raise SystemExit("BLOCKED: gh CLI not found on PATH")
    try:
        raw = subprocess.check_output(["gh", *args], text=True, timeout=120, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        detail = " ".join(str(exc.stderr or exc).split())[:300]
        raise SystemExit(f"BLOCKED: gh repo list failed: {detail}") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"BLOCKED: gh repo list error: {exc}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"BLOCKED: gh returned non-JSON: {exc}") from exc


def discover(org: str, limit: int) -> tuple[list[dict], bool, list[str]]:
    per_page = min(max(limit, 1), 100)
    page = 1
    rows: list[dict] = []
    complete = False
    errors: list[str] = []
    while page <= PAGE_GUARD:
        payload = _gh_json(["api", f"orgs/{org}/repos?per_page={per_page}&page={page}&type=all"])
        if not isinstance(payload, list):
            errors.append("BLOCKED: unexpected gh payload")
            return [], False, errors
        page_rows = [row for row in payload if isinstance(row, dict)]
        rows.extend(page_rows)
        if len(payload) < per_page:
            complete = True
            break
        page += 1
    else:
        complete = False
        errors.append("BLOCKED: fleet page guard reached before a short page")

    out: list[dict] = []
    for row in rows:
        if row.get("archived") or row.get("isArchived"):
            continue
        full_name = row.get("full_name") or row.get("nameWithOwner")
        out.append(
            {
                "name": row.get("name"),
                "full_name": full_name,
                "url": row.get("html_url") or row.get("url"),
                "updated_at": row.get("updated_at") or row.get("updatedAt"),
                "description": row.get("description") or "",
            }
        )
    if not complete:
        errors.append("BLOCKED: fleet inventory incomplete")
    return out, complete, errors


def _search_repository(item: object, org: str) -> str | None:
    """``owner/name`` of one search result, or None when it is not a repository of org."""
    url = str(item.get("repository_url") or "") if isinstance(item, dict) else ""
    match = _SEARCH_REPO_RE.fullmatch(url)
    if match is None or match.group(1).lower() != org.lower():
        return None
    return f"{match.group(1)}/{match.group(2)}"


def discover_by_issue_search(org: str) -> tuple[list[dict], bool, list[str]]:
    """Return the non-archived repositories that have an open issue."""
    query = f"org:{org} is:issue state:open archived:false"
    updated: dict[str, str] = {}
    seen = 0
    total = 0
    for page in range(1, SEARCH_CAP // SEARCH_PAGE + 1):
        payload = _gh_json(
            [
                "api",
                "--method=GET",
                "search/issues",
                "-f",
                f"q={query}",
                "-F",
                f"per_page={SEARCH_PAGE}",
                "-F",
                f"page={page}",
            ]
        )
        items = payload.get("items") if isinstance(payload, dict) else None
        count = payload.get("total_count") if isinstance(payload, dict) else None
        if not isinstance(items, list) or not isinstance(count, int):
            return [], False, ["BLOCKED: unexpected issue search payload"]
        total = count if page == 1 else total
        if payload.get("incomplete_results"):
            return [], False, ["BLOCKED: GitHub reported incomplete issue search results"]
        seen += len(items)
        for item in items:
            name = _search_repository(item, org)
            if name is None:
                return [], False, ["BLOCKED: issue search returned an unusable repository"]
            stamp = str(item.get("updated_at") or "")
            updated[name] = max(stamp, updated.get(name, ""))
        if len(items) < SEARCH_PAGE:
            break
    repos = [
        {
            "name": name.split("/", 1)[1],
            "full_name": name,
            "url": f"https://github.com/{name}",
            "updated_at": updated[name],
            "description": "",
        }
        for name in sorted(updated)
    ]
    if total > SEARCH_CAP or seen < total:
        return repos, False, [f"BLOCKED: issue search read {seen} of {total} open issues"]
    return repos, True, []


def discover_fleet(org: str, limit: int) -> dict:
    """Discover the fleet from the organization listing, else from issue search."""
    source = "org_listing"
    reason = ""
    try:
        repos, complete, errors = discover(org, limit)
    except SystemExit as exc:
        source, reason = "issue_search", str(exc)
        repos, complete, errors = discover_by_issue_search(org)
    fleet = {
        "org": org,
        "generated_at": datetime.now(UTC).isoformat(),
        "source": source,
        "count": len(repos),
        "complete": complete and not errors,
        "partial": (not complete) or bool(errors),
        "errors": errors,
        "repos": repos,
    }
    if reason:
        fleet["fallback_reason"] = reason
    return fleet


def page_complete(page_lengths: list[int], per_page: int) -> bool:
    if not page_lengths:
        return True
    return page_lengths[-1] < per_page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--org", default="Quantum-L9")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--output", default="fleet.json")
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 1000:
        raise SystemExit("BLOCKED: --limit must be 1..1000")
    payload = discover_fleet(_validated_owner(args.org), args.limit)
    path = _validated_output(args.output)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    ok = payload["complete"]
    print(
        json.dumps(
            {
                "ok": ok,
                "count": payload["count"],
                "complete": ok,
                "source": payload["source"],
                "output": str(path),
            }
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
