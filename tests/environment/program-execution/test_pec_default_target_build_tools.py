"""The default PEC target carries a pinned wheel-build toolchain (#1401).

A campaign task that built a wheel (sce TASK-004 test_node_distribution) failed
in validation: the toolchain venv the `default` target produced had no build,
setuptools or wheel, and a worker cannot pip install. Each must be present and
pinned exactly, so every container build resolves the same versions.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_build_tools_under_test", CONTAINER / "pec_container.py")


@pytest.mark.parametrize("tool", ["build", "setuptools", "wheel"])
def test_the_default_target_pins_each_wheel_build_tool(tool: str) -> None:
    shipped = pec.load_config(pec.DEFAULT_CONFIG)
    packages = shipped["targets"]["default"]["python_packages"]
    entries = [p for p in packages if p.split("==")[0].lower() == tool]
    assert len(entries) == 1, f"default target must declare {tool} exactly once: {packages}"
    name, sep, version = entries[0].partition("==")
    assert sep == "==" and version, f"{tool} must be pinned with ==, got {entries[0]!r}"


def test_an_unmatched_repository_resolves_to_the_build_capable_default(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "remote",
            "add",
            "origin",
            "https://github.com/Quantum-L9/some-unlisted-repo.git",
        ],
        check=True,
    )
    shipped = pec.load_config(pec.DEFAULT_CONFIG)
    key, target = pec.select_target(shipped, tmp_path)
    assert key == "default"
    names = {p.split("==")[0].lower() for p in target["python_packages"]}
    assert {"build", "setuptools", "wheel"} <= names
