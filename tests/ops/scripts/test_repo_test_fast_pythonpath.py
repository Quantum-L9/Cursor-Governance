"""repo-test-fast keeps the caller's PYTHONPATH (lane CG-PYTHONPATH).

Repo.mk's repo-test-fast recipe set ``PYTHONPATH="$(CURDIR)"``, which replaced
the environment's PYTHONPATH. Core's Analyze job injects its report plugin
through PYTHONPATH (with PYTEST_PLUGINS naming it), so the plugin never loaded
and Cursor-Governance's Core receipt read ``complete=unknown``. The recipe now
prepends: the checkout stays first, the caller's entries follow.

The real recipe runs, with ``-o venv`` (the uv environment is not rebuilt) and a
stub interpreter that records the PYTHONPATH pytest would have been given.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _recipe_pythonpath(tmp_path: Path, caller: str | None) -> list[str]:
    record = tmp_path / "pythonpath.txt"
    stub = tmp_path / "python"
    stub.write_text(
        f'#!/bin/sh\nprintf "%s" "${{PYTHONPATH-<unset>}}" > "{record}"\nexit 0\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    if caller is not None:
        env["PYTHONPATH"] = caller
    done = subprocess.run(
        ["make", "--no-print-directory", "-o", "venv", "repo-test-fast", f"PYTHON={stub}"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return record.read_text(encoding="utf-8").split(os.pathsep)


def test_a_caller_pythonpath_survives_into_the_test_recipe(tmp_path: Path) -> None:
    plugin_dir = str(tmp_path / "core-report-plugin")
    entries = _recipe_pythonpath(tmp_path, f"{plugin_dir}{os.pathsep}/opt/other")
    assert entries[0] == str(ROOT), "the checkout must stay first on PYTHONPATH"
    assert entries[1:] == [plugin_dir, "/opt/other"]


@pytest.mark.parametrize("caller", [None, ""])
def test_no_caller_pythonpath_leaves_only_the_checkout(tmp_path: Path, caller: str | None) -> None:
    assert _recipe_pythonpath(tmp_path, caller) == [str(ROOT)]
