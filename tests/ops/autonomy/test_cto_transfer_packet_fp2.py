"""FP-2 organizational continuity: the TRANSFER-PACKET carries all five recovery items.

A successor Master CTO given only the packet must recover (1) campaigns and ownership,
(2) outstanding obligations, (3) applicable authority and settled decisions, (4) current
evidence and dependencies, and (5) the next authorized execution frontier, from recorded
state alone, and the FP-2 witness must pass only when the frontier it reconstructs
matches the current one item for item.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
import cto_campaign  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
SPEC_SHA = "c" * 40
SPEC = f"{GH}:docs/lanes/PENDING.md@{SPEC_SHA}"
RULING = "Founder verbatim 2026-12-15: 'AUTHORIZE RELAUNCH.' Merges reserved for CG."


class _Origin:
    def has_commit(self, repo: str, sha: str) -> bool:
        return sha == SPEC_SHA

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return sha == SPEC_SHA and path == "docs/lanes/PENDING.md"


def _lane(ws: Path, agent: str, lane: str, state: str, prs: list[int], **kw: Any) -> None:
    cto_campaign.pool_set(
        ws,
        agent=agent,
        session=f"s_{agent}",
        lane=lane,
        state=state,
        prs=prs,
        repo=None,
        spec=SPEC,
        origin=_Origin(),
        **kw,
    )


def _ask(ws: Path, decision_id: str, question: str) -> None:
    cto_campaign.decide_ask(
        ws,
        decision_id=decision_id,
        question=question,
        options=["A:authorize", "B:hold"],
        recommended="A",
        supersedes=None,
    )


def _observe(ws: Path, observations: dict[str, dict[str, Any]]) -> None:
    path = cto_campaign.snapshot_path(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"observations": observations}), encoding="utf-8")


def _sends(ws: Path, sends: list[dict[str, Any]]) -> None:
    path = cto_campaign.sends_path(ws)
    path.write_text(
        json.dumps({"schema": cto_campaign.SENDS_SCHEMA, "sends": sends}), encoding="utf-8"
    )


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
    cto_campaign.bind_checkin(tmp_path, kind="create_trigger", trigger_id="trig_1", schedule="*/10")
    _ask(tmp_path, "C1-1", "Relaunch the campaigns?")
    cto_campaign.decide_answer(tmp_path, decision_id="C1-1", answer="A", note=RULING, free=False)
    _ask(tmp_path, "C1-2", "Approve the production redeploy?")
    _ask(tmp_path, "C1-3", "Unpark the D3 fix?")
    _lane(tmp_path, "builder", "L-ACTIVE", "working", [11], decisions=["C1-1"])
    _lane(tmp_path, "waiter", "L-WAIT", "working", [12], decisions=["C1-2"])
    _lane(tmp_path, "merger", "L-READY", "ready-to-merge", [13, 14])
    _lane(tmp_path, "asker", "L-Q", "question", [])
    _lane(tmp_path, "spare", None, "idle", [])
    _observe(
        tmp_path,
        {
            f"{GH}#11": {
                "state": "open",
                "head": "a" * 40,
                "base": "main",
                "default_branch": "main",
                "mergeable_state": "clean",
            },
            f"{GH}#12": {
                "state": "open",
                "head": "b" * 40,
                "base": "lane/parent",
                "default_branch": "main",
                "mergeable_state": "blocked",
                "failing": ["Test Suite"],
            },
            f"{GH}#13": {
                "state": "open",
                "head": "d" * 40,
                "base": "main",
                "default_branch": "main",
                "mergeable_state": "clean",
            },
            f"{GH}#14": {
                "state": "merged",
                "head": "e" * 40,
                "base": "main",
                "default_branch": "main",
                "merge_commit": "f" * 40,
            },
        },
    )
    _sends(
        tmp_path,
        [
            {
                "id": "C1-S1",
                "to": "s_builder",
                "kind": "ASSIGN",
                "sent_at_utc": "2026-12-15T20:00:00Z",
                "acked": None,
            },
            {
                "id": "C1-S2",
                "to": "s_merger",
                "kind": "READY",
                "pr": f"{GH}#13",
                "sent_at_utc": "2026-12-15T20:01:00Z",
                "acked": {"how": "echoed", "at_utc": "2026-12-15T20:02:00Z"},
            },
        ],
    )
    return tmp_path


def _packet(ws: Path, **kw: Any) -> str:
    return cto_campaign.transfer_packet(ws, to_session="session_successor", **kw)


def test_packet_is_complete_and_names_every_section(ws: Path) -> None:
    packet = _packet(ws)
    assert cto_campaign.check_transfer_packet(packet) == []
    for name in ("OBLIGATIONS", "DEPENDENCIES", "FRONTIER", "SOURCES"):
        assert name in cto_campaign.TRANSFER_SECTIONS
        trimmed = "\n".join(line for line in packet.splitlines() if line != f"{name}:")
        assert cto_campaign.check_transfer_packet(trimmed) == [f"missing section {name}"]


def test_item1_campaigns_and_ownership(ws: Path) -> None:
    lanes = cto_campaign.packet_section(_packet(ws), "LANES")
    assert any(
        line.startswith("builder lane=L-ACTIVE state=working session=s_builder")
        and f"repo={GH}" in line
        and "decisions=C1-1" in line
        for line in lanes
    )
    assert any(line.startswith("spare lane=- state=idle session=s_spare") for line in lanes)


def test_item2_outstanding_obligations(ws: Path) -> None:
    obligations = cto_campaign.packet_section(_packet(ws), "OBLIGATIONS")
    assert "decision C1-2 pending: Approve the production redeploy?" in obligations
    assert "decision C1-3 pending: Unpark the D3 fix?" in obligations
    assert any(line.startswith("send C1-S1 ASSIGN to s_builder") for line in obligations)
    assert not any("C1-S2" in line for line in obligations), "an acknowledged send is done"
    assert f"{GH}#14 satisfied: merged at {'f' * 40}" in obligations
    assert f"{GH}#12 red: Test Suite (fix-first)" in obligations
    assert not any("C1-1" in line for line in obligations), "a settled ruling is no obligation"


def test_item3_authority_cites_recorded_rulings_never_re_requests(ws: Path) -> None:
    packet = _packet(ws)
    decisions = cto_campaign.packet_section(packet, "DECISIONS")
    answered = next(line for line in decisions if line.startswith("C1-1 "))
    assert "answered answer=A — authorize" in answered
    assert f"ruling: {RULING}" in decisions
    assert "settled rulings are cited by id; an answered decision is never re-requested" in (
        decisions
    )
    assert not any("C1-1" in item for item in cto_campaign.packet_section(packet, "FRONTIER"))


def test_item4_evidence_and_dependencies(ws: Path) -> None:
    packet = _packet(ws)
    prs = cto_campaign.packet_section(packet, "PRS")
    assert f"{GH}#12 head={'b' * 40} state=open mergeable_state=blocked failing=Test Suite" in prs
    dependencies = cto_campaign.packet_section(packet, "DEPENDENCIES")
    assert f"{GH}#12 base=lane/parent stacked (merges after its base lands)" in dependencies
    assert f"{GH}#11 base=main" in dependencies
    sources = cto_campaign.packet_section(packet, "SOURCES")
    assert any(line.startswith("campaign.json sha256=") for line in sources)
    assert any(line.startswith("decisions.json sha256=") for line in sources)
    assert any(line.startswith("tick-snapshot.json sha256=") for line in sources)


def test_item5_frontier_is_derived_item_for_item(ws: Path) -> None:
    frontier = cto_campaign.packet_section(_packet(ws), "FRONTIER")
    assert frontier == [
        f"continue L-ACTIVE (builder s_builder): {GH}#11@{'a' * 40}",
        "blocked L-WAIT (waiter s_waiter): awaiting decision C1-2",
        f"merge-candidate L-READY (merger s_merger): {GH}#13@{'d' * 40} (merge bar applies)",
        "answer L-Q (asker s_asker): lane is in state question",
        "assignable - (spare s_spare)",
        "operator-decision C1-3: pending, no lane bound",
    ]


def test_unobserved_pr_is_unknown_in_the_frontier(ws: Path) -> None:
    _lane(ws, "late", "L-LATE", "assigned", [99])
    frontier = cto_campaign.packet_section(_packet(ws), "FRONTIER")
    assert f"continue L-LATE (late s_late): {GH}#99@UNKNOWN" in frontier


def test_committed_export_rebuilds_the_same_packet(ws: Path, tmp_path_factory: Any) -> None:
    export = tmp_path_factory.mktemp("export")
    for name in ("campaign.json", "decisions.json", "sends.json", "tick-snapshot.json"):
        shutil.copy(cto_campaign.state_dir(ws) / name, export / name)
    elsewhere = tmp_path_factory.mktemp("successor")
    from_export = _packet(elsewhere, state_dir_override=export)
    from_live = _packet(ws)
    for name in cto_campaign.TRANSFER_SECTIONS:
        assert cto_campaign.packet_section(from_export, name) == cto_campaign.packet_section(
            from_live, name
        ), name


def _train(ws: Path) -> None:
    """A train whose execution order differs from its prs array order (cto_train.py)."""
    cto_campaign.default_train_path(ws).write_text(
        json.dumps(
            {
                "schema": cto_campaign.TRAIN_SCHEMA,
                "repo": GH,
                "prs": [{"number": 13}, {"number": 14}],
                "order": [14, 13],
            }
        ),
        encoding="utf-8",
    )


def test_train_dependency_follows_its_explicit_order(ws: Path) -> None:
    """Codex P2 on #2144: the executor runs train["order"], not the prs array order."""
    _train(ws)
    packet = _packet(ws)
    assert f"train {GH}: 14 -> 13" in cto_campaign.packet_section(packet, "DEPENDENCIES")
    assert any(
        line.startswith("train.json sha256=")
        for line in cto_campaign.packet_section(packet, "SOURCES")
    )


def test_exported_train_survives_a_rebuild(ws: Path, tmp_path_factory: Any) -> None:
    """Codex P2 on #2144: --state-dir must not silently drop an exported train."""
    _train(ws)
    export = tmp_path_factory.mktemp("export")
    for name in ("campaign.json", "decisions.json", "tick-snapshot.json", "train.json"):
        shutil.copy(cto_campaign.state_dir(ws) / name, export / name)
    rebuilt = _packet(tmp_path_factory.mktemp("successor"), state_dir_override=export)
    assert f"train {GH}: 14 -> 13" in cto_campaign.packet_section(rebuilt, "DEPENDENCIES")
    (export / "train.json").unlink()
    without = _packet(tmp_path_factory.mktemp("successor2"), state_dir_override=export)
    assert "train.json absent" in cto_campaign.packet_section(without, "SOURCES")


def test_export_without_a_campaign_is_refused(tmp_path: Path) -> None:
    with pytest.raises(cto_campaign.CampaignError, match="no campaign at"):
        _packet(tmp_path, state_dir_override=tmp_path)


def test_witness_passes_on_the_current_frontier_and_fails_on_drift(ws: Path) -> None:
    received = _packet(ws)
    assert cto_campaign.witness_frontier(received, _packet(ws)) == []
    _lane(ws, "spare", "L-NEW", "assigned", [])
    gaps = cto_campaign.witness_frontier(received, _packet(ws))
    assert "only in received: assignable - (spare s_spare)" in gaps
    assert "only in current: continue L-NEW (spare s_spare)" in gaps


def test_witness_fails_on_an_incomplete_or_reordered_packet(ws: Path) -> None:
    current = _packet(ws)
    trimmed = "\n".join(line for line in current.splitlines() if line != "SOURCES:")
    assert cto_campaign.witness_frontier(trimmed, current) == [
        "received packet: missing section SOURCES"
    ]
    lines = current.splitlines()
    start = lines.index("FRONTIER:") + 1
    lines[start], lines[start + 1] = lines[start + 1], lines[start]
    assert cto_campaign.witness_frontier("\n".join(lines), current) == [
        "same frontier items in a different order"
    ]


def _ticked(ws: Path, at: str) -> None:
    """What `tick` writes: campaign.json's last tick and the snapshot bound to it."""
    campaign = cto_campaign.load_campaign(ws)
    campaign["checkin"]["last_tick_at"] = at
    cto_campaign.save_campaign(ws, campaign)
    path = cto_campaign.snapshot_path(ws)
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    snapshot["campaign_tick_at"] = at
    path.write_text(json.dumps(snapshot), encoding="utf-8")


def _audited(ws: Path) -> str:
    return _packet(ws, audit_checker=lambda repo, pr, head: "none")


NOW = datetime(2026, 12, 15, 21, 0, tzinfo=UTC)


def test_authority_lists_the_rulings_in_force(ws: Path) -> None:
    authority = cto_campaign.packet_section(_packet(ws), "AUTHORITY")
    assert authority == [f"C1-1 A — authorize: {RULING}"]


def test_check_refuses_a_structurally_complete_but_useless_packet(ws: Path) -> None:
    """The master's baseline: headers present, content unusable, `--check` said complete."""
    packet = _packet(ws)
    assert cto_campaign.check_transfer_packet(packet) == []
    gaps = cto_campaign.packet_content_gaps(packet, now=NOW)
    assert f"AUDIT {GH}#11: not read (build with --audit)" in gaps
    assert "SCHEDULE: no tick recorded" in gaps


def test_check_passes_a_current_audited_packet(ws: Path) -> None:
    _ticked(ws, "2026-12-15T20:55:00Z")
    assert cto_campaign.packet_content_gaps(_audited(ws), now=NOW) == []


def test_check_refuses_a_stale_tick(ws: Path) -> None:
    _ticked(ws, "2026-12-15T20:07:00Z")
    assert cto_campaign.packet_content_gaps(_audited(ws), now=NOW) == [
        "SCHEDULE: last tick 2026-12-15T20:07:00Z is 53 min old (limit 20 min)"
    ]


def test_check_refuses_unobserved_prs_and_unknown_frontier_items(ws: Path) -> None:
    _ticked(ws, "2026-12-15T20:55:00Z")
    _lane(ws, "late", "L-LATE", "assigned", [99])
    gaps = cto_campaign.packet_content_gaps(_audited(ws), now=NOW)
    assert f"PRS {GH}#99: not observed (run `tick` before transfer)" in gaps
    assert f"FRONTIER: unresolved item: continue L-LATE (late s_late): {GH}#99@UNKNOWN" in gaps


def test_check_refuses_an_answer_without_its_recorded_ruling(ws: Path) -> None:
    _ticked(ws, "2026-12-15T20:55:00Z")
    cto_campaign.decide_answer(ws, decision_id="C1-3", answer="B", note=None, free=False)
    gaps = cto_campaign.packet_content_gaps(_audited(ws), now=NOW)
    assert gaps == [
        "AUTHORITY C1-3: answered without the recorded ruling "
        "(record the Founder's words with `decide answer --note`)"
    ]


def test_check_cli_judges_content(
    ws: Path, tmp_path_factory: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    packet_file = tmp_path_factory.mktemp("packet") / "packet.txt"
    packet_file.write_text(_packet(ws), encoding="utf-8")
    argv = ["--workspace", str(ws), "transfer-packet", "--check", str(packet_file)]
    assert cto_campaign.main(argv) == 1
    assert "INCOMPLETE: " in capsys.readouterr().out
    _ticked(ws, cto_campaign.now_iso())
    packet_file.write_text(_audited(ws), encoding="utf-8")
    assert cto_campaign.main(argv) == 0
    assert "TRANSFER-PACKET complete" in capsys.readouterr().out


def test_witness_cli_exit_codes(
    ws: Path, tmp_path_factory: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    packet_file = tmp_path_factory.mktemp("packet") / "packet.txt"
    packet_file.write_text(_packet(ws), encoding="utf-8")
    argv = ["--workspace", str(ws), "transfer-packet", "--witness", str(packet_file)]
    assert cto_campaign.main(argv) == 0
    assert "WITNESS PASS" in capsys.readouterr().out
    _lane(ws, "spare", "L-NEW", "assigned", [])
    assert cto_campaign.main(argv) == 1
    assert "WITNESS FAIL" in capsys.readouterr().out


def _export(ws: Path, root: Path, without: str | None = None) -> Path:
    export = root / "export"
    export.mkdir()
    for path in cto_campaign.state_dir(ws).iterdir():
        if path.is_file() and path.name != without:
            shutil.copy(path, export / path.name)
    return export


def _rebuilt(root: Path, export: Path) -> str:
    successor = root / "successor"
    successor.mkdir()
    return _packet(
        successor, state_dir_override=export, audit_checker=lambda repo, pr, head: "none"
    )


def test_check_passes_a_complete_export(ws: Path, tmp_path_factory: Any) -> None:
    _ticked(ws, "2026-12-15T20:55:00Z")
    root = tmp_path_factory.mktemp("full")
    packet = _rebuilt(root, _export(ws, root))
    assert cto_campaign.packet_content_gaps(packet, now=NOW) == []
    assert "binding campaign=c1 decision_prefix=C1- ledger_campaign=c1" in (
        cto_campaign.packet_section(packet, "SOURCES")
    )


def test_check_refuses_an_export_without_decisions_json(ws: Path, tmp_path_factory: Any) -> None:
    """F-fpintel-01: the Founder-pending lane must not turn into `continue`."""
    _ticked(ws, "2026-12-15T20:55:00Z")
    root = tmp_path_factory.mktemp("nodecisions")
    packet = _rebuilt(root, _export(ws, root, without="decisions.json"))
    gaps = cto_campaign.packet_content_gaps(packet, now=NOW)
    assert any(gap.startswith("SOURCES: decisions.json absent") for gap in gaps)
    assert "LANES builder: binds decision C1-1, absent from DECISIONS" in gaps
    assert "LANES waiter: binds decision C1-2, absent from DECISIONS" in gaps


def test_check_refuses_another_campaigns_decisions(
    ws: Path, tmp_path_factory: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """F-fpintel-02: a ruling of campaign c2 is not c1's AUTHORITY."""
    _ticked(ws, "2026-12-15T20:55:00Z")
    other = tmp_path_factory.mktemp("c2")
    cto_campaign.init_campaign(
        other,
        campaign="c2",
        cto_session="other_cto",
        repos=[GH],
        train=None,
        cadence_min=10,
        force=False,
        decision_prefix="C2-",
    )
    _ask(other, "C2-9", "Delete production?")
    cto_campaign.decide_answer(
        other, decision_id="C2-9", answer="A", note="Founder: yes for c2 only", free=False
    )
    root = tmp_path_factory.mktemp("foreign")
    export = _export(ws, root)
    shutil.copy(cto_campaign.decisions_path(other), export / "decisions.json")
    packet = _rebuilt(root, export)
    gaps = cto_campaign.packet_content_gaps(packet, now=NOW)
    assert "DECISIONS: ledger belongs to campaign c2, not c1" in gaps
    assert "DECISIONS C2-9: outside this campaign's decision_prefix C1-" in gaps
    # An unstamped ledger (written before the stamp) is still bound by the prefix.
    ledger = json.loads((export / "decisions.json").read_text(encoding="utf-8"))
    del ledger["campaign"]
    (export / "decisions.json").write_text(json.dumps(ledger), encoding="utf-8")
    root2 = tmp_path_factory.mktemp("foreign_unstamped")
    unstamped = _rebuilt(root2, export)
    assert "DECISIONS C2-9: outside this campaign's decision_prefix C1-" in (
        cto_campaign.packet_content_gaps(unstamped, now=NOW)
    )
    packet_file = root / "packet.txt"
    packet_file.write_text(packet, encoding="utf-8")
    argv = ["--workspace", str(ws), "transfer-packet", "--check", str(packet_file)]
    assert cto_campaign.main(argv) == 1
    assert "ledger belongs to campaign c2" in capsys.readouterr().out


def test_a_foreign_ledger_is_never_restamped(ws: Path, tmp_path_factory: Any) -> None:
    """F-fpintel-02: writing a ledger stamped for another campaign is refused."""
    ledger = cto_campaign.load_decisions(ws)
    assert ledger["campaign"] == "c1"
    ledger["campaign"] = "c2"
    with pytest.raises(cto_campaign.CampaignError, match="belongs to campaign 'c2'"):
        cto_campaign.save_decisions(ws, ledger)


def test_check_refuses_a_snapshot_from_another_tick(ws: Path, tmp_path_factory: Any) -> None:
    """F-fpintel-03: observations from an older tick do not pass the freshness gate."""
    _ticked(ws, "2026-12-10T00:00:00Z")
    stale = cto_campaign.snapshot_path(ws).read_text(encoding="utf-8")
    _ticked(ws, "2026-12-15T20:55:00Z")
    cto_campaign.snapshot_path(ws).write_text(stale, encoding="utf-8")
    gaps = cto_campaign.packet_content_gaps(_audited(ws), now=NOW)
    assert gaps == [
        "SCHEDULE: tick snapshot 2026-12-10T00:00:00Z is not the campaign's last tick "
        "2026-12-15T20:55:00Z (run `tick` before transfer)"
    ]
    cto_campaign.snapshot_path(ws).unlink()
    gaps = cto_campaign.packet_content_gaps(_audited(ws), now=NOW)
    assert "SCHEDULE: tick-snapshot.json absent while PRs are tracked (run `tick`)" in gaps


def test_witness_refuses_a_relabelled_campaign(ws: Path) -> None:
    """F-fpintel-04: the same frontier under another campaign's header is not a pass."""
    current = _packet(ws)
    relabelled = current.replace("campaign=c1 ", "campaign=c9-OTHER ", 1)
    assert cto_campaign.witness_frontier(relabelled, current) == [
        "received packet names campaign c9-OTHER, current is c1"
    ]


@pytest.mark.parametrize(
    "path", ["governance/cto-mode/MODE.yaml", "commands/lcto.md"], ids=["mode", "lcto"]
)
def test_transfer_procedure_names_every_sender_step_check_enforces(path: str) -> None:
    """F-fpintel-05: each step `--check` requires is named where the procedure lives."""
    text = (ROOT / path).read_text(encoding="utf-8")
    for step in (
        "checkin-bind",
        "cto_campaign.py tick",
        "decide answer --note",
        "merge-bar",
        "--audit",
        "decisions.json",
        "tick-snapshot.json",
        "transfer-packet --witness",
    ):
        assert step in text, f"{path} does not name the sender step {step!r}"
