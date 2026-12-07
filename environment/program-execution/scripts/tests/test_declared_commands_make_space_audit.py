"""Auditor tests for P1-F2 (PR #1575), re-audit at 2fe7cf81: whitespace in a make definition.

GNU make reads a command-line argument that contains an assignment operator as a
variable definition, and it allows whitespace before the name and around the
operator (`'MAKEFLAGS =--eval=x'`, `' MAKEFLAGS=x'`, `'MAKEFLAGS<TAB>+= x'`).
Each of these was run against GNU make: `.SHELLFLAGS = -xc` took effect, and a
`MAKEFLAGS =--eval=$(info …)` definition evaluated its text.

`_MAKE_DEFINITION` requires the operator directly after the name and the name at
the start of the token. A quoted argument with a space therefore reaches make as
the reserved definition while the ceiling grants it.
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
    "make build 'MAKEFLAGS =--eval=x'",
    "make build 'MAKEFLAGS += --eval=x'",
    "make build ' MAKEFLAGS=--eval=x'",
    "make build 'MAKEFLAGS\t+=--eval=x'",
    "make build '.SHELLFLAGS = -xc'",
    "make build '.SHELLFLAGS += -x'",
    "make build 'SHELL := ./tools/sh'",
]


@pytest.mark.parametrize("entry", REFUSED)
def test_a_reserved_make_definition_with_whitespace_is_refused(entry: str) -> None:
    assert declared_command_error(entry) is not None, entry


def test_an_ordinary_make_definition_with_whitespace_is_still_granted() -> None:
    assert declared_command_error("make build 'PREFIX = build/out'") is None
