"""CAMPAIGN-STATE-CONVERGENCE C5: a merged PR with unmet qualification does not close its lane.

The lane graph distinguishes implemented, integrated, qualified and operational. Only a
qualified (or operational) lane is done and lets its dependents advance; qualification is
the lane's acceptance criteria each bound to evidence on its ledger item
(``cto_campaign.py ledger qualify``). Proven end to end: ledger record -> tick lane graph.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import lane_graph  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
MATRIX = """| Lane | Priority | Wave | Write paths | Decision | Depends on |
|---|---|---|---|---|---|
| A1 | P0 | 1 | `ops/a.py` | - | none |
| B1 | P0 | 2 | `ops/b.py` | - | after A1 |
"""


def _fixtures() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_c5_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _fixtures()
ws = _fx.ws
gh = _fx.gh


@pytest.fixture
def campaign(ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch) -> Path:
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    cto_mode.request(ws, session_id="session_cto")
    _fx._init(ws)
    argv = ["pool", "set", "--agent", "a", "--session", "session_a", "--lane", "A1"]
    assert _fx._cli(ws, *argv, "--spec", _fx.LANE_SPEC, "--state", "working", "--pr", "1") == 0
    item = cto_campaign.ledger_add(ws, kind="request", request="lane A1", source_quote="go")
    assert item["id"] == "L-1"
    (ws.parent / "LANE_MATRIX.md").write_text(MATRIX, encoding="utf-8")
    return ws


def _merge(gh: Any, pr: int) -> None:
    gh.open(pr)
    gh.pulls[pr].update(state="merged", merge_commit="c" * 40, mergeable_state="unknown")


def _graph(ws: Path) -> dict[str, Any]:
    return cto_campaign.tick(ws, lane_matrix=ws.parent / "LANE_MATRIX.md")["lane_graph"]


def _lane(graph: dict[str, Any], lane: str) -> dict[str, Any]:
    return {entry["id"]: entry for entry in graph["lanes"]}[lane]


def test_a_merged_pr_with_unmet_qualification_does_not_close_its_lane(
    campaign: Path, gh: Any
) -> None:
    gh.open(1)
    assert _lane(_graph(campaign), "A1")["stage"] == "implemented"

    _merge(gh, 1)
    graph = _graph(campaign)
    assert _lane(graph, "A1")["state"] == "integrated"
    assert "A1" not in graph["done"]
    assert graph["blocked"]["B1"] == ["A1 integrated"]
    lines = lane_graph.render_lines(graph)
    assert any(line.startswith("UNQUALIFIED A1 integrated") for line in lines)

    cto_campaign.ledger_qualify(
        campaign,
        item_id="L-1",
        lane="A1",
        criteria=[("ops/a.py serves the contract", "run 123: test_a passed at the merge head")],
    )
    graph = _graph(campaign)
    assert _lane(graph, "A1")["state"] == "qualified"
    assert graph["done"] == ["A1"]
    assert "B1" in graph["ready"]

    cto_campaign.ledger_qualify(
        campaign, item_id="L-1", lane="A1", operational="prod smoke 2026-12-21 green"
    )
    assert _lane(_graph(campaign), "A1")["stage"] == "operational"


def test_qualification_without_a_merge_is_not_done(campaign: Path, gh: Any) -> None:
    gh.open(1)
    cto_campaign.ledger_qualify(
        campaign, item_id="L-1", lane="A1", criteria=[("criterion", "evidence")]
    )
    graph = _graph(campaign)
    assert _lane(graph, "A1")["stage"] == "implemented"
    assert "A1" not in graph["done"] and "B1" in graph["blocked"]


@pytest.mark.parametrize(
    ("criteria", "operational", "code"),
    [
        ([("criterion", " ")], None, "LEDGER_QUALIFY_CRITERION_NEEDS_EVIDENCE"),
        ([(" ", "evidence")], None, "LEDGER_QUALIFY_CRITERION_NEEDS_EVIDENCE"),
        ([], None, "LEDGER_QUALIFY_NEEDS_CRITERIA_OR_OPERATIONAL"),
        ([], "running", "LEDGER_OPERATIONAL_NEEDS_QUALIFIED"),
    ],
)
def test_qualification_needs_evidence_for_every_criterion(
    campaign: Path, criteria: list[tuple[str, str]], operational: str | None, code: str
) -> None:
    with pytest.raises(cto_campaign.LedgerError, match=code):
        cto_campaign.ledger_qualify(
            campaign, item_id="L-1", lane="A1", criteria=criteria, operational=operational
        )
    assert cto_campaign.ledger_qualifications(campaign) == {}


def test_an_unreadable_ledger_proves_no_qualification(campaign: Path, gh: Any) -> None:
    cto_campaign.ledger_qualify(
        campaign, item_id="L-1", lane="A1", criteria=[("criterion", "evidence")]
    )
    (campaign / "cto-ledger" / "ledger.json").write_text("{not json", encoding="utf-8")
    _merge(gh, 1)
    assert cto_campaign.ledger_qualifications(campaign) == {}
    assert _lane(_graph(campaign), "A1")["state"] == "integrated"
