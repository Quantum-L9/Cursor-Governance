"""Read-only GitHub REST reader for the command center (ADR-0062, WP1).

GET only. The transport refuses any other method, and the collector never calls
a dispatch, rerun, cancel or write endpoint. Credentials stay inside ``gh``: this
module never reads, prints or stores a token.

Coverage is recorded, not assumed:

* every section of a repository ends ``ok``, ``denied`` (401/403/404),
  ``rate_limited``, ``budget_exhausted``, ``truncated`` or ``error``;
* the workflow-runs list caps at 1,000 results for a ``created`` filter, so a
  window is split until each sub-range reports ``total_count <= 1000``; a range
  that cannot be split further is ``truncated``;
* a page that was not fetched is named, so no total is presented as complete.
"""

from __future__ import annotations

import json
import re
import subprocess
import time as _time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from ops.command_center.window import Window, iso, parse_utc, split

PER_PAGE = 100
RUNS_RESULT_CAP = 1000
MIN_SPLIT = timedelta(minutes=10)
MAX_RETRY_WAIT_S = 60

OK = "ok"
DENIED = "denied"
RATE_LIMITED = "rate_limited"
BUDGET_EXHAUSTED = "budget_exhausted"
TRUNCATED = "truncated"
ERROR = "error"
NOT_COLLECTED = "not_collected"


@dataclass(frozen=True)
class Response:
    status: int
    body: Any
    headers: dict[str, str]


class StopCollection(Exception):
    """The request budget or rate limit ended collection; the reason names which."""

    def __init__(self, outcome: str, detail: str) -> None:
        super().__init__(detail)
        self.outcome = outcome
        self.detail = detail


Fetch = Callable[[str, dict[str, str]], Response]


def gh_fetch(path: str, headers: dict[str, str]) -> Response:
    """One GET through ``gh api -i``. Never anything but GET."""
    argv = ["gh", "api", "-i", "-X", "GET", "-H", "Accept: application/vnd.github+json"]
    for name, value in headers.items():
        argv += ["-H", f"{name}: {value}"]
    argv.append(path)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, check=False, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Response(0, None, {"x-l9-transport-error": type(exc).__name__})
    return parse_include_output(proc.stdout)


def gh_download(path: str) -> bytes | None:
    """One GET of a binary body (an artifact archive) through ``gh api``. GET only."""
    try:
        proc = subprocess.run(
            ["gh", "api", "-X", "GET", path], capture_output=True, check=False, timeout=120
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout if proc.returncode == 0 else None


def parse_include_output(raw: str) -> Response:
    head, _, body_text = raw.replace("\r\n", "\n").partition("\n\n")
    lines = head.split("\n")
    status = 0
    if lines and lines[0].startswith("HTTP/"):
        parts = lines[0].split()
        status = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    headers: dict[str, str] = {}
    for line in lines[1:]:
        name, sep, value = line.partition(":")
        if sep:
            headers[name.strip().lower()] = value.strip()
    body: Any = None
    if body_text.strip():
        try:
            body = json.loads(body_text)
        except json.JSONDecodeError:
            body = None
    return Response(status, body, headers)


@dataclass
class Client:
    """Budgeted, rate-limit-aware GET client with an ETag cache."""

    fetch: Fetch = gh_fetch
    budget: int = 4000
    etag_cache: dict[str, dict[str, Any]] = field(default_factory=dict)
    sleep: Callable[[float], None] = _time.sleep
    calls: int = 0
    not_modified: int = 0
    stopped: StopCollection | None = None
    accepted_permissions: dict[str, str] = field(default_factory=dict)

    def get(self, path: str) -> Response:
        if self.stopped is not None:
            raise self.stopped
        if self.calls >= self.budget:
            self.stopped = StopCollection(BUDGET_EXHAUSTED, f"request budget {self.budget} spent")
            raise self.stopped
        cached = self.etag_cache.get(path)
        headers = {"If-None-Match": cached["etag"]} if cached else {}
        for attempt in (1, 2):
            self.calls += 1
            response = self.fetch(path, headers)
            if response.status == 304 and cached:
                self.not_modified += 1
                return Response(200, cached["body"], response.headers)
            if response.status in (403, 429) and _is_rate_limit(response):
                wait = _retry_wait(response)
                if attempt == 1 and wait is not None and wait <= MAX_RETRY_WAIT_S:
                    self.sleep(wait)
                    continue
                self.stopped = StopCollection(
                    RATE_LIMITED,
                    f"rate limited at {path} (retry-after={response.headers.get('retry-after')}, "
                    f"reset={response.headers.get('x-ratelimit-reset')})",
                )
                raise self.stopped
            break
        accepted = response.headers.get("x-accepted-github-permissions")
        if accepted:
            self.accepted_permissions[path.split("?")[0]] = accepted
        if response.status == 200 and response.headers.get("etag"):
            self.etag_cache[path] = {"etag": response.headers["etag"], "body": response.body}
        return response


def _is_rate_limit(response: Response) -> bool:
    if response.status == 429:
        return True
    if response.headers.get("x-ratelimit-remaining") == "0":
        return True
    if "retry-after" in response.headers:
        return True
    message = (
        str((response.body or {}).get("message", "")) if isinstance(response.body, dict) else ""
    )
    return "rate limit" in message.lower()


def _retry_wait(response: Response) -> float | None:
    retry_after = response.headers.get("retry-after")
    if retry_after and retry_after.isdigit():
        return float(retry_after)
    reset = response.headers.get("x-ratelimit-reset")
    if response.headers.get("x-ratelimit-remaining") == "0" and reset and reset.isdigit():
        return max(0.0, float(reset) - _time.time())
    return None


@dataclass
class Section:
    """One evidence section of one repository and how completely it was read."""

    name: str
    outcome: str = OK
    detail: str = ""
    items: list[Any] = field(default_factory=list)
    pages_fetched: int = 0
    pages_missing: list[str] = field(default_factory=list)
    http_status: int = 200

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "outcome": self.outcome,
            "detail": self.detail,
            "count": len(self.items),
            "pages_fetched": self.pages_fetched,
            "pages_missing": self.pages_missing,
            "http_status": self.http_status,
        }


def _denied(status: int) -> bool:
    return status in (401, 403, 404, 410, 451)


_LINK_NEXT = re.compile(r'<([^>]+)>;\s*rel="next"')


def next_link(headers: dict[str, str]) -> str | None:
    """The API path of the ``rel="next"`` page, if the response names one."""
    match = _LINK_NEXT.search(headers.get("link", ""))
    if not match:
        return None
    url = match.group(1)
    for prefix in ("https://api.github.com/", "http://api.github.com/"):
        if url.startswith(prefix):
            return url[len(prefix) :]
    return None


def paginate(
    client: Client,
    section: Section,
    path: str,
    params: dict[str, Any],
    *,
    item_key: str | None = None,
    stop_when: Callable[[Any], bool] | None = None,
    max_pages: int = 50,
    cursor: bool = False,
) -> Iterator[Any]:
    """Yield items page by page; record why reading stopped on ``section``.

    The ``Link: rel="next"`` header is followed when present. ``cursor=True`` is for
    endpoints that refuse ``page=`` (Dependabot alerts): they page only by Link.
    """
    first = (
        {**params, "per_page": PER_PAGE} if cursor else {**params, "per_page": PER_PAGE, "page": 1}
    )
    url = f"{path}?{urlencode(first)}"
    page = 1
    while page <= max_pages:
        try:
            response = client.get(url)
        except StopCollection as stop:
            section.outcome = stop.outcome
            section.detail = stop.detail
            section.pages_missing.append(url)
            return
        section.http_status = response.status
        if _denied(response.status):
            section.outcome = DENIED
            section.detail = _message(response)
            return
        if response.status != 200:
            section.outcome = ERROR
            section.detail = f"HTTP {response.status}: {_message(response)}"
            section.pages_missing.append(url)
            return
        section.pages_fetched += 1
        body = response.body
        items = (body or {}).get(item_key, []) if item_key else (body or [])
        if not isinstance(items, list):
            section.outcome = ERROR
            section.detail = "unexpected response shape"
            return
        for item in items:
            if stop_when is not None and stop_when(item):
                return
            yield item
        following = next_link(response.headers)
        if following:
            url = following
        elif cursor or len(items) < PER_PAGE:
            return
        else:
            url = f"{path}?{urlencode({**params, 'per_page': PER_PAGE, 'page': page + 1})}"
        page += 1
    section.outcome = TRUNCATED
    section.detail = f"stopped after {max_pages} pages"
    section.pages_missing.append(f"{path} page>{max_pages}")


def _message(response: Response) -> str:
    if isinstance(response.body, dict):
        return str(response.body.get("message", ""))[:300]
    return response.headers.get("x-l9-transport-error", "")


def read_repo(client: Client, repo: str) -> Section:
    section = Section("meta")
    try:
        response = client.get(f"repos/{repo}")
    except StopCollection as stop:
        section.outcome, section.detail = stop.outcome, stop.detail
        return section
    section.http_status = response.status
    if _denied(response.status):
        section.outcome, section.detail = DENIED, _message(response)
    elif response.status != 200 or not isinstance(response.body, dict):
        section.outcome, section.detail = ERROR, f"HTTP {response.status}: {_message(response)}"
    else:
        body = response.body
        section.items = [
            {
                "full_name": body.get("full_name"),
                "default_branch": body.get("default_branch"),
                "private": body.get("private"),
                "archived": body.get("archived"),
                "html_url": body.get("html_url"),
                "pushed_at": body.get("pushed_at"),
            }
        ]
    return section


def read_pulls(client: Client, repo: str, window: Window) -> Section:
    """PRs updated in the window plus every open PR (for the point-in-time inventory)."""
    section = Section("pulls")
    keep = ("number", "state", "created_at", "closed_at", "merged_at", "draft", "html_url")
    for pr in paginate(
        client,
        section,
        f"repos/{repo}/pulls",
        {"state": "all", "sort": "updated", "direction": "desc"},
        stop_when=lambda item: (
            _before(item.get("updated_at"), window.start) and item.get("state") != "open"
        ),
    ):
        row = {k: pr.get(k) for k in keep}
        row["head_sha"] = (pr.get("head") or {}).get("sha")
        row["updated_at"] = pr.get("updated_at")
        section.items.append(row)
    if section.outcome == OK:
        # Open PRs updated before the window are below the stop point; read them explicitly.
        seen = {row["number"] for row in section.items}
        extra = Section("pulls-open")
        for pr in paginate(client, extra, f"repos/{repo}/pulls", {"state": "open"}):
            if pr.get("number") not in seen:
                row = {k: pr.get(k) for k in keep}
                row["head_sha"] = (pr.get("head") or {}).get("sha")
                row["updated_at"] = pr.get("updated_at")
                section.items.append(row)
        section.pages_fetched += extra.pages_fetched
        if extra.outcome != OK:
            section.outcome, section.detail = extra.outcome, f"open-PR inventory: {extra.detail}"
            section.pages_missing += extra.pages_missing
    return section


def read_commits(client: Client, repo: str, branch: str, window: Window) -> Section:
    section = Section("commits")
    for commit in paginate(
        client,
        section,
        f"repos/{repo}/commits",
        {"sha": branch, "since": iso(window.start), "until": iso(window.end)},
    ):
        section.items.append({"sha": commit.get("sha"), "html_url": commit.get("html_url")})
    return section


def read_releases(client: Client, repo: str, window: Window) -> Section:
    section = Section("releases")
    for release in paginate(
        client,
        section,
        f"repos/{repo}/releases",
        {},
        stop_when=lambda item: (
            _before(item.get("created_at"), window.start)
            and _before(item.get("published_at"), window.start)
        ),
        max_pages=5,
    ):
        section.items.append(
            {
                "tag_name": release.get("tag_name"),
                "draft": release.get("draft"),
                "prerelease": release.get("prerelease"),
                "published_at": release.get("published_at"),
                "created_at": release.get("created_at"),
                "html_url": release.get("html_url"),
            }
        )
    return section


RUN_KEEP = (
    "id",
    "run_attempt",
    "name",
    "path",
    "event",
    "status",
    "conclusion",
    "head_sha",
    "head_branch",
    "created_at",
    "run_started_at",
    "updated_at",
    "html_url",
    "workflow_id",
)


def _run_row(run: dict[str, Any]) -> dict[str, Any]:
    row = {k: run.get(k) for k in RUN_KEEP}
    row["pull_requests"] = [pr.get("number") for pr in run.get("pull_requests") or []]
    return row


def read_runs(client: Client, repo: str, window: Window) -> Section:
    """Latest attempt of every run created in the window, splitting past the 1,000 cap."""
    section = Section("runs")
    path = f"repos/{repo}/actions/runs"
    ranges = [(window.start, window.end)]
    seen: set[int] = set()
    while ranges:
        start, end = ranges.pop(0)
        created = f"{iso(start)}..{iso(end - timedelta(seconds=1))}"
        rows: list[dict[str, Any]] = []
        total = 0
        for page in range(1, RUNS_RESULT_CAP // PER_PAGE + 1):
            url = f"{path}?{urlencode({'created': created, 'per_page': PER_PAGE, 'page': page})}"
            try:
                response = client.get(url)
            except StopCollection as stop:
                section.outcome, section.detail = stop.outcome, stop.detail
                section.pages_missing.append(url)
                break
            section.http_status = response.status
            if _denied(response.status):
                section.outcome, section.detail = DENIED, _message(response)
                return section
            body = response.body if isinstance(response.body, dict) else {}
            page_rows = body.get("workflow_runs")
            if response.status != 200 or not isinstance(page_rows, list):
                section.outcome = ERROR
                section.detail = f"HTTP {response.status}: {_message(response)}"
                section.pages_missing.append(url)
                break
            total = int(body.get("total_count") or 0)
            if page == 1 and total > RUNS_RESULT_CAP and end - start > MIN_SPLIT:
                break
            section.pages_fetched += 1
            rows += page_rows
            if len(page_rows) < PER_PAGE:
                break
        if total > RUNS_RESULT_CAP and end - start > MIN_SPLIT and not rows:
            ranges[0:0] = list(split(start, end))
            continue
        if total > RUNS_RESULT_CAP and section.outcome == OK:
            section.outcome = TRUNCATED
            section.detail = f"{created}: {total} runs exceed the 1,000-result cap"
            section.pages_missing.append(created)
        for run in rows:
            run_id = int(run.get("id") or 0)
            if run_id and run_id not in seen and window.contains(run.get("created_at")):
                seen.add(run_id)
                section.items.append(_run_row(run))
        if section.outcome not in (OK, TRUNCATED):
            return section
    return section


def read_attempts_and_jobs(
    client: Client, repo: str, runs: list[dict[str, Any]], job_budget: int
) -> Section:
    """Earlier attempts and per-attempt jobs, newest runs first, within ``job_budget`` requests.

    Identity is ``(run_id, run_attempt)``: each attempt's jobs are read once from the
    attempt-scoped endpoint, so a rerun never double-counts the first attempt's jobs.
    """
    section = Section("attempts")
    spent = 0
    for run in sorted(runs, key=lambda r: str(r.get("created_at") or ""), reverse=True):
        attempts = int(run.get("run_attempt") or 1)
        for number in range(1, attempts + 1):
            if spent >= job_budget:
                section.outcome = BUDGET_EXHAUSTED
                section.detail = f"job budget {job_budget} requests spent"
                return section
            record: dict[str, Any] = {"run_id": run["id"], "run_attempt": number, "jobs": None}
            try:
                if number < attempts:
                    response = client.get(
                        f"repos/{repo}/actions/runs/{run['id']}/attempts/{number}"
                    )
                    spent += 1
                    if response.status == 200 and isinstance(response.body, dict):
                        record["run"] = _run_row(response.body)
                jobs_section = Section("jobs")
                jobs = list(
                    paginate(
                        client,
                        jobs_section,
                        f"repos/{repo}/actions/runs/{run['id']}/attempts/{number}/jobs",
                        {},
                        item_key="jobs",
                        max_pages=3,
                    )
                )
                spent += max(1, jobs_section.pages_fetched)
            except StopCollection as stop:
                section.outcome, section.detail = stop.outcome, stop.detail
                return section
            if jobs_section.outcome == OK:
                record["jobs"] = [
                    {
                        "id": job.get("id"),
                        "name": job.get("name"),
                        "status": job.get("status"),
                        "conclusion": job.get("conclusion"),
                        "created_at": job.get("created_at"),
                        "started_at": job.get("started_at"),
                        "completed_at": job.get("completed_at"),
                        "labels": job.get("labels") or [],
                        "runner_group_name": job.get("runner_group_name"),
                        "html_url": job.get("html_url"),
                    }
                    for job in jobs
                ]
            else:
                record["jobs_outcome"] = jobs_section.outcome
            section.items.append(record)
    return section


SECURITY_ENDPOINTS = {
    "code_scanning": "code-scanning/alerts",
    "dependabot": "dependabot/alerts",
    "secret_scanning": "secret-scanning/alerts",
}


def read_security(client: Client, repo: str) -> dict[str, Section]:
    out: dict[str, Section] = {}
    for name, endpoint in SECURITY_ENDPOINTS.items():
        section = Section(f"security:{name}")
        for alert in paginate(
            client,
            section,
            f"repos/{repo}/{endpoint}",
            {"state": "open"},
            max_pages=10,
            cursor=name == "dependabot",
        ):
            section.items.append(
                {
                    "number": alert.get("number"),
                    "severity": _severity(alert),
                    "html_url": alert.get("html_url"),
                }
            )
        out[name] = section
    return out


def _severity(alert: dict[str, Any]) -> str:
    rule = alert.get("rule") or {}
    advisory = alert.get("security_advisory") or {}
    return str(
        rule.get("security_severity_level")
        or rule.get("severity")
        or advisory.get("severity")
        or "unknown"
    )


def _before(stamp: str | None, moment: datetime) -> bool:
    parsed = parse_utc(stamp)
    return parsed is not None and parsed < moment


def collect_repo(
    client: Client,
    repo: str,
    window: Window,
    *,
    job_budget: int,
    security: bool = True,
) -> dict[str, Any]:
    """Every section for one repository; a failed section never hides the others."""
    meta = read_repo(client, repo)
    evidence: dict[str, Any] = {"repository": repo, "sections": {"meta": meta.to_dict()}}
    if meta.outcome != OK:
        evidence["access"] = meta.outcome
        return evidence
    evidence["access"] = OK
    info = meta.items[0]
    evidence["meta"] = info
    branch = str(info.get("default_branch") or "main")
    for section in (
        read_pulls(client, repo, window),
        read_commits(client, repo, branch, window),
        read_releases(client, repo, window),
    ):
        evidence["sections"][section.name] = section.to_dict()
        evidence[section.name] = section.items
    runs = read_runs(client, repo, window)
    evidence["sections"]["runs"] = runs.to_dict()
    latest: dict[str, int] = {}
    for run in runs.items:
        key = (
            str(run.get("conclusion") or run.get("status"))
            if run.get("status") == "completed"
            else str(run.get("status"))
        )
        latest[key] = latest.get(key, 0) + 1
    evidence["sections"]["runs"]["latest_attempt_by_outcome"] = dict(sorted(latest.items()))
    evidence["runs"] = runs.items
    if job_budget > 0 and runs.items:
        attempts = read_attempts_and_jobs(client, repo, runs.items, job_budget)
        evidence["sections"]["attempts"] = attempts.to_dict()
        evidence["attempts"] = attempts.items
    else:
        evidence["sections"]["attempts"] = Section(
            "attempts", NOT_COLLECTED, "job budget is 0" if job_budget <= 0 else "no runs"
        ).to_dict()
        evidence["attempts"] = []
    if security:
        for name, section in read_security(client, repo).items():
            evidence["sections"][f"security:{name}"] = section.to_dict()
            evidence[f"security:{name}"] = section.items
    return evidence
