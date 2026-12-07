"""Auditor tests for P1-F2 (PR #1575), re-audit at 8d3beffd: a make function in braces.

GNU make expands a command-line definition's value, and a `$(shell ...)` or
`${shell ...}` reference there runs its command before any target. Run against
GNU make, `make build 'X:=${shell touch pwned}'` and `'X=${shell touch pwned}'`
both created `pwned`.

The parenthesised spelling is refused only incidentally, by the shell
command-substitution rule matching the literal `$(`. The brace spelling has no
such rule: the shell sees a single-quoted literal and the make rules see an
ordinary variable, so the ceiling grants it. That is the class the F2 fix names
(`_make_definition_runs_code`: a make definition that makes make run something).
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
    "make build 'X:=${shell touch pwned}'",
    "make build 'X=${shell touch pwned}'",
    "make build 'X+=${shell touch pwned}'",
    "make 'X:=${shell touch pwned}' build",
]


@pytest.mark.parametrize("entry", REFUSED)
def test_a_make_definition_calling_shell_in_braces_is_refused(entry: str) -> None:
    assert declared_command_error(entry) is not None, entry


def test_an_ordinary_definition_is_still_granted() -> None:
    assert declared_command_error("make build PREFIX=build/out") is None
