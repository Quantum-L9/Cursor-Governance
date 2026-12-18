#!/usr/bin/env python3
"""Unified PR signal snapshot. Stdlib only.

Replaces the gh-cookbook half of signal-ingestion.md. Fetches CI, reviews,
inline comments, issue comments, and unresolved review threads, then
normalizes optional scanner snapshots. Does not invent disposition, board,
HUMAN, or FALSE_POSITIVE.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn

from protocol import (
    VERIFY_COMMAND,
    discover_gate_registry,
    edit_axis,
    is_code_review_agent,
    ledger_source,
    merge_findings,
    normalize_audit_findings,
    normalize_scanner_findings,
    reviewer_class,
    severity_hint,
)
from protocol import rest_only as _rest_only
from protocol import validated_output as _validated_output

GH_TIMEOUT_SEC = 30
_FINDING_THREADS = (
    Path(__file__).resolve().parents[2] / "l9-pr-audit" / "scripts" / "finding_threads.py"
)


def _load_finding_threads() -> Any:
    """The audit skill's finding-thread module: the one owner of the marker and body format.

    Loaded by path (the skill directory is not a package) and without bytecode, because the
    audit pack's self-test refuses ``__pycache__`` residue in its tree.
    """
    name = "_l9_pr_audit_finding_threads"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _FINDING_THREADS)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {_FINDING_THREADS}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    finally:
        sys.dont_write_bytecode = previous
    return module


_finding_threads = _load_finding_threads()
AUDIT_MARKER = _finding_threads.MARKER
THREADS_QUERY = """
query($owner: String!, $repo: String!, $pr: Int!, $cursor: String) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $pr) {
      reviewThreads(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          isResolved
          comments(first: 20) {
            pageInfo { hasNextPage endCursor }
            nodes {
              id
              databaseId
              body
              path
              line
              author { login }
            }
          }
        }
      }
    }
  }
}
"""


def _fail(msg: str) -> NoReturn:
    print(f"FAIL: {msg}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def _run_gh(argv: list[str], *, input_text: str | None = None) -> str:
    try:
        proc = subprocess.run(  # noqa: S603
            argv,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SEC,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        _fail(f"gh timed out after {GH_TIMEOUT_SEC}s: {' '.join(argv[:6])}: {exc}")
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()[-800:]
        _fail(f"gh exit {proc.returncode}: {' '.join(argv[:6])}: {err}")
    return proc.stdout


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        _fail(f"unreadable {path}: {exc}")


def _fixture(root: Path | None, name: str, default: Any) -> Any:
    if root is None:
        return default
    path = root / name
    if not path.is_file():
        return default
    return _load_json(path)


def _login(obj: dict[str, Any] | None) -> str:
    if not isinstance(obj, dict):
        return ""
    user = obj.get("user") or obj.get("author") or {}
    if isinstance(user, dict):
        return str(user.get("login") or "")
    return str(user or "")


def _annotate(finding: dict[str, Any], required: set[str]) -> dict[str, Any]:
    finding["reviewer_class"] = reviewer_class(str(finding.get("author") or ""))
    finding["ownership_hint"] = edit_axis(finding.get("file"))
    finding["severity_hint"] = severity_hint(finding, required)
    finding.setdefault("local_verify_command", VERIFY_COMMAND)
    return finding


def _stable_id(kind: str, *candidates: Any, fallback: dict[str, Any] | None = None) -> str:
    for value in candidates:
        if value not in (None, ""):
            return f"{kind}-{value}"
    blob = json.dumps(fallback or {}, sort_keys=True, default=str)
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
    return f"{kind}-h{digest}"


def _from_review(item: dict[str, Any], index: int) -> dict[str, Any]:
    login = _login(item)
    body = str(item.get("body") or "")
    return {
        "id": _stable_id(
            "review",
            item.get("id"),
            item.get("databaseId"),
            fallback={"author": login, "body": body, "state": item.get("state")},
        ),
        "source": ledger_source(author=login, kind="review"),
        "surface": "general",
        "author": login,
        "file": None,
        "line": None,
        "message": body.splitlines()[0][:240] if body else login,
        "gate": None,
        "raw": body,
        "thread_id": item.get("id"),
        "severity_label": None,
    }


def _with_audit_finding(record: dict[str, Any], body: str) -> dict[str, Any]:
    """Add ``audit_finding`` when the body carries the l9-pr-audit marker; else leave it out.

    ``stale_head`` starts as None: the PR head is not known here, and a finding is never
    assumed current. ``_bind_audit_head`` sets it once the head is known.
    """
    if not AUDIT_MARKER.search(body):
        return record
    parsed = _finding_threads.parse_finding_body(body)
    if parsed is None:
        return record
    parsed["stale_head"] = None
    record["audit_finding"] = parsed
    return record


def _bind_audit_head(record: dict[str, Any], head_sha: str) -> dict[str, Any]:
    """Set ``audit_finding.stale_head``: true when the marker's head is not the PR head.

    The marker may carry an abbreviated head, so the PR head is matched by prefix. With no
    PR head the value stays None.
    """
    found = record.get("audit_finding")
    if isinstance(found, dict) and head_sha:
        found["stale_head"] = not head_sha.startswith(str(found["head"]))
    return record


def _from_inline(item: dict[str, Any], index: int) -> dict[str, Any]:
    login = _login(item)
    body = str(item.get("body") or "")
    record = {
        "id": _stable_id(
            "inline",
            item.get("id"),
            item.get("databaseId"),
            fallback={
                "author": login,
                "path": item.get("path"),
                "line": item.get("line") or item.get("original_line"),
                "body": body,
            },
        ),
        "source": ledger_source(author=login, kind="review"),
        "surface": "inline",
        "author": login,
        "file": item.get("path"),
        "line": item.get("line") or item.get("original_line"),
        "message": body.splitlines()[0][:240] if body else login,
        "gate": None,
        "raw": body,
        "thread_id": item.get("id"),
        "comment_id": item.get("databaseId") or item.get("id"),
        "severity_label": _severity_label(body),
    }
    return _with_audit_finding(record, body)


def _severity_label(body: str) -> str | None:
    lowered = body.lower()
    for label in ("error", "warning", "note"):
        if f"**{label}**" in lowered or f"`{label}`" in lowered or f"{label}:" in lowered:
            return label
    return None


_WAIT_STATUSES = frozenset({"queued", "in_progress", "pending", "waiting", "requested", "expected"})
_IGNORED_CONCLUSIONS = frozenset(
    {"success", "skipped", "neutral", "stale", "cancelled", "unavailable", "superseded"}
)


def _from_check(item: dict[str, Any], index: int) -> dict[str, Any] | None:
    status = str(item.get("status") or "").lower()
    conclusion = str(item.get("conclusion") or item.get("state") or "").lower()
    if status in _WAIT_STATUSES or conclusion in _WAIT_STATUSES:
        return None
    if conclusion in _IGNORED_CONCLUSIONS:
        return None
    if not conclusion and status in {"completed", ""}:
        return None
    name = str(item.get("name") or item.get("context") or f"check-{index}")
    message = str(item.get("output") or item.get("description") or conclusion or name)
    return {
        "id": _stable_id(
            "ci",
            item.get("id"),
            fallback={"name": name, "conclusion": conclusion, "status": status},
        ),
        "source": "ci",
        "surface": "check",
        "author": "github-actions",
        "file": item.get("path") or item.get("file"),
        "line": item.get("line"),
        "message": message.splitlines()[0][:240],
        "gate": name,
        "raw": message,
        "thread_id": None,
    }


def _from_thread(node: dict[str, Any], index: int) -> dict[str, Any] | None:
    if node.get("isResolved") is True:
        return None
    comments = ((node.get("comments") or {}).get("nodes")) or []
    first = comments[0] if comments else {}
    login = _login(first) if first else ""
    body = str(first.get("body") or "")
    record = {
        "id": _stable_id(
            "thread",
            node.get("id"),
            node.get("comment_id") or first.get("databaseId"),
            fallback={"path": first.get("path"), "line": first.get("line"), "body": body},
        ),
        "source": ledger_source(author=login, kind="review"),
        "surface": "inline" if first.get("path") else "general",
        "author": login,
        "file": first.get("path"),
        "line": first.get("line"),
        "message": body.splitlines()[0][:240] if body else login,
        "gate": None,
        "raw": body,
        "thread_id": node.get("id"),
        # REST surfaces have no node id; reply_threads.py addresses the thread by
        # its first comment instead. Carry both so a ledger is portable — but the
        # REST key is the comment's *databaseId*, never its GraphQL node id.
        # `id` here is `PRRC_…`, which int() rejects, so storing it would make a
        # GraphQL-built ledger look REST-portable and fail on the REST surface.
        "comment_id": node.get("comment_id") or first.get("databaseId"),
        "severity_label": _severity_label(body),
    }
    return _with_audit_finding(record, body)


def _rest_thread_nodes(owner: str, repo: str, pr: int) -> list[dict[str, Any]]:
    """THREADS_QUERY's node shape, rebuilt from REST for GraphQL-less surfaces.

    `ccr/review_threads` supplies the grouping and resolved state but no bodies
    or authors, and no GraphQL node id — so `id` is None here and `comment_id`
    carries the addressable key instead. Bodies come from the native review
    comments route. `_login` already reads either `user` or `author`, so REST
    comment objects need no reshaping.
    """
    threads = _gh_json(f"repos/{owner}/{repo}/pulls/{pr}/ccr/review_threads")
    if not isinstance(threads, list):
        _fail(f"ccr/review_threads returned {type(threads).__name__}, expected list")
    comments = _gh_json(f"repos/{owner}/{repo}/pulls/{pr}/comments")
    by_id = {c["id"]: c for c in comments if isinstance(c, dict) and c.get("id") is not None}

    nodes: list[dict[str, Any]] = []
    for thread in threads:
        if not isinstance(thread, dict):
            continue
        ids = [cid for cid in (thread.get("comment_ids") or []) if cid in by_id]
        if not ids:
            # A thread whose comments the REST route did not return is not
            # silently dropped: without a body there is nothing to disposition.
            _fail(
                f"thread on {thread.get('path')}:{thread.get('line')} has no "
                f"retrievable comments (ids={thread.get('comment_ids')})"
            )
        nodes.append(
            {
                "id": None,
                "comment_id": ids[0],
                "isResolved": bool(thread.get("resolved")),
                "comments": {"nodes": [by_id[cid] for cid in ids]},
            }
        )
    return nodes


def _paginate_threads(owner: str, repo: str, pr: int) -> list[dict[str, Any]]:
    if _rest_only():
        return _rest_thread_nodes(owner, repo, pr)
    nodes: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        payload = {
            "query": THREADS_QUERY,
            "variables": {"owner": owner, "repo": repo, "pr": pr, "cursor": cursor},
        }
        data = json.loads(
            _run_gh(["gh", "api", "graphql", "--input", "-"], input_text=json.dumps(payload))
        )
        errors = data.get("errors")
        if errors:
            _fail(f"graphql errors: {json.dumps(errors)[:800]}")
        block = (((data.get("data") or {}).get("repository") or {}).get("pullRequest") or {}).get(
            "reviewThreads"
        ) or {}
        nodes.extend(block.get("nodes") or [])
        page = block.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            break
        cursor = page.get("endCursor")
        if not cursor:
            _fail("reviewThreads pagination stalled (hasNextPage without cursor)")
    return nodes


def _gh_json(path: str) -> Any:
    """Parse every --paginate page. gh concatenates documents; --slurp arrays them."""
    raw = _run_gh(["gh", "api", "--paginate", "--slurp", path])
    pages = json.loads(raw or "[]")
    if not isinstance(pages, list):
        return pages
    if not pages:
        return []
    if all(isinstance(page, list) for page in pages):
        out: list[Any] = []
        for page in pages:
            out.extend(page)
        return out
    if all(isinstance(page, dict) and "check_runs" in page for page in pages):
        runs: list[Any] = []
        for page in pages:
            runs.extend(page.get("check_runs") or [])
        return runs
    if len(pages) == 1:
        return pages[0]
    return pages


def flatten_check_runs(payload: Any) -> list[Any]:
    """Flatten every check-run page, including later object pages."""
    if isinstance(payload, dict):
        return list(payload.get("check_runs") or [])
    if not isinstance(payload, list):
        return []
    if payload and all(isinstance(page, dict) and "check_runs" in page for page in payload):
        runs: list[Any] = []
        for page in payload:
            runs.extend(page.get("check_runs") or [])
        return runs
    return list(payload)


def _already_ingested(findings: list[dict[str, Any]], candidate: dict[str, Any]) -> bool:
    """Duplicate only when the native identity already exists.

    Distinct findings that share a file and line stay separate.
    """
    cid = candidate.get("id")
    comment_id = candidate.get("comment_id")
    thread_id = candidate.get("thread_id")
    for item in findings:
        if cid and item.get("id") == cid:
            return True
        if comment_id not in (None, "") and item.get("comment_id") == comment_id:
            return True
        if (
            thread_id not in (None, "")
            and item.get("thread_id") == thread_id
            and item.get("source") == candidate.get("source")
        ):
            return True
    return False


def sonar_snapshot_binding_error(
    snapshot: Any,
    pr: int,
    *,
    require_binding: bool,
) -> str | None:
    """Explain why a Sonar snapshot is not evidence for ``pr``; None when it binds.

    ``sonar_fetch.py`` records the analysis scope it was asked for under
    ``branch_or_pull_request`` (``{"pullRequest": N}``, ``{"branch": ...}`` or
    ``{"scope": "main-analysis"}``); ``analysis_revision`` is a Sonar analysis
    id, not a git SHA, so the pull-request scope is the only field that can bind
    a snapshot to the PR under census. File presence is not evidence identity.
    """
    if not isinstance(snapshot, dict):
        return "snapshot is not an object"
    scope = snapshot.get("branch_or_pull_request")
    if not isinstance(scope, dict) or not scope:
        return (
            "snapshot carries no branch_or_pull_request binding; it is unbound"
            if require_binding
            else None
        )
    bound_pr = scope.get("pullRequest")
    if bound_pr is None:
        described = ", ".join(f"{key}={value}" for key, value in sorted(scope.items()))
        return f"snapshot is scoped to {described}, not to pullRequest={pr}"
    if str(bound_pr).strip() != str(pr):
        return f"snapshot is bound to pullRequest={bound_pr}, not to pullRequest={pr}"
    return None


def resolve_sonar_snapshot(
    cwd: Path,
    fixture_dir: Path | None,
    explicit: str | None,
    *,
    pr: int,
) -> Path | None:
    """Attach Sonar whenever sonar-project.properties exists. --sonar stays optional.

    ``--sonar`` is the operator's explicit assertion and is returned unchecked.
    Auto-selected candidates must prove they describe ``pr``: a worktree-retained
    ``sonarcloud-issues-before.json`` (from another PR or an earlier run) is
    rejected unless ``branch_or_pull_request.pullRequest`` names this PR, and an
    unbound one is rejected too. A ``--fixture-dir`` snapshot is an explicit
    offline payload for this invocation, so it is rejected only when it names a
    different scope outright.
    """
    if explicit:
        return Path(explicit)
    if not (cwd / "sonar-project.properties").is_file():
        return None
    candidates: list[tuple[Path, bool]] = []
    if fixture_dir is not None:
        candidates.extend(
            [(fixture_dir / "sonar.json", False), (fixture_dir / "sonarcloud.json", False)]
        )
    candidates.extend(
        [
            (cwd / "sonarcloud-issues-before.json", True),
            (cwd / ".l9" / "pr" / "sonarcloud-issues-before.json", True),
        ]
    )
    rejected: list[str] = []
    for path, require_binding in candidates:
        if not path.is_file():
            continue
        error = sonar_snapshot_binding_error(_load_json(path), pr, require_binding=require_binding)
        if error is None:
            return path
        rejected.append(f"{path}: {error}")
        print(
            f"ingest_signals: rejected Sonar snapshot {path} for pullRequest={pr}: {error}",
            file=sys.stderr,
            flush=True,
        )
    detail = ("; rejected " + "; ".join(rejected)) if rejected else ""
    _fail(
        "sonar-project.properties exists; complete census requires a Sonar snapshot "
        f"bound to pullRequest={pr} (--sonar, or sonarcloud-issues-before.json / fixture "
        f"sonar.json fetched with `sonar_fetch.py --pull-request {pr}`){detail}"
    )
    return None


def scanner_binding_error(
    snapshot: dict[str, Any],
    *,
    repo: str,
    pr: int,
    head_sha: str,
    source: str,
) -> str | None:
    """Reject scanner evidence that is not bound to repo, PR, and live head."""
    bound_repo = snapshot.get("repository") or snapshot.get("repo") or snapshot.get("github_repo")
    if isinstance(bound_repo, dict):
        bound_repo = bound_repo.get("full_name") or bound_repo.get("name")
    if bound_repo:
        text = str(bound_repo).removeprefix("https://github.com/").rstrip("/")
        names = {repo, repo.split("/", 1)[-1]}
        if text not in names:
            local_debt = source == "debt" and (text.startswith("/") or text.startswith("."))
            if not local_debt:
                return f"{source} snapshot repository {text} does not match {repo}"
    else:
        return f"{source} snapshot is not bound to repository {repo}"

    scope = snapshot.get("branch_or_pull_request")
    scope_pr = scope.get("pullRequest") if isinstance(scope, dict) else None
    bound_pr = (
        snapshot.get("pull_request")
        or snapshot.get("pr")
        or snapshot.get("pullRequest")
        or scope_pr
    )
    if bound_pr is None:
        ref = str(snapshot.get("ref") or "")
        match = re.search(r"refs/pull/(\d+)/", ref)
        if match:
            bound_pr = match.group(1)
    if bound_pr is None:
        return f"{source} snapshot is not bound to pull request {pr}"
    if str(bound_pr).strip() != str(pr):
        return f"{source} snapshot is bound to pull request {bound_pr}, not {pr}"

    analysis = (
        snapshot.get("latest_analysis") if isinstance(snapshot.get("latest_analysis"), dict) else {}
    )
    bound_head = (
        snapshot.get("head_sha")
        or snapshot.get("analyzed_commit_sha")
        or snapshot.get("commit_sha")
        or snapshot.get("sha")
        or analysis.get("commit_sha")
    )
    if not bound_head:
        return f"{source} snapshot is not bound to live head {head_sha}"
    if str(bound_head) != str(head_sha):
        return f"{source} snapshot head {bound_head} does not match live head {head_sha}"
    return None


def collect(
    *,
    owner: str,
    repo: str,
    pr: int,
    required_checks: set[str],
    fixture_dir: Path | None,
    cwd: Path,
    scanners: dict[str, Path],
    audit: Path | None = None,
) -> dict[str, Any]:
    if fixture_dir is None:
        pr_doc = _gh_json(f"repos/{owner}/{repo}/pulls/{pr}")
        reviews = _gh_json(f"repos/{owner}/{repo}/pulls/{pr}/reviews")
        comments = _gh_json(f"repos/{owner}/{repo}/pulls/{pr}/comments")
        issue_comments = _gh_json(f"repos/{owner}/{repo}/issues/{pr}/comments")
        head_sha = str((pr_doc.get("head") or {}).get("sha") or "")
        if not head_sha:
            _fail("PR head SHA missing")
        checks = flatten_check_runs(_gh_json(f"repos/{owner}/{repo}/commits/{head_sha}/check-runs"))
        threads = _paginate_threads(owner, repo, pr)
    else:
        pr_doc = _fixture(fixture_dir, "pr.json", {})
        reviews = _fixture(fixture_dir, "reviews.json", [])
        comments = _fixture(fixture_dir, "comments.json", [])
        issue_comments = _fixture(fixture_dir, "issue_comments.json", [])
        checks = flatten_check_runs(_fixture(fixture_dir, "checks.json", []))
        threads_doc = _fixture(fixture_dir, "threads.json", {"nodes": []})
        threads = threads_doc.get("nodes") if isinstance(threads_doc, dict) else threads_doc
        head_sha = str(
            pr_doc.get("head_sha")
            or pr_doc.get("headRefOid")
            or (pr_doc.get("head") or {}).get("sha")
            or ""
        )

    findings: list[dict[str, Any]] = []
    waiting_checks: list[str] = []
    unresolved_checks: list[str] = []
    for index, item in enumerate(checks or [], start=1):
        if isinstance(item, dict):
            status = str(item.get("status") or "").lower()
            conclusion = str(item.get("conclusion") or item.get("state") or "").lower()
            name = str(item.get("name") or item.get("context") or f"check-{index}")
            if status in _WAIT_STATUSES or conclusion in _WAIT_STATUSES:
                waiting_checks.append(name)
                continue
            if conclusion in {"cancelled", "unavailable", "superseded"}:
                unresolved_checks.append(name)
                continue
            built = _from_check(item, index)
            if built:
                findings.append(_annotate(built, required_checks))
    for index, node in enumerate(threads or [], start=1):
        if isinstance(node, dict):
            built = _from_thread(node, index)
            if built:
                findings.append(_annotate(_bind_audit_head(built, head_sha), required_checks))
    for index, item in enumerate(reviews or [], start=1):
        if not isinstance(item, dict):
            continue
        state = str(item.get("state") or "").upper()
        login = _login(item)
        body = str(item.get("body") or "").strip()
        keep = state == "CHANGES_REQUESTED" or is_code_review_agent(login) or bool(body)
        if not keep:
            continue
        built = _annotate(_from_review(item, index), required_checks)
        if not _already_ingested(findings, built):
            findings.append(built)
    for index, item in enumerate(comments or [], start=1):
        if not isinstance(item, dict):
            continue
        # A reply inside a thread already in the ledger is part of that thread's
        # obligation, not a new finding. Once same-line findings stopped
        # collapsing (F-003), replies such as the author's own "Fixed in …"
        # surfaced as standalone findings to disposition.
        parent = item.get("in_reply_to_id")
        if parent not in (None, "") and _already_ingested(findings, {"comment_id": parent}):
            continue
        built = _annotate(_bind_audit_head(_from_inline(item, index), head_sha), required_checks)
        if not _already_ingested(findings, built):
            findings.append(built)
    for index, item in enumerate(issue_comments or [], start=1):
        if not isinstance(item, dict):
            continue
        built = _annotate(_from_review(item, 1000 + index), required_checks)
        if not _already_ingested(findings, built):
            findings.append(built)

    repo_name = f"{owner}/{repo}"
    for source, path in scanners.items():
        snapshot = _load_json(path)
        if not isinstance(snapshot, dict):
            _fail(f"{source} snapshot is not an object")
        if str(snapshot.get("status") or "").upper() == "BLOCKED":
            _fail(f"{source} snapshot status=BLOCKED (incomplete pagination)")
        bind_error = scanner_binding_error(
            snapshot, repo=repo_name, pr=pr, head_sha=head_sha, source=source
        )
        if bind_error:
            _fail(bind_error)
        findings.extend(normalize_scanner_findings(source, snapshot))

    if audit is not None:
        packet = _load_json(audit)
        if not isinstance(packet, dict):
            _fail("audit handoff is not an object")
        if str(packet.get("schema_version") or "") != "l9.pr-audit.remediation-handoff.v2.0":
            _fail("audit handoff schema is not supported")
        findings.extend(normalize_audit_findings(packet, pr, head_sha=head_sha))

    cra_before_merge = [
        item for item in findings if item.get("reviewer_class") == "code_review_agent"
    ]
    pre_merge = list(findings)
    findings = merge_findings(findings)
    cra_seen = {
        _login(item)
        for bucket in (reviews, comments, issue_comments)
        for item in (bucket or [])
        if isinstance(item, dict) and is_code_review_agent(_login(item))
    }
    cra_findings = [item for item in findings if item.get("reviewer_class") == "code_review_agent"]
    unresolved = [
        node
        for node in (threads or [])
        if isinstance(node, dict) and node.get("isResolved") is not True
    ]
    ledger_key, node_key = ("comment_id", "comment_id") if _rest_only() else ("thread_id", "id")
    missing_identity = [node for node in unresolved if not node.get(node_key)]
    partial_comments = any(
        bool(((node.get("comments") or {}).get("pageInfo") or {}).get("hasNextPage"))
        for node in unresolved
        if isinstance(node, dict)
    )
    final_ids = {str(item.get("id")) for item in findings if item.get("id")}
    pre_ids = {str(item.get("id")) for item in pre_merge if item.get("id")}
    identities_survived = pre_ids <= final_ids or all(
        any(
            item.get("id") == prior.get("id")
            or (prior.get("thread_id") and item.get("thread_id") == prior.get("thread_id"))
            or (
                prior.get("comment_id") not in (None, "")
                and item.get("comment_id") == prior.get("comment_id")
            )
            for item in findings
        )
        for prior in pre_merge
        if prior.get("id")
    )
    captured = (
        not missing_identity
        and not partial_comments
        and identities_survived
        and all(
            any(item.get(ledger_key) == node.get(node_key) for item in findings)
            for node in unresolved
            if node.get(node_key)
        )
    )
    completeness = {
        "makefile_verbs": True,
        "cra_logins_present": sorted(cra_seen),
        "cra_comment_logins": len(cra_seen),
        "cra_findings": len(cra_findings),
        "cra_comments_ingested": (not cra_seen) or bool(cra_before_merge),
        "unresolved_threads": len(unresolved),
        "waiting_checks": waiting_checks,
        "unresolved_checks": unresolved_checks,
        "unresolved_threads_captured": captured,
        "final_identities_survived": identities_survived,
    }
    return {
        "schema_version": "pr-signals-1.0",
        "pr": f"{owner}/{repo}#{pr}",
        "head_sha": head_sha,
        "ingested_at": datetime.now(tz=UTC).isoformat(),
        "gate_registry": discover_gate_registry(cwd),
        "required_checks": sorted(required_checks),
        "findings": findings,
        "completeness": completeness,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest a unified PR finding snapshot.")
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--required-checks",
        default="",
        help="comma-separated required check names",
    )
    parser.add_argument("--fixture-dir", help="offline GitHub payloads; skips gh")
    parser.add_argument("--sonar")
    parser.add_argument("--semgrep")
    parser.add_argument("--codeql")
    parser.add_argument("--debt")
    parser.add_argument("--audit", help="same-head remediation-handoff.json")
    args = parser.parse_args(argv)

    if "/" not in args.repo:
        _fail("--repo must be owner/name")
    owner, name = args.repo.split("/", 1)
    required = {item.strip() for item in args.required_checks.split(",") if item.strip()}
    fixture_dir = Path(args.fixture_dir) if args.fixture_dir else None
    if fixture_dir and not fixture_dir.is_dir():
        _fail(f"fixture-dir missing: {fixture_dir}")
    sonar_path = resolve_sonar_snapshot(Path.cwd(), fixture_dir, args.sonar, pr=args.pr)
    scanners = {
        key: Path(value)
        for key, value in (
            ("sonar", str(sonar_path) if sonar_path else None),
            ("semgrep", args.semgrep),
            ("codeql", args.codeql),
            ("debt", args.debt),
        )
        if value
    }
    for path in scanners.values():
        if not path.is_file():
            _fail(f"scanner snapshot missing: {path}")
    audit_path = Path(args.audit) if args.audit else None
    if audit_path is not None and not audit_path.is_file():
        _fail(f"audit handoff missing: {audit_path}")

    output = _validated_output(args.output)
    snapshot = collect(
        owner=owner,
        repo=name,
        pr=args.pr,
        required_checks=required,
        fixture_dir=fixture_dir,
        cwd=Path.cwd(),
        scanners=scanners,
        audit=audit_path,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    complete = snapshot["completeness"]
    if not complete["cra_comments_ingested"]:
        _fail("CRA comments present on the PR were not ingested")
    if not complete["unresolved_threads_captured"]:
        _fail(
            "unresolved review threads were collapsed before "
            f"{'comment_id' if _rest_only() else 'thread_id'} capture"
        )
    print(
        f"snapshot: {output} findings={len(snapshot['findings'])} "
        f"cra={complete['cra_findings']} threads={complete['unresolved_threads']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
