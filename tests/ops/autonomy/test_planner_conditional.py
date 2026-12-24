"""Planner mode ``load-conditional``: one conditional projection for one stated task.

The canonical binding ``l9.domain-consumer-binding/strategic-planner@2`` names conditional
domains (activation ``explicit_task_requirement``). They are never part of the mode's required
selection; they load only when the mode is ACTIVE in this session, the task requirement is
stated, and the binding's own verifier reports ADMITTED_AND_CURRENT.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import planner_mode  # noqa: E402
import projection_mode  # noqa: E402
from planner_mode import MODE  # noqa: E402

OK = projection_mode.ADMITTED
CONFORMANCE = "l9.projection/contracts-conformance@2"
IDENTITY = "l9.projection/identity-attribution@1"
VALUE = "l9.projection/strategic-planner-value@2"
SID = "session-conditional"


def verifier(**overrides: str) -> projection_mode.Verify:
    """ADMITTED_AND_CURRENT unless the binding file's stem is overridden."""

    def verify(binding: Path, _root: Path | None) -> dict[str, Any]:
        status = overrides.get(binding.stem, OK)
        return {"status": status, "reason": status}

    return verify


@pytest.fixture(autouse=True)
def no_session_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(env, raising=False)


@pytest.fixture
def active(tmp_path: Path) -> Path:
    MODE.request(tmp_path, session_id=SID)
    return tmp_path


def load(workspace: Path, ref: str, requirement: str = "audit a contract claim", **kw: Any) -> Any:
    kw.setdefault("verify", verifier())
    return planner_mode.conditional_load(workspace, ref, requirement, session_id=SID, **kw)


def test_contract_declares_the_bindings_conditional_domains_outside_the_selection() -> None:
    contract = MODE.load_contract()
    declared = planner_mode.check_conditional(contract)
    selected = {entry["ref"] for entry in contract["selection"]["projections"]}
    refs = [entry["ref"] for entry in declared]
    assert refs[:2] == [CONFORMANCE, IDENTITY]
    assert VALUE in refs
    assert not selected & set(refs)
    assert contract["conditional_projections"]["activation"] == "explicit_task_requirement"


@pytest.mark.parametrize("stem", ["contracts-conformance", "identity-attribution"])
def test_committed_conditional_bindings_declare_the_planner_task_route(stem: str) -> None:
    binding = yaml.safe_load((REPO / "governance/projection-bindings" / f"{stem}.yaml").read_text())
    condition = binding["load_condition"]
    assert "planner_mode_task_requirement" in condition["when"]
    # A conditional domain is not loaded merely because planner mode is on.
    assert "planner_mode_active" not in condition["when"]
    assert condition["repository_presence_alone_loads"] is False


def test_loads_the_composed_view_when_active_and_admitted(active: Path) -> None:
    report = load(active, CONFORMANCE)
    assert report["status"] == "LOADED"
    assert report["authority_effect"] == "none"
    assert report["task_requirement"] == "audit a contract claim"
    view = Path(report["load"]["composed_view"])
    assert view.is_file() and view.name == "composed.json"
    assert "domain_contracts_conformance" in str(view)


def test_refused_when_the_mode_was_never_requested(tmp_path: Path) -> None:
    report = load(tmp_path, CONFORMANCE)
    assert (report["status"], report["reason"], report["mode"]) == ("REFUSED", "NOT_ACTIVE", "OFF")
    assert "load" not in report


def test_refused_when_a_required_projection_blocks_the_mode(active: Path) -> None:
    report = load(active, CONFORMANCE, verify=verifier(signals="BLOCKED"))
    assert (report["status"], report["reason"]) == ("REFUSED", "NOT_ACTIVE")
    assert report["mode"] == "BLOCKED"


def test_refused_in_another_session(active: Path) -> None:
    report = planner_mode.conditional_load(
        active, CONFORMANCE, "audit", session_id="someone-else", verify=verifier()
    )
    assert (report["status"], report["mode_reason"]) == ("REFUSED", "REQUESTED_IN_ANOTHER_SESSION")


@pytest.mark.parametrize("requirement", ["", "   "])
def test_refused_without_a_stated_task_requirement(active: Path, requirement: str) -> None:
    report = load(active, CONFORMANCE, requirement)
    assert (report["status"], report["reason"]) == ("REFUSED", "TASK_REQUIREMENT_MISSING")


def test_a_required_selection_is_not_a_conditional_projection(active: Path) -> None:
    report = load(active, "l9.projection/signals@1")
    assert (report["status"], report["reason"]) == ("REFUSED", "NOT_A_CONDITIONAL_PROJECTION")


def test_blocked_when_the_conditional_verifier_is_not_admitted(active: Path) -> None:
    report = load(active, IDENTITY, verify=verifier(**{"identity-attribution": "STALE"}))
    assert (report["status"], report["verifier_status"]) == ("BLOCKED", "STALE")
    assert "load" not in report


def test_blocked_when_the_binding_is_not_committed_yet(
    active: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    contract = copy.deepcopy(yaml.safe_load(MODE.contract.read_text()))
    contract["conditional_projections"]["projections"].append(
        {"ref": "l9.projection/not-yet@1", "binding": "governance/projection-bindings/not-yet.yaml"}
    )
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(contract), "utf-8")
    workspace = tmp_path / "ws"
    workspace.mkdir()
    MODE.request(workspace, session_id=SID, contract_path=path)
    report = load(workspace, "l9.projection/not-yet@1", contract_path=path)
    assert (report["status"], report["reason"]) == ("BLOCKED", "BINDING_ABSENT")


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda s: s.update(activation="always"), "CONDITIONAL_ACTIVATION_MUST_BE"),
        (lambda s: s.update(projections=[]), "CONDITIONAL_PROJECTIONS_EMPTY"),
        (lambda s: s["projections"].append({"ref": "x"}), "CONDITIONAL_ENTRY_MALFORMED"),
        (
            lambda s: s["projections"].append(
                {"ref": "l9.projection/signals@1", "binding": "governance/x.yaml"}
            ),
            "CONDITIONAL_REPEATS_SELECTION",
        ),
        (
            lambda s: s["projections"].append(dict(s["projections"][0])),
            "CONDITIONAL_DUPLICATE",
        ),
    ],
)
def test_contract_refuses_a_malformed_conditional_section(mutate: Any, reason: str) -> None:
    contract = copy.deepcopy(MODE.load_contract())
    mutate(contract["conditional_projections"])
    with pytest.raises(planner_mode.ContractError, match=reason):
        planner_mode.check_conditional(contract)


def _contract_with(tmp_path: Path, extra: dict[str, str]) -> Path:
    contract = copy.deepcopy(yaml.safe_load(MODE.contract.read_text()))
    contract["conditional_projections"]["projections"].append(extra)
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(contract), "utf-8")
    return path


def test_the_committed_numerical_value_entry_reports_binding_absent_until_its_bundle_lands(
    active: Path,
) -> None:
    # The entry names a binding a later slice commits. Before that: BINDING_ABSENT. After: the
    # binding's own verdict decides, and BINDING_ABSENT must be gone. Both are asserted; no skip.
    binding = REPO / "governance/projection-bindings/strategic-planner-value.yaml"
    report = load(active, VALUE)
    if binding.is_file():
        assert report["status"] == "LOADED"
        assert "strategic_planner_value" in report["load"]["composed_view"]
    else:
        assert (report["status"], report["reason"]) == ("BLOCKED", "BINDING_ABSENT")


def test_blocked_when_the_binding_file_binds_another_profile(tmp_path: Path) -> None:
    # A committed binding file that binds a different profile than the contract entry names.
    path = _contract_with(
        tmp_path,
        {
            "ref": "l9.projection/renamed@1",
            "binding": "governance/projection-bindings/identity-attribution.yaml",
        },
    )
    workspace = tmp_path / "ws"
    workspace.mkdir()
    MODE.request(workspace, session_id=SID, contract_path=path)
    report = load(workspace, "l9.projection/renamed@1", contract_path=path)
    assert (report["status"], report["reason"]) == ("BLOCKED", "BINDING_REF_MISMATCH")


def test_refused_when_the_contract_changed_after_the_request(active: Path, tmp_path: Path) -> None:
    changed = _contract_with(
        tmp_path, {"ref": "l9.projection/later@1", "binding": "governance/x.yaml"}
    )
    report = load(active, CONFORMANCE, contract_path=changed)
    assert (report["status"], report["mode"]) == ("REFUSED", "STALE")


@pytest.mark.parametrize("binding", ["/etc/passwd", "governance/../../outside.yaml"])
def test_contract_refuses_a_conditional_binding_outside_the_repository(binding: str) -> None:
    contract = copy.deepcopy(MODE.load_contract())
    contract["conditional_projections"]["projections"].append(
        {"ref": "l9.projection/elsewhere@1", "binding": binding}
    )
    with pytest.raises(planner_mode.ContractError, match="CONDITIONAL_BINDING_OUTSIDE_REPOSITORY"):
        planner_mode.check_conditional(contract)


def test_an_undeclared_ref_is_refused_before_any_verifier_runs(active: Path) -> None:
    def explode(_binding: Path, _root: Path | None) -> dict[str, Any]:
        raise AssertionError("no verifier may run for a ref the contract does not declare")

    # An ACTIVE workspace: here the old ordering would have run all seven verifiers first.
    report = load(active, "l9.projection/unknown@1", verify=explode)
    assert (report["status"], report["reason"]) == ("REFUSED", "NOT_A_CONDITIONAL_PROJECTION")


def test_loading_writes_nothing(active: Path) -> None:
    def tree() -> dict[str, bytes]:
        return {str(p): p.read_bytes() for p in sorted(active.rglob("*")) if p.is_file()}

    before = tree()
    assert load(active, CONFORMANCE)["status"] == "LOADED"
    blocked = load(active, IDENTITY, verify=verifier(**{"identity-attribution": "STALE"}))
    assert blocked["status"] == "BLOCKED"
    assert tree() == before


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("- not\n- a mapping\n", "BINDING_MALFORMED"),
        (": : not yaml : [\n", "BINDING_MALFORMED"),
        ("schema: x\ninput: {}\n", "BINDING_MALFORMED"),
    ],
)
def test_a_malformed_binding_file_is_blocked_not_a_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str, reason: str
) -> None:
    # A fake repository root holding only the contract's bindings plus one malformed binding.
    fake = tmp_path / "repo"
    (fake / "governance/projection-bindings").mkdir(parents=True)
    (fake / "governance/projection-bindings/broken.yaml").write_text(body, "utf-8")
    path = _contract_with(
        tmp_path,
        {"ref": "l9.projection/broken@1", "binding": "governance/projection-bindings/broken.yaml"},
    )
    workspace = tmp_path / "ws"
    workspace.mkdir()
    MODE.request(workspace, session_id=SID, contract_path=path)
    real = projection_mode.REPO

    class Root(type(real)):  # type: ignore[misc]
        def __truediv__(self, other: Any) -> Path:
            return (fake if str(other).endswith("broken.yaml") else real) / other

    monkeypatch.setattr(projection_mode, "REPO", Root(real))
    report = load(workspace, "l9.projection/broken@1", contract_path=path)
    assert (report["status"], report["reason"]) == ("BLOCKED", reason)


def test_a_binding_that_declares_no_view_is_blocked(
    active: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = projection_mode.binding_views

    def no_view_for_the_conditional_binding(binding: dict[str, Any]) -> list[Path]:
        ref, _verifier = projection_mode.binding_profile(binding)
        return [] if ref == CONFORMANCE else real(binding)

    monkeypatch.setattr(projection_mode, "binding_views", no_view_for_the_conditional_binding)
    report = load(active, CONFORMANCE)
    assert (report["status"], report["reason"]) == ("BLOCKED", "BINDING_DECLARES_NO_VIEW")


def test_a_required_binding_that_declares_no_view_blocks_the_mode(
    active: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The shared engine indexed views[0] and raised IndexError on an admitted binding with none.
    monkeypatch.setattr(projection_mode, "binding_views", lambda _binding: [])
    status = MODE.evaluate(active, session_id=SID, verify=verifier())
    assert status["mode"] == "BLOCKED" and status["load"] == []
    assert {b["reason"] for b in status["blockers"]} == {"BINDING_DECLARES_NO_VIEW"}


def test_an_unreadable_contract_is_a_refusal_not_an_exception(active: Path, tmp_path: Path) -> None:
    broken = tmp_path / "MODE.yaml"
    broken.write_text("schema: something-else\n", "utf-8")
    report = load(active, CONFORMANCE, contract_path=broken)
    assert (report["status"], report["mode"]) == ("REFUSED", "REJECTED")


def test_contract_refuses_a_retrieval_key_whose_tag_disagrees_with_the_manifest_kind() -> None:
    contract = copy.deepcopy(MODE.load_contract())
    contract["plan_access"]["retrieval_key"]["tag"] = "something-else"
    with pytest.raises(planner_mode.ContractError, match="RETRIEVAL_KEY_TAG_DISAGREES"):
        planner_mode.check_conditional(contract)


def test_cli_exits_3_when_blocked_and_1_when_refused(
    active: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stale_identity = verifier(**{"identity-attribution": "STALE"})
    defaults = {**(planner_mode.conditional_load.__kwdefaults__ or {}), "verify": stale_identity}
    monkeypatch.setattr(planner_mode.conditional_load, "__kwdefaults__", defaults)
    common = ["--workspace", str(active), "--session-id", SID, "--task-requirement", "audit"]
    assert planner_mode.main(["load-conditional", "--ref", IDENTITY, *common]) == 3
    assert '"BLOCKED"' in capsys.readouterr().out
    assert planner_mode.main(["load-conditional", "--ref", CONFORMANCE, *common]) == 0
    assert '"LOADED"' in capsys.readouterr().out
    off = ["--workspace", str(tmp_path / "never"), "--session-id", SID, "--task-requirement", "a"]
    assert planner_mode.main(["load-conditional", "--ref", CONFORMANCE, *off]) == 1


def test_cli_exit_codes(active: Path, capsys: pytest.CaptureFixture[str]) -> None:
    refused = planner_mode.main(
        ["load-conditional", "--workspace", str(active), "--ref", CONFORMANCE]
        + ["--task-requirement", " ", "--session-id", SID]
    )
    assert refused == 1
    assert '"TASK_REQUIREMENT_MISSING"' in capsys.readouterr().out


def test_help_lists_the_planner_only_commands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        planner_mode.main(["--help"])
    out = capsys.readouterr().out
    assert "load-conditional" in out and "appraise" in out and "consume" in out
