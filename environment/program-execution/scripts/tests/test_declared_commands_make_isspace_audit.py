"""Auditor tests for P1-F2 (PR #1575), re-audit at 83fb8c00: leading whitespace make skips.

The fix at db95bd8f reads a make definition's name as the text before its
operator, with spaces and tabs stripped. GNU make also skips a leading vertical
tab or form feed before the name. Run against GNU make:

* `$'\\vMAKEFLAGS=--eval=$(info A)'` and the form-feed spelling evaluated;
* `$'\\v.SHELLFLAGS= -xc'` ran the recipe under `-xc`;
* `$'\\vSHELL=/bin/false'` ran the recipe with that shell.

The ceiling's single-shell-line rule already refuses newline and carriage
return, but `\\v` and `\\f` fit on one line, so these definitions are granted.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution.validation_command import declared_command_error  # noqa: E402

REFUSED = [
    "make build '\vMAKEFLAGS=--eval=x'",
    "make build '\fMAKEFLAGS=--eval=x'",
    "make build '\v.SHELLFLAGS= -xc'",
    "make build '\f.SHELLFLAGS += -x'",
]


@pytest.mark.parametrize("entry", REFUSED)
def test_a_reserved_make_definition_with_any_isspace_is_refused(entry: str) -> None:
    assert declared_command_error(entry) is not None, repr(entry)


def test_an_ordinary_definition_with_a_vertical_tab_is_still_granted() -> None:
    assert declared_command_error("make build '\vPREFIX=build/out'") is None
