"""The State client and the Gate SDK install from their bound sources, and only from them.

Cursor-Governance's CTO State backend (governance/cto-mode/state/) reaches
l9-state through ``l9_state.client.StateClient`` over the Gate SDK's
``GateClient``. ``ops/config/state-binding.json`` names the private State commit,
and that commit's own ``uv.lock`` names the Gate SDK wheel by its sha256. The
binding carries no Gate SDK pin: a second one fell behind when the engine moved
the State client alone (#2582).

An import and a version are not provenance: a floating git requirement can
install the same version from another source. So each installed distribution is
checked against the exact wheel it must come from:

- it carries no VCS origin (``direct_url.json`` with ``vcs_info``);
- every file the wheel's own RECORD lists is installed with that path, hash and
  size (the installed RECORD is a superset: the installer adds its own files);
- that wheel's sha256 is the bound digest: the State lock's for the Gate SDK, and
  for State the binding's ``wheel_sha256`` once State releases, until then the
  digest of the wheel the proof job built from the bound commit
  (``L9_STATE_WHEEL_SHA256``).

The State wheel's own requirement must accept that Gate SDK, so the two can be
installed together.

The install needs the private State repository, which a unit environment
cannot construct, so these proofs run only when an interpreter is bound through
``L9_STATE_CLIENT_INTERPRETER``, the wheels through
``L9_STATE_CLIENT_WHEELHOUSE`` and the State lock through
``L9_STATE_CLIENT_LOCK``. ``.github/workflows/state-client-install.yml``
builds that environment and sets ``L9_STATE_CLIENT_REQUIRED=1``, which turns an
absent environment from a skip into a failure, the same contract as the memory
cross-repo proof (tests/ops/memory/test_cross_repo_lifecycle.py).

The binding's own shape is checked everywhere, with no interpreter.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import subprocess
import tomllib
import zipfile
from email.parser import HeaderParser
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[3]
BINDING = ROOT / "ops" / "config" / "state-binding.json"
ENV_INTERPRETER = "L9_STATE_CLIENT_INTERPRETER"
ENV_WHEELHOUSE = "L9_STATE_CLIENT_WHEELHOUSE"
ENV_LOCK = "L9_STATE_CLIENT_LOCK"
ENV_STATE_WHEEL_SHA256 = "L9_STATE_WHEEL_SHA256"
ENV_REQUIRED = "L9_STATE_CLIENT_REQUIRED"
SHA = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")

# Run inside the bound interpreter: report what is installed and where it came
# from. Reads only package metadata; imports nothing from the packages.
_INSTALLED = """
import importlib.metadata, json, sys
dist = importlib.metadata.distribution(sys.argv[1])
print(json.dumps({
    "version": dist.version,
    "direct_url": dist.read_text("direct_url.json"),
    "record": dist.read_text("RECORD"),
}))
"""


def _binding() -> dict:
    return json.loads(BINDING.read_text(encoding="utf-8"))


def _required() -> bool:
    return os.environ.get(ENV_REQUIRED, "").strip() in {"1", "true", "yes"}


def _bound(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    if _required():
        pytest.fail(f"{ENV_REQUIRED}=1 but {name} is not set")
    pytest.skip(
        f"no State client environment bound (set {ENV_INTERPRETER}, {ENV_WHEELHOUSE} "
        f"and {ENV_LOCK}; "
        f"{ENV_REQUIRED}=1 makes that a failure, as CI does)"
    )


def _run(interpreter: str, *args: str) -> str:
    completed = subprocess.run(
        [interpreter, "-I", *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    return completed.stdout.strip()


def _record_rows(text: str) -> set[tuple[str, str, str]]:
    return {(row[0], row[1], row[2]) for row in csv.reader(io.StringIO(text)) if row}


def _wheel_with_digest(wheelhouse: Path, digest: str) -> Path:
    for wheel in sorted(wheelhouse.glob("*.whl")):
        if hashlib.sha256(wheel.read_bytes()).hexdigest() == digest:
            return wheel
    raise AssertionError(f"no wheel in {wheelhouse} has the bound sha256 {digest}")


def _wheel_record(wheel: Path) -> set[tuple[str, str, str]]:
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith(".dist-info/RECORD")]
        rows = _record_rows(archive.read(name).decode("utf-8"))
    # RECORD lists itself with empty hash and size.
    return {row for row in rows if row[1]}


def _locked_gate_sdk(package: str) -> tuple[str, str]:
    """``(version, wheel sha256)`` of the Gate SDK in the bound State commit's lock."""
    lock = tomllib.loads(Path(_bound(ENV_LOCK)).read_text(encoding="utf-8"))
    (entry,) = [found for found in lock["package"] if found["name"] == package]
    (wheel,) = [w for w in entry["wheels"] if w["url"].endswith("-py3-none-any.whl")]
    algorithm, _, digest = wheel["hash"].partition(":")
    assert algorithm == "sha256" and SHA256.fullmatch(digest), wheel["hash"]
    return entry["version"], digest


def _state_wheel(wheelhouse: Path) -> Path:
    digest = _binding()["state"].get("wheel_sha256") or _bound(ENV_STATE_WHEEL_SHA256)
    return _wheel_with_digest(wheelhouse, digest)


def _assert_installable_together(state_wheel: Path, package: str, version: str) -> None:
    """``state_wheel`` requires ``package`` and every such requirement accepts ``version``."""
    with zipfile.ZipFile(state_wheel) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        metadata = HeaderParser().parsestr(archive.read(name).decode("utf-8"))
    requirements = [Requirement(line) for line in metadata.get_all("Requires-Dist") or []]
    named = [
        need
        for need in requirements
        if canonicalize_name(need.name) == package
        and (need.marker is None or need.marker.evaluate({"extra": ""}))
    ]
    assert named, f"{state_wheel.name} does not require {package}"
    refused = [str(need) for need in named if need.url or version not in need.specifier]
    assert not refused, (
        f"{state_wheel.name} requires {refused}, and the proof installs {package} {version}"
    )


def _assert_provenance(interpreter: str, package: str, wheel: Path, version: str) -> None:
    installed = json.loads(_run(interpreter, "-c", _INSTALLED, package))
    origin = json.loads(installed["direct_url"]) if installed["direct_url"] else {}
    assert "vcs_info" not in origin, (
        f"{package} {installed['version']} was installed from "
        f"{origin.get('url')}@{origin['vcs_info'].get('commit_id')} (git), "
        f"not from the bound wheel {wheel.name}"
    )
    if origin.get("url"):
        assert origin["url"].rsplit("/", 1)[-1] == wheel.name, (
            f"{package} was installed from {origin['url']}, not {wheel.name}"
        )
    missing = _wheel_record(wheel) - _record_rows(installed["record"] or "")
    assert not missing, (
        f"{package}: {len(missing)} files of {wheel.name} are not installed with its "
        f"hashes, e.g. {sorted(missing)[:3]}"
    )
    assert installed["version"] == version, (package, installed["version"])


def test_binding_names_an_exact_state_commit_and_no_second_gate_sdk_pin() -> None:
    binding = _binding()
    state = binding["state"]
    gate = binding["gate_sdk"]
    assert state["repository"] == "Quantum-L9/l9-state"
    assert state["package"] == "l9-state"
    assert SHA.fullmatch(state["ref"]), "State is bound by a full commit SHA"
    if "wheel_sha256" in state:
        assert SHA256.fullmatch(state["wheel_sha256"])
    assert gate["repository"] == "Quantum-L9/Gate_SDK"
    assert gate["package"] == "constellation-node-sdk"
    # The engine moves state.ref alone, so a version or digest here would fall behind it.
    said = json.dumps(gate)
    assert not re.search(r"\d+\.\d+\.\d+|[0-9a-f]{40}|https?://", said), said
    for entry in (*state["imports"], *gate["imports"]):
        module, _, attribute = entry.partition(":")
        assert module and attribute, entry


def test_gate_sdk_is_installed_from_the_bound_wheel() -> None:
    interpreter = _bound(ENV_INTERPRETER)
    wheelhouse = Path(_bound(ENV_WHEELHOUSE))
    package = _binding()["gate_sdk"]["package"]
    version, digest = _locked_gate_sdk(package)
    wheel = _wheel_with_digest(wheelhouse, digest)
    _assert_provenance(interpreter, package, wheel, version)


def test_state_client_is_installed_from_the_bound_build() -> None:
    interpreter = _bound(ENV_INTERPRETER)
    wheelhouse = Path(_bound(ENV_WHEELHOUSE))
    state = _binding()["state"]
    wheel = _state_wheel(wheelhouse)
    _assert_provenance(interpreter, state["package"], wheel, state["expected_package_version"])


def test_the_bound_state_client_accepts_the_gate_sdk_the_proof_installs() -> None:
    package = _binding()["gate_sdk"]["package"]
    version, _ = _locked_gate_sdk(package)
    _assert_installable_together(_state_wheel(Path(_bound(ENV_WHEELHOUSE))), package, version)


@pytest.mark.parametrize(
    ("requires", "version", "accepted"),
    [
        ("constellation-node-sdk==1.3.4", "1.3.4", True),
        ("constellation-node-sdk[telemetry]==1.4.1", "1.4.1", True),
        ("constellation-node-sdk[telemetry]==1.4.1", "1.3.4", False),  # the pair of #2582
        ("constellation-node-sdk==1.3.4", "1.4.1", False),
        ("constellation-node-sdk @ git+https://example.invalid/sdk.git@v1", "1.4.1", False),
        ("fastapi>=0.115.0", "1.4.1", False),
        ('constellation-node-sdk==1.4.1; extra == "server"', "1.4.1", False),
    ],
)
def test_a_pair_that_cannot_be_installed_together_is_refused(
    tmp_path: Path, requires: str, version: str, accepted: bool
) -> None:
    wheel = tmp_path / "l9_state-9.9.9-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(
            "l9_state-9.9.9.dist-info/METADATA",
            f"Metadata-Version: 2.4\nName: l9-state\nVersion: 9.9.9\nRequires-Dist: {requires}\n",
        )
    if accepted:
        _assert_installable_together(wheel, "constellation-node-sdk", version)
    else:
        with pytest.raises(AssertionError, match="require"):
            _assert_installable_together(wheel, "constellation-node-sdk", version)


def test_state_client_and_gate_sdk_import_from_the_bound_environment() -> None:
    interpreter = _bound(ENV_INTERPRETER)
    binding = _binding()
    for section in ("state", "gate_sdk"):
        for target in binding[section]["imports"]:
            module, _, attribute = target.partition(":")
            _run(interpreter, "-c", f"import {module}; {module}.{attribute}")


# Built inside the bound interpreter with the real SDK: the overrides the CTO State backend
# hands to get_gate_client_config_from_env must form a client that can be activated.
_GATE_CONFIG = """
import json, sys
from constellation_node_sdk.gate.config import get_gate_client_config_from_env
config = get_gate_client_config_from_env(**json.loads(sys.argv[1]))
print(json.dumps({"problems": list(config.admission_problems()),
                  "key_id": config.signing_key_id, "node": config.local_node}))
"""


def test_backend_overrides_build_an_activatable_gate_client_config() -> None:
    import base64
    import secrets
    import sys

    interpreter = _bound(ENV_INTERPRETER)
    sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
    import cto_state_backend as backend

    # Throwaway ed25519 material (random 32-byte seed and key); never a real credential.
    throwaway = {
        "L9_STATE_SIGNING_PRIVATE_KEY_CLAUDE_CODE": base64.b64encode(
            secrets.token_bytes(32)
        ).decode(),
        "L9_GATE_PROD_VERIFYING_KEY": base64.b64encode(secrets.token_bytes(32)).decode(),
    }
    overrides = backend.gate_client_overrides(
        {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_ENTRYPOINT": "remote_mobile"},
        bind=throwaway.get,
    )
    built = json.loads(_run(interpreter, "-c", _GATE_CONFIG, json.dumps(overrides)))
    assert built == {"problems": [], "key_id": "claude-code-state-v1", "node": "claude-code"}
