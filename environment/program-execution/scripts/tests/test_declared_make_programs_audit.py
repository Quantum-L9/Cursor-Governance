"""Auditor tests for lane P1-F2 (by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-F2.md. The shared ceiling refuses "a make
command that is handed a makefile or a shell to run", and SHELL, .SHELLFLAGS, MAKEFLAGS, MFLAGS,
GNUMAKEFLAGS, MAKE and MAKESHELL "whether set as a make argument or as a leading assignment".
A make command-line argument is a full makefile assignment: `:=`, `::=`, `+=` and `!=` set a
variable as `=` does, and `VAR != command` runs that command through the shell when make starts
(`make 'X!=touch pwned' all` creates `pwned`). Intake and the renderer must refuse each.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]
CONTROLLER_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"
for _path in (str(PE_ROOT), str(CONTROLLER_SCRIPTS)):
    if _path not in sys.path:
        sys.path.append(_path)

from pec import contracts  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


renderer = _load(
    "p1f2_permission_renderer_audit", PE_ROOT / "adapters/claude-code/permission_renderer.py"
)

RESERVED = ["SHELL", ".SHELLFLAGS", "MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS", "MAKE", "MAKESHELL"]
OPERATORS = ["=", ":=", "::=", "+=", "!="]


def _refused_by_both(command: str) -> bool:
    try:
        renderer.declared_command_grants(command)
    except ValueError:
        rendered = True
    else:
        rendered = False
    return rendered and contracts.allowed_command_error(command) is not None


@pytest.mark.parametrize("operator", OPERATORS)
@pytest.mark.parametrize("variable", RESERVED)
def test_a_reserved_variable_set_as_a_make_argument_is_refused_by_every_operator(
    variable: str, operator: str
) -> None:
    command = f"make {variable}{operator}-x build"
    assert _refused_by_both(command), command


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("make 'X!=git push' build", id="shell-assignment-git-write"),
        pytest.param("make 'X!=gh api user' build", id="shell-assignment-gh"),
        pytest.param("make 'X!=python3 -c 1' build", id="shell-assignment-inline-code"),
        pytest.param("make 'X!=touch pwned' build", id="shell-assignment-any-command"),
    ],
)
def test_a_shell_assignment_on_makes_command_line_is_refused(command: str) -> None:
    """`VAR != command` makes make run `command` before any target: it is a shell handed
    to make, carrying whatever the ceiling refuses elsewhere."""
    assert _refused_by_both(command), command


@pytest.mark.parametrize(
    "command",
    ["make build", "make -C docs html", "make -j4 test", "make VERBOSE=1 build", "make CC:=gcc"],
)
def test_ordinary_targets_options_and_variables_stay_granted(command: str) -> None:
    """The other direction: plain targets, options and ordinary variables, any operator."""
    assert contracts.allowed_command_error(command) is None, command
    assert renderer.declared_command_grants(command)


@pytest.mark.parametrize(
    ("command", "program"),
    [
        pytest.param(
            "make build \"CC=sh -c 'touch pwned'\"",
            "sh -c 'touch pwned'",
            id="inline-shell-program",
        ),
        pytest.param("make build CC=./evil", "./evil", id="undeclarable-executable"),
        pytest.param(
            "make build 'CC=env touch pwned'", "env touch pwned", id="launcher-of-another"
        ),
    ],
)
def test_a_definition_value_is_not_a_way_around_the_command_ceiling(
    command: str, program: str
) -> None:
    """A recipe line `$(CC) …` runs the value as its command: make 'CC=sh -c "touch pwned"'
    ran `touch pwned` (GNU make 4.3, recipe `@$(CC) --version`). Each program here is refused
    when declared directly; through a make definition it must be refused as well."""
    assert contracts.allowed_command_error(program) is not None, program
    assert _refused_by_both(command), command


@pytest.mark.parametrize(
    "command",
    ["make build CC=gcc", "make build 'CFLAGS=-O2 -Wall'", "make build PREFIX=build/out"],
)
def test_ordinary_definition_values_stay_granted(command: str) -> None:
    """The other direction for the value rule."""
    assert contracts.allowed_command_error(command) is None, command
    assert renderer.declared_command_grants(command)
