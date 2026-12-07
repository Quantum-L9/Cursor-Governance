"""Auditor tests for P1-F2 (PR #1575), re-audit at a04a4615: shell syntax in a definition's value.

The lane spec refuses a literal `$$` in a definition's value because a recipe
that uses the variable "hands that text to its shell". The same holds for any
shell control character. Run against GNU make with a recipe line
`@$(CC) --version >/dev/null 2>&1; echo built`, the command
`make -s build 'CC=touch pwned;'` created `pwned`. The value carries no `$`
and no reserved name, so the ceiling grants it.

A value made of ordinary words, paths and options stays declarable.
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
    "make build 'CC=touch pwned;'",
    "make build 'CFLAGS=-O2 && touch pwned'",
    "make build 'CC=cc | sh'",
    "make build 'LDFLAGS=-lm > pwned'",
]
GRANTED = [
    "make build PREFIX=build/out",
    "make build CC=gcc",
    "make build 'CFLAGS=-O2 -Wall'",
]


@pytest.mark.parametrize("entry", REFUSED)
def test_a_definition_value_with_shell_syntax_is_refused(entry: str) -> None:
    assert declared_command_error(entry) is not None, entry


@pytest.mark.parametrize("entry", GRANTED)
def test_an_ordinary_definition_value_is_still_granted(entry: str) -> None:
    assert declared_command_error(entry) is None, entry
