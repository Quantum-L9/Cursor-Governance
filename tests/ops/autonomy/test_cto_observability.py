"""CAMPAIGN-STATE-CONVERGENCE C6: what a fresh reader sees is not stale or ambiguous.

Dogfood findings this proves fixed (memory d82282ec, 8e74aacf):

* a decision a later one replaced (FO-10 after FO-11, asked without --supersedes) still read
  as answered; ``decide supersede`` marks it, the tick lists it, and it reaches State;
* pool PR lists were bare numbers; a PR is now stored as owner/name#n whenever its
  repository is known, and every reader (tick, lane graph, State lane aggregate, memory
  snapshot) reads that form and the older bare form alike;
* CTO tooling ran from a governance clone behind origin/main and nothing said so.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_memory_snapshot  # noqa: E402
import cto_state_backend as backend  # noqa: E402
import lane_graph  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _load("test_cto_campaign.py", "_c6_campaign_fixtures")
ws = _fx.ws
gh = _fx.gh


def _ask(ws: Path, did: str, *extra: str) -> None:
    argv = ["decide", "ask", "--question", f"{did}?", "--id", did, "--option", "A:yes"]
    assert _fx._cli(ws, *argv, *extra) == 0
    assert _fx._cli(ws, "decide", "answer", "--id", did, "--answer", "A") == 0


def test_a_replaced_decision_is_marked_superseded_after_the_fact(ws: Path, gh: Any) -> None:
    _fx._init(ws)
    _ask(ws, "FO-10")
    _ask(ws, "FO-11")  # the replacement, asked without --supersedes (the dogfood case)
    states = {d["id"]: d["state"] for d in cto_campaign.load_decisions(ws)["decisions"]}
    assert states == {"FO-10": "answered", "FO-11": "answered"}

    argv = ["decide", "supersede", "--id", "FO-10", "--by", "FO-11", "--reason", "founder FO-11"]
    assert _fx._cli(ws, *argv) == 0
    by_id = {d["id"]: d for d in cto_campaign.load_decisions(ws)["decisions"]}
    assert by_id["FO-10"]["state"] == "superseded"
    assert by_id["FO-10"]["superseded_by"] == "FO-11"
    assert "superseded by FO-11: founder FO-11" in by_id["FO-10"]["note"]
    assert by_id["FO-11"]["supersedes"] == "FO-10"
    assert cto_campaign.tick(ws)["superseded"] == [
        "SUPERSEDED FO-10 by FO-11 (no longer authorises work)"
    ]
    # Twice is refused: a superseded decision is not superseded again.
    assert _fx._cli(ws, *argv) == 1


def test_a_supersession_reaches_the_state_campaign_record(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = _load("test_cto_state_backend.py", "_c6_double").PublishedContractState()
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _fx._init(ws)
    _ask(ws, "FO-10")
    _ask(ws, "FO-11")
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: state)
    argv = ["decide", "supersede", "--id", "FO-10", "--by", "FO-11", "--reason", "FO-11 replaces"]
    assert _fx._cli(ws, *argv) == 0
    record = state.objects[(backend.campaign_scope("c1"), "campaign")][-1]["payload"]
    by_id = {d["id"]: d for d in record["decisions_record"]["decisions"]}
    assert by_id["FO-10"]["state"] == "superseded" and by_id["FO-11"]["supersedes"] == "FO-10"


@pytest.mark.parametrize(
    ("first", "by", "message"),
    [("FO-10", "FO-10", "itself"), ("FO-10", "FO-99", "no decision FO-99")],
)
def test_supersede_refuses_a_bad_link(ws: Path, gh: Any, first: str, by: str, message: str) -> None:
    _fx._init(ws)
    _ask(ws, "FO-10")
    with pytest.raises(cto_campaign.CampaignError, match=message):
        cto_campaign.decide_supersede(ws, decision_id=first, by=by, reason="r")


def test_a_pool_pr_is_stored_with_its_repository_and_every_reader_reads_it(
    ws: Path, gh: Any
) -> None:
    _fx._init(ws)
    argv = ["pool", "set", "--agent", "a", "--session", "session_a", "--lane", "A1"]
    assert _fx._cli(ws, *argv, "--spec", _fx.LANE_SPEC, "--state", "working", "--pr", "7") == 0
    campaign = cto_campaign.load_campaign(ws)
    assert campaign["pool"][0]["prs"] == [f"{GH}#7"]
    gh.open(7)
    gh.pulls[7].update(state="merged", merge_commit="c" * 40)
    observations = cto_campaign.tick(ws)["observations"]
    assert set(observations) == {f"{GH}#7"}

    lanes = lane_graph.parse_matrix("| Lane | Depends on |\n|---|---|\n| A1 | none |\n")
    graph = lane_graph.build(lanes, pool=campaign["pool"], observations=observations, repo=None)
    assert graph["lanes"][0]["state"] == "integrated" and graph["lanes"][0]["prs"] == [7]

    aggregate = backend.lane_aggregates(campaign, observations)["A1"]
    assert aggregate["prs"] == [
        {"number": 7, "state": "merged", "head": observations[f"{GH}#7"]["head"]}
    ]
    assert cto_memory_snapshot._pr_key(GH, f"{GH}#7") == f"{GH}#7"
    assert cto_memory_snapshot._pr_key(GH, 7) == f"{GH}#7"


def test_an_older_bare_number_is_still_read(ws: Path, gh: Any) -> None:
    pool = [{"agent": "a", "session": "s", "lane": "A1", "state": "working", "prs": [7]}]
    lanes = lane_graph.parse_matrix("| Lane | Depends on |\n|---|---|\n| A1 | none |\n")
    graph = lane_graph.build(lanes, pool=pool, observations={f"{GH}#7": {"state": "open"}}, repo=GH)
    assert graph["lanes"][0]["stage"] == "implemented"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def test_a_governance_clone_behind_its_origin_main_is_named(tmp_path: Path) -> None:
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    _git(tmp_path, "init", "-q", "-b", "main", str(origin))
    for root in (origin,):
        _git(root, "config", "user.email", "f@example.invalid")
        _git(root, "config", "user.name", "f")
        _git(root, "commit", "-q", "--allow-empty", "-m", "one")
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    assert cto_campaign.governance_clone_lines(clone) == []
    _git(origin, "commit", "-q", "--allow-empty", "-m", "two")
    _git(clone, "fetch", "-q", "origin")
    (line,) = cto_campaign.governance_clone_lines(clone)
    assert line.startswith(f"GOVERNANCE_CLONE_BEHIND {clone} is 1 commit(s) behind")
    # Unknown (no origin/main) is silent, never reported as current or behind.
    assert cto_campaign.governance_clone_lines(tmp_path / "missing") == []


# ---------------------------------------------------------------- CC-14

_ledger_fx = _load("test_cto_campaign_ledger.py", "_c6_ledger_fixtures")


def _owner_lines(ws: Path, monkeypatch: pytest.MonkeyPatch, tree: dict[str, Any]) -> list[str]:
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    cto_mode.request(ws, session_id="session_cto")
    _fx._init(ws)
    cto_campaign.ledger_add(ws, kind="request", request="lane", source_quote="go")
    cto_campaign.ledger_dispatch(
        ws, item_id="L-1", to="session_child", send_id="M-1", kind="ASSIGN"
    )
    result = cto_campaign.tick(ws, tree=tree)
    return [line for line in result["sweep_lines"] if line.startswith("LEDGER-OWNER")]


def test_an_owner_absent_from_the_dump_is_unverified_not_gone(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CC-14: a live cloud child missing from the local session dump is not gone."""
    tree = {"data": [{"id": "session_cto", "parent_session_id": "", "status": "idle"}]}
    assert _owner_lines(ws, monkeypatch, tree) == [
        "LEDGER-OWNER-UNVERIFIED L-1 session_child: not in the session dump; "
        "confirm with get_session session_child"
    ]


def test_an_owner_the_dump_shows_ended_is_gone(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = {
        "data": [
            {"id": "session_cto", "parent_session_id": "", "status": "idle"},
            {"id": "session_child", "parent_session_id": "session_cto", "status": "archived"},
        ]
    }
    assert _owner_lines(ws, monkeypatch, tree) == ["LEDGER-OWNER-GONE L-1 session_child (archived)"]


def test_the_audit_relay_is_inert_while_the_auditor_hold_stands(
    tmp_path: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CC-14 / FO-8: the hold suppresses AWAITING_AUDIT and RELAY-DUE like `auditor none`;
    the heads stay unaudited (the master audits) and nothing pages a missing auditor."""
    import session_role

    ws = tmp_path / "ws"
    ws.mkdir()
    fx = _ledger_fx
    fx._campaign_with(ws, gh)
    idle = {"data": [{"id": fx.AUDITOR, "status": "idle", "status_bucket": "completed"}]}
    fx._tick(ws, at=fx.T0, children=idle)
    before = fx._tick(ws, at=fx.T0 + timedelta(hours=1), children=idle)
    assert before["awaiting_audit"] and before["relay_due"]  # reproduction
    monkeypatch.setattr(session_role, "auditor_hold_active", lambda: True, raising=False)
    after = fx._tick(ws, at=fx.T0 + timedelta(hours=2), children=idle)
    assert after["awaiting_audit"] == [] and after["relay_due"] == []
    assert after["audit_by"] == "master"
    assert any("AUDITOR HOLD" in line for line in after["liveness"])
    assert after["pending_audit"]  # still unaudited: the master audits them
    monkeypatch.setattr(session_role, "auditor_hold_active", lambda: False, raising=False)
    again = fx._tick(ws, at=fx.T0 + timedelta(hours=3), children=idle)
    assert again["awaiting_audit"]  # hold lifted: the relay pages again
