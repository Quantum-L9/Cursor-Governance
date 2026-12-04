"""Auditor mode: opt-in binding of the auditor execution and PR-audit projections (GV2-01).

Covers the skill-relative verifier resolution in projection_mode (CTO ANSWER GV2-01 item 2):
a binding under skills/<name>/integrations/ declares its verifier relative to that skill's
root, every other binding relative to the repository root, and an undeclared or missing
verifier still fails closed with BINDING_VERIFIER_UNDECLARED.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import auditor_mode  # noqa: E402
import projection_mode  # noqa: E402

PR_AUDIT_REF = "l9.projection/pr-audit@1"
PR_AUDIT_BINDING = "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml"


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in auditor_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def test_mode_identity_matches_the_coding_agent_shape() -> None:
    assert auditor_mode.MODE == projection_mode.ProjectionMode("auditor")
    assert auditor_mode.MODE_CONTRACT == REPO / "governance/auditor-mode/MODE.yaml"
    assert auditor_mode.STATE_REL == Path(".l9/auditor-mode/session.json")
    assert auditor_mode.MODE.contract_schema == "l9.cursor-governance.auditor-mode/v1"
    assert auditor_mode.MODE.state_schema == "l9.auditor-mode-session/v1"


def test_contract_is_opt_in_session_bound_and_skill_free() -> None:
    doc = yaml.safe_load(auditor_mode.MODE_CONTRACT.read_text(encoding="utf-8"))
    activation = doc["activation"]
    assert activation["default"] is False
    assert activation["always_enabled"] is False
    assert activation["session_bound"] is True
    assert activation["skill_presence_alone_activates"] is False
    assert activation["entrypoint"] == "commands/auditor.md"
    assert activation["control"] == "ops/autonomy/auditor_mode.py"
    assert doc["intended_consumer"]["depends_on_skill"] is False
    assert doc["organization_policy"]["governing_law"] == "L9-AUDIT-001"
    assert doc["organization_policy"]["governing_contract"] == "l9.contract/independent-audit@1"
    refs = {(p["ref"], p["binding"], p["required"]) for p in doc["selection"]["projections"]}
    assert refs == {
        (
            "l9.projection/auditor-execution@1",
            "governance/authority-bindings/auditor-execution.yaml",
            True,
        ),
        (PR_AUDIT_REF, PR_AUDIT_BINDING, True),
    }


# --- skill-relative verifier resolution -------------------------------------------------


def test_skill_binding_verifier_resolves_relative_to_the_skill_root() -> None:
    resolved = projection_mode.resolve_verifier(
        REPO / PR_AUDIT_BINDING, "scripts/verify_canonical_authority.py"
    )
    assert resolved == REPO / "skills/l9-pr-audit/scripts/verify_canonical_authority.py"
    assert resolved.is_file()


def test_repository_binding_verifier_stays_repository_relative() -> None:
    binding = REPO / "governance/projection-bindings/architecture.yaml"
    verifier = "skills/l9-global-architect/scripts/verify_architecture_intelligence.py"
    assert projection_mode.resolve_verifier(binding, verifier) == REPO / verifier


def test_binding_outside_the_repository_stays_repository_relative(tmp_path: Path) -> None:
    assert projection_mode.resolve_verifier(tmp_path / "b.yaml", "x.py") == REPO / "x.py"


def _write_tree(root: Path, binding_rel: str, verifier_decl: str | None, create: str | None):
    binding = root / binding_rel
    binding.parent.mkdir(parents=True, exist_ok=True)
    pins: dict = {"authority": {"projection_profile_ref": PR_AUDIT_REF}}
    if verifier_decl is not None:
        pins["verifier"] = verifier_decl
    binding.write_text(yaml.safe_dump({"input": pins}), encoding="utf-8")
    if create is not None:
        (root / create).parent.mkdir(parents=True, exist_ok=True)
        (root / create).write_text("", encoding="utf-8")
    contract = root / "governance/auditor-mode/MODE.yaml"
    contract.parent.mkdir(parents=True, exist_ok=True)
    contract.write_text(
        yaml.safe_dump(
            {
                "schema": "l9.cursor-governance.auditor-mode/v1",
                "activation": {"default": False, "always_enabled": False},
                "selection": {
                    "projections": [{"ref": PR_AUDIT_REF, "binding": binding_rel, "required": True}]
                },
            }
        ),
        encoding="utf-8",
    )
    return contract


SKILL_BINDING = "skills/demo/integrations/BINDING.yaml"


def test_new_session_starts_off_and_a_request_never_carries_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(projection_mode, "REPO", tmp_path)
    contract = _write_tree(
        tmp_path, SKILL_BINDING, "scripts/verify.py", "skills/demo/scripts/verify.py"
    )
    mode = projection_mode.ProjectionMode("auditor")
    ws = tmp_path / "ws"
    ws.mkdir()

    def admitted(_binding, _root):
        return {"status": "ADMITTED_AND_CURRENT", "reason": "test"}

    off = mode.evaluate(ws, contract_path=contract, verify=admitted, session_id="session-a")
    assert (off["mode"], off["reason"]) == ("OFF", "NOT_REQUESTED_IN_THIS_WORKSPACE")
    mode.request(ws, session_id="session-a", contract_path=contract)
    other = mode.evaluate(ws, contract_path=contract, verify=admitted, session_id="session-b")
    assert (other["mode"], other["reason"]) == ("OFF", "REQUESTED_IN_ANOTHER_SESSION")


def test_load_contract_accepts_a_skill_relative_verifier(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(projection_mode, "REPO", tmp_path)
    contract = _write_tree(
        tmp_path, SKILL_BINDING, "scripts/verify.py", "skills/demo/scripts/verify.py"
    )
    doc = projection_mode.ProjectionMode("auditor").load_contract(contract)
    assert doc["selection"]["projections"][0]["ref"] == PR_AUDIT_REF


def test_load_contract_accepts_a_repository_relative_verifier(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(projection_mode, "REPO", tmp_path)
    contract = _write_tree(
        tmp_path, "governance/projection-bindings/demo.yaml", "tools/verify.py", "tools/verify.py"
    )
    projection_mode.ProjectionMode("auditor").load_contract(contract)


@pytest.mark.parametrize(
    ("binding_rel", "declared", "created"),
    [
        # skill binding whose verifier is missing at the skill root
        (SKILL_BINDING, "scripts/verify.py", None),
        # skill binding whose verifier exists only repository-relative: not accepted
        (SKILL_BINDING, "scripts/verify.py", "scripts/verify.py"),
        # skill binding with no verifier declared
        (SKILL_BINDING, None, None),
        # repository binding whose verifier exists only skill-relative: not accepted
        (
            "governance/projection-bindings/demo.yaml",
            "scripts/verify.py",
            "skills/demo/scripts/verify.py",
        ),
        # repository binding with no verifier declared
        ("governance/projection-bindings/demo.yaml", None, None),
    ],
)
def test_undeclared_or_missing_verifier_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    binding_rel: str,
    declared: str | None,
    created: str | None,
) -> None:
    monkeypatch.setattr(projection_mode, "REPO", tmp_path)
    contract = _write_tree(tmp_path, binding_rel, declared, created)
    with pytest.raises(projection_mode.ContractError, match="BINDING_VERIFIER_UNDECLARED"):
        projection_mode.ProjectionMode("auditor").load_contract(contract)


# --- Auditor binding (governance/authority-bindings/auditor-execution.yaml) -------------------

AUDITOR_BINDING = Path("governance/authority-bindings/auditor-execution.yaml")
CODING_BINDING = Path("governance/authority-bindings/coding-agent-execution.yaml")


def _status_module():
    sys.path.insert(0, str(REPO / "ops" / "scripts"))
    import coding_projection_status  # noqa: PLC0415

    return coding_projection_status


def test_auditor_binding_pins_the_committed_bundle_profile() -> None:
    import json  # noqa: PLC0415

    binding = yaml.safe_load((REPO / AUDITOR_BINDING).read_text(encoding="utf-8"))
    lock = json.loads(
        (REPO / binding["bundle"]["path"] / binding["bundle"]["lock"]).read_text(encoding="utf-8")
    )
    assert binding["schema"] == projection_mode.CODING_BINDING_SCHEMA
    assert binding["upstream"]["profile_ref"] == "l9.projection/auditor-execution@1"
    assert lock["projection_profile"] == {
        "ref": binding["upstream"]["profile_ref"],
        "digest": binding["upstream"]["profile_digest"],
    }
    assert [c["source_class"] for c in lock["components"]] == binding["upstream"]["source_classes"]
    decisions = binding["admission"]["decisions"]
    assert [d["candidate_digest"] for d in decisions] == [binding["upstream"]["profile_digest"]]


def test_auditor_status_reader_classifies_its_own_binding_not_the_coding_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doc = yaml.safe_load((REPO / AUDITOR_BINDING).read_text(encoding="utf-8"))
    _ref, reader = projection_mode.binding_profile(doc)
    assert reader == "ops/scripts/auditor_projection_status.py"
    sys.path.insert(0, str(REPO))
    from ops.scripts import auditor_projection_status  # noqa: PLC0415
    from ops.scripts import coding_projection_status as status  # noqa: PLC0415

    seen: list[Path] = []

    def fake_classify(**kwargs):
        seen.append(kwargs["binding_path"])
        return {"status": "BOUND", "detail": "x", "profile_ref": "p"}

    monkeypatch.setattr(status, "classify", fake_classify)
    assert auditor_projection_status.main(["--format", "json"]) == 0
    assert seen == [REPO / AUDITOR_BINDING]
    assert auditor_projection_status.main(["--binding", str(CODING_BINDING)]) == 2


def test_auditor_profile_digest_drift_is_stale_not_the_coding_verdict(tmp_path: Path) -> None:
    status = _status_module()
    doc = yaml.safe_load((REPO / AUDITOR_BINDING).read_text(encoding="utf-8"))
    doc["upstream"]["profile_digest"] = "sha256:" + "0" * 64
    drifted = tmp_path / "auditor-execution.yaml"
    drifted.write_text(yaml.safe_dump(doc), encoding="utf-8")
    result = status.classify(repo_root=REPO, binding_path=drifted, authority_root=tmp_path)
    assert result["profile_ref"] == "l9.projection/auditor-execution@1"
    assert result["status"] == "STALE"


def test_non_default_binding_without_profile_coordinates_fails_closed(tmp_path: Path) -> None:
    status = _status_module()
    doc = yaml.safe_load((REPO / AUDITOR_BINDING).read_text(encoding="utf-8"))
    del doc["upstream"]["profile_class"]
    broken = tmp_path / "auditor-execution.yaml"
    broken.write_text(yaml.safe_dump(doc), encoding="utf-8")
    result = status.classify(repo_root=REPO, binding_path=broken, authority_root=tmp_path)
    assert result["status"] == "BLOCKED"
    assert "profile_class" in result["detail"]
