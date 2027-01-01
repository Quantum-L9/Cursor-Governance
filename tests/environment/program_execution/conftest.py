"""The tests in this folder test the optional consumer it is named after.

They are skipped while that consumer is uninstalled; the root ``conftest.py`` decides when.
"""

from __future__ import annotations

from pathlib import Path

import pytest


def pytest_pycollect_makemodule(
    module_path: Path, parent: pytest.Collector
) -> pytest.Module | None:
    root = parent.config.pluginmanager.get_plugin(str(parent.config.rootpath / "conftest.py"))
    assert root is not None
    return root.uninstalled_module(module_path, parent)
