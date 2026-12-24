"""Regression tests for ORG-ISSUE-CONVERGENCE-01 baseline defects OIC-1 and OIC-2.

Both were reproduced on live data on 2026-12-24 with pack 1.7.0:

- OIC-1: a CTO registry or nightly tracker was only recognised as standing after
  someone supplied a verification record for it. Without one the run ended
  INCOMPLETE_CONVERGE, planned a comment on the tracker, ranked it above the
  repository's one real defect, and blocked the pull-request handoff.
- OIC-2: fleet discovery used only ``orgs/{org}/repos``, which a cloud session
  bound to its configured repositories is refused (HTTP 403).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-issue-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import cluster_rank  # noqa: E402
import converge_run  # noqa: E402
import fleet_discover  # noqa: E402
import issue_ingest  # noqa: E402
import open_issues_gate  # noqa: E402

REPO_NAME = "acme/app"
REGISTRY = {
    "number": 84,
    "title": "L9 CTO lane registry",
    "body": "Advisory lane registry. One comment per campaign.",
    "labels": [{"name": "l9-cto-registry"}],
    "updated_at": "2026-12-01T00:00:00Z",
}
NIGHTLY = {
    "number": 110,
    "title": "Nightly findings (Core central scan)",
    "body": (
        "<!-- l9-nightly-findings -->\n"
        "- [#11](https://example.invalid/11) `actions/untrusted-checkout/medium` (medium)"
        " in `.github/workflows/feedback.yml`\n"
    ),
    "labels": [],
    "updated_at": "2026-12-01T00:00:00Z",
}
DEFECT = {
    "number": 129,
    "title": "Contract test covers less than its comment says",
    "body": "`tests/contracts/test_phase.py` misses a split git command.",
    "labels": [],
    "updated_at": "2026-12-02T00:00:00Z",
}


def _ingest(*rows: dict, comments: dict[int, list[dict]] | None = None) -> list[dict]:
    return issue_ingest.ingest_rows(REPO_NAME, list(rows), comments or {})


def _members(plan: dict) -> dict[str, dict]:
    return {m["id"]: m for c in plan["clusters"] for m in c["members"]}


# --- OIC-1: standing is mechanical and needs no verification record -------------


@pytest.mark.parametrize("row", [REGISTRY, NIGHTLY], ids=["registry", "nightly"])
def test_ingest_marks_a_tracker_standing(row: dict) -> None:
    (issue,) = _ingest(row)
    assert issue["standing"] is True


def test_ingest_does_not_mark_an_ordinary_issue_standing() -> None:
    (issue,) = _ingest(DEFECT)
    assert not issue.get("standing")


@pytest.mark.parametrize(
    ("title", "body"),
    [
        ("Nightly findings job crashes on main", "The dispatch job raises KeyError."),
        ("Tracker counts are stale", "The marker `<!-- l9-nightly-findings -->` is doubled."),
        ("L9 CTO lane registry drops a lane", "register() loses the second lane."),
    ],
    ids=["title-prefix", "quoted-marker", "registry-prefix"],
)
def test_a_defect_about_a_tracker_is_never_skipped(title: str, body: str) -> None:
    issues = _ingest({**DEFECT, "title": title, "body": body})
    assert not issues[0].get("standing")
    plan = converge_run.run_converge(issues, {})
    assert plan["completeness"]["outstanding"] == [f"{REPO_NAME}#129"]


def test_a_tracker_owes_nothing_but_its_counted_findings_do() -> None:
    assert converge_run.run_converge(_ingest(REGISTRY), {})["completeness"]["complete"] is True
    plan = converge_run.run_converge(_ingest(REGISTRY, NIGHTLY), {})
    # CTO ruling [OIC-S5]: a counted finding nobody verified holds the run.
    assert plan["completeness"]["complete"] is False
    assert plan["completeness"]["outstanding"] == [f"{REPO_NAME}#110/11"]
    for member in _members(plan).values():
        assert member["next_action"] == "leave_standing"
        assert member["comment"] is False


def test_an_unverified_defect_beside_trackers_is_still_outstanding() -> None:
    plan = converge_run.run_converge(_ingest(REGISTRY, NIGHTLY, DEFECT), {})
    assert plan["completeness"]["status"] == "INCOMPLETE_CONVERGE"
    # The tracker's own unverified finding holds the run beside the issue [OIC-S7].
    held = [f"{REPO_NAME}#110/11", f"{REPO_NAME}#129"]
    assert plan["completeness"]["outstanding"] == held


def test_run_marks_trackers_from_an_older_inventory() -> None:
    issues = _ingest(REGISTRY)
    issues[0].pop("standing")
    plan = converge_run.run_converge(issues, {})
    assert _members(plan)[f"{REPO_NAME}#84"]["next_action"] == "leave_standing"


def test_an_unbound_verification_does_not_unmark_a_tracker() -> None:
    plan = converge_run.run_converge(
        _ingest(REGISTRY), {f"{REPO_NAME}#84": {"verdict": "already-fixed"}}
    )
    assert _members(plan)[f"{REPO_NAME}#84"]["next_action"] == "leave_standing"


def test_an_unverified_nightly_tracker_still_yields_its_findings() -> None:
    plan = converge_run.run_converge(_ingest(NIGHTLY), {})
    (entry,) = plan["candidate_findings"]
    assert entry["candidate_findings"] == [
        {
            "rule": "actions/untrusted-checkout/medium",
            "path": ".github/workflows/feedback.yml",
            "alert_id": "11",
        }
    ]


def test_credential_wording_does_not_rank_a_tracker_above_a_defect() -> None:
    issues = _ingest(
        REGISTRY,
        DEFECT,
        comments={84: [{"id": 1, "body": "lane: secret exposure sweep"}]},
    )
    clusters = cluster_rank.cluster_issues(issues)
    assert clusters[0]["issues"] == [f"{REPO_NAME}#129"]
    # The flag stays visible: only its effect on a standing cluster's rank is gone.
    assert clusters[1]["credential_exposure"] is True


def test_credential_wording_still_ranks_an_ordinary_issue_first() -> None:
    exposed = {**DEFECT, "number": 200, "title": "Agent printed a secret in a transcript"}
    clusters = cluster_rank.cluster_issues(_ingest(DEFECT, exposed))
    assert clusters[0]["issues"] == [f"{REPO_NAME}#200"]


def test_an_unverified_tracker_does_not_block_the_pr_handoff() -> None:
    assert open_issues_gate.leftover_only_from_payload({"issues": _ingest(REGISTRY)}) is True
    assert (
        open_issues_gate.leftover_only_from_payload({"issues": _ingest(REGISTRY, DEFECT)}) is False
    )


# --- OIC-2: discovery works where the organization listing is refused -----------


def _refuse_org(args: list[str]) -> None:
    if args[1].startswith("orgs/"):
        raise SystemExit("BLOCKED: gh repo list failed: HTTP 403")


def _page(names: list[str], total: int, *, incomplete: bool = False) -> dict:
    return {
        "total_count": total,
        "incomplete_results": incomplete,
        "items": [
            {"repository_url": f"https://api.github.com/repos/{name}", "updated_at": "x"}
            for name in names
        ],
    }


def _page_number(args: list[str]) -> int:
    return int(next(a.split("=", 1)[1] for a in args if a.startswith("page=")))


def test_discovery_falls_back_to_issue_search(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake(args: list[str]) -> object:
        calls.append(args)
        _refuse_org(args)
        names = ["acme/b"] * 60 + ["acme/a"] * 40 if _page_number(args) == 1 else ["acme/c"]
        return _page(names, 101)

    monkeypatch.setattr(fleet_discover, "_gh_json", fake)
    fleet = fleet_discover.discover_fleet("acme", 100)
    assert [row["full_name"] for row in fleet["repos"]] == ["acme/a", "acme/b", "acme/c"]
    assert fleet["source"] == "issue_search"
    assert fleet["complete"] is True
    assert fleet["errors"] == []
    assert "403" in fleet["fallback_reason"]
    assert any("archived:false" in arg for arg in calls[-1])


@pytest.mark.parametrize(
    "page",
    [
        _page(["acme/a"], 5),
        _page(["acme/a"], 1, incomplete=True),
        _page(["acme/a"] * 100, 1001),
        ["not", "a", "search", "payload"],
        {"items": _page(["acme/a"], 1)["items"]},
        {**_page(["acme/a"], 1), "total_count": "many"},
        {**_page([], 1), "items": [None]},
        {**_page([], 1), "items": [{"updated_at": "x"}]},
        _page(["other/x"], 1),
        _page(["../../etc"], 1),
    ],
    ids=[
        "short",
        "github-incomplete",
        "over-search-cap",
        "malformed",
        "no-total",
        "bad-total",
        "bad-item",
        "no-repository",
        "foreign-owner",
        "traversal",
    ],
)
def test_a_partial_search_is_never_a_complete_fleet(
    monkeypatch: pytest.MonkeyPatch, page: object
) -> None:
    def fake(args: list[str]) -> object:
        _refuse_org(args)
        return page if _page_number(args) == 1 else _page([], 0)

    monkeypatch.setattr(fleet_discover, "_gh_json", fake)
    fleet = fleet_discover.discover_fleet("acme", 100)
    assert fleet["complete"] is False
    assert fleet["errors"]


def test_both_routes_refused_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(_args: list[str]) -> object:
        raise SystemExit("BLOCKED: gh repo list failed: HTTP 403")

    monkeypatch.setattr(fleet_discover, "_gh_json", fake)
    with pytest.raises(SystemExit, match="BLOCKED"):
        fleet_discover.discover_fleet("acme", 100)


def test_the_organization_listing_stays_the_first_choice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake(args: list[str]) -> object:
        assert args[1].startswith("orgs/")
        return [{"name": "a", "full_name": "acme/a"}, {"full_name": "acme/z", "archived": True}]

    monkeypatch.setattr(fleet_discover, "_gh_json", fake)
    fleet = fleet_discover.discover_fleet("acme", 100)
    assert fleet["source"] == "org_listing"
    assert [row["full_name"] for row in fleet["repos"]] == ["acme/a"]
