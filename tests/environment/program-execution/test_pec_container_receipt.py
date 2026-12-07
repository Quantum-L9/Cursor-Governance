"""The PEC container receipt names where the campaign's commits land.

Program Execution never writes the caller's checkout: for an existing target
it clones into <PE home>/program-worktrees/<campaign_id> and commits there.
Inside a PEC container the PE home is <HOME>/.l9 and HOME is the host run
directory, so the receipt can name the host path. scu-2026-12 lane M read the
mounted WS, found nothing, and wrongly reported verified work as lost.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
RUN_CAMPAIGN = REPO / "environment" / "program-execution" / "scripts" / "run_campaign.py"
INNER = CONTAINER / "inner.sh"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_receipt_under_test", CONTAINER / "pec_container.py")


def test_program_worktrees_sit_under_the_run_dir() -> None:
    assert pec.program_worktrees_dir("/runs/r1") == "/runs/r1/.l9/program-worktrees"
    assert pec.program_worktrees_dir(None) is None


def test_the_path_matches_where_run_campaign_clones_targets() -> None:
    source = RUN_CAMPAIGN.read_text(encoding="utf-8")
    assert re.search(r'l9_home\s*/\s*"program-worktrees"\s*/\s*campaign_id', source), (
        "run_campaign no longer clones targets to l9_home/program-worktrees/<id>; "
        "update program_worktrees_dir"
    )


def test_the_container_pe_home_is_dot_l9_under_the_run_home() -> None:
    """PE's home is L9_ROOT, else ~/.l9; the container sets no L9_ROOT, and HOME is the run dir."""
    source = RUN_CAMPAIGN.read_text(encoding="utf-8")
    assert 'os.environ.get("L9_ROOT", Path.home() / ".l9")' in source
    text = INNER.read_text(encoding="utf-8") + (CONTAINER / "pec_container.py").read_text(
        encoding="utf-8"
    )
    assert "L9_ROOT" not in text, "the container must not move PE home away from the run dir"
