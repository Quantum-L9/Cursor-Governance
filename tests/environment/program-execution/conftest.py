"""The tests in this folder test the optional consumer it is named after.

They are skipped while that consumer is uninstalled; the root ``conftest.py`` decides when.
The few tests of root governance that live here are listed below and always run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT_TESTS = {
    "test_campaign_mk_invocation.py": {"test_the_fragment_never_assigns_or_exports_the_invocation"},
    "test_pec_container_entrypoint_audit.py": {
        "test_pec_container_is_not_composed_into_the_root_graph"
    },
    "test_pec_worker_environment.py": {
        "test_a_misclassed_gate_lets_an_in_scope_write_proceed",
        "test_a_misclassed_gate_that_cannot_run_blocks_and_is_not_a_skip",
        "test_a_misclassed_gate_that_denies_still_denies",
    },
}


def pytest_pycollect_makemodule(
    module_path: Path, parent: pytest.Collector
) -> pytest.Module | None:
    if module_path.name in ROOT_TESTS:
        return None
    root = parent.config.pluginmanager.get_plugin(str(parent.config.rootpath / "conftest.py"))
    assert root is not None
    return root.uninstalled_module(module_path, parent)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    here = Path(__file__).resolve().parent
    for item in items:
        if item.path.parent == here and item.name not in ROOT_TESTS.get(item.path.name, set()):
            item.add_marker("optional_consumer")
