"""PEC-DELEG, Context7 deliverable: CONTEXT7_API_KEY reaches the container by NAME only.

The in-container stack-proof (``environment/program-execution/scripts/
context7_stack_proof.py``) uses CONTEXT7_API_KEY, the key the governed Context7
binding names (rule 22). ``pec-container.yaml`` forwards it by name when the
caller holds it; otherwise the stack-proof binds it in-process from Infisical
through ``ops/secrets/capability_bind.py``. It is never a value in the config,
argv, the route file or the receipt, and an unbound key is a stack-proof FAIL
naming it, never a skip.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
SCRIPTS = REPO / "environment" / "program-execution" / "scripts"
KEY = "CONTEXT7_API_KEY"
SENTINEL = "SENTINEL-CONTEXT7-KEY-5a7e"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_context7_container", CONTAINER / "pec_container.py")


def _plan(tmp_path: Path, environ: dict[str, str]):
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True, exist_ok=True)
    campaign = tmp_path / "CAMPAIGN_SOURCE.yaml"
    campaign.write_text("metadata: {campaign_id: X}\n", encoding="utf-8")
    config = pec.load_config(pec.DEFAULT_CONFIG)
    return pec.build_plan(config, campaign=campaign, workspace=ws, workers=None, environ=environ)


BASE = {
    "PATH": os.environ.get("PATH", ""),
    "L9_PE_OPERATOR_INVOCATION": "run campaign X lane 1 now",
}


def test_config_names_the_key_and_carries_no_value() -> None:
    config = pec.load_config(pec.DEFAULT_CONFIG)
    assert config["context7"]["credential_env_names"] == [KEY]
    text = (CONTAINER / "pec-container.yaml").read_text(encoding="utf-8")
    assert f"{KEY}=" not in text and f"{KEY}:" not in text
    assert KEY not in (CONTAINER / "inference-route.json").read_text(encoding="utf-8")


def test_the_key_is_forwarded_by_name_only(tmp_path: Path) -> None:
    plan = _plan(tmp_path, {**BASE, KEY: SENTINEL})
    assert KEY in plan.forwarded_env_names
    argv = plan.argv
    assert argv[argv.index(KEY) - 1] == "--env"
    assert SENTINEL not in " ".join(argv)
    assert SENTINEL not in json.dumps(plan.container_env)
    assert KEY not in plan.container_env


def test_an_absent_key_is_not_forwarded(tmp_path: Path) -> None:
    plan = _plan(tmp_path, dict(BASE))
    assert KEY not in plan.forwarded_env_names
    assert KEY not in plan.argv


def test_an_unbound_key_fails_the_stack_proof_by_name(tmp_path: Path, monkeypatch) -> None:
    """No key in the process and none in Infisical: FAIL naming CONTEXT7_API_KEY."""
    proof = _load("pec_context7_stack_proof", SCRIPTS / "context7_stack_proof.py")
    monkeypatch.delenv(KEY, raising=False)
    fake = types.ModuleType("capability_bind")
    fake.bind = lambda name: None  # type: ignore[attr-defined]
    fake.bind_status = lambda name: {"name": name, "bound": False, "source": "unbound"}  # type: ignore[attr-defined]
    fake.literal_source = lambda source: str(source)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "capability_bind", fake)

    def fetch(_url, _headers=None):  # would succeed: the key is the only missing input
        return 200, json.dumps({"results": [{"id": "/fastapi/fastapi"}]})

    seed = {"campaign_id": "X", "objective": "Add a route", "stack_tools": ["FastAPI"]}
    with pytest.raises(proof.StackProofError) as caught:
        proof.prove_stack(seed, primed_dir=tmp_path / "primed", fetch=fetch)
    assert "CONTEXT7_API_KEY missing" in str(caught.value)
    assert "source=unbound" in str(caught.value)
    receipt = tmp_path / "primed" / "X" / "stack-proof.json"
    assert not receipt.exists() or json.loads(receipt.read_text())["status"] != "pass"
