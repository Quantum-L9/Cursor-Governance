#!/usr/bin/env python3
"""Ingest open GitHub issues for a fleet or single repo via gh (read-only).

Pages until a short or empty following page. Fetches comments. Emits
secret-free normalized JSON findings. Never prints tokens.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from ownership import (  # noqa: E402
    bot_managed_item,
    candidate_findings,
    classify_ownership,
    mark_standing,
)
from pack_io import gh_api, gh_pages, output_path, write_json  # noqa: E402
from secret_redact import redact_secrets  # noqa: E402

REF_RE = re.compile(
    r"\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(\d+)\b|"
    r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)"
)
SHORTHAND_RE = re.compile(r"(?<![A-Za-z0-9_./-])([A-Z][A-Za-z0-9_-]{1,20})#(\d+)\b")

_GH_REPO_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")

_CREDENTIAL_EXPOSURE = re.compile(
    r"(?i)("
    r"credential[- ]exposure|"
    r"secret value|"
    r"printed a secret|"
    r"leaked secret|"
    r"exposed secret|"
    r"secret exposure|"
    r"exposed (?:a |the )?(?:secret|credential|token)|"
    r"(?:secret|credential)s?\s+(?:exposure|exposed|leak|leaked|printed)"
    r")"
)

PAGE_SIZE_DEFAULT = 100
PAGE_GUARD = 200
GITHUB_PAGE_MAX = 100


def effective_page_size(per_page: int) -> int:
    """GitHub list endpoints return at most 100 rows, even when a larger size is requested."""
    return min(max(int(per_page), 1), GITHUB_PAGE_MAX)


def _validated_repo(value: str) -> str:
    """Return ``value`` once proven to be an ``owner/name`` slug."""
    if not _GH_REPO_RE.fullmatch(value) or value.endswith((".", ".git")):
        raise SystemExit(f"BLOCKED: not a valid owner/name repository: {value!r}")
    return value


def _redact(text: str) -> str:
    return redact_secrets(text or "")


def _gh_json(args: list[str]) -> object:
    """One REST read; ``args`` is ``["api", path]``."""
    return gh_api(args[1])


def _extract_unresolved_refs(body: str) -> list[str]:
    """Record shorthand references that do not name owner/repo."""
    text = body or ""
    resolved_numbers = {item.rsplit("#", 1)[-1] for item in _extract_links(text)}
    refs: list[str] = []
    seen: set[str] = set()
    for match in SHORTHAND_RE.finditer(text):
        token = match.group(0)
        if match.group(2) in resolved_numbers and "/" in text:
            continue
        if token not in seen:
            seen.add(token)
            refs.append(token)
    return refs


def _extract_links(body: str) -> list[str]:
    links: list[str] = []
    for match in REF_RE.finditer(body or ""):
        if match.group(1) and match.group(2):
            links.append(f"{match.group(1)}#{match.group(2)}")
        elif match.group(3) and match.group(4):
            links.append(f"{match.group(3)}#{match.group(4)}")
    seen: set[str] = set()
    out: list[str] = []
    for item in links:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _label_names(raw: object) -> list[str]:
    names: list[str] = []
    if not isinstance(raw, list):
        return names
    for item in raw:
        if isinstance(item, dict):
            names.append(str(item.get("name") or ""))
        else:
            names.append(str(item))
    return [name for name in names if name]


def credential_exposure(title: str, body: str = "", labels: list[str] | None = None) -> bool:
    """True when unlabeled or labeled text uses narrow credential-exposure language."""
    del labels
    blob = f"{title or ''} {body or ''}"
    return bool(_CREDENTIAL_EXPOSURE.search(blob))


def _has_severity_token(text: str, tokens: tuple[str, ...]) -> bool:
    return any(
        re.search(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])", text) for token in tokens
    )


def _severity(labels: list[str], title: str, body: str = "") -> str:
    joined = " ".join(labels).lower() + " " + (title or "").lower()
    if _has_severity_token(joined, ("critical", "sev1", "p0")):
        return "critical"
    if _has_severity_token(joined, ("high", "sev2", "p1", "blocker", "blocking")):
        return "high"
    if _has_severity_token(joined, ("medium", "sev3", "p2")):
        return "medium"
    if not labels and credential_exposure(title, body, labels):
        return "critical"
    return "low"


def _normalize_comment(row: dict) -> dict:
    body = _redact(str(row.get("body") or ""))
    return {
        "id": row.get("id"),
        "body": body,
        "created_at": row.get("created_at") or row.get("createdAt") or "",
        "author": str((row.get("user") or {}).get("login") or row.get("author") or ""),
    }


_OBS_OWNER_REPO = re.compile(r"\bQuantum-L9/([A-Za-z0-9_.-]+)\b")
_OBS_BLOB = re.compile(r"https://github\.com/Quantum-L9/([A-Za-z0-9_.-]+)")
_OBS_SLUG = re.compile(r"\b(l9-[a-z0-9-]+|Cursor-Governance)\b")


def extract_observation_owners(text: str, own_repo: str = "") -> list[str]:
    """Record other repositories named by a plan, report, or rule citation."""
    found: list[str] = []
    seen: set[str] = set()
    own = own_repo.strip().lower()

    def _add(name: str) -> None:
        repo = name if "/" in name else f"Quantum-L9/{name}"
        key = repo.lower()
        if not name or key == own or key in seen:
            return
        seen.add(key)
        found.append(repo)

    blob = text or ""
    for match in _OBS_OWNER_REPO.finditer(blob):
        _add(f"Quantum-L9/{match.group(1)}")
    for match in _OBS_BLOB.finditer(blob):
        _add(f"Quantum-L9/{match.group(1)}")
    for match in _OBS_SLUG.finditer(blob):
        _add(match.group(1))
    return found


def _normalize(full_name: str, issue: dict, comments: list[dict] | None = None) -> dict:
    labels = _label_names(issue.get("labels"))
    title = _redact(str(issue.get("title") or ""))
    body = _redact(str(issue.get("body") or ""))
    number = issue.get("number")
    comment_rows = [_normalize_comment(row) for row in (comments or []) if isinstance(row, dict)]
    comment_blob = "\n".join(row["body"] for row in comment_rows)
    exposure = credential_exposure(title, f"{body}\n{comment_blob}", labels)
    severity = _severity(labels, title, body)
    if exposure and not labels:
        severity = "critical"
    normalized = {
        "id": f"{full_name}#{number}",
        "repo": full_name,
        "number": number,
        "title": title,
        "body_excerpt": body[:800],
        "body_redacted": body,
        "labels": labels,
        "severity": severity,
        "credential_exposure": exposure,
        "url": issue.get("url") or issue.get("html_url"),
        "updated_at": issue.get("updatedAt") or issue.get("updated_at"),
        "linked_issues": _extract_links(f"{title}\n{body}\n{comment_blob}"),
        "unresolved_refs": _extract_unresolved_refs(f"{title}\n{body}\n{comment_blob}"),
        "observation_owners": extract_observation_owners(
            f"{title}\n{body}\n{comment_blob}", full_name
        ),
        "state": issue.get("state") or "OPEN",
        "comments": comment_rows,
        "comment_count": len(comment_rows),
        "comments_fetched": comments is not None,
    }
    if issue.get("ownership"):
        normalized["ownership"] = str(issue.get("ownership")).upper()
    else:
        normalized["ownership"] = classify_ownership(normalized)
    normalized["author"] = str((issue.get("user") or {}).get("login") or "")
    item = bot_managed_item(str(issue.get("body") or ""), normalized["author"], full_name)
    if item:
        normalized["bot_managed"] = item
    if issue.get("disproof_evidence"):
        normalized["disproof_evidence"] = issue.get("disproof_evidence")
    return mark_standing(normalized)


def _api_pages(path: str, per_page: int) -> tuple[list[dict], bool, str | None]:
    """Page a GitHub list endpoint until a short or empty following page."""
    if path.startswith("-") or ".." in path:
        raise SystemExit("BLOCKED: unsafe api path")
    per_page = effective_page_size(per_page)
    items: list[dict] = []
    page = 1
    complete = False
    while page <= PAGE_GUARD:
        sep = "&" if "?" in path else "?"
        payload = _gh_json(["api", f"{path}{sep}per_page={per_page}&page={page}"])
        if not isinstance(payload, list):
            return items, False, f"unexpected payload for {path}"
        rows = [row for row in payload if isinstance(row, dict)]
        items.extend(rows)
        if len(payload) < per_page:
            complete = True
            break
        if len(payload) == 0:
            complete = True
            break
        page += 1
    else:
        complete = False
    return items, complete, None


def _fetch_comments(
    full_name: str, number: int, per_page: int
) -> tuple[list[dict], bool, str | None]:
    path = f"repos/{full_name}/issues/{int(number)}/comments"
    return _api_pages(path, per_page)


def _list_repo_issues(full_name: str, per_page: int) -> tuple[list[dict], bool, list[str]]:
    path = f"repos/{full_name}/issues?state=open"
    rows, complete, error = _api_pages(path, per_page)
    errors: list[str] = []
    if error:
        errors.append(error)
        complete = False
    findings: list[dict] = []
    for row in rows:
        if row.get("pull_request"):
            continue
        number = row.get("number")
        comments: list[dict] | None
        try:
            comments, comments_complete, comment_error = _fetch_comments(
                full_name, int(number), per_page
            )
            if comment_error:
                errors.append(comment_error)
                complete = False
            if not comments_complete:
                errors.append(f"BLOCKED: comments incomplete for {full_name}#{number}")
                complete = False
        except SystemExit as exc:
            comments = []
            errors.append(str(exc))
            complete = False
        findings.append(_normalize(full_name, row, comments))
    if not complete:
        errors.append(f"BLOCKED: inventory incomplete for {full_name}")
    return findings, complete, errors


def read_alerts(findings: list[dict]) -> None:
    """Give each nightly tracker the lines of its open code-scanning alerts.

    One listing per tracker. Many sessions may not read alerts; the refusal is recorded and
    not retried, and the findings are verified from the tracker's rule and path. It is no
    gap in the inventory: every finding is in the tracker's own text.
    """
    for row in findings:
        if not any(item["alert_id"] for item in candidate_findings(row)):
            continue
        try:
            alerts = gh_pages(f"repos/{row['repo']}/code-scanning/alerts?state=open")
        except SystemExit as exc:
            row["alerts_unread"] = str(exc)
            continue
        lines = {}
        for alert in alerts:
            place = (alert.get("most_recent_instance") or {}).get("location") or {}
            if place.get("start_line"):
                lines[str(alert.get("number"))] = int(place["start_line"])
        row["alert_lines"] = lines


def _repos_from_fleet(path: Path) -> tuple[list[str], bool]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    repos = payload.get("repos") or []
    out: list[str] = []
    for row in repos:
        name = row.get("full_name")
        if name:
            out.append(str(name))
    fleet_complete = bool(payload.get("complete", True)) and not payload.get("partial", False)
    return out, fleet_complete


def _parse_link(value: str) -> tuple[str, int] | None:
    if "#" not in (value or ""):
        return None
    repo, number = value.rsplit("#", 1)
    if not number.isdigit() or "/" not in repo:
        return None
    return repo, int(number)


def _fetch_issue_row(full_name: str, number: int) -> dict:
    payload = _gh_json(["api", f"repos/{full_name}/issues/{int(number)}"])
    if not isinstance(payload, dict):
        raise SystemExit(f"BLOCKED: linked issue lookup returned no issue for {full_name}#{number}")
    return payload


def fetch_linked_issues(
    findings: list[dict],
    *,
    per_page: int = PAGE_SIZE_DEFAULT,
    fetch_issue=None,
    fetch_comments=None,
) -> tuple[list[dict], list[str]]:
    """Fetch one hop of linked Quantum-L9 issues before clustering.

    A tracker or a bot-managed issue quotes other work, so its links are not followed.
    A link that cannot be read marks the issue that names it ``UNREADABLE``; the
    inventory of the bound target is still complete.
    """
    fetch_issue = fetch_issue or _fetch_issue_row
    fetch_comments = fetch_comments or (
        lambda repo, number: _fetch_comments(repo, number, per_page)
    )
    present = {str(row.get("id") or "").lower() for row in findings}
    seen_prs: set[str] = set()
    unreadable: list[str] = []
    extras: list[dict] = []
    seeds = [row for row in findings if not (row.get("standing") or row.get("bot_managed"))]

    def _unreadable(row: dict, issue_id: str, reason: object) -> None:
        detail = " ".join(str(reason).split())[:300]
        row["linkage"] = "UNREADABLE"
        row.setdefault("unreadable_links", {})[issue_id] = detail
        unreadable.append(f"UNREADABLE: {issue_id} linked from {row.get('id')}: {detail}")

    for row in seeds:
        linked_prs: list[str] = list(row.get("linked_pull_requests") or [])
        for linked in row.get("linked_issues") or []:
            parsed = _parse_link(str(linked))
            if parsed is None:
                continue
            repo, number = parsed
            owner = repo.split("/", 1)[0]
            if owner != "Quantum-L9":
                continue
            issue_id = f"{repo}#{number}"
            if issue_id.lower() in present:
                if issue_id in seen_prs and issue_id not in linked_prs:
                    linked_prs.append(issue_id)
                continue
            try:
                payload = fetch_issue(repo, number)
            except (SystemExit, OSError, ValueError) as exc:
                _unreadable(row, issue_id, exc)
                continue
            if not isinstance(payload, dict):
                _unreadable(row, issue_id, "no issue in the answer")
                continue
            if payload.get("pull_request"):
                if issue_id not in linked_prs:
                    linked_prs.append(issue_id)
                seen_prs.add(issue_id)
                present.add(issue_id.lower())
                continue
            try:
                fetched_comments = fetch_comments(repo, number)
            except (SystemExit, OSError, ValueError) as exc:
                fetched_comments = []
                _unreadable(row, issue_id, f"comments: {exc}")
            comments_complete = True
            comment_error = None
            if isinstance(fetched_comments, tuple):
                comments = fetched_comments[0] if fetched_comments else []
                if len(fetched_comments) > 1:
                    comments_complete = bool(fetched_comments[1])
                if len(fetched_comments) > 2:
                    comment_error = fetched_comments[2]
            else:
                comments = fetched_comments
            if comment_error:
                _unreadable(row, issue_id, f"comments: {comment_error}")
            elif not comments_complete:
                _unreadable(row, issue_id, "comments incomplete")
            normalized = _normalize(repo, payload, comments if isinstance(comments, list) else [])
            state = str(normalized.get("state") or payload.get("state") or "OPEN").upper()
            normalized["state"] = state
            if state == "CLOSED":
                normalized["open_mutation"] = False
                normalized["cluster_context"] = True
            extras.append(normalized)
            present.add(issue_id.lower())
        if linked_prs:
            row["linked_pull_requests"] = linked_prs
    findings.extend(extras)
    return findings, unreadable


def ingest_rows(
    full_name: str,
    rows: list[dict],
    comments_by_number: dict[int, list[dict]] | None = None,
) -> list[dict]:
    """Normalize already-fetched rows. Used by tests and qualification helpers."""
    findings: list[dict] = []
    for row in rows:
        if row.get("pull_request"):
            continue
        number = int(row.get("number") or 0)
        comments = None
        if comments_by_number is not None:
            comments = comments_by_number.get(number, [])
        elif "comments" in row and isinstance(row.get("comments"), list):
            comments = [c for c in row["comments"] if isinstance(c, dict)]
        findings.append(_normalize(full_name, row, comments))
    return findings


def page_complete(page_lengths: list[int], per_page: int) -> bool:
    """A count equal to the requested limit is incomplete until a later page is short."""
    if not page_lengths:
        return True
    per_page = effective_page_size(per_page)
    if page_lengths[-1] == per_page:
        return False
    return page_lengths[-1] < per_page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fleet", help="fleet.json from fleet_discover.py")
    parser.add_argument("--repo", help="single owner/name")
    parser.add_argument("--limit-per-repo", type=int, default=PAGE_SIZE_DEFAULT)
    parser.add_argument("--output", default="", help="default: issues.json in the run")
    parser.add_argument(
        "--fetch-linked",
        action="store_true",
        help="fetch one hop of linked Quantum-L9 issues before clustering",
    )
    args = parser.parse_args()
    if bool(args.fleet) == bool(args.repo):
        raise SystemExit("BLOCKED: provide exactly one of --fleet or --repo")
    if args.limit_per_repo < 1 or args.limit_per_repo > 200:
        raise SystemExit("BLOCKED: --limit-per-repo must be 1..200")

    fleet_complete = True
    if args.repo:
        repos = [_validated_repo(args.repo)]
    else:
        fleet_path = Path(args.fleet)
        if not fleet_path.is_file():
            raise SystemExit(f"BLOCKED: fleet file missing: {fleet_path}")
        repos = []
        raw_repos, fleet_complete = _repos_from_fleet(fleet_path.resolve())
        for name in raw_repos:
            repos.append(_validated_repo(name))

    findings: list[dict] = []
    errors: list[str] = []
    complete = fleet_complete
    if not fleet_complete:
        errors.append("BLOCKED: fleet inventory incomplete")
    for full_name in repos:
        try:
            rows, repo_complete, repo_errors = _list_repo_issues(full_name, args.limit_per_repo)
            findings.extend(rows)
            errors.extend(repo_errors)
            if not repo_complete:
                complete = False
        except SystemExit as exc:
            errors.append(str(exc))
            complete = False
            continue

    read_alerts(findings)
    unreadable: list[str] = []
    if args.fetch_linked:
        findings, unreadable = fetch_linked_issues(findings, per_page=args.limit_per_repo)

    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    findings.sort(
        key=lambda f: (
            sev_rank.get(str(f.get("severity")), 9),
            str(f.get("updated_at") or ""),
        ),
    )

    partial = (not complete) or bool(errors)
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "repo_count": len(repos),
        "issue_count": len(findings),
        "errors": errors,
        "complete": complete and not errors,
        "partial": partial,
        "unreadable_links": unreadable,
        "issues": findings,
    }
    path = write_json(output_path(args.output, "issues.json"), payload)
    ok = (not errors) and complete and not partial
    print(
        json.dumps(
            {
                "ok": ok,
                "issue_count": len(findings),
                "error_count": len(errors),
                "complete": payload["complete"],
                "partial": payload["partial"],
                "unreadable_links": len(unreadable),
                "output": str(path),
            }
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
