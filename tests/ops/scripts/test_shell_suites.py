"""Run every shell test (``test_*.sh``) of the repository.

pytest collects none of them, and until 2026-12-23 no CI job ran 21 of the 25.
Each runs with a home directory of its own that holds a clone of this repository at
``~/.cursor-governance``, where several expect the governance root, so none can touch
the real one. A new ``test_*.sh`` is picked up by its name alone.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
RETIRED = ("_archived/", "_archive/", "archive/", "archived/", "docs/")


def shell_tests(root: Path = ROOT) -> list[str]:
    done = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--", "test_*.sh", "*/test_*.sh"],
        check=True,
        capture_output=True,
        text=True,
    )
    return [n for n in done.stdout.split("\n") if n and not any(r in f"{n}/" for r in RETIRED)]


@pytest.fixture(scope="module")
def governance(tmp_path_factory: pytest.TempPathFactory) -> Path:
    clone = tmp_path_factory.mktemp("governance") / "clone"
    subprocess.run(["git", "clone", "-q", str(ROOT), str(clone)], check=True, capture_output=True)
    (clone / ".venv").symlink_to(sys.prefix)
    return clone


@pytest.mark.parametrize("name", shell_tests())
def test_shell(name: str, governance: Path, tmp_path: Path) -> None:
    (tmp_path / ".cursor-governance").symlink_to(governance)
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith(("GIT_", "GITHUB_"))
    }
    environment |= {
        # As the nightly runs them. Outside CI, ensure_uv_environment.sh first asks
        # `uv sync --help`, which the stub uv of its own test counts as a sync.
        "CI": "true",
        "HOME": str(tmp_path),
        "GIT_CONFIG_GLOBAL": str(tmp_path / ".gitconfig"),
        "PATH": f"{Path(sys.executable).parent}:{os.environ['PATH']}",
    }
    done = subprocess.run(
        ["bash", name], cwd=ROOT, env=environment, capture_output=True, text=True, timeout=240
    )
    assert done.returncode == 0, f"{name} exited {done.returncode}\n{done.stdout}\n{done.stderr}"
