"""Planner mode ``consume``: a receipt that the bound projections were actually read (FP-1 S2)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import planner_mode  # noqa: E402

CONTEXT_VIEW = REPO / "generated/governance/strategic_planning_context/composed.json"
REF = "l9.projection/strategic-planning-context@2"


def _d(name: str) -> str:
    """The real content digest of the view ``_view`` writes for *name*."""
    encoded = json.dumps({"payload": name}, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _view(tmp_path: Path, name: str, digest: str | None = None) -> Path:
    """Write a view for *name*; its declared digest is the real one unless *digest* is given."""
    path = tmp_path / f"{name}.json"
    declared = _d(name) if digest is None else digest
    path.write_text(json.dumps({"composition_digest": declared, "payload": name}), "utf-8")
    return path


def _item(ref: str, path: Path, attested: str | None) -> dict[str, Any]:
    provenance = {} if attested is None else {"composition_digest": attested}
    return {"ref": ref, "composed_view": str(path), "provenance": provenance}


def _receipt(report: dict[str, Any]) -> dict[str, Any]:
    return planner_mode.consumption_receipt(
        report, session_id="sid", contract_digest="sha256:c", consumed_at="2026-12-15T00:00:00Z"
    )


def test_receipt_binds_every_view_to_its_attested_digest_and_read_bytes(tmp_path: Path) -> None:
    a = _view(tmp_path, "a")
    b = _view(tmp_path, "b")
    report = {
        "mode": "ACTIVE",
        "load": [_item("p/a@1", a, _d("a")), _item("p/b@1", b, _d("b"))],
    }
    receipt = _receipt(report)
    assert receipt["schema"] == "l9.planner-mode-consumption/v1"
    assert receipt["session_id"] == "sid"
    assert receipt["contract_digest"] == "sha256:c"
    assert [v["ref"] for v in receipt["views"]] == ["p/a@1", "p/b@1"]
    assert receipt["views"][0]["composition_digest"] == _d("a")
    assert (
        receipt["views"][0]["file_sha256"] == "sha256:" + hashlib.sha256(a.read_bytes()).hexdigest()
    )
    assert "grants no Strategic Authority" in receipt["claim"]


def test_receipt_reads_the_real_plan_keeper_context_view() -> None:
    attested = json.loads(CONTEXT_VIEW.read_text("utf-8"))["composition_digest"]
    receipt = _receipt({"mode": "ACTIVE", "load": [_item(REF, CONTEXT_VIEW, attested)]})
    assert receipt["views"][0]["composition_digest"] == attested


@pytest.mark.parametrize("mode", ["OFF", "BLOCKED", "STALE", "REJECTED", None])
def test_refused_unless_active(mode: str | None, tmp_path: Path) -> None:
    a = _view(tmp_path, "a")
    with pytest.raises(planner_mode.ConsumptionRefused, match=f"NOT_ACTIVE:{mode}"):
        _receipt({"mode": mode, "load": [_item("p/a@1", a, _d("a"))]})


def test_refused_on_empty_load() -> None:
    with pytest.raises(planner_mode.ConsumptionRefused, match="EMPTY_LOAD"):
        _receipt({"mode": "ACTIVE", "load": []})


def test_refused_when_the_file_digest_differs_from_the_attested_one(tmp_path: Path) -> None:
    a = _view(tmp_path, "a", "sha256:tampered")
    with pytest.raises(planner_mode.ConsumptionRefused, match="VIEW_DIGEST_MISMATCH:p/a@1"):
        _receipt({"mode": "ACTIVE", "load": [_item("p/a@1", a, _d("a"))]})


def test_refused_when_the_content_does_not_hash_to_the_attested_digest(tmp_path: Path) -> None:
    # The declared field matches the attestation, but the payload changed under it.
    a = tmp_path / "a.json"
    a.write_text(json.dumps({"composition_digest": _d("a"), "payload": "altered"}), "utf-8")
    with pytest.raises(planner_mode.ConsumptionRefused, match="VIEW_CONTENT_MISMATCH:p/a@1"):
        _receipt({"mode": "ACTIVE", "load": [_item("p/a@1", a, _d("a"))]})


def test_refused_when_no_digest_was_attested(tmp_path: Path) -> None:
    a = _view(tmp_path, "a")
    with pytest.raises(planner_mode.ConsumptionRefused, match="ATTESTED_DIGEST_MISSING:p/a@1"):
        _receipt({"mode": "ACTIVE", "load": [_item("p/a@1", a, None)]})


def test_refused_when_a_view_is_missing_or_unreadable(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    with pytest.raises(planner_mode.ConsumptionRefused, match="VIEW_UNREADABLE:p/a@1"):
        _receipt({"mode": "ACTIVE", "load": [_item("p/a@1", missing, "sha256:aa")]})
    garbled = tmp_path / "garbled.json"
    garbled.write_text("{not json", "utf-8")
    with pytest.raises(planner_mode.ConsumptionRefused, match="VIEW_UNREADABLE:p/b@1"):
        _receipt({"mode": "ACTIVE", "load": [_item("p/b@1", garbled, "sha256:aa")]})


def test_refused_when_load_names_no_composed_view() -> None:
    item = {"ref": "p/a@1", "provenance": {"composition_digest": "sha256:aa"}}
    with pytest.raises(planner_mode.ConsumptionRefused, match="NO_COMPOSED_VIEW:p/a@1"):
        _receipt({"mode": "ACTIVE", "load": [item]})


def test_one_bad_view_refuses_the_whole_receipt(tmp_path: Path) -> None:
    good = _view(tmp_path, "good")
    bad = _view(tmp_path, "bad", "sha256:other")
    report = {
        "mode": "ACTIVE",
        "load": [_item("p/a@1", good, _d("good")), _item("p/b@1", bad, _d("bad"))],
    }
    with pytest.raises(planner_mode.ConsumptionRefused, match="VIEW_DIGEST_MISMATCH:p/b@1"):
        _receipt(report)


def test_write_receipt_is_atomic_under_the_workspace(tmp_path: Path) -> None:
    a = _view(tmp_path, "a")
    receipt = _receipt({"mode": "ACTIVE", "load": [_item("p/a@1", a, _d("a"))]})
    path = planner_mode.write_receipt(tmp_path, receipt)
    assert path == tmp_path / ".l9/planner-mode/consumption.json"
    assert json.loads(path.read_text("utf-8")) == receipt
    assert not path.with_suffix(".tmp").exists()


def test_consume_refuses_and_writes_nothing_when_the_mode_was_never_requested(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = planner_mode.main(["consume", "--workspace", str(tmp_path), "--session-id", "sid"])
    assert code == 1
    assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"
    assert not (tmp_path / ".l9/planner-mode/consumption.json").exists()
