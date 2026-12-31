"""ops/scripts/install_state_client.py: the pinned private l9-state wheel, or nothing.

Subprocesses are replaced by a recorder: no network, no gh, no pip. The recorder writes
the "downloaded" bytes so the digest check runs on real bytes.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

import install_state_client as isc  # noqa: E402

WHEEL_BYTES = b"pinned wheel bytes"
PINNED = hashlib.sha256(WHEEL_BYTES).hexdigest()


def _binding(sha: str = PINNED, release: bool = True) -> dict[str, Any]:
    state: dict[str, Any] = {
        "repository": "Quantum-L9/l9-state",
        "package": "l9-state",
        "expected_package_version": "0.1.0",
    }
    if release:
        state["wheel_sha256"] = sha
        state["release"] = {"tag": "v0.1.0", "asset": "l9_state-0.1.0-py3-none-any.whl"}
    return {"state": state}


class Recorder:
    def __init__(self, installed: dict[str, Any] | None = None, body: bytes = WHEEL_BYTES):
        self.installed = installed
        self.body = body
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], **kw: Any) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        if argv[:2] == ["py", "-I"]:  # installed-distribution probe
            return subprocess.CompletedProcess(argv, 0, json.dumps(self.installed or {}), "")
        if argv[:2] == ["gh", "api"] and "--jq" in argv:
            return subprocess.CompletedProcess(argv, 0, "4242\n", "")
        if argv[:2] == ["gh", "api"]:
            kw["stdout"].write(self.body)
            return subprocess.CompletedProcess(argv, 0, None, b"")
        return subprocess.CompletedProcess(argv, 0, "", "")  # pip install


def _installed(sha: str) -> dict[str, Any]:
    origin = {"archive_info": {"hashes": {"sha256": sha}}, "url": "file:///w.whl"}
    return {"version": "0.1.0", "direct_url": json.dumps(origin)}


def test_no_bound_release_installs_nothing() -> None:
    run = Recorder()
    assert "nothing to install" in isc.install("py", binding=_binding(release=False), run=run)
    assert run.calls == []


def test_the_pinned_install_is_skipped_when_already_present() -> None:
    run = Recorder(installed=_installed(PINNED))
    assert "already installed" in isc.install("py", binding=_binding(), run=run)
    assert all(c[0] != "gh" for c in run.calls)


def test_a_wheel_with_another_digest_is_refused_and_never_installed() -> None:
    run = Recorder(body=b"tampered bytes")
    with pytest.raises(isc.InstallError, match="is not the pinned"):
        isc.install("py", binding=_binding(), run=run)
    assert not [c for c in run.calls if "pip" in c]


def test_the_pinned_wheel_is_installed_without_dependencies_and_with_its_hash() -> None:
    run = Recorder(installed=_installed("0" * 64))  # an older or other install
    assert "installed l9-state 0.1.0" in isc.install("py", binding=_binding(), run=run)
    (pip,) = [c for c in run.calls if "pip" in c]
    assert "--no-deps" in pip and "--only-binary" in pip
    assert pip[-1].startswith("l9-state @ file://") and pip[-1].endswith(f"#sha256={PINNED}")


def test_an_unreadable_release_asset_is_reported_not_installed() -> None:
    class NoAsset(Recorder):
        def __call__(self, argv: list[str], **kw: Any) -> subprocess.CompletedProcess:
            if argv[:2] == ["gh", "api"] and "--jq" in argv:
                self.calls.append(list(argv))
                return subprocess.CompletedProcess(argv, 1, "", "HTTP 404")
            return super().__call__(argv, **kw)

    with pytest.raises(isc.InstallError, match="no readable asset .*: HTTP 404"):
        isc.install("py", binding=_binding(), run=NoAsset())


def test_the_repository_binding_pins_a_release_the_installer_can_read() -> None:
    binding = json.loads(isc.BINDING.read_text(encoding="utf-8"))
    pin = isc._release(binding)  # noqa: SLF001 - the installer's own reader
    # The engine moves the version, so the test holds the pin's parts to each other.
    version = binding["state"]["expected_package_version"]
    assert pin is not None and pin["tag"] == f"v{version}"
    assert pin["asset"] == f"l9_state-{version}-py3-none-any.whl"
    assert len(pin["sha256"]) == 64 and pin["asset"].endswith(".whl")
