"""FP-5 (MC-A332): Founder-load operating metrics from a campaign's ledgers."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "cto_operating_metrics.py"


def _load():
    spec = importlib.util.spec_from_file_location("cto_operating_metrics", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["cto_operating_metrics"] = module
    spec.loader.exec_module(module)
    return module


m = _load()


def _decision(did: str, question: str, state: str = "answered", **extra) -> dict:
    return {
        "id": did,
        "question": question,
        "state": state,
        "note": extra.pop("note", None),
        **extra,
    }


def _write(
    directory: Path, decisions: list[dict], sends: list[dict] | None = None, **campaign
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "decisions.json").write_text(
        json.dumps({"schema": "l9.cto-decisions/v1", "decisions": decisions}), encoding="utf-8"
    )
    if sends is not None:
        (directory / "sends.json").write_text(
            json.dumps({"schema": "l9.cto-sends/v1", "sends": sends}), encoding="utf-8"
        )
    if campaign:
        (directory / "campaign.json").write_text(json.dumps(campaign), encoding="utf-8")
    return directory


def test_counts_classifies_and_finds_repeats(tmp_path: Path) -> None:
    d = _write(
        tmp_path / "c",
        [
            _decision("D1", "Merge PR #7 after green?"),
            _decision("D2", "Use the faster fixture layout?", note="operator: 'Use recommended'"),
            _decision("D3", "Merge PR #7 after green?"),
            _decision("D4", "Rename the lane?", supersedes="D2"),
            _decision("D5", "Pending one", state="pending"),
            _decision("D6", "Old", state="superseded", note="relayed by master CTO"),
            _decision("D7", "Pick a fixture layout?", recommended="A", answer="B"),
            _decision("D8", "Approve the test-only compose override?"),
        ],
        campaign="CAMP",
    )
    out = m.compute(d)
    fi = out["founder_interventions"]
    assert (fi["answered"], fi["pending"], fi["superseded"]) == (6, 1, 1)
    by_id = {c["id"]: c for c in fi["classification"]}
    assert by_id["D1"]["class"] == "authority_reserved"
    assert by_id["D1"]["rule"] == "names_reserved_subject:merge"
    assert by_id["D2"] == {
        "id": "D2",
        "class": "avoidable",
        "rule": "confirmed_recommendation_unreserved",
        "basis": "inferred",
    }
    assert by_id["D3"]["rule"] == "re_asks_an_earlier_decision"
    assert by_id["D7"]["class"] == "owner_judgment"
    assert by_id["D8"]["rule"] == "names_reserved_subject:compose"
    assert (fi["reserved"], fi["owner_judgment"], fi["avoidable"]) == (2, 1, 3)
    repeats = out["repeated_authorization_requests"]
    assert repeats["value"] == 2
    assert {"id": "D3", "of": "D1", "how": "same_question"} in repeats["items"]
    assert {"id": "D4", "of": "D2", "how": "supersedes"} in repeats["items"]
    assert out["manual_relays"] == {"value": 1, "ids": ["D6"], "basis": "text_rule_relay"}
    assert out["campaign"] == "CAMP"


def test_missing_sends_is_unknown_never_zero(tmp_path: Path) -> None:
    out = m.compute(_write(tmp_path / "c", [_decision("D1", "x")]))
    assert out["session_recovery_burden"]["status"] == "UNKNOWN"
    assert out["session_recovery_burden"]["value"] is None
    assert out["operational_capabilities_activated"]["status"] == "UNKNOWN"


def test_recovery_counts_transfers_and_adoption(tmp_path: Path) -> None:
    sends = [
        {"id": "S1", "kind": "TRANSFER"},
        {"id": "S2", "kind": "ASSIGN"},
        {"id": "S3", "kind": "TRANSFER"},
    ]
    d = _write(
        tmp_path / "c", [_decision("D1", "x")], sends, campaign="C", adopted_from="old-session"
    )
    out = m.compute(d)
    assert out["session_recovery_burden"] == {
        "value": 3,
        "status": "observed",
        "transfers": 2,
        "adoptions": 1,
    }
    assert out["sends_by_kind"] == {"TRANSFER": 2, "ASSIGN": 1}


def test_missing_decisions_fails_closed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "c").mkdir()
    assert m.main(["--campaign-dir", str(tmp_path / "c")]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNKNOWN"


def test_committed_campaign_snapshot_computes(capsys: pytest.CaptureFixture[str]) -> None:
    snapshot = ROOT / "docs/campaigns/12-01-26/LAST_MILE_MASTER_CTO/handoff"
    assert m.main(["--campaign-dir", str(snapshot)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["founder_interventions"]["answered"] == 31
    assert out["founder_interventions"]["superseded"] == 3
