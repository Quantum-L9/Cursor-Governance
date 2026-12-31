"""Skill tests leave no git reader behind.

``skills/l9-coding-agent/scripts/admission_evidence.py`` keeps one ``git cat-file --batch``
process open per authority folder and closes them when Python exits. That is right for a
verifier that runs once, but a test worker runs hundreds of tests, many with an authority
folder of their own, so the processes piled up until the child-process budget in
``ops/scripts/tests/test_fixture_wrapper_reentry_guard.py`` failed for them.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

import pytest

ADMISSION_EVIDENCE = "/skills/l9-coding-agent/scripts/admission_evidence.py"


@pytest.fixture(autouse=True)
def close_admission_readers() -> Iterator[None]:
    """After each test, close the readers of every loaded copy of the module.

    A test may load it from its path under another name, so copies are found by file, not by
    module name. A test that never loaded it costs one scan of ``sys.modules``.
    """
    yield
    for module in list(sys.modules.values()):
        names = getattr(module, "__dict__", {})
        if str(names.get("__file__") or "").endswith(ADMISSION_EVIDENCE):
            names["_close_batch"]()
