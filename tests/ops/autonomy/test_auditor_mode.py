"""Auditor mode: opt-in binding of the auditor execution and PR-audit projections (GV2-01).

Covers the skill-relative verifier resolution in projection_mode (CTO ANSWER GV2-01 item 2):
a binding under skills/<name>/integrations/ declares its verifier relative to that skill's
root, every other binding relative to the repository root, and an undeclared or missing
verifier still fails closed with BINDING_VERIFIER_UNDECLARED.
"""

from __future__ import annotations

import json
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
#: The domains l9.domain-consumer-binding/pr-audit@2 requires, each with its binding file.
PR_AUDIT_DOMAINS = {
    "l9.projection/architecture@2": "architecture-v2",
    "l9.projection/contracts-conformance@3": "contracts-conformance-v3",
    "l9.projection/governance@2": "governance-v2",
    "l9.projection/evidence-provenance@2": "evidence-provenance-v2",
    "l9.projection/capabilities-dependencies@2": "capabilities-dependencies-v2",
    "l9.projection/identity-attribution@1": "identity-attribution",
}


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
            "l9.projection/auditor-execution@2",
            "governance/authority-bindings/auditor-execution.yaml",
            True,
        ),
        *(
            (ref, f"governance/projection-bindings/{name}.yaml", True)
            for ref, name in PR_AUDIT_DOMAINS.items()
        ),
    }


def test_the_mode_and_the_audit_bind_the_same_domains_in_the_same_order() -> None:
    """The auditor reads exactly what the audit it runs cites from."""
    mode = yaml.safe_load(auditor_mode.MODE_CONTRACT.read_text(encoding="utf-8"))
    audit = yaml.safe_load((REPO / PR_AUDIT_BINDING).read_text(encoding="utf-8"))
    selected = [(p["ref"], p["binding"]) for p in mode["selection"]["projections"]]
    bound = [(d["profile"], d["binding"]) for d in audit["input"]["domains"]]
    assert selected[1:] == bound
    assert [ref for ref, _ in bound] == list(PR_AUDIT_DOMAINS)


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


# --- G1 (scu-2026-12): the auditor-execution authority binding -------------------------
#
# GV2-01 (#1408) merged "incomplete" with MODE.yaml selecting
# governance/authority-bindings/auditor-execution.yaml, which it never wrote; #1419 then
# committed only the bundle. On main 2ff6c4a every `auditor_mode.py on` was
# REJECTED (BINDING_ABSENT). These tests pin the binding to the committed bundle and keep
# every failure mode closed and named.

AUDITOR_REF = "l9.projection/auditor-execution@2"
AUDITOR_BINDING = "governance/authority-bindings/auditor-execution.yaml"
CODING_BINDING = "governance/authority-bindings/coding-agent-execution.yaml"
ADMITTED_AT = "88f6f96c2c1d7b61d7be3ede05df603f2174110b"
# The release the committed bundle is cut from. A rebuild moves it; the admission stays.
CUT_AT = "3b27df0db74b90e031eb4a4b31ca0bca5f26b01f"


def _yaml(rel: str) -> dict:
    return yaml.safe_load((REPO / rel).read_text(encoding="utf-8"))


def test_committed_contract_loads_with_its_auditor_binding() -> None:
    # main 2ff6c4a: ContractError("BINDING_ABSENT: <AUDITOR_BINDING>")
    doc = auditor_mode.load_contract()
    assert AUDITOR_REF in {p["ref"] for p in doc["selection"]["projections"]}


def test_auditor_binding_has_the_sibling_shape_and_pins_the_committed_bundle() -> None:
    binding = _yaml(AUDITOR_BINDING)
    sibling = _yaml(CODING_BINDING)
    assert binding["schema"] == sibling["schema"] == projection_mode.CODING_BINDING_SCHEMA
    assert set(sibling) - {"enforcement"} <= set(binding)
    lock = json.loads(
        (REPO / binding["bundle"]["path"] / binding["bundle"]["lock"]).read_text("utf-8")
    )
    upstream = binding["upstream"]
    assert binding["bundle"]["path"] == "generated/governance/auditor_execution"
    assert upstream["profile_ref"] == AUDITOR_REF == lock["projection_profile"]["ref"]
    assert upstream["profile_digest"] == lock["projection_profile"]["digest"]
    assert upstream["admitted_revision"] == ADMITTED_AT
    assert lock["authority"]["revision"] == CUT_AT
    assert upstream["source_classes"] == [c["source_class"] for c in lock["components"]]
    (decision,) = [
        d for d in binding["admission"]["decisions"] if d["candidate_ref"] == AUDITOR_REF
    ]
    assert decision["candidate_ref"] == AUDITOR_REF
    assert decision["candidate_digest"] == upstream["profile_digest"]
    assert decision["decision"] == "admit"
    assert decision["admitted_revision"] == ADMITTED_AT
    assert decision["authority_ref"].startswith("Quantum-L9/.github ADR-046")


def test_auditor_binding_grants_no_authority() -> None:
    enforcement = _yaml(AUDITOR_BINDING)["enforcement"]
    assert enforcement["grants"] == "none"
    for key in ("execution_authority", "publication_authority", "merge_authority"):
        assert enforcement[key] is False
    # It gates nothing: no mutation gate, unlike the coding-agent binding.
    assert "coding_agent_mutation" not in enforcement
    assert enforcement["status_surface"]["mode"] == "report_only"


def test_auditor_views_are_the_auditor_bundle_not_the_coding_bundle() -> None:
    views = projection_mode.binding_views(_yaml(AUDITOR_BINDING))
    assert views and all(
        v.parent.parent == REPO / "generated/governance/auditor_execution" for v in views
    )


def _real_tree(tmp_path: Path, binding_text: str | None) -> Path:
    """The committed auditor contract with the auditor binding replaced (None: removed)."""
    contract = tmp_path / "governance/auditor-mode/MODE.yaml"
    contract.parent.mkdir(parents=True)
    contract.write_bytes(auditor_mode.MODE_CONTRACT.read_bytes())
    for rel in (
        PR_AUDIT_BINDING,
        "skills/l9-pr-audit/scripts/verify_canonical_authority.py",
        "ops/scripts/coding_projection_status.py",
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes((REPO / rel).read_bytes())
    if binding_text is not None:
        (tmp_path / AUDITOR_BINDING).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / AUDITOR_BINDING).write_text(binding_text, encoding="utf-8")
    return contract


_OTHER_REF = "<committed binding re-pointed at another profile>"


@pytest.mark.parametrize(
    ("binding_text", "reason"),
    [
        (None, f"BINDING_ABSENT: {AUDITOR_BINDING}"),
        ("schema: [unterminated\n", f"BINDING_MALFORMED: {AUDITOR_BINDING}"),
        ("- a list, not a mapping\n", f"BINDING_MALFORMED: {AUDITOR_BINDING}"),
        ("", f"BINDING_MALFORMED: {AUDITOR_BINDING}"),
        (_OTHER_REF, f"BINDING_REF_MISMATCH: {AUDITOR_BINDING}"),
    ],
)
def test_removed_or_malformed_binding_is_rejected_with_a_named_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, binding_text: str | None, reason: str
) -> None:
    if binding_text is _OTHER_REF:
        # The committed binding, re-pointed at another profile than MODE.yaml selects.
        binding_text = (
            (REPO / AUDITOR_BINDING)
            .read_text(encoding="utf-8")
            .replace(f"profile_ref: {AUDITOR_REF}", "profile_ref: l9.projection/other@1")
        )
    monkeypatch.setattr(projection_mode, "REPO", tmp_path)
    contract = _real_tree(tmp_path, binding_text)
    ws = tmp_path / "ws"
    ws.mkdir()
    report = auditor_mode.AuditorMode("auditor").evaluate(
        ws, contract_path=contract, session_id="s"
    )
    assert (report["mode"], report["reason"]) == ("REJECTED", reason)


def _classifier(profile_ref: str) -> dict:
    return {
        "status": "BOUND",
        "detail": "bundle verifies",
        "profile_ref": profile_ref,
        "admission": {"status": projection_mode.ADMITTED},
    }


def test_a_coding_verdict_is_never_lent_to_the_auditor_binding() -> None:
    # The status reader judges the binding it was written for; a report naming the coding
    # profile must not admit the auditor profile (observed fail-open before G1).
    leaked = auditor_mode.held_to_its_profile(
        _classifier("l9.projection/coding-agent-execution@1"), AUDITOR_REF
    )
    assert leaked["status"] == "BLOCKED"
    assert leaked["reason"].startswith("VERIFIER_JUDGED_ANOTHER_BINDING")
    own = auditor_mode.held_to_its_profile(_classifier(AUDITOR_REF), AUDITOR_REF)
    assert own["status"] == projection_mode.ADMITTED


def test_verify_points_the_shared_classifier_at_the_auditor_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader = auditor_mode._status_reader()
    before = (reader.BINDING_PATH, reader.BUNDLE_PATH)
    seen: list[tuple[Path, Path]] = []

    def classify(**_kw):
        seen.append((reader.BINDING_PATH, reader.BUNDLE_PATH))
        return _classifier(AUDITOR_REF)

    monkeypatch.setattr(reader, "classify", classify)
    assert auditor_mode.verify(REPO / AUDITOR_BINDING, None)["status"] == projection_mode.ADMITTED
    assert seen == [(Path(AUDITOR_BINDING), Path("generated/governance/auditor_execution"))]
    # The reader's own constants are restored: the coding agent's verdict is untouched.
    assert (reader.BINDING_PATH, reader.BUNDLE_PATH) == before
    assert before[0] == Path(CODING_BINDING)


def test_verify_blocks_a_verdict_for_another_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    reader = auditor_mode._status_reader()
    monkeypatch.setattr(
        reader, "classify", lambda **_kw: _classifier("l9.projection/coding-agent-execution@1")
    )
    verdict = auditor_mode.verify(REPO / AUDITOR_BINDING, None)
    assert verdict["status"] == "BLOCKED"
    assert "VERIFIER_JUDGED_ANOTHER_BINDING" in verdict["reason"]


def test_a_wrong_auditor_digest_is_never_admitted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Before G1 the coding verdict was lent to this binding, so this was ADMITTED_AND_CURRENT.
    # Judged against its own (unchanged) bundle, a binding pinning another digest is STALE.
    tree = tmp_path / "repo"
    for rel in (AUDITOR_BINDING, "generated/governance/auditor_execution/bundle.lock.json"):
        (tree / rel).parent.mkdir(parents=True, exist_ok=True)
        (tree / rel).write_bytes((REPO / rel).read_bytes())
    binding = tree / AUDITOR_BINDING
    binding.write_text(
        binding.read_text(encoding="utf-8").replace("sha256:aae9b0", "sha256:0000b0"), "utf-8"
    )
    monkeypatch.setattr(projection_mode, "REPO", tree)
    verdict = auditor_mode.verify(binding, None)
    assert verdict["status"] != projection_mode.ADMITTED
    assert verdict["status"] == "STALE"


def test_auditor_binding_pins_the_profile_class_and_consumer_the_catalog_declares() -> None:
    upstream = _yaml(AUDITOR_BINDING)["upstream"]
    # Quantum-L9/.github semantics/projection_profiles.yaml at 88f6f96c (:3606-3608):
    # l9.projection/auditor-execution@2 {class: runtime, consumer: Cursor-Governance}.
    assert (upstream["profile_class"], upstream["profile_consumer"]) == (
        "runtime",
        "Cursor-Governance",
    )


def test_verify_restores_every_name_it_points_at_the_auditor_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader = auditor_mode._status_reader()
    before = (reader.BINDING_PATH, reader.BUNDLE_PATH, reader.verify_bundle)
    monkeypatch.setattr(reader, "classify", lambda **_kw: 1 / 0)
    verdict = auditor_mode.verify(REPO / AUDITOR_BINDING, None)
    assert verdict["status"] == "BLOCKED"
    assert (reader.BINDING_PATH, reader.BUNDLE_PATH, reader.verify_bundle) == before


def test_verify_blocks_a_coding_shape_binding_without_a_profile_spec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = tmp_path / "repo"
    (tree / AUDITOR_BINDING).parent.mkdir(parents=True)
    text = (REPO / AUDITOR_BINDING).read_text(encoding="utf-8")
    (tree / AUDITOR_BINDING).write_text(
        text.replace("  profile_consumer: Cursor-Governance\n", ""), encoding="utf-8"
    )
    monkeypatch.setattr(projection_mode, "REPO", tree)
    verdict = auditor_mode.verify(tree / AUDITOR_BINDING, None)
    assert verdict == {
        "status": "BLOCKED",
        "reason": "BINDING_PROFILE_SPEC_UNDECLARED: profile_consumer",
    }


def test_active_report_cites_each_bundle_digest(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    auditor_mode.MODE.request(ws, session_id="s")

    def admitted(_binding, _root):
        return {"status": projection_mode.ADMITTED, "reason": "test"}

    report = auditor_mode.MODE.evaluate(ws, verify=admitted, session_id="s")
    assert report["mode"] == "ACTIVE"
    digests = {item["ref"]: item["digests"] for item in report["load"]}
    auditor_lock = json.loads(
        (REPO / "generated/governance/auditor_execution/bundle.lock.json").read_text("utf-8")
    )
    assert digests[AUDITOR_REF]["projection_profile"] == auditor_lock["projection_profile"]
    assert digests[AUDITOR_REF]["composition"] is None  # upstream composes no auditor view
    assert set(digests[AUDITOR_REF]["components"]) == {"invariants", "contracts", "authority_model"}
    for ref, name in PR_AUDIT_DOMAINS.items():
        binding = REPO / f"governance/projection-bindings/{name}.yaml"
        bundle = REPO / yaml.safe_load(binding.read_text("utf-8"))["input"]["bundle"]["path"]
        lock = json.loads((bundle / "bundle.lock.json").read_text("utf-8"))
        assert digests[ref]["composition"] == {
            "profile": lock["composition_profile"],
            "digest": lock["composed"]["composition_digest"],
        }


# --- Audit (scu-2026-12, independent auditor): G1-3 for a schema-invalid mapping ----------
#
# Lane spec G1-3: "a removed or malformed binding still yields REJECTED with a named reason".
# A mapping that parses but lacks a field the binding schema requires is malformed. At
# e3183167 it is reported BLOCKED, and the shared classifier's own reason
# ("binding.upstream.<field> is required") is replaced by
# "VERIFIER_JUDGED_ANOTHER_BINDING: ... verifier judged None", which names a fault that did
# not occur and hides the one that did.


@pytest.mark.parametrize(
    "drop",
    [
        "  profile_digest: sha256:aae9b046fe7d9f7cb2338e8c4d20db72c94895423"
        "35ce8807e573c0886f70ded\n",
        "  source_classes: [invariants, contracts, authority_model]\n",
    ],
    ids=["no-profile-digest", "no-source-classes"],
)
def test_audit_schema_invalid_binding_is_rejected_as_malformed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, drop: str
) -> None:
    text = (REPO / AUDITOR_BINDING).read_text(encoding="utf-8")
    assert drop in text
    monkeypatch.setattr(projection_mode, "REPO", tmp_path)
    contract = _real_tree(tmp_path, text.replace(drop, ""))
    ws = tmp_path / "ws"
    ws.mkdir()
    mode = auditor_mode.AuditorMode("auditor")
    try:  # a requested session, so the binding's verifier is reached, not only the contract
        mode.request(ws, contract_path=contract, session_id="s")
    except projection_mode.ContractError as exc:
        assert str(exc).startswith(f"BINDING_MALFORMED: {AUDITOR_BINDING}")
        return
    report = mode.evaluate(ws, contract_path=contract, session_id="s")
    reasons = [str(report.get("reason"))] + [
        str(p.get("reason")) for p in report.get("projections") or []
    ]
    assert not any("VERIFIER_JUDGED_ANOTHER_BINDING" in r for r in reasons), reasons
    assert report["mode"] == "REJECTED"
    assert str(report["reason"]).startswith(f"BINDING_MALFORMED: {AUDITOR_BINDING}")
