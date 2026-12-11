"""The memory binding follows the deployed release (lane MEM-FOLLOW-DEPLOYED).

Pins `.l9/bindings.yaml` to Core's l9.bindings/v1 `version_source` shape (l9-ci-core
#552, docs/CONVERGENCE.md) and `ops/scripts/memory_pin_refresh.py`, the binding's
`refresh`, which moves the exact pyproject.toml pins and uv.lock to one release.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "ops" / "scripts" / "memory_pin_refresh.py"
BINDINGS = REPO / ".l9" / "bindings.yaml"
MANIFEST = REPO / "ops" / "config" / "memory-binding.json"

PYPROJECT = """[project]
dependencies = [
    "cryptography>=42,<51",
    "l9-graphite-memory==3.4.7",
    "l9-graphite-memory[postgres]==3.4.7",
    "l9-graphite-memory-tools==3.4.7",
]
"""


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("memory_pin_refresh", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


mpr = _load()


class _Run:
    def __init__(self, returncode: int = 0, stderr: str = "") -> None:
        self.calls: list[list[str]] = []
        self.returncode = returncode
        self.stderr = stderr

    def __call__(self, argv: list[str], **_kw: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv)
        return subprocess.CompletedProcess(argv, self.returncode, "", self.stderr)


def _workspace(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (tmp_path / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    return tmp_path


def test_moves_every_exact_pin_including_extras_and_nothing_else(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    run = _Run()
    count = mpr.refresh(ws, "l9-graphite-memory", "3.4.8", "uv.lock", run=run)
    text = (ws / "pyproject.toml").read_text(encoding="utf-8")
    assert count == 2
    assert '"l9-graphite-memory==3.4.8"' in text
    assert '"l9-graphite-memory[postgres]==3.4.8"' in text
    # A different distribution whose name merely starts the same is untouched.
    assert '"l9-graphite-memory-tools==3.4.7"' in text
    assert '"cryptography>=42,<51"' in text
    assert run.calls == [["uv", "lock", "--upgrade-package", "l9-graphite-memory==3.4.8"]]


def test_a_failing_lock_fails_the_refresh(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    with pytest.raises(mpr.RefreshError, match="uv lock failed"):
        mpr.refresh(ws, "l9-graphite-memory", "3.4.8", "uv.lock", run=_Run(1, "no solution"))
    # pyproject.toml is put back: never a moved requirement over an unmoved lock.
    assert (ws / "pyproject.toml").read_text(encoding="utf-8") == PYPROJECT


@pytest.mark.parametrize(
    ("package", "version", "lock", "reason"),
    [
        ("l9-graphite-memory", "3.4", "uv.lock", "MAJOR.MINOR.PATCH"),
        ("l9-graphite-memory", "3.4.8; rm -rf /", "uv.lock", "MAJOR.MINOR.PATCH"),
        ("not-pinned-here", "3.4.8", "uv.lock", "no exact pin"),
        ("l9-graphite-memory", "3.4.8", "../uv.lock", "not this checkout"),
        ("l9-graphite-memory", "3.4.8", "other.lock", "not this checkout"),
    ],
)
def test_refuses_rather_than_half_moving(
    tmp_path: Path, package: str, version: str, lock: str, reason: str
) -> None:
    ws = _workspace(tmp_path)
    run = _Run()
    with pytest.raises(mpr.RefreshError, match=reason):
        mpr.refresh(ws, package, version, lock, run=run)
    assert run.calls == []
    assert (ws / "pyproject.toml").read_text(encoding="utf-8") == PYPROJECT


def test_cli_reports_a_refusal_with_exit_1(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    assert (
        mpr.main(["--package", "l9-graphite-memory", "--version", "x", "--workspace", str(ws)]) == 1
    )


# --- the declaration -----------------------------------------------------------------


def _memory_binding() -> dict[str, Any]:
    data = yaml.safe_load(BINDINGS.read_text(encoding="utf-8"))
    assert data["schema"] == "l9.bindings/v1"
    (binding,) = [b for b in data["bindings"] if b["id"] == "memory"]
    return binding


def test_binding_follows_the_deployed_readiness_version() -> None:
    binding = _memory_binding()
    assert binding["version_source"] == {
        "kind": "deployed-readiness",
        "url": "https://memory.quantumaipartners.com/readyz",
        "field": "package_version",
        "environment": "production",
    }
    # Core refuses version_source on a deployed-class binding.
    assert binding["class"] == "contract"
    assert binding["producer"] == "Quantum-L9/l9-graphiti-memory"
    assert binding["channel"] == "v3"


def test_binding_moves_pyproject_lock_and_manifest_together() -> None:
    binding = _memory_binding()
    assert binding["lock"] == "uv.lock"
    assert binding["package"] == "l9-graphite-memory"
    refresh = binding["refresh"]
    assert "{package}" in refresh and "{version}" in refresh and "{lock}" in refresh
    assert refresh.split()[1] == "ops/scripts/memory_pin_refresh.py"
    assert binding["file"] == "ops/config/memory-binding.json"


def _dotted(document: dict[str, Any], path: str) -> Any:
    node: Any = document
    for part in path.split("."):
        node = node[part]
    return node


def test_every_declared_field_exists_in_the_manifest() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for name, destination in _memory_binding()["fields"].items():
        paths = destination["path"] if isinstance(destination, dict) else destination
        for path in [paths] if isinstance(paths, str) else paths:
            assert _dotted(manifest, path) is not None, f"{name}: {path} missing"
    assert _dotted(manifest, "release_evidence.memory_tag") == (
        "v" + manifest["expected_package_version"]
    )
