"""G35 residual audit (#1372 @ 98bb9640): class-B members hidden behind data-only heads.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR; CTO ASSIGN 14:38Z "name further
class-B members as failing tests"). Builders must not edit this file.

The residual rule closes ``parallel :::`` and every unknown head whose multi-word argument is a
command. It does not reach heads in ``_DATA_HEADS``: those are never scanned, yet some of their
subcommands run their arguments as a command on this machine:

- ``git bisect run <cmd…>`` and ``git submodule foreach <cmd…>`` (``git`` is a data head);
- ``npm exec``, ``pnpm exec`` and ``yarn exec`` (``npm``, ``pnpm`` and ``yarn`` are data heads),
  which run their arguments the way ``npx`` does (``npx make test`` is already refused);
- a command list piped into ``at``, which is the stdin form of ``at now <<< '…'`` (already refused).

Each line below runs ``make test`` (or a push) here and the gate returns no hit. The controls
are those subcommands' ordinary data uses, which must stay allowed. The mechanism is the
builder's choice. Still residual, out of scope: ``docker run`` and ``ssh`` (another machine or
container), git config that names a command (``git -c core.pager=…``), and arguments supplied
at run time (``echo test | xargs make``).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import local_execution_gate as gate  # noqa: E402

PUSH = "git push origin HEAD"

HIDDEN = {
    "git-bisect-run": "git bisect run make test",
    "git-submodule-foreach-quoted": "git submodule foreach 'make test'",
    "git-submodule-foreach-words": "git submodule foreach make test",
    "npm-exec": "npm exec -- make test",
    "pnpm-exec": "pnpm exec make test",
    "yarn-exec": "yarn exec make test",
    "pipe-into-at": "printf 'make test\\n' | at now",
}


@pytest.mark.parametrize("command", HIDDEN.values(), ids=HIDDEN.keys())
def test_a_data_heads_command_running_subcommand_is_read(command: str) -> None:
    assert gate.command_runs_unscoped_pytest(command), command


def test_submodule_foreach_carrying_a_push_is_remote_mutation() -> None:
    assert gate.command_is_remote_mutation(f"git submodule foreach '{PUSH}'")


@pytest.mark.parametrize(
    "command",
    [
        "git bisect start",
        "git bisect good HEAD~3",
        "git submodule update --init",
        "git submodule status",
        "npm exec -- biome check .",
        "pnpm exec prettier --check docs",
        "npm test",
        "echo hello | at now",
    ],
)
def test_ordinary_data_uses_stay_allowed(command: str, tmp_path: Path) -> None:  # control
    assert not gate.command_runs_unscoped_pytest(command), command
    assert not gate.command_is_remote_mutation(command), command
