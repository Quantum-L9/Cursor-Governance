"""Regressions for the P0 truth defects in docs/command-center/development-plan.md §1."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from ops.autonomy import cto_claims
from ops.command_center import collect, derive_executive, receipts_source
from ops.command_center import snapshot as store
from ops.command_center.github_source import Client, Response
from ops.command_center.window import iso, make_window

AT = "2026-12-16T12:00:00Z"
NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
WINDOW = make_window("today", NOW)
ET = ZoneInfo("America/New_York")


# --- P0-1 ---------------------------------------------------------------------------------


def _release(root: Path, version: str, text: str) -> None:
    path = root / "docs" / "semantic-foundation" / version / "RELEASE_VALIDATION.md"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")


def test_release_status_line_wins_over_history_prose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _release(
        tmp_path,
        "v3.56.0",
        "# v3.56.0\nStatus: **ADMITTED ADDITIVE SUCCESSOR** (ADR-047, 2026-12-11)\n\n"
        "History: the candidate was cut on 12-09; the candidate bundle was re-run; "
        "candidate digest unchanged.\n",
    )
    _release(
        tmp_path,
        "v3.57.0",
        "# v3.57.0\nStatus: ADDITIVE SUCCESSOR CANDIDATE (not admitted)\n",
    )
    _release(tmp_path, "v3.58.0", "# v3.58.0 admitted release\n\nNo status line here.\n")
    monkeypatch.setenv("L9_AUTHORITY_ROOT", str(tmp_path))
    rows = {r["version"]: r for r in receipts_source.foundation_releases(AT)["items"]}
    assert rows["v3.56.0"]["classification"] == "admitted"
    assert rows["v3.56.0"]["classification_source"] == "status_line"
    assert rows["v3.57.0"]["classification"] == "candidate"
    assert rows["v3.58.0"]["classification_source"] == "heading"


# --- P0-2 ---------------------------------------------------------------------------------


def _evidence(repo: str, pulls_section: dict[str, Any], pulls: list[dict[str, Any]]) -> dict:
    ok = {"outcome": "ok"}
    sections = {name: ok for name in ("meta", "runs", "commits", "releases", "attempts")}
    sections["pulls"] = pulls_section
    return {"repository": repo, "access": "ok", "sections": sections, "pulls": pulls}


def test_partial_pulls_section_keeps_read_records() -> None:
    pull = {
        "number": 7,
        "state": "open",
        "created_at": iso(WINDOW.start + timedelta(hours=1)),
        "html_url": "https://github.com/o/r/pull/7",
    }
    obs = derive_executive.derive(
        [
            _evidence("o/r", {"outcome": "rate_limited", "pages_fetched": 1}, [pull]),
            _evidence("o/denied", {"outcome": "denied", "pages_fetched": 0}, [pull]),
        ],
        fleet={"state": "available", "in_scope": ["o/r", "o/denied", "o/unvisited"]},
        local={},
        window=WINDOW,
        observed_at=AT,
        locator="t",
    )
    tile = next(o for o in obs if o["metric_id"] == "exec.prs.open_inventory")
    assert tile["state"] == "partial"
    assert tile["detail"]["by_repository"] == {"o/r": 1}
    uncovered = {r["repository"]: r["outcome"] for r in tile["detail"]["uncovered_repositories"]}
    assert uncovered == {
        "o/r": "rate_limited",
        "o/denied": "denied",
        "o/unvisited": "not visited",
    }


# --- P0-3 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("day", [datetime(2026, 12, 16), datetime(2026, 7, 16)])
def test_window_superseded_at_cutoff_boundary(tmp_path: Path, day: datetime) -> None:
    def at(hour: int, minute: int) -> datetime:
        return day.replace(hour=hour, minute=minute, tzinfo=ET).astimezone(UTC)

    generated = at(4, 59)
    snap = {"generated_at": iso(generated), "window": make_window("today", generated).to_dict()}
    assert store.freshness(snap, tmp_path, now=generated)["stale"] is False
    for moment in (at(5, 0), at(5, 1)):
        fresh = store.freshness(snap, tmp_path, now=moment)
        assert fresh["stale"] is True
        assert any(r.startswith("window superseded: reports") for r in fresh["reasons"])
        assert "age_hours" in fresh


# --- P0-4 ---------------------------------------------------------------------------------


class FakeRest:
    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes

    def get(self, path: str) -> Any:
        base = path.split("?")[0]
        if base not in self.routes:
            raise cto_claims.ClaimsError(f"{base}: HTTP 403")
        return self.routes[base]

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        raise AssertionError("the command center must never write")


def _registry_routes() -> dict[str, Any]:
    doc = cto_claims._new_doc("cc-campaign", "session-a", "o/r", "a" * 40, AT)
    doc["lanes"] = [{"lane": "L1", "paths": ["ops/**"], "pr": 12, "state": "active"}]
    doc["decisions"] = [
        {"id": "D1", "state": "pending", "question": "Ship?", "asked_at": AT},
        {"id": "D2", "state": "answered"},
    ]
    cto_claims.validate_doc(doc)
    return {
        "repos/o/r/issues": [{"number": 5, "title": cto_claims.REGISTRY_TITLE}],
        "repos/o/r/issues/5/comments": [{"id": 99, "body": cto_claims.render_body(doc)}],
        "repos/o/empty/issues": [],
    }


def test_campaigns_read_from_registry_not_stale_ledger() -> None:
    local = {
        "cto_registry": receipts_source.cto_registry(AT, ["o/r"], FakeRest(_registry_routes())),
        "campaigns": {
            "state": "available",
            "ledger_updated": "2026-08-28T19:26:19Z",
            "items": [{"id": "old", "lifecycle": "in_progress"}],
            "source_locator": "ledger",
        },
    }
    obs = derive_executive.derive(
        [], fleet={"in_scope": ["o/r"]}, local=local, window=WINDOW, observed_at=AT, locator="t"
    )
    tile = next(o for o in obs if o["metric_id"] == "exec.campaigns")
    assert tile["state"] == "available" and tile["value"] == 1
    assert tile["detail"]["open"][0]["campaign"] == "cc-campaign"
    assert [d["id"] for d in tile["detail"]["pending_decisions"]] == ["D1"]
    assert tile["detail"]["pending_decisions"][0]["addressee"] == "unknown"
    ledger = next(o for o in obs if o["metric_id"] == "exec.campaigns.ledger")
    assert "2026-08-28" in ledger["label"] and "historical" in ledger["label"]


def test_registry_absent_is_unknown() -> None:
    source = receipts_source.cto_registry(AT, ["o/r", "o/empty"], FakeRest(_registry_routes()))
    assert source["no_registry_record"] == ["o/empty"]
    obs = derive_executive._registry_campaigns(source, AT).to_dict()
    assert obs["state"] == "partial"
    assert "unknown (no registry record): ['o/empty']" in obs["reason"]
    unreadable = receipts_source.cto_registry(AT, ["o/none"], FakeRest({}))
    assert unreadable["state"] == "unavailable"


def test_registry_reader_is_get_only_and_shares_the_collector_budget() -> None:
    seen: list[str] = []

    def fetch(path: str, headers: dict[str, str]) -> Response:
        seen.append(path)
        return Response(200, [], {})

    rest = collect._RegistryRest(Client(fetch=fetch, budget=1))
    assert rest.get("repos/o/r/issues?labels=x") == []
    with pytest.raises(cto_claims.ClaimsError):
        rest.get("repos/o/r/issues?labels=y")
    with pytest.raises(RuntimeError):
        rest.send("POST", "repos/o/r/issues", {})
    assert len(seen) == 1
