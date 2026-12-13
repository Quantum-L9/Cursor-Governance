#!/usr/bin/env python3
"""Fail-closed, secret-safe SonarCloud issue snapshot fetcher (stdlib only).

Retrieves the complete issue set for a project's branch or pull request, plus the
distinct rule metadata, the quality gate, and headline measures, and writes a single
secret-free JSON snapshot (`sonarcloud-issues-before.json` by convention).

Read-only against SonarCloud: this never mutates issue or hotspot state.

Authentication: ``capability_bind.bind_first`` resolves SONAR_TOKEN (or
SONARCLOUD_TOKEN) in-process (already-present env, then the Infisical machine
profile ``~/.infisical/l9-machine.json`` over HTTP). The value is never
exported to ``os.environ``, never printed, and never written to the snapshot.
The Infisical CLI keyring and AWS are not bind paths. Without a bound token
the fetch is an unauthenticated public read and says so. Authorization
headers are redacted.

Sonar findings never block merge (that is the PR board's call); they are
work the remediator resolves fully when they exist.

Fail-closed: if pagination cannot retrieve every reported issue, the snapshot is marked
BLOCKED and the process exits non-zero rather than emitting a smaller-than-real set.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

# Local bind (Infisical machine profile over HTTP). The capability broker is retired.
_OPS_SECRETS = Path(__file__).resolve().parents[3] / "ops" / "secrets"
_OPS_LIB = Path(__file__).resolve().parents[3] / "ops" / "lib"
for _extra in (_OPS_SECRETS, _OPS_LIB):
    if str(_extra) not in sys.path:
        sys.path.insert(0, str(_extra))

from capability_bind import bind_first  # noqa: E402
from safe_https import https_exchange  # noqa: E402
from surface_trust import classify  # noqa: E402

TOKEN_ENV = ("SONAR_TOKEN", "SONARCLOUD_TOKEN")

_SONAR_HOSTS = frozenset({"sonarcloud.io"})
#: Tokens keyed by transport identity, never stored on the instance.
_TOKENS: dict[int, str | None] = {}

MEASURE_METRICS = [
    "bugs",
    "vulnerabilities",
    "code_smells",
    "security_hotspots",
    "coverage",
    "duplicated_lines_density",
    "reliability_rating",
    "security_rating",
    "sqale_rating",
]
PAGE_SIZE = 500
MAX_PAGES = 40  # 500 * 40 = 20000 issues; SonarCloud caps /issues/search near 10000


class DirectTransport:
    """HTTPS transport; bearer only when a token was already in the environment.

    The token never appears in ``repr``/``vars`` output and is never written
    to the snapshot. Surface trust is recorded for the receipt, not consulted
    to refuse a token the operator environment supplied.
    """

    def __init__(self, base_url: str, token: str | None, surface: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.surface_trust = classify(surface).trust_class
        # Kept off the instance dict so vars()/json.dumps cannot leak it.
        _TOKENS[id(self)] = token

    @property
    def authenticated(self) -> bool:
        return bool(_TOKENS.get(id(self)))

    def get(self, path: str, params: dict[str, str]) -> dict:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        request = urllib.request.Request(f"{self.base_url}{path}?{query}", method="GET")
        token = _TOKENS.get(id(self))
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        try:
            with https_exchange(
                request, timeout=45, allowed_hosts=_SONAR_HOSTS, label="SonarCloud URL"
            ) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            raise SystemExit(
                f"BLOCKED: SonarCloud {path} returned HTTP {exc.code}: {detail}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise SystemExit(f"BLOCKED: SonarCloud {path} request failed: {exc}") from exc


def build_transport(base_url: str, surface: str | None = None) -> DirectTransport:
    """Authenticated when bind_first finds a token, on any surface.

    The token may already be in the process environment, or capability_bind
    may resolve it from the Infisical machine profile (l9-machine.json over
    HTTP; the CLI keyring is not consulted). ops/secrets still refuses to
    export a value onto a model-controlled surface. Without a token the read
    is public and the receipt says ``authenticated: false``.
    """
    token = bind_first(*TOKEN_ENV)
    if not token:
        print(
            "sonar_fetch: no SONAR_TOKEN bound (env or Infisical machine profile); continuing "
            "UNAUTHENTICATED — private findings will be absent and the quality "
            "gate may be incomplete",
            file=sys.stderr,
        )
    return DirectTransport(base_url, token, surface)


def _validated_base_url(value: str) -> str:
    """Sanitize the base URL before any network use (S8703 / SSRF).

    Require HTTPS and an allow-listed SonarCloud host so a crafted --base-url cannot
    redirect requests (and any Authorization header) to an attacker-controlled or
    internal endpoint. A self-hosted SonarQube would extend this allow-list explicitly.
    """
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "https" or parsed.hostname != "sonarcloud.io":
        raise SystemExit("BLOCKED: --base-url must be https://sonarcloud.io")
    return value


def _validated_output(value: str) -> Path:
    """Sanitize the output path before any file write (S8707 / path traversal).

    Resolve the requested path and require it to stay within the current working
    directory, so a crafted --output cannot escape the working tree. The snapshot is a
    working-directory artifact (e.g. sonarcloud-issues-before.json), so this preserves
    the intended use while making arbitrary out-of-tree writes fail closed.
    """
    base = Path.cwd().resolve()
    resolved = (base / value).resolve()
    if resolved != base and base not in resolved.parents:
        raise SystemExit("BLOCKED: --output must stay within the working directory")
    return resolved


def _scope_params(branch: str | None, pull_request: str | None) -> dict[str, str]:
    if pull_request:
        return {"pullRequest": pull_request}
    if branch:
        return {"branch": branch}
    return {}


def fetch_issues(
    transport: DirectTransport,
    project: str,
    organization: str,
    scope: dict[str, str],
) -> dict:
    issues: list[dict] = []
    page = 1
    total = None
    while page <= MAX_PAGES:
        params = {
            "componentKeys": project,
            "organization": organization,
            "ps": str(PAGE_SIZE),
            "p": str(page),
            "additionalFields": "rules",
            **scope,
        }
        payload = transport.get("/issues/search", params)
        total = payload.get("total", 0)
        issues.extend(payload.get("issues", []))
        if len(issues) >= total or not payload.get("issues"):
            break
        page += 1
    complete = total is not None and len(issues) == total
    return {"issues": issues, "total": total, "retrieved": len(issues), "complete": complete}


def fetch_rules(transport: DirectTransport, rule_keys: list[str], organization: str) -> dict:
    rules: dict[str, dict] = {}
    for rule_key in sorted(set(rule_keys)):
        payload = transport.get("/rules/show", {"key": rule_key, "organization": organization})
        rule = payload.get("rule", {})
        rules[rule_key] = {
            "name": rule.get("name"),
            "lang": rule.get("lang"),
            "type": rule.get("type"),
            "severity": rule.get("severity"),
            "tags": rule.get("sysTags") or rule.get("tags"),
            "remediation": rule.get("remFnType"),
        }
    return rules


def _repo_from_remote(remote: str) -> str | None:
    """Return owner/name only when the remote host is exactly github.com."""
    text = remote.strip()
    if text.endswith(".git"):
        text = text[: -len(".git")]
    host = ""
    path = ""
    if text.startswith("git@") and ":" in text and "://" not in text:
        userhost, path = text.split(":", 1)
        host = userhost.rsplit("@", 1)[-1]
    else:
        parsed = urllib.parse.urlparse(text)
        host = parsed.hostname or ""
        path = parsed.path
    if host.lower() != "github.com":
        return None
    parts = [part for part in path.strip("/").split("/") if part]
    if len(parts) < 2:
        return None
    owner, name = parts[0], parts[1]
    if owner in {".", ".."} or name in {".", ".."}:
        return None
    return f"{owner}/{name}"


def _checkout_binding() -> tuple[str | None, str | None]:
    """Derive repository from the current checkout. HEAD is not analysis identity."""
    try:
        remote = subprocess.check_output(
            ["git", "remote", "get-url", "origin"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None, None
    return _repo_from_remote(remote), None


def _sha(value: object) -> str | None:
    text = str(value or "").strip()
    if re.fullmatch(r"[0-9a-f]{40}", text, re.IGNORECASE):
        return text.lower()
    return None


def _commit_sha(row: object) -> str | None:
    if not isinstance(row, dict):
        return None
    commit = row.get("commit")
    if isinstance(commit, dict):
        return _sha(commit.get("sha"))
    return None


def _analyzed_revision(
    transport: DirectTransport,
    project: str,
    organization: str,
    branch: str | None,
    pull_request: str | None,
) -> tuple[str | None, str | None]:
    """Return (analyzed commit, analysis marker) for the scope's latest analysis.

    SonarCloud contract (api/webservices/list, checked 2026-12-13):
    ``qualitygates/project_status`` carries no analysis id, so it cannot bind a
    revision. A pull request's analyzed commit is ``commit.sha`` on its
    ``project_pull_requests/list`` row, marked by ``analysisDate``.
    ``project_analyses/search`` takes no ``pullRequest`` parameter; for a branch
    its newest analysis carries ``revision``, marked by the analysis ``key``.
    Anything else is unbound: never the live checkout or pull-request head.
    """
    if pull_request:
        listed = transport.get(
            "/project_pull_requests/list",
            {"project": project, "organization": organization},
        )
        for row in listed.get("pullRequests") or []:
            if isinstance(row, dict) and str(row.get("key") or "") == str(pull_request):
                marker = str(row.get("analysisDate") or "") or None
                sha = _commit_sha(row)
                return (sha, marker) if sha and marker else (None, None)
        return None, None
    params = {"project": project, "organization": organization, "ps": "1"}
    if branch:
        params["branch"] = branch
    listed = transport.get("/project_analyses/search", params)
    analyses = [row for row in listed.get("analyses") or [] if isinstance(row, dict)]
    if not analyses:
        return None, None
    newest = analyses[0]
    sha = _sha(newest.get("revision"))
    marker = str(newest.get("key") or "") or None
    return (sha, marker) if sha and marker else (None, None)


def _stable_revision(
    before: tuple[str | None, str | None], after: tuple[str | None, str | None]
) -> str | None:
    """Bind only when the same analysis was current before and after the issue read.

    A new analysis landing between the two samples means the issues read may
    belong to either one, so the snapshot stays unbound and ingestion holds.
    """
    if before[0] and before[1] and before == after:
        return before[0]
    return None


def _scanned_head(
    repo: str | None,
    pull_request: str | None,
    explicit: str | None,
    analysis_revision: object,
) -> str | None:
    """Bind the snapshot to the revision the analysis describes."""
    revision = _sha(analysis_revision)
    if revision:
        if explicit and explicit.lower() != revision:
            raise SystemExit("BLOCKED: supplied head does not match the analyzed revision")
        return revision
    # A non-SHA analysis id is not the analyzed revision. Do not stamp the
    # live pull-request head onto findings from an earlier analysis.
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch a secret-free SonarCloud issue snapshot.")
    parser.add_argument("--project", required=True, help="sonar.projectKey")
    parser.add_argument("--organization", required=True, help="sonar.organization")
    parser.add_argument("--branch", help="analyzed branch (mutually exclusive with --pull-request)")
    parser.add_argument(
        "--pull-request", help="pull request number (mutually exclusive with --branch)"
    )
    parser.add_argument("--base-url", default="https://sonarcloud.io/api")
    parser.add_argument("--output", required=True)
    parser.add_argument("--github-repo", help="owner/name this snapshot is evidence for")
    parser.add_argument("--head-sha", help="live pull-request head this snapshot describes")
    args = parser.parse_args()

    if args.branch and args.pull_request:
        raise SystemExit("BLOCKED: pass only one of --branch / --pull-request")
    derived_repo, _derived_head = _checkout_binding()
    if not args.github_repo:
        args.github_repo = derived_repo

    # Sanitize both tainted CLI inputs before they reach a network or file-system sink.
    base_url = _validated_base_url(args.base_url)
    output_path = _validated_output(args.output)
    transport = build_transport(base_url)
    scope = _scope_params(args.branch, args.pull_request)

    analysis_before = _analyzed_revision(
        transport, args.project, args.organization, args.branch, args.pull_request
    )
    issues_result = fetch_issues(transport, args.project, args.organization, scope)
    rule_keys = [issue.get("rule", "") for issue in issues_result["issues"] if issue.get("rule")]
    rules = fetch_rules(transport, rule_keys, args.organization)

    gate = transport.get(
        "/qualitygates/project_status",
        {"projectKey": args.project, "organization": args.organization, **scope},
    )
    measures = transport.get(
        "/measures/component",
        {
            "component": args.project,
            "organization": args.organization,
            "metricKeys": ",".join(MEASURE_METRICS),
            **scope,
        },
    )

    # The quality gate carries no analysis id, and a per-issue `hash` is a line
    # hash: neither binds a revision. Bind only to an analysis that stayed current
    # across the whole read.
    analysis_after = _analyzed_revision(
        transport, args.project, args.organization, args.branch, args.pull_request
    )
    analyzed = _stable_revision(analysis_before, analysis_after)
    args.head_sha = _scanned_head(args.github_repo, args.pull_request, args.head_sha, analyzed)
    snapshot = {
        "schema_version": "sonarcloud-snapshot-1.0",
        "status": "COMPLETE" if issues_result["complete"] else "BLOCKED",
        "api_metadata": {
            "base_url": base_url,
            "endpoints": [
                "/issues/search",
                "/rules/show",
                "/qualitygates/project_status",
                "/measures/component",
                "/project_pull_requests/list",
                "/project_analyses/search",
            ],
            "authenticated": transport.authenticated,
            "authorization_header": "REDACTED" if transport.authenticated else None,
            "fetched_at": datetime.now(tz=UTC).isoformat(),
            "request_scope": scope or {"scope": "main-analysis"},
            "pagination": {
                "page_size": PAGE_SIZE,
                "total": issues_result["total"],
                "retrieved": issues_result["retrieved"],
            },
        },
        "project": args.project,
        "organization": args.organization,
        "branch_or_pull_request": scope or {"scope": "main-analysis"},
        "repository": args.github_repo,
        "pull_request": args.pull_request,
        "head_sha": args.head_sha,
        "analysis_revision": analyzed,
        "quality_gate": gate.get("projectStatus"),
        "measures": measures.get("component", {}).get("measures", []),
        "rules": rules,
        "issues": issues_result["issues"],
    }
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(
        f"snapshot: {output_path} status={snapshot['status']} "
        f"issues={issues_result['retrieved']}/{issues_result['total']} "
        f"rules={len(rules)} authenticated={transport.authenticated}"
    )
    if not issues_result["complete"]:
        print("BLOCKED: incomplete pagination — retrieved count does not equal API total")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
