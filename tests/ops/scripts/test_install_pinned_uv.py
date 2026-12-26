"""The hosted container gets the pinned uv, hash-checked, and nothing else is ever touched."""

from __future__ import annotations

import re
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import install_pinned_uv as pin  # noqa: E402

VERSION, DIGESTS = pin.load_pin()
HOSTED = {"CLAUDE_CODE_REMOTE": "true"}


def _script(version: str) -> str:
    return f'#!/bin/sh\necho "$(basename "$0") {version} (fixture)"\n'


def _home(tmp_path: Path, version: str = "0.11.32") -> Path:
    home = tmp_path / "home"
    (home / ".local" / "bin").mkdir(parents=True)
    for name in pin.BINARIES:
        path = home / ".local" / "bin" / name
        path.write_text(_script(version), encoding="utf-8")
        path.chmod(0o755)
    return home


class Pip:
    """Runs the binaries for real and answers `pip download` with a synthetic wheel."""

    def __init__(self, *, inside: str = VERSION, names: tuple[str, ...] = pin.BINARIES) -> None:
        self.inside, self.names = inside, names
        self.refuse = ""
        self.commands: list[list[str]] = []
        self.requirements = ""

    def __call__(self, cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
        if "pip" not in cmd:
            return subprocess.run(cmd, **kwargs)  # noqa: PLW1510 - the caller passes check
        self.commands.append(cmd)
        self.requirements = Path(cmd[cmd.index("--requirement") + 1]).read_text(encoding="utf-8")
        if self.refuse:
            return subprocess.CompletedProcess(cmd, 1, "", self.refuse)
        out = Path(cmd[cmd.index("--dest") + 1])
        out.mkdir()
        with zipfile.ZipFile(out / f"uv-{VERSION}-py3-none-any.whl", "w") as wheel:
            for name in self.names:
                wheel.writestr(f"uv-{VERSION}.data/scripts/{name}", _script(self.inside))
        return subprocess.CompletedProcess(cmd, 0, "", "")


def _versions(home: Path) -> list[str | None]:
    return [pin.installed_version(home / ".local" / "bin" / name) for name in pin.BINARIES]


def test_the_pin_is_the_version_every_workflow_installs() -> None:
    found = set()
    for path in (REPO / ".github" / "workflows").glob("*.yml"):
        text = path.read_text(encoding="utf-8")
        found |= set(re.findall(r"\buv==([0-9.]+)", text))
        found |= set(re.findall(r"\bUV_VERSION: \"([0-9.]+)\"", text))
    assert found == {VERSION}


def test_a_hosted_container_moves_to_the_pin_once(tmp_path: Path) -> None:
    home, pip = _home(tmp_path), Pip()
    assert pin.ensure(HOSTED, home, run=pip) == f"installed uv {VERSION} (was 0.11.32)"
    assert _versions(home) == [VERSION, VERSION]
    assert sorted(p.name for p in (home / ".local" / "bin").iterdir()) == ["uv", "uvx"]
    assert "already installed" in pin.ensure(HOSTED, home, run=pip)
    assert len(pip.commands) == 1
    assert "--require-hashes" in pip.commands[0] and "--only-binary=:all:" in pip.commands[0]
    assert all(f"--hash=sha256:{digest}" in pip.requirements for digest in DIGESTS)


@pytest.mark.parametrize("env", [{}, {"CLAUDE_CODE_REMOTE": "false"}])
def test_a_workstation_is_never_touched(tmp_path: Path, env: dict[str, str]) -> None:
    home, pip = _home(tmp_path), Pip()
    assert "not a hosted container" in pin.ensure(env, home, run=pip)
    assert _versions(home) == ["0.11.32", "0.11.32"] and pip.commands == []


def test_a_hash_mismatch_keeps_the_uv_that_is_there(tmp_path: Path) -> None:
    home, pip = _home(tmp_path), Pip()
    pip.refuse = "ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE."
    with pytest.raises(pin.PinError, match="DO NOT MATCH THE HASHES"):
        pin.ensure(HOSTED, home, run=pip)
    assert _versions(home) == ["0.11.32", "0.11.32"]


@pytest.mark.parametrize("pip", [Pip(inside="0.13.7"), Pip(names=("uv",))])
def test_a_wrong_or_incomplete_wheel_replaces_nothing(tmp_path: Path, pip: Pip) -> None:
    home = _home(tmp_path)
    with pytest.raises(pin.PinError):
        pin.ensure(HOSTED, home, run=pip)
    assert _versions(home) == ["0.11.32", "0.11.32"]
    assert sorted(p.name for p in (home / ".local" / "bin").iterdir()) == ["uv", "uvx"]


def test_check_reports_drift_and_installs_nothing(tmp_path: Path) -> None:
    home, pip = _home(tmp_path), Pip()
    with pytest.raises(pin.PinError, match=f"uv is 0.11.32, the pin is {VERSION}"):
        pin.ensure(HOSTED, home, check=True, run=pip)
    assert pip.commands == [] and _versions(home) == ["0.11.32", "0.11.32"]


def test_the_bootstrap_ensures_the_pin_before_the_first_sync() -> None:
    body = (REPO / "ops/scripts/bootstrap_agent_environment.sh").read_text(encoding="utf-8")
    assert body.index("install_pinned_uv.py") < body.index('bash "$ENSURE" "$GOV_DIR" apply')
