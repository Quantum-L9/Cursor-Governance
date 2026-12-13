"""REST thread discovery for ingest_signals on GraphQL-less surfaces.

`_paginate_threads` reached `gh api graphql` for the reviewThreads query, so on
a Claude Code Web/Mobile gateway ingestion 403'd before a ledger existed at all
— the resolve fix in reply_threads.py is unreachable without this half.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import ingest_signals  # noqa: E402

REST_ENV = ("L9_GITHUB_GRAPHQL_MODE", "CLAUDE_CODE_REMOTE", "GH_GRAPHQL_UNSUPPORTED")


@pytest.fixture
def rest(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in REST_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")


@pytest.fixture
def graphql(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in REST_ENV:
        monkeypatch.delenv(name, raising=False)


def _fake_gh_json(monkeypatch: pytest.MonkeyPatch, mapping: dict[str, Any]) -> list[str]:
    seen: list[str] = []

    def fake(path: str) -> Any:
        seen.append(path)
        for key, value in mapping.items():
            if path.endswith(key):
                return value
        raise AssertionError(f"unexpected REST path: {path}")

    monkeypatch.setattr(ingest_signals, "_gh_json", fake)
    return seen


THREADS = [
    {"resolved": False, "outdated": False, "path": "a.py", "line": 7, "comment_ids": [11, 12]},
    {"resolved": True, "outdated": False, "path": "b.py", "line": 3, "comment_ids": [21]},
]
COMMENTS = [
    {"id": 11, "body": "first finding\nmore", "path": "a.py", "line": 7, "user": {"login": "bot"}},
    {"id": 12, "body": "reply", "path": "a.py", "line": 7, "user": {"login": "igor"}},
    {"id": 21, "body": "done", "path": "b.py", "line": 3, "user": {"login": "bot"}},
]


def test_rest_discovery_uses_no_graphql(rest: None, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake_gh_json(monkeypatch, {"ccr/review_threads": THREADS, "/comments": COMMENTS})

    def explode(*_a: Any, **_k: Any) -> str:
        raise AssertionError("_run_gh reached on a REST surface (graphql path)")

    monkeypatch.setattr(ingest_signals, "_run_gh", explode)

    nodes = ingest_signals._paginate_threads("o", "r", 612)

    assert seen == ["repos/o/r/pulls/612/ccr/review_threads", "repos/o/r/pulls/612/comments"]
    assert len(nodes) == 2
    assert [n["isResolved"] for n in nodes] == [False, True]
    assert [n["comment_id"] for n in nodes] == [11, 21]
    assert all(n["id"] is None for n in nodes), "REST cannot supply a GraphQL node id"


def test_rest_nodes_satisfy_from_thread(rest: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """The synthesized shape must feed _from_thread unchanged."""
    _fake_gh_json(monkeypatch, {"ccr/review_threads": THREADS, "/comments": COMMENTS})
    nodes = ingest_signals._paginate_threads("o", "r", 612)

    finding = ingest_signals._from_thread(nodes[0], 0)
    assert finding is not None
    assert finding["author"] == "bot"  # _login reads REST's `user` key
    assert finding["file"] == "a.py"
    assert finding["line"] == 7
    assert finding["message"] == "first finding"
    assert finding["comment_id"] == 11
    assert finding["thread_id"] is None

    # Resolved threads are dropped, same as on GraphQL.
    assert ingest_signals._from_thread(nodes[1], 1) is None


def test_thread_with_no_retrievable_comments_fails_loudly(
    rest: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_gh_json(
        monkeypatch,
        {"ccr/review_threads": THREADS, "/comments": []},
    )
    with pytest.raises(SystemExit):
        ingest_signals._paginate_threads("o", "r", 612)


def _rest_node(comment_id: int, *, resolved: bool = False) -> dict[str, Any]:
    return {
        "id": None,
        "comment_id": comment_id,
        "isResolved": resolved,
        "comments": {
            "nodes": [
                {
                    "id": comment_id,
                    "body": "finding",
                    "path": "a.py",
                    "line": 1,
                    "user": {"login": "bot"},
                }
            ]
        },
    }


def _collect(fixtures: Path, nodes: list[dict[str, Any]], tmp: Path) -> dict[str, Any]:
    (fixtures / "pr.json").write_text('{"head_sha": "abc"}', encoding="utf-8")
    (fixtures / "threads.json").write_text(json.dumps({"nodes": nodes}), encoding="utf-8")
    return ingest_signals.collect(
        owner="o",
        repo="r",
        pr=612,
        required_checks=set(),
        fixture_dir=fixtures,
        cwd=tmp,
        scanners={},
    )


def test_rest_completeness_reports_capture(rest: None, tmp_path: Path) -> None:
    fixtures = tmp_path / "fx"
    fixtures.mkdir()
    snap = _collect(fixtures, [_rest_node(11), _rest_node(12)], tmp_path)
    assert snap["completeness"]["unresolved_threads"] == 2
    assert snap["completeness"]["unresolved_threads_captured"] is True


def test_rest_completeness_is_not_vacuously_true(
    rest: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The regression: keyed on "id", every REST node was filtered out.

    `all([])` is True, so a surface that captured nothing reported full
    capture and the `_fail` guard in main() never fired.
    """
    fixtures = tmp_path / "fx"
    fixtures.mkdir()
    monkeypatch.setattr(ingest_signals, "_from_thread", lambda node, index: None)
    snap = _collect(fixtures, [_rest_node(11)], tmp_path)
    assert snap["completeness"]["unresolved_threads"] == 1
    assert snap["completeness"]["unresolved_threads_captured"] is False


def test_graphql_thread_keys_comment_id_on_databaseid_not_node_id() -> None:
    """A GraphQL-built ledger must stay usable on a REST surface.

    Regression: comment_id fell back to the comment's GraphQL node id
    (`PRRC_…`), so the ledger looked REST-portable and then failed in
    reply_threads._comment_id, which int()s that value.
    """
    node = {
        "id": "PRRT_kwDOabc",
        "isResolved": False,
        "comments": {
            "nodes": [
                {
                    "id": "PRRC_kwDOxyz",
                    "databaseId": 4053495282,
                    "body": "finding",
                    "path": "a.py",
                    "line": 1,
                    "author": {"login": "bot"},
                }
            ]
        },
    }
    finding = ingest_signals._from_thread(node, 0)
    assert finding is not None
    assert finding["thread_id"] == "PRRT_kwDOabc"
    assert finding["comment_id"] == 4053495282
    assert finding["comment_id"] != "PRRC_kwDOxyz"
    # The point of carrying it: reply_threads can address it on a REST surface.
    assert int(str(finding["comment_id"])) == 4053495282


def _write_fixture(root: Path, **payloads: Any) -> Path:
    fixtures = root / "fx"
    fixtures.mkdir()
    defaults = {
        "pr.json": {"head": {"sha": "c" * 40}},
        "reviews.json": [],
        "comments.json": [],
        "issue_comments.json": [],
        "checks.json": [],
        "threads.json": {"nodes": []},
    }
    defaults.update(payloads)
    for name, value in defaults.items():
        (fixtures / name).write_text(json.dumps(value), encoding="utf-8")
    return fixtures


def test_p01_flattens_later_check_run_object_pages() -> None:
    pages = [
        {"check_runs": [{"id": 1, "name": "lint", "conclusion": "failure"}]},
        {"check_runs": [{"id": 2, "name": "test", "conclusion": "failure"}]},
    ]
    flat = ingest_signals.flatten_check_runs(pages)
    assert [item["id"] for item in flat] == [1, 2]
    via_pages = ingest_signals._gh_json
    assert via_pages is not None


def test_p01_collect_keeps_later_page_checks(tmp_path: Path) -> None:
    fixtures = _write_fixture(
        tmp_path,
        **{
            "checks.json": [
                {"check_runs": [{"id": 11, "name": "lint", "conclusion": "failure"}]},
                {"check_runs": [{"id": 12, "name": "types", "conclusion": "failure"}]},
            ]
        },
    )
    snap = ingest_signals.collect(
        owner="acme",
        repo="app",
        pr=7,
        required_checks={"lint"},
        fixture_dir=fixtures,
        cwd=tmp_path,
        scanners={},
    )
    ids = {item["id"] for item in snap["findings"] if item["source"] == "ci"}
    assert ids == {"ci-11", "ci-12"}


def test_p02_pending_check_is_wait_evidence(tmp_path: Path) -> None:
    fixtures = _write_fixture(
        tmp_path,
        **{
            "checks.json": [
                {"id": 3, "name": "lint", "status": "in_progress", "conclusion": None},
                {"id": 4, "name": "queued", "status": "queued", "conclusion": None},
                {"id": 5, "name": "gone", "status": "completed", "conclusion": "cancelled"},
            ]
        },
    )
    snap = ingest_signals.collect(
        owner="acme",
        repo="app",
        pr=7,
        required_checks=set(),
        fixture_dir=fixtures,
        cwd=tmp_path,
        scanners={},
    )
    assert [item for item in snap["findings"] if item["source"] == "ci"] == []
    assert snap["completeness"]["waiting_checks"] == ["lint", "queued"]
    assert snap["completeness"]["unresolved_checks"] == ["gone"]
    assert ingest_signals._from_check({"id": 3, "name": "lint", "status": "in_progress"}, 1) is None


def test_p03_distinct_findings_share_file_and_line(tmp_path: Path) -> None:
    fixtures = _write_fixture(
        tmp_path,
        **{
            "comments.json": [
                {
                    "id": 21,
                    "user": {"login": "igor"},
                    "path": "a.py",
                    "line": 4,
                    "body": "first note",
                },
                {
                    "id": 22,
                    "user": {"login": "igor"},
                    "path": "a.py",
                    "line": 4,
                    "body": "second note",
                },
            ],
            "checks.json": [
                {"id": 31, "name": "lint", "conclusion": "failure", "path": "a.py", "line": 4}
            ],
        },
    )
    snap = ingest_signals.collect(
        owner="acme",
        repo="app",
        pr=7,
        required_checks=set(),
        fixture_dir=fixtures,
        cwd=tmp_path,
        scanners={},
    )
    ids = {item["id"] for item in snap["findings"]}
    assert {"inline-21", "inline-22", "ci-31"} <= ids


def test_reply_inside_an_ingested_thread_is_not_a_new_finding(tmp_path: Path) -> None:
    """The author's "Fixed in …" reply folds into its thread; a new root survives."""
    fixtures = _write_fixture(
        tmp_path,
        **{
            "comments.json": [
                {
                    "id": 41,
                    "user": {"login": "reviewer-bot[bot]"},
                    "path": "a.py",
                    "line": 4,
                    "body": "P1: bind the analyzed revision",
                },
                {
                    "id": 42,
                    "in_reply_to_id": 41,
                    "user": {"login": "igor"},
                    "path": "a.py",
                    "line": 4,
                    "body": "**Fixed** in `abc1234`",
                },
                {
                    "id": 43,
                    "user": {"login": "igor"},
                    "path": "a.py",
                    "line": 4,
                    "body": "separate concern on the same line",
                },
            ],
        },
    )
    snap = ingest_signals.collect(
        owner="acme",
        repo="app",
        pr=7,
        required_checks=set(),
        fixture_dir=fixtures,
        cwd=tmp_path,
        scanners={},
    )
    ids = {item["id"] for item in snap["findings"]}
    assert {"inline-41", "inline-43"} <= ids
    assert "inline-42" not in ids


def test_p04_identity_stable_when_order_changes() -> None:
    first = ingest_signals._from_inline(
        {"id": 9, "user": {"login": "igor"}, "path": "a.py", "line": 1, "body": "n"},
        1,
    )
    second = ingest_signals._from_inline(
        {"id": 9, "user": {"login": "igor"}, "path": "a.py", "line": 1, "body": "n"},
        8,
    )
    assert first["id"] == second["id"] == "inline-9"
    review_a = ingest_signals._from_review({"id": 4, "user": {"login": "igor"}, "body": "x"}, 1)
    review_b = ingest_signals._from_review({"id": 4, "user": {"login": "igor"}, "body": "x"}, 3)
    assert review_a["id"] == review_b["id"] == "review-4"


def test_p05_scanner_evidence_for_another_head_is_rejected(tmp_path: Path) -> None:
    fixtures = _write_fixture(tmp_path)
    scanner = tmp_path / "semgrep.json"
    scanner.write_text(
        json.dumps(
            {
                "repository": "acme/app",
                "pull_request": "7",
                "head_sha": "d" * 40,
                "findings": [{"id": "sg", "path": "a.py", "start_line": 1, "message": "x"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit):
        ingest_signals.collect(
            owner="acme",
            repo="app",
            pr=7,
            required_checks=set(),
            fixture_dir=fixtures,
            cwd=tmp_path,
            scanners={"semgrep": scanner},
        )
    error = ingest_signals.scanner_binding_error(
        {
            "repository": "acme/app",
            "pull_request": "7",
            "head_sha": "c" * 40,
        },
        repo="acme/app",
        pr=7,
        head_sha="c" * 40,
        source="semgrep",
    )
    assert error is None
    missing_repo = ingest_signals.scanner_binding_error(
        {"pull_request": "7", "head_sha": "c" * 40},
        repo="acme/app",
        pr=7,
        head_sha="c" * 40,
        source="debt",
    )
    assert missing_repo is not None
    foreign = ingest_signals.scanner_binding_error(
        {"repository": "other/repo", "pull_request": "7", "head_sha": "c" * 40},
        repo="acme/app",
        pr=7,
        head_sha="c" * 40,
        source="debt",
    )
    assert foreign is not None


def test_p06_completeness_fails_when_final_ledger_loses_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixtures = _write_fixture(
        tmp_path,
        **{
            "threads.json": {
                "nodes": [
                    {
                        "id": "T9",
                        "isResolved": False,
                        "comments": {
                            "nodes": [
                                {
                                    "databaseId": 44,
                                    "author": {"login": "igor"},
                                    "path": "a.py",
                                    "line": 2,
                                    "body": "keep me",
                                }
                            ]
                        },
                    }
                ]
            }
        },
    )
    monkeypatch.setattr(ingest_signals, "merge_findings", lambda findings: [])
    snap = ingest_signals.collect(
        owner="acme",
        repo="app",
        pr=7,
        required_checks=set(),
        fixture_dir=fixtures,
        cwd=tmp_path,
        scanners={},
    )
    assert snap["completeness"]["unresolved_threads_captured"] is False
    assert snap["completeness"]["final_identities_survived"] is False


def test_p06_partial_comment_read_stays_unresolved(tmp_path: Path) -> None:
    fixtures = _write_fixture(
        tmp_path,
        **{
            "threads.json": {
                "nodes": [
                    {
                        "id": "T8",
                        "isResolved": False,
                        "comments": {
                            "pageInfo": {"hasNextPage": True},
                            "nodes": [
                                {
                                    "databaseId": 45,
                                    "author": {"login": "igor"},
                                    "path": "a.py",
                                    "line": 2,
                                    "body": "partial",
                                }
                            ],
                        },
                    }
                ]
            }
        },
    )
    snap = ingest_signals.collect(
        owner="acme",
        repo="app",
        pr=7,
        required_checks=set(),
        fixture_dir=fixtures,
        cwd=tmp_path,
        scanners={},
    )
    assert snap["completeness"]["unresolved_threads_captured"] is False


def test_p07_missing_path_does_not_authorize_codebase_edit() -> None:
    import protocol

    assert protocol.edit_axis(None) == "UNKNOWN"
    assert protocol.edit_axis(None) != "CODEBASE"
    finding = ingest_signals._from_review({"id": 1, "user": {"login": "igor"}, "body": "x"}, 1)
    annotated = ingest_signals._annotate(finding, set())
    assert annotated["ownership_hint"] == "UNKNOWN"


def test_graphql_surface_still_uses_graphql(graphql: None, monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[list[str]] = []

    def fake_run_gh(argv: list[str], *, input_text: str | None = None) -> str:
        called.append(argv)
        return (
            '{"data":{"repository":{"pullRequest":{"reviewThreads":'
            '{"pageInfo":{"hasNextPage":false},"nodes":[]}}}}}'
        )

    monkeypatch.setattr(ingest_signals, "_run_gh", fake_run_gh)
    ingest_signals._paginate_threads("o", "r", 612)
    assert called and "graphql" in called[0]
