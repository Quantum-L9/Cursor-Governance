"""Sonar snapshots bind only to the revision SonarCloud actually analyzed.

SonarCloud contract (api/webservices/list, 2026-12-13): qualitygates/project_status
carries no analysis id; project_pull_requests/list rows carry commit.sha and
analysisDate; project_analyses/search takes no pullRequest parameter and lists the
newest analysis first with its revision. The live pull-request head is never the
analyzed revision, and a new analysis landing mid-read leaves the snapshot unbound.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sonar_fetch  # noqa: E402

A = "a" * 40
B = "b" * 40


class FakeTransport:
    def __init__(self, responses: dict[str, list[dict[str, Any]]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((path, params))
        queue = self.responses[path]
        return queue.pop(0) if len(queue) > 1 else queue[0]


def _pr_row(sha: str, date: str, key: str = "7") -> dict[str, Any]:
    return {"key": key, "commit": {"sha": sha}, "analysisDate": date}


def test_pull_request_binds_to_listed_analyzed_commit() -> None:
    t = FakeTransport({"/project_pull_requests/list": [{"pullRequests": [_pr_row(A, "d1")]}]})
    assert sonar_fetch._analyzed_revision(t, "p", "o", None, "7") == (A, "d1")


def test_pull_request_without_row_or_sha_is_unbound() -> None:
    missing = FakeTransport(
        {"/project_pull_requests/list": [{"pullRequests": [_pr_row(A, "d1", "8")]}]}
    )
    assert sonar_fetch._analyzed_revision(missing, "p", "o", None, "7") == (None, None)
    placeholder = FakeTransport(
        {"/project_pull_requests/list": [{"pullRequests": [_pr_row("P1A5Axms", "d1")]}]}
    )
    assert sonar_fetch._analyzed_revision(placeholder, "p", "o", None, "7") == (None, None)


def test_pull_request_scope_never_queries_analyses_by_pull_request() -> None:
    t = FakeTransport({"/project_pull_requests/list": [{"pullRequests": [_pr_row(A, "d1")]}]})
    sonar_fetch._analyzed_revision(t, "p", "o", None, "7")
    assert [path for path, _ in t.calls] == ["/project_pull_requests/list"]


def test_branch_binds_to_newest_analysis_revision() -> None:
    t = FakeTransport(
        {
            "/project_analyses/search": [
                {"analyses": [{"key": "A2", "revision": B}, {"key": "A1", "revision": A}]}
            ]
        }
    )
    assert sonar_fetch._analyzed_revision(t, "p", "o", "main", None) == (B, "A2")
    assert t.calls[0][1]["branch"] == "main"


def test_branch_newest_analysis_without_revision_is_unbound() -> None:
    t = FakeTransport(
        {"/project_analyses/search": [{"analyses": [{"key": "A2"}, {"key": "A1", "revision": A}]}]}
    )
    assert sonar_fetch._analyzed_revision(t, "p", "o", "main", None) == (None, None)


def test_stable_revision_requires_same_analysis_across_read() -> None:
    assert sonar_fetch._stable_revision((A, "d1"), (A, "d1")) == A
    # A re-analysis of the same commit or a new commit mid-read: unbound.
    assert sonar_fetch._stable_revision((A, "d1"), (A, "d2")) is None
    assert sonar_fetch._stable_revision((A, "d1"), (B, "d2")) is None
    assert sonar_fetch._stable_revision((None, None), (None, None)) is None


def test_scanned_head_refuses_a_mismatched_supplied_head() -> None:
    assert sonar_fetch._scanned_head("o/r", "7", A, A) == A
    assert sonar_fetch._scanned_head("o/r", "7", A, None) is None
    try:
        sonar_fetch._scanned_head("o/r", "7", B, A)
    except SystemExit as exc:
        assert "does not match the analyzed revision" in str(exc)
    else:  # pragma: no cover - the assertion is the failure
        raise AssertionError("mismatched supplied head was accepted")


def test_codeql_snapshot_binds_to_the_analyzed_commit() -> None:
    """Codex P2 on #2107: a supplied head must not override the analyzed commit."""
    import codeql_fetch

    assert codeql_fetch._analyzed_head({"commit_sha": A.upper()}, None) == A
    assert codeql_fetch._analyzed_head({"commit_sha": A}, A) == A
    assert codeql_fetch._analyzed_head(None, B) is None
    assert codeql_fetch._analyzed_head({"commit_sha": "short"}, None) is None
    try:
        codeql_fetch._analyzed_head({"commit_sha": A}, B)
    except SystemExit as exc:
        assert "does not match the analyzed CodeQL commit" in str(exc)
    else:  # pragma: no cover - the assertion is the failure
        raise AssertionError("a supplied head overrode the analyzed commit")
