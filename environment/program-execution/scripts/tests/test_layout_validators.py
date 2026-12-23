"""The two validators only ``make program-execution-*`` targets ran, never a test.

Both judge the committed files, so each test works on a copy of them: a cache another
test left in the checkout is no finding, and a defect can be planted.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, PE_ROOT / "scripts" / f"{name}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adapters = load("validate_execution_adapters")
thin = load("validate_thin_providers")


@pytest.fixture
def subsystem(tmp_path: Path) -> Path:
    listed = subprocess.run(
        ["git", "-C", str(PE_ROOT), "ls-files", "-z"], capture_output=True, text=True, check=True
    )
    for name in filter(None, listed.stdout.split("\0")):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PE_ROOT / name, target)
    return tmp_path


def test_the_committed_subsystem_passes_both(subsystem: Path) -> None:
    report = adapters.validate(subsystem)
    assert report["errors"] == []
    (digests,) = report["evidence"]
    assert set(digests["values"]) == adapters.EXPECTED_ADAPTERS
    report = thin.validate(subsystem)
    assert report["errors"] == []
    assert len(report["checked_thin_providers"]) == len(adapters.EXPECTED_ADAPTERS)


def test_a_forbidden_operation_in_an_adapter_fails(subsystem: Path) -> None:
    provider = subsystem / "adapters/cursor-foreground/provider.py"
    provider.write_text(provider.read_text("utf-8") + '\nMERGE = "merge_pull_request("\n', "utf-8")
    assert adapters.validate(subsystem)["errors"] == [
        "forbidden operation 'merge_pull_request(': adapters/cursor-foreground/provider.py"
    ]
    assert adapters.main([str(subsystem)]) == 1


def test_a_provider_that_owns_the_lifecycle_fails(subsystem: Path) -> None:
    provider = subsystem / "adapters/cursor-foreground/provider.py"
    thick = "\n\nclass Thick(BaseExecutionAdapter):\n    pass\n"
    provider.write_text(provider.read_text("utf-8") + thick, "utf-8")
    assert thin.validate(subsystem)["errors"] == [
        "cursor-foreground: thin provider inherits lifecycle owner: BaseExecutionAdapter"
    ]
    assert thin.main([str(subsystem)]) == 1
