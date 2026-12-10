# AUDITOR-SECTION-BEGIN (audit of #1836 @ccd6c0fcad779a58be514799026aedda76197fc1, auditor
# session_0144YsS4PAADzHenhW2ybtKn).
"""Every test module that imports ``launch_record_fixture`` collects on its own.

``make test-fast`` selects test modules by the files a change touches, so a module can be
collected without the sibling that happens to put this directory on ``sys.path``. Under
``--import-mode=importlib`` the module must insert its own directory itself. #1836 fixed
``test_auditor_contribution_publication.py``, but the same defect remained in another
importer. This test collects each importer in a separate interpreter.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[3]
IMPORTERS = sorted(
    path
    for path in HERE.glob("test_*.py")
    if path.name != Path(__file__).name
    and "from launch_record_fixture import" in path.read_text(encoding="utf-8")
)


def test_audit_the_fixture_has_importers() -> None:
    assert IMPORTERS, "no module imports launch_record_fixture"


@pytest.mark.parametrize("module", IMPORTERS, ids=lambda path: path.name)
def test_audit_each_importer_collects_on_its_own(module: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            str(module.relative_to(REPO_ROOT)),
        ],
        cwd=REPO_ROOT,
        env={key: value for key, value in os.environ.items() if key != "PYTEST_ADDOPTS"},
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    # Exit 2 is a collection error (the import this guards). Exit 5 is "no tests collected":
    # the module imported, but a selection the CI run passes down (Analyze's test-fast)
    # deselected every test in it. Only the import is at issue here.
    assert result.returncode in (0, 5), result.stdout[-2000:] + result.stderr[-2000:]
    assert "error" not in result.stdout.strip().splitlines()[-1].lower(), result.stdout[-2000:]


# AUDITOR-SECTION-END
