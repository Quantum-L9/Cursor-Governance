"""Meta-planner mode: opt-in binding of the strategic-metacognition projections.

The consumer of the admitted Quantum-L9/.github role strategic_plan_metacognitive_reasoner
(ADR-014/ADR-018; role projection strategic-metacognition@2, ADR-032). Advisory only.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "tools" / "authority"))

import architect_mode  # noqa: E402
import cto_mode  # noqa: E402
import meta_planner_mode  # noqa: E402
import operator_alignment  # noqa: E402
import org_policy_binding  # noqa: E402
import planner_mode  # noqa: E402
import produce_projection_bundle  # noqa: E402
import projection_mode  # noqa: E402

MODE = meta_planner_mode.MODE
OK = projection_mode.ADMITTED
SID = "meta-planner-session"
ROLE_PROJECTION = "l9.projection/strategic-metacognition@2"
CONTEXT = "l9.projection/strategic-planning-context@2"
# The role projection, the read-only planning context, then the meta_planner view's declared
# global profiles (Quantum-L9/.github strategy/alignment/agent_views.yaml).
SELECTED = [
    ROLE_PROJECTION,
    CONTEXT,
    "l9.projection/strategic-value@1",
    "l9.projection/governance@1",
    "l9.projection/evidence-provenance@1",
]
EXCLUDED = {
    "l9.projection/cursor-governance-operating-plane@3",
    "l9.projection/technical-coordination@3",
    "l9.projection/autonomy@1",
    "l9.projection/coding-agent-execution@1",
    "l9.projection/strategic-planner-value@1",
    "l9.projection/strategic-planner-value@2",
    "l9.projection/strategic-planner-interaction@1",
    "l9.projection/strategic-metacognition@1",
    "l9.projection/architecture@1",
    "l9.projection/signals@1",
    "l9.projection/capabilities-dependencies@1",
    "l9.projection/contracts-conformance@2",
    "l9.projection/identity-attribution@1",
}
# strategic_cognition_model.yaml roles.strategic_plan_metacognitive_reasoner.may_not at the
# admitted revision; the mode must forbid every one of them.
ROLE_MAY_NOT = {
    "modify_strategic_plan",
    "supersede_plan_keeper",
    "become_strategic_authority",
    "grant_itself_strategic_authority",
    "treat_metacognitive_analysis_as_strategic_decision",
    "convert_metacognitive_conclusions_into_strategic_decisions",
}


@pytest.fixture(autouse=True)
def _isolate_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(env, raising=False)


@pytest.fixture
def contract() -> dict[str, Any]:
    return MODE.load_contract()


def statuses(**overrides: str):
    """A verifier stub: ADMITTED_AND_CURRENT unless the binding file name is overridden."""

    def verifier(binding: Path, _root: Path | None) -> dict[str, str]:
        status = overrides.get(binding.stem, OK)
        return {"status": status, "reason": status}

    return verifier


def bindings(contract: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        entry["ref"]: yaml.safe_load((REPO / entry["binding"]).read_text())
        for entry in contract["selection"]["projections"]
    }


def test_selection_is_the_role_projection_view_profiles_and_read_only_context(
    contract: dict[str, Any],
) -> None:
    activation = contract["activation"]
    assert not any(
        activation[key]
        for key in (
            "default",
            "always_enabled",
            "repository_presence_alone_activates",
            "skill_presence_alone_activates",
        )
    )
    entries = contract["selection"]["projections"]
    assert [e["ref"] for e in entries] == SELECTED
    assert {e["required"] for e in entries} == {True}
    assert EXCLUDED.isdisjoint(e["ref"] for e in entries)
    assert contract["intended_consumer"]["role"] == "strategic_plan_metacognitive_reasoner"
    assert contract["intended_consumer"]["skill"] is None
    assert contract["organization_policy"]["role"] == "meta-planner"


def test_role_projection_is_the_reasoner_s_own(contract: dict[str, Any]) -> None:
    authority = bindings(contract)[ROLE_PROJECTION]["input"]["authority"]
    assert authority["projection_profile_class"] == "consumer"
    assert authority["projection_profile_consumer"] == "strategic_plan_metacognitive_reasoner"


def test_scope_is_advisory_and_never_strategic_authority(contract: dict[str, Any]) -> None:
    must_not = set(contract["behavioral_scope"]["must_not"])
    assert must_not >= ROLE_MAY_NOT
    assert {
        "modify_or_rewrite_planner_episodes",
        "emit_a_strategic_plan_revision_candidate",
        "rank_or_re_rank_strategic_alternatives",
        "reconstruct_a_blocked_projection_from_memory",
        "publish_merge_or_deploy_without_specific_authorization",
    } <= must_not
    output = contract["analysis_scope"]["output"]
    assert output["artifact"] == "strategic_plan_metacognitive_analysis"
    assert (output["authority"], output["authority_effect"]) == ("advisory", "none")
    assert output["consumer"] == "plan_keeper"


def test_strategic_value_is_a_retrospective_audit_not_an_appraisal(
    contract: dict[str, Any],
) -> None:
    assert "strategic_value_appraisal" not in contract
    use = contract["strategic_value_use"]
    assert use["kind"] == "retrospective_reasoning_audit"
    assert use["source"]["projection"] == "l9.projection/strategic-value@1"
    assert "rank_or_re_rank_alternatives" in use["may_not"]
    composed = json.loads((REPO / use["source"]["path"]).read_text())
    for pointer in use["sections"]:
        node: Any = composed
        for part in pointer.removeprefix("#/").split("/"):
            node = node[part]
        assert node, pointer


def test_operator_view_is_declared_and_cannot_block_the_mode(contract: dict[str, Any]) -> None:
    view = contract["operator_alignment"]
    assert view["role"] == "meta_planner"
    assert view["view_ref"] == "qap.operator-alignment/meta-planner-view@2"
    assert view["required_for_mode"] is False
    assert view["effect_when_unverified"] == "VIEW_BLOCKED_MODE_UNAFFECTED"
    assert operator_alignment.meta_planner_status() == operator_alignment.BLOCKED_VIEW_NOT_BOUND


def test_every_binding_matches_its_lock_and_names_this_mode(contract: dict[str, Any]) -> None:
    for ref, binding in bindings(contract).items():
        pins = binding["input"]["authority"]
        lock_path = REPO / binding["input"]["bundle"]["path"] / "bundle.lock.json"
        lock = json.loads(lock_path.read_text())
        expected_pairs = {
            (ref, pins["projection_profile_digest"]),
            (pins["composition_profile_ref"], pins["composition_profile_digest"]),
        }
        recorded_pairs = {
            (d["candidate_ref"], d["candidate_digest"]) for d in binding["admission"]["decisions"]
        }
        assert recorded_pairs == expected_pairs, ref
        assert (lock["projection_profile"]["ref"], lock["projection_profile"]["digest"]) == (
            ref,
            pins["projection_profile_digest"],
        ), ref
        assert lock["composition_profile"]["digest"] == pins["composition_profile_digest"], ref
        assert [c["source_class"] for c in lock["components"]] == pins["expected_source_classes"], (
            ref
        )
        condition = binding["load_condition"]
        assert "meta_planner_mode_active" in condition["when"], ref
        assert condition["repository_presence_alone_loads"] is False, ref
        assert "meta-planner mode" in binding["purpose"]["assertion"], ref


def test_role_projection_is_meta_planner_only(contract: dict[str, Any]) -> None:
    role = bindings(contract)[ROLE_PROJECTION]
    assert role["load_condition"]["when"] == ["meta_planner_mode_active"]
    for sibling in (planner_mode.MODE, architect_mode.MODE, cto_mode.MODE):
        sibling_refs = {e["ref"] for e in sibling.load_contract()["selection"]["projections"]}
        assert ROLE_PROJECTION not in sibling_refs


def test_producer_and_ci_know_every_meta_planner_bundle(contract: dict[str, Any]) -> None:
    workflows = [
        (REPO / ".github/workflows" / name).read_text()
        for name in ("l9-projection-bundle-verify.yml", "l9-projection-bundle-trusted-replay.yml")
    ]
    for ref, binding in bindings(contract).items():
        registered = produce_projection_bundle.BUNDLES[ref]
        assert registered["output"] == Path(binding["input"]["bundle"]["path"]), ref
        assert (
            registered["composition_profile"]
            == binding["input"]["authority"]["composition_profile_ref"]
        ), ref
    assert all("strategic_metacognition" in text for text in workflows)


def test_organization_policy_binds_a_distinct_meta_planner_role() -> None:
    assert "meta-planner" in org_policy_binding.ROLES
    item = org_policy_binding.bind("meta-planner", REPO)
    assert item["status"] == "BOUND"
    assert "treat a metacognitive lesson as organization law" in item["must_not"]


def test_lifecycle_off_active_and_released(tmp_path: Path) -> None:
    assert MODE.evaluate(tmp_path, verify=statuses(), session_id=SID)["mode"] == "OFF"
    MODE.request(tmp_path, session_id=SID)
    active = MODE.evaluate(tmp_path, verify=statuses(), session_id=SID)
    assert active["mode"] == "ACTIVE"
    assert [item["ref"] for item in active["load"]] == SELECTED
    assert all(Path(item["composed_view"]).is_file() for item in active["load"])
    elsewhere = MODE.evaluate(tmp_path, verify=statuses(), session_id="another-session")
    assert elsewhere["mode"] == "OFF"
    assert MODE.release(tmp_path) is True
    assert MODE.evaluate(tmp_path, verify=statuses(), session_id=SID)["mode"] == "OFF"


def test_stale_role_projection_blocks_with_no_partial_load(tmp_path: Path) -> None:
    MODE.request(tmp_path, session_id=SID)
    report = MODE.evaluate(
        tmp_path, verify=statuses(**{"strategic-metacognition": "STALE"}), session_id=SID
    )
    assert (report["mode"], report["load"]) == ("BLOCKED", [])
    assert [blocker["ref"] for blocker in report["blockers"]] == [ROLE_PROJECTION]


def test_state_is_isolated_from_sibling_modes(tmp_path: Path) -> None:
    MODE.request(tmp_path, session_id=SID)
    assert (tmp_path / ".l9" / "meta-planner-mode" / "session.json").is_file()
    for sibling in (planner_mode.MODE, architect_mode.MODE, cto_mode.MODE):
        assert sibling.evaluate(tmp_path, verify=statuses(), session_id=SID)["mode"] == "OFF"
    MODE.release(tmp_path)
    assert sorted(p.name for p in (tmp_path / ".l9").iterdir()) == ["meta-planner-mode"]


def test_command_is_registered_and_indexed() -> None:
    manifest = yaml.safe_load((REPO / "commands" / "COMMANDS_MANIFEST.yaml").read_text())
    entries = manifest["commands"] if isinstance(manifest, dict) else manifest
    entry = next(e for e in entries if e.get("slash") == "/meta-planner")
    assert entry["file"] == "commands/meta-planner.md"
    assert entry["enabled"] is True
    assert "/meta-planner" in (REPO / "commands" / "commands-index.md").read_text()


def test_cli_resolves_admission_only_against_an_authority_checkout(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops" / "autonomy" / "meta_planner_mode.py"),
            "on",
            "--session-id",
            SID,
            "--workspace",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    report = json.loads(result.stdout)
    assert result.returncode == 3, result.stderr
    assert (report["mode"], report["load"]) == ("BLOCKED", [])
    assert {p["reason"] for p in report["projections"]} == {"AUTHORITY_ROOT_REQUIRED"}
