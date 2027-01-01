"""FP-2 scope expansion (MC-A344): what three CTO audits found the packet could not carry.

Each test names its MC-A344 item. The acceptance is a fresh session recovering a campaign
from the packet without transcripts, so every fact here must be in the packet text.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
DOTGH = "Quantum-L9/.github"
CORE = "Quantum-L9/l9-ci-core"
NOW = datetime(2026, 12, 15, 21, 0, tzinfo=UTC)
WAIVER = "Founder verbatim 2026-12-15: 'No auditor'."
CG_RULE = "auditor PASS at the exact head plus explicit Founder approval per merge; no queue"


def _fakes() -> Any:
    """test_cto_claims.py's FakeRest, loaded by path (one fake, not two)."""
    name = "_l9_cto_claims_fakes"
    module = sys.modules.get(name)
    if module is None:
        path = Path(__file__).resolve().parent / "test_cto_claims.py"
        spec = importlib.util.spec_from_file_location(name, path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


class Router:
    """One in-memory registry per repository."""

    def __init__(self) -> None:
        self.repos: dict[str, Any] = {}

    def _fake(self, path: str) -> Any:
        owner, name = path.split("/")[1:3]
        return self.repos.setdefault(f"{owner}/{name}", _fakes().FakeRest())

    def get(self, path: str) -> Any:
        return self._fake(path).get(path)

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        return self._fake(path).send(method, path, body)


@pytest.fixture
def rest(monkeypatch: pytest.MonkeyPatch) -> Router:
    fake = Router()
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: fake)
    return fake


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    cto_campaign.init_campaign(
        tmp_path,
        campaign="MC",
        cto_session="session_master",
        repos=[GH, CORE],
        train=None,
        cadence_min=10,
        force=False,
        decision_prefix="MC-",
    )
    return tmp_path


def _ask(ws: Path, decision_id: str, question: str = "Proceed?") -> None:
    cto_campaign.decide_ask(
        ws,
        decision_id=decision_id,
        question=question,
        options=["A:yes", "B:no"],
        recommended="A",
        supersedes=None,
    )


def _ruled(ws: Path, decision_id: str, note: str, **kw: Any) -> None:
    _ask(ws, decision_id)
    cto_campaign.decide_answer(ws, decision_id=decision_id, answer="A", note=note, free=False, **kw)


def _sub_cto(ws: Path, agent: str, prs: list[int | str], **kw: Any) -> None:
    """A sub-CTO lane: brief only (no pack spec), as the master pool records them."""
    cto_campaign.pool_set(
        ws,
        agent=agent,
        session=f"s_{agent}",
        lane=kw.pop("lane", f"L-{agent}"),
        state=None,
        prs=prs,
        repo=kw.pop("repo", None),
        brief_sha256="a" * 64,
        **kw,
    )


def _packet(ws: Path, **kw: Any) -> str:
    return cto_campaign.transfer_packet(ws, to_session="session_successor", **kw)


def _section(ws: Path, name: str, **kw: Any) -> list[str]:
    return cto_campaign.packet_section(_packet(ws, **kw), name)


# ------------------------------------------------------------------ item 1


def test_item1_one_agent_lists_prs_in_several_repositories(ws: Path) -> None:
    _sub_cto(ws, "ci", [f"{CORE}#588", f"{GH}#2128"])
    prs = _section(ws, "PRS")
    assert prs[0].startswith(f"{CORE}#588 head=UNKNOWN")
    assert prs[1].startswith(f"{GH}#2128 head=UNKNOWN")
    assert cto_campaign.campaign_prs(cto_campaign.load_campaign(ws), None) == [
        (GH, 2128),
        (CORE, 588),
    ]


# ------------------------------------------------------------------ item 2


def test_item2_an_agent_carries_a_queued_lane_order(ws: Path) -> None:
    _sub_cto(ws, "ca", [], lane="WP1", queue=["WP2", "WP3"])
    assert any(line.endswith("queue=WP2,WP3") for line in _section(ws, "LANES"))
    assert "next ca: WP2 -> WP3" in _section(ws, "FRONTIER")
    with pytest.raises(cto_campaign.CampaignError, match="current, not queued"):
        _sub_cto(ws, "ca", [], lane="WP1", queue=["WP1"])
    cto_campaign.pool_set(
        ws, agent="ca", session=None, lane=None, state=None, prs=None, repo=None, queue=[]
    )
    assert "queue" not in cto_campaign.load_campaign(ws)["pool"][0]


# ------------------------------------------------------------------ item 3


def test_item3_merge_bar_follows_the_campaign_ledger(ws: Path) -> None:
    assert _section(ws, "MERGE BAR") == [
        f"standard (no campaign override recorded): {cto_campaign.TRANSFER_MERGE_BAR}"
    ]
    _ruled(ws, "MC-A220", WAIVER)
    _ruled(ws, "MC-FR-PROTECTED", "Founder: CG and .github merges are mine.")
    cto_campaign.set_merge_bar(
        ws, text="green at live head, not behind or blocked; no auditor", decision_id="MC-A220"
    )
    cto_campaign.set_merge_bar(ws, text=CG_RULE, decision_id="MC-FR-PROTECTED", repo=GH)
    cto_campaign.set_merge_bar(ws, text=CG_RULE, decision_id="MC-FR-PROTECTED", repo=DOTGH)
    assert _section(ws, "MERGE BAR") == [
        "default: green at live head, not behind or blocked; no auditor (ruling MC-A220)",
        f"{DOTGH}: {CG_RULE} (ruling MC-FR-PROTECTED)",
        f"{GH}: {CG_RULE} (ruling MC-FR-PROTECTED)",
    ]


def test_item3_a_merge_bar_needs_an_answered_ruling(ws: Path) -> None:
    _ask(ws, "MC-OPEN")
    with pytest.raises(cto_campaign.CampaignError, match="not answered"):
        cto_campaign.set_merge_bar(ws, text="anything", decision_id="MC-OPEN")


def test_item3_check_refuses_a_bar_whose_ruling_is_no_longer_in_force(ws: Path) -> None:
    _ruled(ws, "MC-A220", WAIVER)
    cto_campaign.set_merge_bar(ws, text="green", decision_id="MC-A220")
    cto_campaign.decide_retract(ws, decision_id="MC-A220", reason="Founder withdrew it")
    gaps = cto_campaign.packet_content_gaps(_packet(ws), now=NOW)
    assert "MERGE BAR: default cites MC-A220, which is not in force" in gaps


# ------------------------------------------------------------------ item 4 + 5


def test_item5_a_routed_decision_stays_open_and_reserved(ws: Path) -> None:
    _ask(ws, "MC-GRANTS", "Save the ADR-111 grants?")
    routed = cto_campaign.decide_route(ws, decision_id="MC-GRANTS", to="founder")
    assert routed["state"] == "routed" and routed["answer"] is None
    packet = _packet(ws)
    decisions = cto_campaign.packet_section(packet, "DECISIONS")
    assert any(
        line.startswith("MC-GRANTS routed to=founder") and "(open, not answered)" in line
        for line in decisions
    )
    assert "reserved MC-GRANTS for founder: Save the ADR-111 grants?" in (
        cto_campaign.packet_section(packet, "AUTHORITY")
    )
    assert "decision MC-GRANTS routed to founder: Save the ADR-111 grants?" in (
        cto_campaign.packet_section(packet, "OBLIGATIONS")
    )
    assert "reserved MC-GRANTS: routed to founder, no lane bound" in (
        cto_campaign.packet_section(packet, "FRONTIER")
    )
    assert [d["id"] for d in cto_campaign.pending(ws)] == ["MC-GRANTS"]
    # Only the Founder's answer closes it; it then reads as a cited ruling.
    cto_campaign.decide_answer(
        ws, decision_id="MC-GRANTS", answer="A", note="Founder: GRANTS SAVED.", free=False
    )
    assert cto_campaign.pending(ws) == []


def test_item5_a_lane_bound_to_a_routed_decision_is_reserved(ws: Path) -> None:
    _ask(ws, "MC-DEPLOY", "Approve production?")
    cto_campaign.decide_route(ws, decision_id="MC-DEPLOY", to="founder")
    _sub_cto(ws, "deploy", [], decisions=["MC-DEPLOY"])
    assert "reserved L-deploy (deploy s_deploy): awaiting MC-DEPLOY (founder)" in _section(
        ws, "FRONTIER"
    )


def test_item5_conditions_and_precedent_travel_with_the_ruling(ws: Path) -> None:
    _ruled(
        ws,
        "MC-A221",
        "Founder: I support Core #588.",
        conditions="subject to exact qualification",
        precedent="supersedes MC-A190 scope",
    )
    decisions = _section(ws, "DECISIONS")
    assert "conditions: subject to exact qualification" in decisions
    assert "precedent: supersedes MC-A190 scope" in decisions
    assert (
        "MC-A221 A — yes: Founder: I support Core #588. "
        "[conditions: subject to exact qualification]"
    ) in _section(ws, "AUTHORITY")


def test_item5_only_a_pending_decision_routes(ws: Path) -> None:
    _ruled(ws, "MC-DONE", "Founder: done.")
    with pytest.raises(cto_campaign.CampaignError, match="only a pending one routes"):
        cto_campaign.decide_route(ws, decision_id="MC-DONE", to="founder")


# ------------------------------------------------------------------ item 6


def test_item6_master_directives_are_rendered_acked_or_not(ws: Path) -> None:
    cto_campaign.record_send(ws, send_id="MC-A344", to="s_child", kind="DIRECTIVE")
    cto_campaign.record_send(ws, send_id="MC-A345", to="s_child", kind="ASSIGN")
    cto_campaign.ack_send(ws, "MC-A345", how="echoed")
    directives = _section(ws, "DIRECTIVES")
    assert any(line.startswith("MC-A344 DIRECTIVE to s_child") for line in directives)
    assert any(line.startswith("MC-A345 ASSIGN to s_child") for line in directives)
    assert directives[0].endswith("unacknowledged") and directives[1].endswith(" acked")


# ------------------------------------------------------------------ item 7


def test_item7_registry_mirror_carries_pool_and_obligations(ws: Path, rest: Router) -> None:
    _sub_cto(ws, "ci", [f"{CORE}#588"], queue=["NEXT"])
    _ask(ws, "MC-Q", "Merge order?")
    cto_campaign.push_ledger(ws)
    schema = json.loads(cto_claims.CLAIMS_SCHEMA_PATH.read_text(encoding="utf-8"))
    for repo in (cto_campaign.load_campaign(ws)["repos"][0],):  # the home repository
        (doc,) = [d for d in rest.repos[repo].docs() if d["campaign"] == "MC"]
        jsonschema.validate(doc, schema)
        assert doc["pool"] == [
            {
                "agent": "ci",
                "session": "s_ci",
                "lane": "L-ci",
                "state": "assigned",
                "prs": [f"{CORE}#588"],
                "queue": ["NEXT"],
            }
        ]
        assert "decision MC-Q pending: Merge order?" in doc["obligations"]


def test_item7_succession_reinitializes_never_adopts(ws: Path, tmp_path_factory: Any) -> None:
    _sub_cto(ws, "ci", [f"{CORE}#588"])
    _ruled(ws, "MC-A220", WAIVER)
    cto_campaign.set_merge_bar(ws, text="green", decision_id="MC-A220")
    cto_campaign.set_no_auditor(ws, reason="MC-A220: the master audits")
    successor = tmp_path_factory.mktemp("successor")
    source = cto_campaign.state_dir(ws)
    with pytest.raises(cto_campaign.CampaignError, match="new campaign id"):
        cto_campaign.carry_campaign(
            successor, source=source, campaign="MC", cto_session="session_new"
        )
    carried = cto_campaign.carry_campaign(
        successor, source=source, campaign="MC-2", cto_session="session_new"
    )
    assert carried["campaign"] == "MC-2" and carried["cto_session"] == "session_new"
    assert carried["carried_from"]["campaign"] == "MC"
    assert carried["carried_from"]["cto_session"] == "session_master"
    assert set(carried["carried_from"]["sources"]) == {
        "campaign.json",
        "decisions.json",
        "auditors.json",
    }
    assert "adopted_from" not in carried
    assert carried["checkin"]["last_tick_at"] is None
    packet = _packet(successor)
    assert packet.startswith("TRANSFER-PACKET campaign=MC-2 from=session_new")
    assert "default: green (ruling MC-A220)" in cto_campaign.packet_section(packet, "MERGE BAR")
    assert any(
        line.startswith("none: audited_by=master")
        for line in cto_campaign.packet_section(packet, "AUDITORS")
    )
    assert cto_campaign.packet_section(packet, "PRS")[0].startswith(f"{CORE}#588")


# ------------------------------------------------------------------ item 9


def test_item9_schedule_names_the_bound_check_in(ws: Path) -> None:
    assert "check-in: none bound" in _section(ws, "SCHEDULE")
    gaps = cto_campaign.packet_content_gaps(_packet(ws), now=NOW)
    assert "SCHEDULE: no recurring check-in bound (`checkin-bind`)" in gaps
    cto_campaign.bind_checkin(ws, kind="send_later", trigger_id="trig_9", schedule="+50m")
    assert any(
        line.startswith("check-in: send_later trig_9 schedule=+50m bound_at=")
        for line in _section(ws, "SCHEDULE")
    )
    with pytest.raises(cto_campaign.CampaignError, match="create_trigger or send_later"):
        cto_campaign.bind_checkin(ws, kind="cron", trigger_id="x")


# ------------------------------------------------------------------ item 10


def test_item10_check_refuses_a_lane_in_an_unknown_state(ws: Path) -> None:
    cto_campaign.pool_set(
        ws, agent="lost", session="s_lost", lane=None, state="unknown", prs=None, repo=None
    )
    gaps = cto_campaign.packet_content_gaps(_packet(ws), now=NOW)
    assert "LANES lost: state unknown (stale lane; re-read its session)" in gaps


def test_item10_audit_flag_is_valid_without_a_receiver(
    ws: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cto_campaign, "audit_at_head", lambda repo, pr, head: "none")
    assert cto_campaign.main(["--workspace", str(ws), "transfer-packet", "--audit"]) == 0
    assert "to=(unaddressed)" in capsys.readouterr().out


# ------------------------------------------------------------------ item 11


def test_item11_the_auditor_role_is_in_the_packet(ws: Path) -> None:
    assert _section(ws, "AUDITORS") == []
    cto_campaign.set_auditors(ws, ["session_cg_auditor"])
    assert _section(ws, "AUDITORS") == ["session_cg_auditor registered auditor"]
    cto_campaign.set_no_auditor(ws, reason="MC-A220: no auditor for these campaigns")
    (line,) = _section(ws, "AUDITORS")
    assert line.startswith(
        "none: audited_by=master reason=MC-A220: no auditor for these campaigns at="
    )
