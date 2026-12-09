"""CL16: any agent instructed to use Program Execution may invoke it.

Operator decision CL16 (2026-12-08), authorized directly in the builder's
session: the explicit-operator-invocation gate is retired. These cases pin both
halves of that decision:

* nobody is refused for who they are: a builder, a CTO, CTO-PEC, a swarm child
  and an unregistered session each get a container plan with no identity
  blocker and no invocation evidence;
* nothing else moved: every limit on WHAT a run may do still refuses, a
  projection mismatch still refuses, and a campaign's material-decision path
  (ADR-035, L9-AUTONOMY-001..003) does not depend on who invoked it.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
SCRIPTS = REPO / "environment" / "program-execution" / "scripts"
TEMPLATE = (
    REPO / "environment" / "program-execution" / "core" / "program-execution-controller-template"
)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_cl16_container", CONTAINER / "pec_container.py")
authority = _load("pec_cl16_campaign_authority", SCRIPTS / "campaign_authority.py")
LIVE = authority.load_campaign_authority(REPO)
IDENTITY_CODES = {
    "OPERATOR_INVOCATION_REQUIRED",
    "OPERATOR_INVOCATION_NOT_A_STATEMENT",
    "CODING_AGENT_MODE_OFF",
    "CODING_AGENT_MODE_MISMATCH",
    "NOT_A_CTO",
}


@pytest.fixture
def container(tmp_path: Path, monkeypatch):
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True)
    campaign = tmp_path / "CAMPAIGN_SOURCE.yaml"
    campaign.write_text("metadata: {campaign_id: C1}\n", encoding="utf-8")
    route = tmp_path / "route.json"
    route.write_text("{}", encoding="utf-8")
    cli = tmp_path / "claude"
    cli.write_text("#!/bin/sh\n", encoding="utf-8")
    config = yaml.safe_load((CONTAINER / "pec-container.yaml").read_text(encoding="utf-8"))
    config["inference_route"]["host_path"] = str(route)
    config["claude_cli"]["host_path"] = str(cli)
    config["image"]["ref"] = "l9-ci-toolchain:core-test"
    config["runtime"]["run_root"] = str(tmp_path / "runs")
    pinned = {
        name: pec.core_locked_version(spec["core_lock"])
        for name, spec in config["tools"]["mounts"].items()
    }
    for name in pinned:
        tool = tmp_path / name
        tool.write_text("#!/bin/sh\n", encoding="utf-8")
        config["tools"]["mounts"][name]["host_path"] = str(tool)
    monkeypatch.setattr(pec, "host_tool_version", lambda path, _args: pinned.get(path.name))
    base = {
        "PATH": os.environ.get("PATH", ""),
        "L9_INFISICAL_CLIENT_ID": "id",
        "L9_INFISICAL_CLIENT_SECRET": "secret",
    }

    def plan(environ=None, cfg=None, workers=None):
        return pec.build_plan(
            cfg or config,
            campaign=campaign,
            workspace=ws,
            workers=workers,
            environ={**base, **(environ or {})},
        )

    return plan, config, route


def _codes(plan) -> set[str]:
    return {b["code"] for b in plan.blockers}


# --- nobody is refused for who they are ---------------------------------------------


@pytest.mark.parametrize(
    "session",
    ["builder-session", "cto-session", "cto-pec-session", "child-session", "unregistered"],
)
def test_every_invoker_gets_a_plan_with_no_evidence_and_no_identity_blocker(
    container, session
) -> None:
    plan, _config, _route = container
    built = plan({"CLAUDE_CODE_SESSION_ID": session})
    assert built.blockers == [], built.blockers
    assert not (_codes(built) & IDENTITY_CODES)


def test_the_profile_no_longer_gates_invocation() -> None:
    assert LIVE["invocation"] == "unrestricted"
    assert "invocation_evidence_env" not in LIVE
    assert not hasattr(authority, "operator_invocation")


# --- every limit on what a run may do still refuses -----------------------------------


def test_workers_beyond_the_policy_are_still_refused(container) -> None:
    plan, _config, _route = container
    built = plan(workers=str(pec.policy_workers() + 1))
    assert "WORKERS_NOT_ENFORCEABLE" in _codes(built)


def test_an_absent_route_and_an_unset_identity_are_still_refused(container) -> None:
    plan, _config, route = container
    route.unlink()
    built = plan({"L9_INFISICAL_CLIENT_SECRET": ""})
    assert {"INFERENCE_ROUTE_FILE_MISSING", "INFISICAL_IDENTITY_UNSET"} <= _codes(built)


def test_a_publishing_run_without_github_credentials_is_still_refused(container) -> None:
    plan, config, _route = container
    publishing = json.loads(json.dumps(config))
    publishing["campaign"]["until"] = "pr"
    built = plan(cfg=publishing)
    assert "GITHUB_CREDENTIAL_UNSET" in _codes(built)


def test_a_widened_publication_route_is_still_refused(tmp_path: Path) -> None:
    profile = yaml.safe_load((REPO / authority.SURFACE_PROFILE).read_text(encoding="utf-8"))
    profile["campaign_execution"]["merge"] = "allowed"
    target = tmp_path / authority.SURFACE_PROFILE
    target.parent.mkdir(parents=True)
    target.write_text(yaml.safe_dump(profile), encoding="utf-8")
    with pytest.raises(authority.CampaignAuthorityError) as caught:
        authority.load_campaign_authority(tmp_path)
    assert caught.value.code == "CAMPAIGN_AUTHORITY_WIDENED"


def test_lanes_above_the_autonomy_ceiling_are_still_refused() -> None:
    ceiling = {"profile": "p", "total_lanes": 4, "mutation_lanes": 2}
    with pytest.raises(authority.CampaignAuthorityError) as caught:
        authority.narrowed_lanes(ceiling, total_lanes=5, mutation_lanes=2)
    assert caught.value.code == "LANE_POLICY_EXCEEDS_AUTONOMY_PROFILE"


def test_a_projection_mismatch_still_refuses(tmp_path: Path) -> None:
    first = {"bundle_lock_digest": "sha256:1", "bundle_revision": "one"}
    authority.record_projection_binding(tmp_path, first)
    with pytest.raises(authority.CampaignAuthorityError) as caught:
        authority.record_projection_binding(
            tmp_path, {"bundle_lock_digest": "sha256:2", "bundle_revision": "two"}
        )
    assert caught.value.code == "PROJECTION_BINDING_DRIFT"


# --- the material-decision path does not depend on the invoker ------------------------


def test_material_decisions_are_still_the_operators_whoever_invoked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-035 / L9-AUTONOMY-001..003: a CTO-invoked campaign escalates exactly as before."""
    tests_dir = TEMPLATE / "scripts" / "tests"
    for entry in (str(tests_dir), str(TEMPLATE / "scripts")):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    helpers = _load("pec_cl16_controller_helpers", tests_dir / "helpers.py")
    from pec import controller  # noqa: PLC0415
    from pec.common import ControllerError  # noqa: PLC0415

    _blueprint, _repo, workspace = helpers.bootstrap_repo(tmp_path, with_decision_unknown=True)
    cto_invocation = authority.invocation_record(
        LIVE, {"CLAUDE_CODE_SESSION_ID": "cto-session"}, campaign_id="C1", home=tmp_path
    )
    authority.record_invocation(workspace, cto_invocation)
    for actor in ("cto", "claude-code", "cto-pec"):
        with pytest.raises(ControllerError) as caught:
            controller.set_decision(workspace, "DEC-001", "accepted", ["EVID-PLAN"], actor)
        assert caught.value.error_code == "DECISION_ACCEPTANCE_REQUIRES_OPERATOR"
    empty = tmp_path / "operator-merge-instructions.json"
    recorder = controller._operator_recorder()
    assert recorder is not None
    monkeypatch.setattr(recorder, "account_store_path", lambda: empty)
    with pytest.raises(ControllerError) as caught:
        controller.set_decision(workspace, "DEC-001", "accepted", ["EVID-PLAN"], "operator")
    assert caught.value.error_code == "DECISION_OPERATOR_UNCORROBORATED"
