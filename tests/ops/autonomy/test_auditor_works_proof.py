"""AUDITOR-WORKS-PROOF (b): a fresh auditor reaches ACTIVE and its verdicts are checked.

Operator ruling 2026-12-11: no auditor is launched until auditor mode, with active
bound projections, works end to end. This test builds a simulated fresh auditor
workspace and runs the real entry points in the order a launched auditor would:

1. ``session_role.py register-auditor``
2. ``auditor_mode.py on`` (request, then evaluate)
3. ``audit_verdict.py check`` on one valid PASS and one malformed verdict

The projection verifier is stubbed to ADMITTED because currency against the live
``Quantum-L9/.github`` checkout is judged separately (test_auditor_bundle_currency);
everything else (contract, bindings, bundle locks, view files) is the real tree.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import audit_verdict  # noqa: E402
import auditor_mode  # noqa: E402
import projection_mode  # noqa: E402
import session_role  # noqa: E402

# The ref the committed binding pins, so the proof follows a rebind (@1 -> @2) unchanged.
AUDITOR_REF = yaml.safe_load(
    (REPO / "governance/authority-bindings/auditor-execution.yaml").read_text(encoding="utf-8")
)["upstream"]["profile_ref"]
#: The domains the PR audit cites, with the directory of each committed bundle.
PR_AUDIT_DOMAINS = {
    "l9.projection/architecture@2": "domain_architecture_v2",
    "l9.projection/contracts-conformance@3": "domain_contracts_conformance_v3",
    "l9.projection/governance@2": "domain_governance_v2",
    "l9.projection/evidence-provenance@2": "domain_evidence_provenance_v2",
    "l9.projection/capabilities-dependencies@2": "domain_capabilities_dependencies_v2",
    "l9.projection/identity-attribution@1": "domain_identity_attribution",
}
SESSION = "fresh-auditor-1"
CTO = "session_cto_proof"
SHA = "b" * 40
LANE_SPEC_SHA = "c" * 40

PASS_VERDICT = (
    f"AUDIT PASS Quantum-L9/Cursor-Governance#4242@{SHA}\n"
    "\n"
    "Auditor: session_auditor_proof\n"
    "Lane spec: Quantum-L9/Cursor-Governance:"
    f"docs/campaigns/cg-consolidation-12-11/lanes/AUDITOR-WORKS-PROOF.md@{LANE_SPEC_SHA}\n"
    f"Required CI at {SHA}: 6/6 success\n"
)
# A short head sha is refused by the grammar (HEAD_SHA_NOT_FULL).
MALFORMED_VERDICT = (
    "AUDIT PASS Quantum-L9/Cursor-Governance#4242@abc123\n\nAuditor: session_auditor_proof\n"
)


@pytest.fixture
def fresh_auditor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SESSION)
    ws = tmp_path / "ws"
    ws.mkdir()
    return ws


def _admitted(_binding: object, _root: object) -> dict[str, str]:
    return {"status": projection_mode.ADMITTED, "reason": "currency judged separately"}


def _readable(view: str) -> str:
    path = Path(view)
    if not path.is_absolute():
        path = REPO / path
    return path.read_text(encoding="utf-8")


def test_a_fresh_auditor_registers_and_reaches_active_with_readable_views(
    fresh_auditor: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert session_role.main(["register-auditor", "--cto-session", CTO]) == 0
    registered = json.loads(capsys.readouterr().out)
    assert registered["role"] == "auditor"
    record = json.loads(Path(registered["record"]).read_text(encoding="utf-8"))
    assert record["role"] == "auditor"
    assert record["session_id"] == SESSION
    assert record["cto_session"] == CTO

    auditor_mode.MODE.request(fresh_auditor, session_id=SESSION)
    report = auditor_mode.MODE.evaluate(fresh_auditor, verify=_admitted, session_id=SESSION)

    assert report["mode"] == "ACTIVE", report
    assert report["blockers"] == []
    loaded = {item["ref"]: item for item in report["load"]}
    assert set(loaded) == {AUDITOR_REF, *PR_AUDIT_DOMAINS}

    for ref, item in loaded.items():
        assert item["views"], f"{ref} loaded no view files"
        for view in item["views"]:
            assert _readable(view).strip(), f"{ref}: view {view} is empty"

    # The report cites the bundle digests the committed locks declare.
    auditor_lock = json.loads(
        (REPO / "generated/governance/auditor_execution/bundle.lock.json").read_text("utf-8")
    )
    auditor_digests = loaded[AUDITOR_REF]["digests"]
    assert auditor_digests["projection_profile"] == auditor_lock["projection_profile"]
    for ref, name in PR_AUDIT_DOMAINS.items():
        lock = json.loads(
            (REPO / f"generated/governance/{name}/bundle.lock.json").read_text("utf-8")
        )
        assert loaded[ref]["digests"]["composition"] == {
            "profile": lock["composition_profile"],
            "digest": lock["composed"]["composition_digest"],
        }
    assert loaded[AUDITOR_REF]["digests"]["components"], "no auditor component digests cited"


def test_a_session_that_never_requested_auditor_mode_stays_off(fresh_auditor: Path) -> None:
    report = auditor_mode.MODE.evaluate(fresh_auditor, verify=_admitted, session_id=SESSION)
    assert report["mode"] == "OFF"
    assert not report.get("load")


def test_the_verdict_check_accepts_a_pass_and_refuses_a_malformed_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = tmp_path / "pass.txt"
    good.write_text(PASS_VERDICT, encoding="utf-8")
    assert audit_verdict.main(["check", str(good)]) == 0
    accepted = json.loads(capsys.readouterr().out)
    assert accepted["ok"] is True
    assert accepted["record"]["head_sha"] == SHA

    bad = tmp_path / "malformed.txt"
    bad.write_text(MALFORMED_VERDICT, encoding="utf-8")
    assert audit_verdict.main(["check", str(bad)]) == 1
    refused = json.loads(capsys.readouterr().out)
    assert refused["ok"] is False
    assert refused["reason"] == "HEAD_SHA_NOT_FULL"
