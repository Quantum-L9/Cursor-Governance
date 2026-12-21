"""P5: the CTO effective view carries bounded replanning by reference to L9-AUTONOMY-003.

The entry is read from the loaded technical-coordination composed view (never hand-written),
cited by invariant id and the bundle's authority path@revision, and a technical-coordination
view that loads without the invariant blocks the mode by name.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

SID = "session-p5"
TC = "l9.projection/autonomy@1"  # the projection that hosts L9-AUTONOMY-003 once split out
INVARIANT = "L9-AUTONOMY-003"
TC_BUNDLE = REPO / "generated/governance/autonomy"


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in cto_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def _admitted(binding: Path, _root: Path | None) -> dict:
    return {"status": cto_mode.ADMITTED, "reason": "ADMITTED"}


def _bound_statement() -> str:
    composed = json.loads((TC_BUNDLE / "composed.json").read_text())
    records = composed["payload"]["invariants"]["invariants"]
    return next(r["statement"] for r in records if r["id"] == INVARIANT)


def _active(tmp_path: Path) -> dict:
    cto_mode.request(tmp_path, session_id=SID)
    return cto_mode.evaluate(tmp_path, verify=_admitted, session_id=SID)


def test_active_carries_bounded_replanning_from_the_bound_projection(tmp_path: Path) -> None:
    report = _active(tmp_path)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    entry = report["projected_operating_protocol"]["bounded_replanning"]
    assert entry["invariant"] == INVARIANT
    # The statement is the projected text, byte for byte: no paraphrased second copy.
    assert entry["statement"] == _bound_statement()
    assert "evidence-backed trigger" in entry["statement"]
    assert entry["projection"] == TC
    assert entry["projection_ref"] == f"{TC}#l9.source/invariants@1"
    lock = json.loads((TC_BUNDLE / "bundle.lock.json").read_text())
    assert entry["source"] == {
        "repository": "Quantum-L9/.github",
        "path": "semantics/invariants.yaml",
        "revision": lock["authority"]["revision"],
    }
    composed = json.loads((TC_BUNDLE / "composed.json").read_text())
    assert entry["composition_digest"] == composed["composition_digest"]
    assert entry["grants_permission"] is False


def test_the_law_text_is_not_written_in_the_mode() -> None:
    source = (REPO / "ops/autonomy/cto_mode.py").read_text()
    assert "evidence-backed trigger" not in source
    assert "evidence-backed trigger" not in (REPO / "governance/cto-mode/MODE.yaml").read_text()


def test_contract_operating_protocol_is_unchanged_beside_it(tmp_path: Path) -> None:
    report = _active(tmp_path)
    assert report["operating_protocol"] == cto_mode.load_contract()["operating_protocol"]


def test_missing_invariant_blocks_by_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bundle = tmp_path / "technical_coordination"
    shutil.copytree(TC_BUNDLE, bundle)
    composed = json.loads((bundle / "composed.json").read_text())
    records = composed["payload"]["invariants"]["invariants"]
    composed["payload"]["invariants"]["invariants"] = [r for r in records if r["id"] != INVARIANT]
    (bundle / "composed.json").write_text(json.dumps(composed))

    real = projection_mode.binding_views

    def views(doc: dict) -> list[Path]:
        if (doc.get("input") or {}).get("authority", {}).get("projection_profile_ref") == TC:
            return [bundle / "composed.json"]
        return real(doc)

    monkeypatch.setattr(projection_mode, "binding_views", views)
    workspace = tmp_path / "ws"
    report = _active(workspace)
    assert report["mode"] == "BLOCKED"
    assert report["load"] == []
    assert report["blockers"] == [
        {
            "ref": TC,
            "required": True,
            "status": cto_mode.BOUNDED_REPLANNING_ABSENT,
            "reason": f"{INVARIANT} is not in the loaded {TC} invariants",
        }
    ]
    assert "projected_operating_protocol" not in report


def test_blocked_or_off_mode_carries_no_projected_entry(tmp_path: Path) -> None:
    assert "projected_operating_protocol" not in cto_mode.evaluate(
        tmp_path, verify=_admitted, session_id=SID
    )
    cto_mode.request(tmp_path, session_id=SID)

    def blocked(binding: Path, _root: Path | None) -> dict:
        ref = yaml.safe_load(binding.read_text())["input"]["authority"]["projection_profile_ref"]
        status = "BLOCKED" if ref == TC else cto_mode.ADMITTED
        return {"status": status, "reason": status}

    report = cto_mode.evaluate(tmp_path, verify=blocked, session_id=SID)
    assert report["mode"] == "BLOCKED"
    assert "projected_operating_protocol" not in report


def test_bounded_replanning_reads_only_the_bound_record(tmp_path: Path) -> None:
    assert cto_mode.bounded_replanning(tmp_path / "absent.json") is None
    entry = cto_mode.bounded_replanning(TC_BUNDLE / "composed.json")
    assert entry is not None and entry["invariant"] == INVARIANT


def test_child_prompt_is_unaffected(tmp_path: Path) -> None:
    # child-prompt never evaluates the mode; its output is the contract's rendering. The
    # launch preflight is satisfied the way the existing suites satisfy it: the child
    # environment records the repository stub's own Setup revision.
    env = {
        **os.environ,
        "L9_STUB_REVISION": projection_mode.launch_preflight({}, Path("/nonexistent"))[
            "stub_revision_expected"
        ],
    }
    for name in cto_mode.SESSION_ENVS:
        env.pop(name, None)
    child = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy/cto_mode.py"),
            "child-prompt",
            "--cto-session",
            "s",
            "--workspace",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert child.returncode == 0, child.stdout + child.stderr
    assert child.stdout == projection_mode.render_child_prompt(cto_mode.load_contract(), "s") + "\n"
    assert "projected_operating_protocol" not in child.stdout


def test_an_optional_unloaded_projection_names_the_entry_unavailable(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    for entry in doc["selection"]["projections"]:
        if entry["ref"] == TC:
            entry["required"] = False
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    cto_mode.request(tmp_path, contract_path=path, session_id=SID)

    def tc_blocked(binding: Path, _root: Path | None) -> dict:
        ref = yaml.safe_load(binding.read_text())["input"]["authority"]["projection_profile_ref"]
        status = "BLOCKED" if ref == TC else cto_mode.ADMITTED
        return {"status": status, "reason": status}

    report = cto_mode.evaluate(tmp_path, contract_path=path, verify=tc_blocked, session_id=SID)
    assert report["mode"] == "ACTIVE"
    assert report["projected_operating_protocol"]["bounded_replanning"] == {
        "invariant": INVARIANT,
        "status": "UNAVAILABLE",
        "reason": f"{TC} is not loaded",
    }


def test_active_carries_three_autonomy_statements(tmp_path: Path) -> None:
    report = _active(tmp_path)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    statements = report["projected_operating_protocol"]["autonomy"]
    assert [row["invariant"] for row in statements] == [
        "L9-AUTONOMY-001",
        "L9-AUTONOMY-002",
        "L9-AUTONOMY-003",
    ]
    composed = json.loads((TC_BUNDLE / "composed.json").read_text())
    assert statements[0]["composition_digest"] == composed["composition_digest"]
    assert statements[0]["composed_view"]
    assert report["campaign_ledger"]["status"] in {"none", "unknown", "outstanding"}


def test_missing_autonomy_001_blocks_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tmp_path / "autonomy"
    shutil.copytree(TC_BUNDLE, bundle)
    composed = json.loads((bundle / "composed.json").read_text())
    records = composed["payload"]["invariants"]["invariants"]
    composed["payload"]["invariants"]["invariants"] = [
        r for r in records if r["id"] != "L9-AUTONOMY-001"
    ]
    (bundle / "composed.json").write_text(json.dumps(composed))

    real = projection_mode.binding_views

    def views(doc: dict) -> list[Path]:
        if (doc.get("input") or {}).get("authority", {}).get("projection_profile_ref") == TC:
            return [bundle / "composed.json"]
        return real(doc)

    monkeypatch.setattr(projection_mode, "binding_views", views)
    workspace = tmp_path / "ws"
    report = _active(workspace)
    assert report["mode"] == "BLOCKED"
    assert report["blockers"][0]["status"] == cto_mode.AUTONOMY_INVARIANT_ABSENT
