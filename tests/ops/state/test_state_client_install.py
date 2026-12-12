"""The State client and the Gate SDK install and import from their bound sources.

Cursor-Governance's CTO State backend (governance/cto-mode/state/) reaches
l9-state through ``l9_state.client.StateClient`` over the Gate SDK's
``GateClient``. ``ops/config/state-binding.json`` names both packages, the
private State commit and the Gate SDK release.

The install itself needs the private State repository, which a unit
environment cannot construct, so the import proof runs only when an
interpreter with both packages installed is bound through
``L9_STATE_CLIENT_INTERPRETER``. ``.github/workflows/state-client-install.yml``
builds that environment and sets ``L9_STATE_CLIENT_REQUIRED=1``, which turns an
absent interpreter from a skip into a failure, the same contract as the memory
cross-repo proof (tests/ops/memory/test_cross_repo_lifecycle.py).

The binding's own shape is checked everywhere, with no interpreter.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BINDING = ROOT / "ops" / "config" / "state-binding.json"
ENV_INTERPRETER = "L9_STATE_CLIENT_INTERPRETER"
ENV_REQUIRED = "L9_STATE_CLIENT_REQUIRED"
SHA = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _binding() -> dict:
    return json.loads(BINDING.read_text(encoding="utf-8"))


def _required() -> bool:
    return os.environ.get(ENV_REQUIRED, "").strip() in {"1", "true", "yes"}


def _interpreter() -> str:
    value = os.environ.get(ENV_INTERPRETER, "").strip()
    if value:
        return value
    if _required():
        pytest.fail(f"{ENV_REQUIRED}=1 but {ENV_INTERPRETER} names no interpreter")
    pytest.skip(
        f"no State client environment bound (set {ENV_INTERPRETER}; "
        f"{ENV_REQUIRED}=1 makes that a failure, as CI does)"
    )


def _probe(interpreter: str, module: str, attribute: str, distribution: str) -> dict:
    program = (
        "import importlib, importlib.metadata, json\n"
        f"module = importlib.import_module({module!r})\n"
        f"getattr(module, {attribute!r})\n"
        f"print(json.dumps({{'version': importlib.metadata.version({distribution!r})}}))\n"
    )
    completed = subprocess.run(
        [interpreter, "-I", "-c", program],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout.strip().splitlines()[-1])


def test_binding_names_an_exact_state_commit_and_a_released_gate_sdk() -> None:
    binding = _binding()
    state = binding["state"]
    gate = binding["gate_sdk"]
    assert state["repository"] == "Quantum-L9/l9-state"
    assert state["package"] == "l9-state"
    assert SHA.fullmatch(state["ref"]), "State is bound by a full commit SHA"
    assert gate["repository"] == "Quantum-L9/Gate_SDK"
    assert gate["package"] == "constellation-node-sdk"
    assert re.fullmatch(r"\d+\.\d+\.\d+", gate["expected_package_version"])
    assert SHA256.fullmatch(gate["pypi_wheel_sha256"])
    for entry in (*state["imports"], *gate["imports"]):
        module, _, attribute = entry.partition(":")
        assert module and attribute, entry


def test_state_client_and_gate_sdk_import_from_the_bound_environment() -> None:
    interpreter = _interpreter()
    binding = _binding()
    for section in ("state", "gate_sdk"):
        entry = binding[section]
        for target in entry["imports"]:
            module, _, attribute = target.partition(":")
            probed = _probe(interpreter, module, attribute, entry["package"])
            assert probed["version"] == entry["expected_package_version"], (section, probed)
