"""Acceptance probes for the command center collector and derivations (ACCEPTANCE.md).

Fixtures prove behavior only; the live reconciliation is recorded separately in
docs/command-center/acceptance-2026-12-16.md. Each test names the probe it covers.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest

from ops.command_center import derive_ci, derive_executive, derive_progressive, github_source, model
from ops.command_center.github_source import Client, Response
from ops.command_center.window import make_window

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
WINDOW = make_window("today", NOW)  # 2026-12-15T10:00Z .. 2026-12-16T10:00Z
T0 = "2026-12-15T12:00:00Z"
AT = "2026-12-16T12:00:00Z"


class FakeGitHub:
    """Route GET paths to canned responses; record every request."""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes
        self.requests: list[tuple[str, dict[str, str]]] = []

    def __call__(self, path: str, headers: dict[str, str]) -> Response:
        self.requests.append((path, headers))
        parsed = urlparse(path)
        handler = self.routes.get("/" + parsed.path.lstrip("/"))
        if handler is None:
            return Response(404, {"message": "Not Found"}, {})
        if callable(handler):
            return handler(parse_qs(parsed.query))
        return handler


def run(
    run_id: int,
    conclusion: str | None,
    *,
    attempt: int = 1,
    event: str = "push",
    status: str = "completed",
    head: str = "a" * 40,
    prs: list[int] | None = None,
    start: str = T0,
    end: str = "2026-12-15T12:10:00Z",
    created: str = T0,
) -> dict[str, Any]:
    return {
        "id": run_id,
        "run_attempt": attempt,
        "name": "CI",
        "path": ".github/workflows/ci.yml",
        "event": event,
        "status": status,
        "conclusion": conclusion,
        "head_sha": head,
        "created_at": created,
        "run_started_at": start,
        "updated_at": end,
        "html_url": f"https://github.com/o/r/actions/runs/{run_id}",
        "pull_requests": prs or [],
    }


def evidence(
    repo: str = "o/r", runs: list[dict[str, Any]] | None = None, **extra: Any
) -> dict[str, Any]:
    ok = {"outcome": "ok"}
    sections = {name: ok for name in ("meta", "runs", "pulls", "commits", "releases", "attempts")}
    sections.update(extra.pop("sections", {}))
    return {"repository": repo, "access": "ok", "sections": sections, "runs": runs or [], **extra}


def by_id(observations: list[dict[str, Any]], metric: str) -> dict[str, Any]:
    return next(o for o in observations if o["metric_id"] == metric)


def ci(evidences: list[dict[str, Any]], declared: int | None = None) -> list[dict[str, Any]]:
    return derive_ci.derive(
        evidences,
        declared=len(evidences) if declared is None else declared,
        window=WINDOW,
        observed_at=AT,
        locator="test",
    )


# --- API unavailable / permission denied -----------------------------------------


def test_unavailable_not_zero() -> None:
    denied = {
        "repository": "o/denied",
        "access": "denied",
        "sections": {"meta": {"outcome": "denied"}},
    }
    obs = ci([denied])
    total = by_id(obs, "ci.attempts.total")
    assert total["state"] == "unavailable"
    assert total["value"] is None
    assert "o/denied" in total["coverage"]["denied"]


def test_findings_unknown_when_denied() -> None:
    ev = evidence(
        sections={
            f"security:{k}": {"outcome": "denied"}
            for k in ("code_scanning", "dependabot", "secret_scanning")
        }
    )
    obs = derive_executive.derive(
        [ev],
        fleet={"state": "available", "in_scope": ["o/r"], "source_locator": "x"},
        local={},
        window=WINDOW,
        observed_at=AT,
        locator="test",
    )
    for kind in ("code_scanning", "dependabot", "secret_scanning"):
        tile = by_id(obs, f"exec.security.{kind}")
        assert tile["state"] == "unavailable", kind
        assert tile["value"] is None


# --- Partial pagination / rate limit ------------------------------------------------


def test_incomplete_pages_partial() -> None:
    page = {"workflow_runs": [run(i, "success") for i in range(100)], "total_count": 150}

    def runs(query: dict[str, list[str]]) -> Response:
        if query.get("page") == ["1"]:
            return Response(200, page, {})
        return Response(
            403,
            {"message": "API rate limit exceeded"},
            {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1"},
        )

    fake = FakeGitHub({"/repos/o/r/actions/runs": runs})
    client = Client(fetch=fake, sleep=lambda _s: None)
    section = github_source.read_runs(client, "o/r", WINDOW)
    assert section.outcome == github_source.RATE_LIMITED
    assert section.pages_missing
    obs = ci([evidence(runs=section.items, sections={"runs": section.to_dict()})])
    assert by_id(obs, "ci.attempts.total")["state"] == "partial"


def test_runs_cap_splits_window() -> None:
    """The runs list caps at 1,000 results per filter: the window is split, not truncated."""
    seen: list[str] = []

    def runs(query: dict[str, list[str]]) -> Response:
        created = query["created"][0]
        seen.append(created)
        if len(seen) == 1:
            return Response(200, {"workflow_runs": [run(1, "success")], "total_count": 1500}, {})
        return Response(200, {"workflow_runs": [run(len(seen), "success")], "total_count": 700}, {})

    client = Client(fetch=FakeGitHub({"/repos/o/r/actions/runs": runs}))
    section = github_source.read_runs(client, "o/r", WINDOW)
    assert section.outcome == github_source.OK
    assert len(seen) == 3  # whole window, then two halves
    assert {r["id"] for r in section.items} == {2, 3}


def test_dependabot_uses_link_pagination() -> None:
    calls: list[dict[str, list[str]]] = []

    def alerts(query: dict[str, list[str]]) -> Response:
        calls.append(query)
        if "page" in query:
            return Response(
                400, {"message": "Pagination using the `page` parameter is not supported."}, {}
            )
        if "after" not in query:
            link = (
                "<https://api.github.com/repos/o/r/dependabot/alerts"
                '?state=open&per_page=100&after=X>; rel="next"'
            )
            return Response(200, [{"number": 1}], {"link": link})
        return Response(200, [{"number": 2}], {})

    client = Client(
        fetch=FakeGitHub(
            {
                "/repos/o/r/dependabot/alerts": alerts,
                "/repos/o/r/code-scanning/alerts": Response(403, {"message": "no"}, {}),
                "/repos/o/r/secret-scanning/alerts": Response(404, {"message": "no"}, {}),
            }
        )
    )
    out = github_source.read_security(client, "o/r")
    assert out["dependabot"].outcome == "ok"
    assert [a["number"] for a in out["dependabot"].items] == [1, 2]
    assert out["code_scanning"].outcome == "denied"


# --- Valid empty result --------------------------------------------------------------


def test_zero_only_with_complete_coverage() -> None:
    complete = model.counted(
        "m",
        "m",
        0,
        coverage=model.Coverage(2, 2),
        measure_kind=model.INTERVAL,
        source_locator="x",
        observed_at=AT,
    )
    assert complete.state == "available" and complete.value == 0
    partial = model.counted(
        "m",
        "m",
        0,
        coverage=model.Coverage(2, 1, denied=("o/x",)),
        measure_kind=model.INTERVAL,
        source_locator="x",
        observed_at=AT,
    )
    assert partial.state == "partial"
    with pytest.raises(ValueError):
        model.Observation(
            "m", "m", "available", model.INTERVAL, "x", AT, value=0, coverage=model.Coverage(2, 1)
        )
    with pytest.raises(ValueError):
        model.Observation("m", "m", "unavailable", model.INTERVAL, "x", AT, value=0, reason="r")


# --- Skipped / cancelled / in-progress -----------------------------------------------


def test_raw_conclusions_distinct() -> None:
    runs = [
        run(1, "success"),
        run(2, "failure"),
        run(3, "skipped"),
        run(4, "cancelled"),
        run(5, None, status="in_progress"),
        run(6, "timed_out"),
    ]
    obs = ci([evidence(runs=runs)])
    counts = by_id(obs, "ci.attempts.total")["detail"]["by_outcome"]
    assert counts == {
        "cancelled": 1,
        "failure": 1,
        "in_progress": 1,
        "skipped": 1,
        "success": 1,
        "timed_out": 1,
    }
    rate = by_id(obs, "ci.success_rate.decisive")
    assert rate["value"] == 0.5
    assert rate["detail"]["denominator"] == 2
    assert set(rate["detail"]["excluded_from_denominator"]) == {
        "cancelled",
        "in_progress",
        "skipped",
        "timed_out",
    }


# --- Rerun and duplicate delivery ------------------------------------------------------


def test_attempt_identity_dedup() -> None:
    latest = run(10, "success", attempt=2, start="2026-12-15T13:00:00Z", end="2026-12-15T13:05:00Z")
    first_attempt_run = run(10, "failure", attempt=1)
    job = {
        "status": "completed",
        "started_at": "2026-12-15T12:00:00Z",
        "completed_at": "2026-12-15T12:01:00Z",
        "created_at": "2026-12-15T12:00:00Z",
        "runner_group_name": "GitHub Actions",
        "labels": ["ubuntu-latest"],
    }
    attempts = [
        {"run_id": 10, "run_attempt": 1, "run": first_attempt_run, "jobs": [job]},
        {
            "run_id": 10,
            "run_attempt": 2,
            "jobs": [
                dict(
                    job,
                    started_at="2026-12-15T13:00:00Z",
                    completed_at="2026-12-15T13:02:00Z",
                    created_at="2026-12-15T13:00:00Z",
                )
            ],
        },
    ]
    # Duplicate delivery: the same run appears twice in the list.
    obs = ci([evidence(runs=[latest], attempts=attempts)])
    total = by_id(obs, "ci.attempts.total")
    assert total["value"] == 2
    assert total["detail"]["by_outcome"] == {"failure": 1, "success": 1}
    compute = by_id(obs, "ci.compute_minutes.measured")
    assert compute["value"] == 3.0  # 1 min first attempt + 2 min rerun, each counted once
    dup = github_source.Section("runs")
    client = Client(
        fetch=FakeGitHub(
            {
                "/repos/o/r/actions/runs": Response(
                    200, {"workflow_runs": [latest, latest], "total_count": 2}, {}
                )
            }
        )
    )
    assert [r["id"] for r in github_source.read_runs(client, "o/r", WINDOW).items] == [10]
    assert dup.outcome == "ok"


def test_unfetched_earlier_attempt_is_partial_not_assumed() -> None:
    # Attempt 1 is in the window (created with the run) but unread; attempt 2's start
    # time was never read, so its window is unknown and it is not assumed in-window
    # (audit CC-02); attempt 3 is the listed latest attempt, started in the window.
    obs = ci([evidence(runs=[run(11, "success", attempt=3)])])
    total = by_id(obs, "ci.attempts.total")
    assert total["value"] == 2
    assert total["state"] == "partial"
    assert total["detail"]["in_window_with_unread_conclusion"] == 1
    assert total["detail"]["unknown_window_membership"] == 1
    assert by_id(obs, "ci.success_rate.decisive")["state"] == "partial"


# --- Superseded PR head ------------------------------------------------------------------


def test_superseded_history_current_separate() -> None:
    pulls = [
        {
            "number": 7,
            "state": "open",
            "head_sha": "b" * 40,
            "html_url": "https://github.com/o/r/pull/7",
        }
    ]
    runs = [
        run(1, "failure", head="a" * 40, prs=[7], event="pull_request"),
        run(2, "success", head="b" * 40, prs=[7], event="pull_request"),
    ]
    obs = ci([evidence(runs=runs, pulls=pulls)])
    assert by_id(obs, "ci.pr_runs.current_head")["detail"]["by_outcome"] == {"success": 1}
    assert by_id(obs, "ci.pr_runs.superseded_head")["detail"]["by_outcome"] == {"failure": 1}


# --- Queue time vs execution; parallel jobs; fixture from a real run ---------------------


def test_queue_and_exec_separate_missing_unknown() -> None:
    jobs = [
        {
            "status": "completed",
            "created_at": "2026-12-15T12:00:00Z",
            "started_at": "2026-12-15T12:00:30Z",
            "completed_at": "2026-12-15T12:02:30Z",
        },
        {
            "status": "completed",
            "created_at": "2026-12-15T12:00:00Z",
            "started_at": None,
            "completed_at": None,
        },
    ]
    obs = ci(
        [
            evidence(
                runs=[run(1, "success")], attempts=[{"run_id": 1, "run_attempt": 1, "jobs": jobs}]
            )
        ]
    )
    queue = by_id(obs, "ci.job_queue")
    assert queue["detail"]["median_seconds"] == 30.0
    assert queue["detail"]["jobs_without_queue_measure"] == 1
    compute = by_id(obs, "ci.compute_minutes.measured")
    assert compute["value"] == 2.0
    assert compute["detail"]["completed_jobs_missing_timestamps"] == 1


def test_compute_sums_jobs_not_wallclock() -> None:
    fixture = json.loads((FIXTURES / "l9_ci_core_run.json").read_text(encoding="utf-8"))
    parallel = [
        {
            "status": "completed",
            "created_at": "2026-12-15T12:00:00Z",
            "started_at": "2026-12-15T12:00:00Z",
            "completed_at": "2026-12-15T12:10:00Z",
            "runner_group_name": "GitHub Actions",
            "labels": ["ubuntu-latest"],
        },
        {
            "status": "completed",
            "created_at": "2026-12-15T12:00:00Z",
            "started_at": "2026-12-15T12:00:00Z",
            "completed_at": "2026-12-15T12:10:00Z",
            "runner_group_name": "self",
            "labels": ["self-hosted"],
        },
    ]
    obs = ci(
        [
            evidence(
                runs=[run(1, "success")],
                attempts=[{"run_id": 1, "run_attempt": 1, "jobs": parallel}],
            )
        ]
    )
    compute = by_id(obs, "ci.compute_minutes.measured")
    assert compute["value"] == 20.0  # two 10-minute jobs in parallel
    assert compute["detail"]["by_runner_class_minutes"] == {
        "github-hosted:ubuntu-latest": 10.0,
        "self-hosted:self": 10.0,
    }
    wall = by_id(obs, "ci.workflow_wallclock")
    assert wall["detail"]["median_seconds"] == 600.0  # 10 minutes of wall-clock, not 20
    # The real captured run classifies its runner from GitHub's own fields.
    assert derive_ci.runner_class(fixture["jobs"][0]).startswith("github-hosted:")


# --- Missing billing; uncorrelated failures ------------------------------------------------


def test_cost_unknown() -> None:
    obs = ci([evidence(runs=[run(1, "success")])])
    for metric in ("ci.billable_minutes", "ci.cost"):
        tile = by_id(obs, metric)
        assert tile["state"] == "unavailable" and tile["value"] is None and tile["next_proof"]


def test_root_defects_unknown() -> None:
    obs = ci([evidence(runs=[run(i, "failure") for i in range(5)])])
    tile = by_id(obs, "ci.root_defects")
    assert tile["state"] == "unavailable" and tile["value"] is None
    assert "5 failed attempts" in tile["reason"]


# --- Conditional / indeterminate assurance; published vs deployed --------------------------


def test_assurance_verbatim_never_green() -> None:
    local = {
        "conformance": {
            "state": "available",
            "source_locator": "c",
            "items": [
                {
                    "product": "l9.state",
                    "overall_verdict": "unresolved",
                    "evidence_grade": "candidate_authority_rehearsal",
                    "link": "https://github.com/x",
                },
                {
                    "product": "p2",
                    "overall_verdict": "conditional",
                    "evidence_grade": "g",
                    "link": "https://github.com/y",
                },
                {
                    "product": "p3",
                    "overall_verdict": "indeterminate",
                    "evidence_grade": "g",
                    "link": "https://github.com/z",
                },
            ],
        }
    }
    obs = derive_executive.derive(
        [],
        fleet={"state": "available", "in_scope": [], "source_locator": "x"},
        local=local,
        window=WINDOW,
        observed_at=AT,
        locator="t",
    )
    tile = by_id(obs, "exec.conformance")
    assert tile["detail"]["by_verdict"] == {"conditional": 1, "indeterminate": 1, "unresolved": 1}
    assert "pass" not in json.dumps(tile["detail"]["by_verdict"])
    assurance = by_id(obs, "exec.assurance")
    assert assurance["state"] == "unavailable"


def test_lifecycle_states_distinct() -> None:
    releases = [
        {
            "tag_name": "v1",
            "draft": False,
            "prerelease": False,
            "published_at": T0,
            "created_at": T0,
            "html_url": "https://github.com/o/r/releases/v1",
        }
    ]
    obs = derive_executive.derive(
        [evidence(releases=releases)],
        fleet={"state": "available", "in_scope": ["o/r"], "source_locator": "x"},
        local={},
        window=WINDOW,
        observed_at=AT,
        locator="t",
    )
    tile = by_id(obs, "exec.releases.published")
    assert tile["value"] == 1
    assert any("not a deployment" in limit for limit in tile["limitations"])
    infra = derive_progressive.infrastructure(AT)
    assert by_id(infra, "infra.deployments")["state"] == "unavailable"


# --- Static role; conflicting sources -------------------------------------------------------


def test_no_active_agent_claim() -> None:
    local = {
        "agents": {
            "state": "available",
            "source_locator": "r",
            "items": [{"agent": "cursor", "role": "x"}],
        },
        "handoffs": {
            "state": "unavailable",
            "reason": "none",
            "next_proof": "p",
            "source_locator": "h",
        },
    }
    obs = derive_progressive.agents(local, AT)
    assert by_id(obs, "agents.configured")["label"].endswith("(not running sessions)")
    active = by_id(obs, "agents.active_sessions")
    assert active["state"] == "unavailable" and active["value"] is None


def test_conflict_exposes_both() -> None:
    first = {"source_locator": "a", "value": 3}
    with pytest.raises(ValueError):
        model.Observation(
            "m",
            "m",
            "conflicting",
            model.POINT_IN_TIME,
            "a",
            AT,
            reason="disagree",
            conflicts=(first,),
        )
    tile = model.Observation(
        "m",
        "m",
        "conflicting",
        model.POINT_IN_TIME,
        "a",
        AT,
        value=None,
        reason="disagree",
        conflicts=(first, {"source_locator": "b", "value": 4}),
    ).to_dict()
    assert [c["source_locator"] for c in tile["conflicts"]] == ["a", "b"]


# --- Source links; refresh is GET only -------------------------------------------------------


def test_links_repo_revision_window() -> None:
    pulls = [
        {
            "number": 9,
            "state": "closed",
            "created_at": T0,
            "merged_at": T0,
            "closed_at": T0,
            "html_url": "https://github.com/o/r/pull/9",
        }
    ]
    obs = derive_executive.derive(
        [evidence(pulls=pulls)],
        fleet={"state": "available", "in_scope": ["o/r"], "source_locator": "x"},
        local={},
        window=WINDOW,
        observed_at=AT,
        locator="window-locator",
    )
    merged = by_id(obs, "exec.prs.merged")
    assert merged["links"] == [{"label": "o/r#9", "url": "https://github.com/o/r/pull/9"}]
    assert merged["source_locator"] == "window-locator"
    outside = derive_executive.derive(
        [evidence(pulls=[dict(pulls[0], merged_at="2026-12-01T00:00:00Z")])],
        fleet={"state": "available", "in_scope": ["o/r"], "source_locator": "x"},
        local={},
        window=WINDOW,
        observed_at=AT,
        locator="w",
    )
    assert by_id(outside, "exec.prs.merged")["value"] == 0


def test_refresh_issues_only_get() -> None:
    import inspect

    source = inspect.getsource(github_source.gh_fetch)
    assert '"-X", "GET"' in source
    code = "\n".join(
        line
        for line in inspect.getsource(github_source).splitlines()
        if not line.strip().startswith(("#", '"'))
    )
    for method in ('"POST"', '"PATCH"', '"PUT"', '"DELETE"'):
        assert method not in code, method
    fake = FakeGitHub(
        {"/repos/o/r": Response(200, {"default_branch": "main", "full_name": "o/r"}, {})}
    )
    client = Client(fetch=fake)
    github_source.collect_repo(client, "o/r", WINDOW, job_budget=0)
    assert fake.requests and all(not path.startswith(("http", "/")) for path, _ in fake.requests)
    for path, _ in fake.requests:
        for verb in ("dispatches", "rerun", "cancel", "approve"):
            assert verb not in path, path


def test_permission_probe_does_not_block_independent_sections() -> None:
    routes = {
        "/repos/o/r": Response(200, {"default_branch": "main", "full_name": "o/r"}, {}),
        "/repos/o/r/pulls": Response(200, [], {}),
        "/repos/o/r/commits": Response(
            200, [{"sha": "c" * 40, "html_url": "https://github.com/o/r/commit/c"}], {}
        ),
        "/repos/o/r/releases": Response(200, [], {}),
        "/repos/o/r/actions/runs": Response(403, {"message": "Resource not accessible"}, {}),
    }
    ev = github_source.collect_repo(Client(fetch=FakeGitHub(routes)), "o/r", WINDOW, job_budget=5)
    assert ev["sections"]["runs"]["outcome"] == "denied"
    assert ev["sections"]["commits"]["outcome"] == "ok"
    obs = derive_executive.derive(
        [ev],
        fleet={"state": "available", "in_scope": ["o/r"], "source_locator": "x"},
        local={},
        window=WINDOW,
        observed_at=AT,
        locator="t",
    )
    assert by_id(obs, "exec.commits.default_branch")["state"] == "available"
    assert by_id(ci([ev]), "ci.attempts.total")["state"] == "unavailable"


def test_window_anchors_to_brief_cutoff() -> None:
    window = make_window("today", NOW)
    assert window.to_dict()["start_utc"] == "2026-12-15T10:00:00Z"
    assert window.to_dict()["end_utc"] == "2026-12-16T10:00:00Z"
    early = make_window("today", datetime(2026, 12, 16, 9, 0, tzinfo=UTC))  # 04:00 New York
    assert early.to_dict()["end_utc"] == "2026-12-15T10:00:00Z"


# --- Audit CC-01..CC-06 regressions (PR #2160 review, head 0d7913d4) -------------------


def test_cc01_unknown_pr_head_is_not_superseded() -> None:
    attempt = run(1, "success", head="a" * 40, prs=[7], event="pull_request")
    # The PR's head was never read: the pulls section is complete but PR 7 is absent.
    absent = ci([evidence(runs=[attempt], pulls=[])])
    assert by_id(absent, "ci.pr_runs.superseded_head")["value"] == 0
    unknown = by_id(absent, "ci.pr_runs.unknown_head")
    assert unknown["value"] == 1
    assert unknown["detail"]["reasons"] == {"PR not among the PRs read": 1}
    assert by_id(absent, "ci.pr_runs.current_head")["state"] == "partial"
    # The pulls section itself was cut short: even a listed PR cannot confirm a head.
    cut = evidence(
        runs=[attempt],
        pulls=[{"number": 7, "state": "open", "head_sha": "b" * 40}],
        sections={"pulls": {"outcome": "rate_limited", "pages_fetched": 1}},
    )
    obs = ci([cut])
    assert by_id(obs, "ci.pr_runs.superseded_head")["value"] == 0
    assert by_id(obs, "ci.pr_runs.unknown_head")["detail"]["reasons"] == {
        "pulls section not completely read": 1
    }


def test_cc02_rerun_outside_window_is_excluded() -> None:
    late = "2026-12-17T09:00:00Z"  # after WINDOW.end (2026-12-16T10:00Z)
    latest = run(20, "success", attempt=2, start=late, end="2026-12-17T09:05:00Z")
    first = run(20, "failure", attempt=1)
    obs = ci(
        [
            evidence(
                runs=[latest],
                attempts=[{"run_id": 20, "run_attempt": 1, "run": first, "jobs": None}],
            )
        ]
    )
    total = by_id(obs, "ci.attempts.total")
    assert total["value"] == 1
    assert total["detail"]["by_outcome"] == {"failure": 1}
    assert total["detail"]["reruns_started_outside_window_excluded"] == 1
    assert total["state"] == "available"
    no_start = run(21, "success", attempt=2, start=None)  # type: ignore[arg-type]
    unknown = by_id(ci([evidence(runs=[no_start])]), "ci.attempts.total")
    assert unknown["state"] == "partial"
    assert unknown["detail"]["unknown_window_membership"] == 1


def _job(
    status: str = "completed", conclusion: str | None = "success", **times: Any
) -> dict[str, Any]:
    base = {
        "status": status,
        "conclusion": conclusion,
        "created_at": "2026-12-15T12:00:00Z",
        "started_at": "2026-12-15T12:00:00Z",
        "completed_at": "2026-12-15T12:05:00Z",
        "runner_group_name": "GitHub Actions",
        "labels": ["ubuntu-latest"],
    }
    base.update(times)
    return base


def test_cc03_full_retrieval_with_missing_duration_is_partial() -> None:
    def compute(jobs: list[dict[str, Any]]) -> dict[str, Any]:
        obs = ci(
            [
                evidence(
                    runs=[run(1, "success")],
                    attempts=[{"run_id": 1, "run_attempt": 1, "jobs": jobs}],
                )
            ]
        )
        return by_id(obs, "ci.compute_minutes.measured")

    measured = compute([_job()])
    assert measured["state"] == "available" and measured["value"] == 5.0
    missing = compute([_job(), _job(completed_at=None)])
    assert missing["state"] == "partial"
    assert "lack a valid start/completion interval" in missing["reason"]
    running = compute([_job(), _job(status="in_progress", conclusion=None, completed_at=None)])
    assert running["state"] == "partial"
    assert "not completed" in running["reason"]
    skipped = compute([_job(), _job(conclusion="skipped", started_at=None, completed_at=None)])
    assert skipped["state"] == "available"
    # GitHub's own shape for skipped jobs: completed one second before started.
    inverted = _job(
        conclusion="skipped", started_at="2026-12-15T09:37:30Z", completed_at="2026-12-15T09:37:29Z"
    )
    real_skip = compute([_job(), inverted])
    assert real_skip["state"] == "available" and real_skip["value"] == 5.0
    assert real_skip["detail"]["skipped_jobs_zero_execution"] == 1
    broken = compute(
        [_job(), _job(started_at="2026-12-15T12:05:00Z", completed_at="2026-12-15T12:00:00Z")]
    )
    assert broken["state"] == "partial"


def test_partial_statistics_do_not_claim_a_bound() -> None:
    obs = ci([evidence(runs=[run(1, "success"), run(2, "failure")])], declared=2)
    rate = by_id(obs, "ci.success_rate.decisive")
    assert rate["state"] == "partial"
    assert "lower bound" not in rate["reason"] and "not a bound" in rate["reason"]
    wall = by_id(obs, "ci.workflow_wallclock")
    assert "lower bound" not in wall["reason"]
    total = by_id(obs, "ci.attempts.total")
    assert "lower bound" in total["reason"]  # a sum over the observed scope is one
