"""Auditor tests for P1-F2 (PR #1575): every make variable-assignment spelling.

GNU make accepts any assignment operator in a command-line variable definition
(`V=x`, `V:=x`, `V::=x`, `V+=x`, `V?=x`, `V!=cmd`), and `.SHELLFLAGS` is a
reserved variable whose name begins with a dot. The shared ceiling only reads
`NAME=value` with an alphanumeric name, so these spellings are granted although
they hand make a shell or re-enter `--eval` through MAKEFLAGS.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.insert(0, str(PE_ROOT))

from peer_execution.validation_command import declared_command_error  # noqa: E402

REFUSED = [
    "make build SHELL:=./tools/sh",
    "make build SHELL::=./tools/sh",
    "make build SHELL+=./tools/sh",
    "make build SHELL?=./tools/sh",
    "make build MAKEFLAGS+=--eval=x",
    "make build .SHELLFLAGS=-c",
    "make build .SHELLFLAGS:=-c",
]


@pytest.mark.parametrize("entry", REFUSED)
def test_every_assignment_operator_on_a_reserved_make_variable_is_refused(entry: str) -> None:
    assert declared_command_error(entry) is not None, entry


def test_an_ordinary_make_variable_is_still_granted() -> None:
    assert declared_command_error("make build PREFIX:=build/out") is None
