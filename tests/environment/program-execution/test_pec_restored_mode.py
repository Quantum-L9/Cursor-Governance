"""SEMGREP-FIX: a refused run's file restore never restores world-write.

Semgrep ``insecure-file-permissions`` (code-scanning alert #2647, tracker #1131) flagged the
restore ``os.chmod`` in the PEC controller. The restore mode now comes from
``controller._restored_mode``, which keeps the captured permission bits except group- and
other-write (the L9 rule's criterion; release gate run 50667751036 flagged group-write).
"""

from __future__ import annotations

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
        (stat.S_IFREG | 0o666, 0o644),
        (stat.S_IFREG | 0o664, 0o644),
        (stat.S_IFREG | 0o777, 0o755),
        (stat.S_IFREG | 0o4755, 0o4755),
        (stat.S_IFREG | 0o1777, 0o1755),
        (stat.S_IFREG | 0o600, 0o600),
    ],
)
def test_restored_mode_keeps_every_bit_but_group_and_other_write(
    captured: int, restored: int
) -> None:
    assert controller._restored_mode(captured) == restored  # noqa: SLF001


def test_restored_mode_drops_the_file_type_bits() -> None:
    mode = controller._restored_mode(stat.S_IFREG | 0o644)  # noqa: SLF001
    assert stat.S_IFMT(mode) == 0
    assert mode == stat.S_IMODE(mode)


def test_no_captured_mode_restores_group_or_other_write() -> None:
    # Every possible permission word, with the regular-file type bits a capture carries.
    for bits in range(0o10000):
        restored = controller._restored_mode(stat.S_IFREG | bits)  # noqa: SLF001
        assert not restored & (stat.S_IWGRP | stat.S_IWOTH), oct(bits)
        assert restored == bits & ~(stat.S_IWGRP | stat.S_IWOTH)
