"""No test leaves a git reader behind.

``skills/l9-coding-agent/scripts/admission_evidence.py`` keeps one ``git cat-file --batch``
process open per authority folder and closes them when Python exits. That is right for a
verifier that runs once, but a test worker runs hundreds of tests, many with an authority
folder of their own, so the processes piled up until the child-process budget in
``ops/scripts/tests/test_fixture_wrapper_reentry_guard.py`` failed for them.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from typing import TypedDict

import pytest

ADMISSION_EVIDENCE = "/skills/l9-coding-agent/scripts/admission_evidence.py"


class _Loaded(TypedDict):
    count: int
    names: list[str]


#: The names the module is loaded under, and how many modules were loaded when they were looked
#: up. A full look after every test would cost about 6 s over ``tests/``; comparing the count
#: costs nothing.
_LOADED: _Loaded = {"count": 0, "names": []}


@pytest.fixture(autouse=True)
def close_admission_readers() -> Iterator[None]:
    """After each test, close the readers of every loaded copy of the module.

    A test may load it from its path under another name, so copies are found by file, not by
    module name.
    """
    yield
    if len(sys.modules) != _LOADED["count"]:
        _LOADED["names"] = [
            name
            for name, module in list(sys.modules.items())
            if str(getattr(module, "__dict__", {}).get("__file__") or "").endswith(
                ADMISSION_EVIDENCE
            )
        ]
        _LOADED["count"] = len(sys.modules)
    for name in _LOADED["names"]:
        close = getattr(sys.modules.get(name), "_close_batch", None)
        if close is not None:
            close()
