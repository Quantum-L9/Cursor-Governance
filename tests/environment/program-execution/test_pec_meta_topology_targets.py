"""PEC-TARGETS-META-TOP: container targets for l9-meta-injector and l9-constellation-topology.

Both targets run with the deterministic architecture extractor. The compile that
reads ``L9_ARCHITECTURE_EXTRACTOR`` (compiler/architecture_extractor.py
``resolve_extractor``) runs inside the container (run_campaign ->
compile_architecture_intent), so the setting must reach the container's
environment. It is a per-target, schema-validated, non-secret declaration:

* a target declaring ``architecture_extractor`` sets ``L9_ARCHITECTURE_EXTRACTOR``
  in the container to exactly that value;
* a target without it sets nothing, so the extractor keeps its own selection;
* the schema refuses a value the extractor does not accept.
"""

from __future__ import annotations

import copy
import importlib.util
import os
import sys
from pathlib import Path

import jsonschema
import pytest

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
ENV = "L9_ARCHITECTURE_EXTRACTOR"
META = "Quantum-L9/l9-meta-injector"
TOPOLOGY = "Quantum-L9/l9-constellation-topology"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_meta_topology_container", CONTAINER / "pec_container.py")


def _workspace(tmp_path: Path, origin: str) -> Path:
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True, exist_ok=True)
    (ws / ".git" / "config").write_text(
        f'[remote "origin"]\n\turl = https://github.com/{origin}.git\n', encoding="utf-8"
    )
    return ws


def _plan(tmp_path: Path, origin: str, config: dict | None = None):
    ws = _workspace(tmp_path, origin)
    campaign = tmp_path / "CAMPAIGN_SOURCE.yaml"
    campaign.write_text("metadata: {campaign_id: X}\n", encoding="utf-8")
    config = config or pec.load_config(pec.DEFAULT_CONFIG)
    environ = {"PATH": os.environ.get("PATH", "")}
    return pec.build_plan(config, campaign=campaign, workspace=ws, workers=None, environ=environ)


def test_both_targets_validate_and_declare_deterministic_extraction() -> None:
    config = pec.load_config(pec.DEFAULT_CONFIG)  # schema-validated
    meta = config["targets"][META]
    topology = config["targets"][TOPOLOGY]
    assert meta["node"] is True
    assert "installable" not in meta  # no pyproject.toml: exec_env installs nothing
    assert meta["validation_command"] == (
        "npm ci --ignore-scripts && npm run lint && npm run validate"
    )
    assert topology["node"] is False
    assert topology["pythonpath"] == ["src"]
    # Every package pinned to an exact version (from the target's uv.lock).
    assert topology["python_packages"]
    assert all("==" in package for package in topology["python_packages"])
    assert "pytest -q" in topology["validation_command"]
    assert meta["architecture_extractor"] == "deterministic"
    assert topology["architecture_extractor"] == "deterministic"


@pytest.mark.parametrize("origin", [META, TOPOLOGY])
def test_the_target_sets_the_extractor_in_the_container(tmp_path: Path, origin: str) -> None:
    plan = _plan(tmp_path, origin)
    assert plan.target == origin
    assert plan.container_env[ENV] == "deterministic"
    argv = plan.argv
    assert f"{ENV}=deterministic" in argv
    assert argv[argv.index(f"{ENV}=deterministic") - 1] == "--env"


@pytest.mark.parametrize("origin", [META, TOPOLOGY, "Quantum-L9/l9-graphiti-memory"])
def test_target_and_checkout_pass_through_from_the_ws_origin(tmp_path: Path, origin: str) -> None:
    """`make campaign` in the container targets WS's repository, not Cursor-Governance."""
    plan = _plan(tmp_path, origin)
    assert plan.container_env["TARGET"] == origin
    assert plan.container_env["TARGET_CHECKOUT"] == pec.C_WORKSPACE
    argv = plan.argv
    for item in (f"TARGET={origin}", f"TARGET_CHECKOUT={pec.C_WORKSPACE}"):
        assert argv[argv.index(item) - 1] == "--env"


def test_an_unresolvable_origin_passes_no_target(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True)
    campaign = tmp_path / "CAMPAIGN_SOURCE.yaml"
    campaign.write_text("metadata: {campaign_id: X}\n", encoding="utf-8")
    config = pec.load_config(pec.DEFAULT_CONFIG)
    plan = pec.build_plan(
        config,
        campaign=campaign,
        workspace=ws,
        workers=None,
        environ={"PATH": os.environ.get("PATH", "")},
    )
    assert plan.target == "default"
    assert "TARGET" not in plan.container_env
    assert "TARGET_CHECKOUT" not in plan.container_env


def test_a_target_without_the_declaration_sets_nothing(tmp_path: Path) -> None:
    plan = _plan(tmp_path, "Quantum-L9/l9-graphiti-memory")
    assert plan.target == "Quantum-L9/l9-graphiti-memory"
    assert ENV not in plan.container_env
    assert not any(item.startswith(f"{ENV}=") for item in plan.argv)


def test_the_meta_target_mounts_node(tmp_path: Path) -> None:
    node_root = tmp_path / "node"
    (node_root / "bin").mkdir(parents=True)
    (node_root / "bin" / "node").write_text("", encoding="utf-8")
    config = copy.deepcopy(pec.load_config(pec.DEFAULT_CONFIG))
    config["toolchain"]["node_host_dir"] = str(node_root)
    plan = _plan(tmp_path, META, config)
    node_dir = config["toolchain"]["node_container_dir"]
    assert plan.container_env["PEC_NODE_BIN"] == f"{node_dir}/bin"
    assert {"host": str(node_root), "container": node_dir, "read_only": True} in plan.mounts
    assert not [b for b in plan.blockers if b["code"] == "NODE_MISSING"]


def test_the_schema_refuses_an_unknown_extractor() -> None:
    import json

    schema = json.loads((CONTAINER / "pec-container.schema.json").read_text(encoding="utf-8"))
    config = copy.deepcopy(pec.load_config(pec.DEFAULT_CONFIG))
    config["targets"][META]["architecture_extractor"] = "guess"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(config, schema)
