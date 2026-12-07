"""PR-P2: coordinator tooling in cto_campaign.py.

- B4 / item 4: TRANSFER-PACKET (lanes, PRs with heads, audit, decisions, schedule, merge bar).
- B7: chunked transcript transport, reassembled and sha256-verified by ``digest --chunks``.
- B9: pending-pr lane spec, ``parked-on <pr>`` counts toward ASSIGN eligibility,
  stand-down reconcile.
- Item 11: ``decide retract`` keeps a tombstone; per-campaign id prefix; mirror check.
- Item 13: ``introduces_invariant`` makes tick ask to serialize the lane.
- Item 15: tick lists needs_action / status_category per pool session and every
  unanswered CTO-QUESTION with its age.

Witnesses: Quantum-L9/Cursor-Governance#1518 end-session briefs and the batched briefs
stacked on it (EIE D15 and D18-D27, sce #81/#83, the master run's dormancies).
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
SPEC_SHA = "c" * 40
PENDING_SPEC = f"{GH}:docs/lanes/PENDING.md@{SPEC_SHA}"


class _Origin:
    """Holds exactly the pending PR's spec commit."""

    def has_commit(self, repo: str, sha: str) -> bool:
        return sha == SPEC_SHA

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return sha == SPEC_SHA and path == "docs/lanes/PENDING.md"


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    cto_campaign.init_campaign(
        tmp_path,
        campaign="c1",
        cto_session="session_cto",
        repos=[GH],
        train=None,
        cadence_min=10,
        force=False,
        decision_prefix="C1-",
    )
    return tmp_path


def _lane(ws: Path, agent: str, lane: str, **kw: Any) -> dict[str, Any]:
    return cto_campaign.pool_set(
        ws,
        agent=agent,
        session=f"s_{agent}",
        lane=lane,
        state=kw.pop("state", "working"),
        prs=kw.pop("prs", None),
        repo=None,
        spec=PENDING_SPEC,
        origin=_Origin(),
        **kw,
    )


# ---------------------------------------------------------------- B9


def test_pool_set_accepts_a_spec_published_on_a_pending_pr(ws: Path) -> None:
    entry = _lane(ws, "a", "L1")
    assert entry["spec"] == {"repo": GH, "path": "docs/lanes/PENDING.md", "commit": SPEC_SHA}


def test_a_pending_pr_spec_that_origin_lacks_is_refused(ws: Path) -> None:
    with pytest.raises(cto_campaign.CampaignError, match="not published on origin"):
        cto_campaign.pool_set(
            ws,
            agent="a",
            session="s_a",
            lane="L1",
            state="working",
            prs=None,
            repo=None,
            spec=f"{GH}:docs/lanes/PENDING.md@{'d' * 40}",
            origin=_Origin(),
        )


def test_parked_on_counts_toward_assign_eligibility(ws: Path) -> None:
    _lane(ws, "a", "L1", prs=[12])
    entry = cto_campaign.pool_set(
        ws, agent="a", session=None, lane=None, state=None, prs=None, repo=None, parked_on=12
    )
    assert entry["state"] == "parked-on" and entry["parked_on"] == 12
    assert cto_campaign.assignable_entry(entry)
    rendered = cto_campaign.render_pool(cto_campaign.load_campaign(ws))
    assert "state=parked-on #12" in rendered and "assignable" in rendered
    # Leaving the state drops the PR it was parked on.
    entry = cto_campaign.pool_set(
        ws, agent="a", session=None, lane=None, state="working", prs=None, repo=None
    )
    assert "parked_on" not in entry and not cto_campaign.assignable_entry(entry)
    cto_campaign.validate(cto_campaign.load_campaign(ws), cto_campaign.CAMPAIGN_SCHEMA)


def test_parked_on_state_without_a_pr_is_refused(ws: Path) -> None:
    _lane(ws, "a", "L1")
    with pytest.raises(cto_campaign.CampaignError, match="needs --parked-on"):
        cto_campaign.pool_set(
            ws, agent="a", session=None, lane=None, state="parked-on", prs=None, repo=None
        )


def test_stand_down_reconciles_host_unpushed_work_with_the_final_line(ws: Path) -> None:
    _lane(ws, "a", "L1")
    bad = cto_campaign.reconcile_stand_down(
        ws, agent="a", final_line="CTO-STATUS: stood-down", unpushed=["agent/a/L1"]
    )
    assert not bad["reconciled"] and "agent/a/L1" in bad["gaps"][0]
    assert cto_campaign.load_campaign(ws)["pool"][0]["state"] == "working"
    good = cto_campaign.reconcile_stand_down(
        ws,
        agent="a",
        final_line="CTO-STATUS: stood-down (unpushed: agent/a/L1)",
        unpushed=["agent/a/L1"],
    )
    assert good["reconciled"] and good["gaps"] == []
    assert cto_campaign.load_campaign(ws)["pool"][0]["state"] == "stood-down"


def test_stand_down_reconcile_refuses_a_line_that_is_not_stood_down(ws: Path) -> None:
    _lane(ws, "a", "L1")
    outcome = cto_campaign.reconcile_stand_down(
        ws, agent="a", final_line="CTO-STATUS: idle", unpushed=[]
    )
    assert not outcome["reconciled"]


# ---------------------------------------------------------------- item 13


def test_invariant_lane_beside_siblings_asks_to_serialize(ws: Path) -> None:
    _lane(ws, "a", "L1", introduces_invariant="ruff rule PLR2004")
    assert cto_campaign.invariant_lines(cto_campaign.load_campaign(ws)) == []
    _lane(ws, "b", "L2")
    lines = cto_campaign.invariant_lines(cto_campaign.load_campaign(ws))
    assert len(lines) == 1 and lines[0].startswith("SERIALIZE lane L1")
    assert "L2" in lines[0] and "pre-apply" in lines[0]


# ---------------------------------------------------------------- item 15


def test_pool_summary_lists_needs_action_and_status_category(ws: Path) -> None:
    _lane(ws, "a", "L1")
    _lane(ws, "b", "L2")
    dump = {
        "data": [
            {
                "id": "s_a",
                "status": "idle",
                "post_turn_summary": {
                    "needs_action": "answer CTO-QUESTION on spec",
                    "status_category": "blocked",
                },
            }
        ]
    }
    lines = cto_campaign.pool_summary_lines(dump, cto_campaign.load_campaign(ws)["pool"])
    assert (
        "POOL s_a lane=L1 status_category=blocked needs_action=answer CTO-QUESTION on spec" in lines
    )
    assert "POOL s_b UNKNOWN: not in the list_sessions dump" in lines


def test_unanswered_questions_are_listed_with_their_age(ws: Path) -> None:
    now = datetime(2026, 12, 6, 20, 0, tzinfo=UTC)
    asked = (now - timedelta(minutes=45)).isoformat().replace("+00:00", "Z")
    lines = [
        f"s_a {asked} CTO-QUESTION: may L1 touch the schema?",
        f"s_b {asked} CTO-QUESTION: rebase or merge?",
    ]
    cto_campaign.record_send(ws, send_id="A1", to="s_b", kind="ANSWER")
    out = cto_campaign.unanswered_question_lines(ws, lines, now=now)
    assert len(out) == 1 and out[0].startswith("UNANSWERED s_a asked ")
    assert "(45 min)" in out[0] and "EST" in out[0]


# ---------------------------------------------------------------- B7


def _chunk(cid: str, i: int, n: int, body: str) -> str:
    sha = hashlib.sha256(body.encode()).hexdigest()
    return f"CTO-CHUNK {cid} {i}/{n} sha256={sha}\n{body}\nCTO-CHUNK-END {cid} {i}"


def _events(*texts: str) -> dict[str, Any]:
    return {"data": [{"content": [{"type": "text", "text": t}]} for t in texts]}


def test_chunks_reassemble_in_order_and_verify() -> None:
    dump = _events(_chunk("brief", 2, 2, "line three\nline four"), _chunk("brief", 1, 2, "one"))
    result = cto_campaign.reassemble_chunks(dump)["brief"]
    assert result["complete"] and result["payload"] == "one\nline three\nline four"
    assert result["sha256"] == hashlib.sha256(result["payload"].encode()).hexdigest()


def test_a_missing_or_tampered_chunk_is_incomplete() -> None:
    tampered = _chunk("brief", 1, 2, "one").replace("\none\n", "\nONE\n")
    result = cto_campaign.reassemble_chunks(_events(tampered))["brief"]
    assert not result["complete"] and result["payload"] is None
    assert result["missing"] == [1, 2]
    assert any("sha256" in p for p in result["problems"])


def test_digest_chunks_cli_exits_one_when_incomplete(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dump = tmp_path / "events.json"
    dump.write_text(json.dumps(_events(_chunk("b", 1, 2, "x"))), encoding="utf-8")
    argv = ["--workspace", str(tmp_path), "digest", "--events", str(dump), "--chunks"]
    assert cto_campaign.main(argv) == 1
    assert "CHUNKS b INCOMPLETE: missing [2]" in capsys.readouterr().out


# ---------------------------------------------------------------- B4


def test_transfer_packet_carries_every_section_and_checks_complete(ws: Path) -> None:
    _lane(ws, "a", "L1", prs=[12])
    packet = cto_campaign.transfer_packet(
        ws, to_session="session_new", audit_checker=lambda r, n, h: "no"
    )
    assert cto_campaign.check_transfer_packet(packet) == []
    assert packet.startswith("TRANSFER-PACKET campaign=c1 from=session_cto to=session_new")
    # No tick has observed the PR yet: its head is UNKNOWN, never omitted.
    assert f"{GH}#12 head=UNKNOWN" in packet
    assert "ready-check" in packet
    trimmed = "\n".join(line for line in packet.splitlines() if line != "MERGE BAR:")
    assert cto_campaign.check_transfer_packet(trimmed) == ["missing section MERGE BAR"]


# ---------------------------------------------------------------- item 11


def _ask(ws: Path, decision_id: str, check: Any = None) -> dict[str, Any]:
    return cto_campaign.decide_ask(
        ws,
        decision_id=decision_id,
        question="Which?",
        options=["a:A", "b:B"],
        recommended="a",
        supersedes=None,
        mirror_check=check,
    )


def test_decision_ids_carry_the_campaign_prefix(ws: Path) -> None:
    with pytest.raises(cto_campaign.CampaignError, match="prefix 'C1-'"):
        _ask(ws, "D15")
    assert _ask(ws, "C1-D15")["id"] == "C1-D15"


def test_retract_keeps_a_tombstone_and_the_id_is_never_reused(ws: Path) -> None:
    _ask(ws, "C1-D1")
    tomb = cto_campaign.decide_retract(ws, decision_id="C1-D1", reason="asked in error")
    assert tomb["state"] == "retracted" and tomb["retracted_reason"] == "asked in error"
    cto_campaign.validate(cto_campaign.load_decisions(ws), cto_campaign.DECISIONS_SCHEMA)
    assert cto_campaign.pending(ws) == []
    with pytest.raises(cto_campaign.CampaignError, match="tombstone"):
        _ask(ws, "C1-D1")
    with pytest.raises(cto_campaign.CampaignError, match="not answered"):
        cto_campaign.brief_block(ws, ["C1-D1"])
    with pytest.raises(cto_campaign.CampaignError, match="--reason"):
        cto_campaign.decide_retract(ws, decision_id="C1-D1", reason=" ")


def test_mirror_check_refuses_an_id_the_registry_already_holds(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    records = {GH: {"status": "ok", "decisions": [{"id": "C1-D2", "state": "answered"}]}}
    monkeypatch.setattr(cto_campaign, "remote_records", lambda workspace: records)
    check = cto_campaign.mirror_id_check(ws)
    with pytest.raises(cto_campaign.CampaignError, match="registry mirror"):
        _ask(ws, "C1-D2", check)
    assert _ask(ws, "C1-D3", check)["id"] == "C1-D3"
    records[GH] = {"status": "unknown", "reason": "403", "decisions": None}
    with pytest.raises(cto_campaign.CampaignError, match="cannot check"):
        _ask(ws, "C1-D4", check)


# ---------------------------------------------------------------- item 1: last_checkin


def test_tick_reports_the_previous_checkin_in_operator_time(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cto_campaign, "campaign_notices", lambda campaign: ({}, []))
    monkeypatch.setattr(cto_campaign, "triage_available", lambda: False)
    first = cto_campaign.tick(ws, children={"data": []})
    assert first["last_checkin"] == "never" and first["liveness"][0] == "LAST_CHECKIN never"
    second = cto_campaign.tick(ws, children={"data": []})
    assert second["last_checkin_utc"] == first["ticked_at"]
    assert second["last_checkin"].endswith((" EST", " EDT"))
    assert second["liveness"][0] == f"LAST_CHECKIN {second['last_checkin']}"
    # Without --children the default output is unchanged.
    assert not any(line.startswith("LAST_CHECKIN") for line in cto_campaign.tick(ws)["liveness"])
