"""CAMPAIGN-STATE-CONVERGENCE C4: directed and autonomous work get identical admission.

ADR-0063: the lane graph is the one readiness authority for CTO lanes. A ledger dispatch
bound to a lane (directed work) is refused while the graph says the lane is not ready; the
/lcto-pec fill (autonomous work) takes its dependency status from the same graph instead of
the queue's own ``done`` flags. Proven here, end to end through the tick:

* a lane whose dependency is merged but not qualified is refused by both paths, and admitted
  by both once the dependency is qualified;
* the gate fails closed when the bound lane matrix cannot be read;
* a lane must exist in the matrix to be bound, and an item binds to one lane only.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import consumer_registry  # noqa: E402
import cto_campaign  # noqa: E402
import lane_graph  # noqa: E402

MATRIX = """| Lane | Priority | Wave | Write paths | Decision | Depends on |
|---|---|---|---|---|---|
| A1 | P0 | 1 | `ops/a.py` | - | none |
| B1 | P0 | 2 | `ops/b.py` | - | after A1 |
"""


def _fixtures() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_c4_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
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
    assert (
        cto_campaign.ledger_add(ws, kind="request", request="lane A1", source_quote="go")["id"]
        == "L-1"
    )
    item = cto_campaign.ledger_add(ws, kind="request", request="lane B1", source_quote="go")
    assert item["id"] == "L-2"
    (ws.parent / "LANE_MATRIX.md").write_text(MATRIX, encoding="utf-8")
    cto_campaign.ledger_bind_lane(
        ws, item_id="L-2", lane="B1", lane_matrix=ws.parent / "LANE_MATRIX.md"
    )
    cto_campaign.ledger_dispatch(ws, item_id="L-2", to="session_b", send_id="s-b1", kind="ASSIGN")
    gh.open(1)
    return ws


@pytest.fixture
def queue(tmp_path: Path) -> Path:
    root = tmp_path / "pec"
    (root / "specs").mkdir(parents=True)
    (root / "specs" / "lane.md").write_text("# spec\n", encoding="utf-8")
    lanes = [
        # The queue claims A1 is done; only the lane graph may decide that (C4).
        {"lane": "A1", "state": "done", "paths": ["ops/a.py"]},
        {"lane": "B1", "state": "queued", "paths": ["ops/b.py"], "depends_on": ["A1"]},
    ]
    document = {
        "schema": "l9.pec-lane-queue/v1",
        "grants_permission": False,
        "root": str(root),
        "repo": "o/r",
        "lanes": [
            {"spec": "specs/lane.md", "campaign_source": "c.md", "ws": "/tmp/ws", **lane}
            for lane in lanes
        ],
    }
    path = root / "pec-queue.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _tick(ws: Path, queue: Path) -> dict[str, Any]:
    return cto_campaign.tick(
        ws,
        lane_matrix=ws.parent / "LANE_MATRIX.md",
        pec_queue=queue,
        pec_counter=lambda: 0,
        pec_cap=8,
        pec_open_prs=lambda _repo: {},
    )


def _directed(ws: Path) -> str | None:
    return cto_campaign.ledger_gate_denial(
        ws, item_id="L-2", send_id="s-b1", kind="ASSIGN", recipient="session_b"
    )


def _autonomous(result: dict[str, Any]) -> bool:
    return "B1" in result["pec_fill"]["ready"]


@pytest.mark.optional_consumer
def test_directed_and_autonomous_work_get_identical_admission(
    campaign: Path, gh: Any, queue: Path
) -> None:
    result = _tick(campaign, queue)
    assert result["pec_fill"]["dependency_authority"] == "lane_graph"
    assert not _autonomous(result)
    assert "lane graph" in result["pec_fill"]["waiting"]["B1"]
    denial = _directed(campaign)
    assert denial and "lane B1" in denial and "blocked by A1" in denial

    # Merged is integrated, not done: both paths still refuse.
    gh.pulls[1].update(state="merged", merge_commit="c" * 40, mergeable_state="unknown")
    result = _tick(campaign, queue)
    assert lane_graph.admission(result["lane_graph"], "B1")[0] is False
    assert not _autonomous(result)
    assert result["pec_fill"]["waiting"]["B1"] == "serial: dependency A1 (integrated) (lane graph)"
    assert _directed(campaign) is not None

    cto_campaign.ledger_qualify(
        campaign, item_id="L-1", lane="A1", criteria=[("a.py serves", "run 1: test_a passed")]
    )
    result = _tick(campaign, queue)
    assert lane_graph.admission(result["lane_graph"], "B1") == (True, "ready")
    assert _autonomous(result)
    assert _directed(campaign) is None


def test_the_gate_fails_closed_on_an_unreadable_lane_matrix(campaign: Path, queue: Path) -> None:
    _tick(campaign, queue)
    (campaign.parent / "LANE_MATRIX.md").unlink()
    denial = _directed(campaign)
    assert denial and "cannot be judged" in denial


def test_a_lane_must_be_in_the_matrix_and_an_item_binds_one_lane(campaign: Path) -> None:
    matrix = campaign.parent / "LANE_MATRIX.md"
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_BIND_LANE_UNKNOWN"):
        cto_campaign.ledger_bind_lane(campaign, item_id="L-1", lane="Z9", lane_matrix=matrix)
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_BIND_LANE_MISMATCH"):
        cto_campaign.ledger_bind_lane(campaign, item_id="L-2", lane="A1", lane_matrix=matrix)


def test_an_unbound_item_is_admitted_as_before(campaign: Path, queue: Path) -> None:
    cto_campaign.ledger_dispatch(
        campaign, item_id="L-1", to="session_a", send_id="s-a1", kind="ASSIGN"
    )
    _tick(campaign, queue)
    assert (
        cto_campaign.ledger_gate_denial(
            campaign, item_id="L-1", send_id="s-a1", kind="ASSIGN", recipient="session_a"
        )
        is None
    )


@pytest.mark.optional_consumer
def test_the_queue_still_decides_outside_a_campaign_tick(queue: Path) -> None:
    pec_fill = consumer_registry.provider(cto_campaign.FILL_POINT)
    assert pec_fill.QUEUE_SCHEMA == json.loads(queue.read_text(encoding="utf-8"))["schema"]
    result = pec_fill.compute(pec_fill.load_queue(queue), running=0, cap=8, open_pr_paths={})
    assert result["dependency_authority"] == "queue"
    assert "B1" in result["ready"]
