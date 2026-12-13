"""SEMGREP-FIX: a refused run's file restore never restores world-write.

Semgrep ``insecure-file-permissions`` (code-scanning alert #2647, tracker #1131) flagged the
restore ``os.chmod`` in the PEC controller. The restore mode now comes from
``controller._restored_mode``, which keeps the captured permission bits except other-write.
"""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "environment/program-execution/core/program-execution-controller-template/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from pec import controller  # noqa: E402


@pytest.mark.parametrize(
    ("captured", "restored"),
    [
        (stat.S_IFREG | 0o644, 0o644),
        (stat.S_IFREG | 0o755, 0o755),
        (stat.S_IFREG | 0o666, 0o664),
        (stat.S_IFREG | 0o777, 0o775),
        (stat.S_IFREG | 0o4755, 0o4755),
        (stat.S_IFREG | 0o1777, 0o1775),
        (stat.S_IFREG | 0o600, 0o600),
    ],
)
def test_restored_mode_keeps_every_bit_but_other_write(captured: int, restored: int) -> None:
    assert controller._restored_mode(captured) == restored  # noqa: SLF001


def test_restored_mode_drops_the_file_type_bits() -> None:
    mode = controller._restored_mode(stat.S_IFREG | 0o644)  # noqa: SLF001
    assert stat.S_IFMT(mode) == 0
    assert mode == stat.S_IMODE(mode)


def test_a_world_writable_capture_is_restored_without_world_write(tmp_path: Path) -> None:
    target = tmp_path / "f"
    target.write_text("x", encoding="utf-8")
    os.chmod(target, controller._restored_mode(stat.S_IFREG | 0o666))  # noqa: SLF001
    assert not stat.S_IMODE(target.stat().st_mode) & stat.S_IWOTH
