"""G35 audit (#1367 @ 6aa085db): wrappers the spec does not list still hide the denied command.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR; CTO ASSIGN 11:33Z "try wrappers
the spec does not list; findings become failing tests"). Builders must not edit this file.

Every listed wrapper is read at this head, and every listed fail-closed form is refused
``GATE_WRAPPER_UNPARSEABLE``. But the spec's defect, "the same blind spot applies to every other
check in the gate that reads the leading word of a segment", is closed only for the names in
``_LAUNCHERS`` and ``_SHELLS``. Each command below runs ``make test`` (or a push) on this machine,
and the gate returns no hit for it. Four structural classes, each with examples. The auditor will
not extend these lists; another member of a class is a residual example of the same finding.

A. A shell given its command string some other way than ``-c``: a here-string, a pipe into the
   shell, ``-s``, or a shell or carrier outside ``_SHELLS`` (``fish``, ``tcsh``, ``busybox sh``,
   ``su -c``, ``script -c``).
B. A launcher outside ``_LAUNCHERS`` that runs its remaining words as a command (``taskset``,
   ``chrt``, ``strace``, ``nsenter``, ``unshare``, ``systemd-run``, ``fakeroot``, ``numactl``,
   ``chroot``, ``find -exec``, ``uv run``).
C. Shell constructs that run a body: function definitions, ``case`` arms, ``coproc``, ``builtin``.
D. A quoted or escaped command word (``'make' test``, ``\\make test``), which the shell runs
   exactly as the bare word.

The controls pin what must stay allowed. The builder chooses the mechanism (for example, reading
every word position as a possible command start, or failing closed on an unknown launcher shape).
Out of scope, recorded as residual: interpreters running a shell (``python -c "os.system(...)"``),
``ssh`` (runs on another host), and command words built at run time (``$(echo make) test``).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import local_execution_gate as gate  # noqa: E402

PUSH = "git push origin HEAD"

UNLISTED = {
    # A. shells and carriers
    "A-here-string": "bash <<< 'make test'",
    "A-pipe-into-shell": "echo 'make test' | bash",
    "A-sh-dash-s": "sh -s <<< 'make test'",
    "A-fish": "fish -c 'make test'",
    "A-tcsh": "tcsh -c 'make test'",
    "A-busybox-sh": "busybox sh -c 'make test'",
    "A-su-c": "su -c 'make test'",
    "A-script-c": "script -qc 'make test' /dev/null",
    # B. launchers
    "B-taskset": "taskset -c 0 make test",
    "B-chrt": "chrt -f 10 make test",
    "B-strace": "strace -f make test",
    "B-nsenter": "nsenter -t 1 make test",
    "B-unshare": "unshare -r make test",
    "B-systemd-run": "systemd-run --user make test",
    "B-fakeroot": "fakeroot make test",
    "B-numactl": "numactl --cpunodebind=0 make test",
    "B-chroot": "chroot / make test",
    "B-find-exec": "find . -maxdepth 0 -exec make test ';'",
    "B-uv-run": "uv run make test",
    # C. shell constructs
    "C-function": "f(){ make test; }; f",
    "C-function-keyword": "function f { make test; }; f",
    "C-case-arm": "case x in x) make test;; esac",
    "C-coproc": "coproc make test",
    "C-builtin": "builtin command make test",
    # D. quoted command word
    "D-single-quoted": "'make' test",
    "D-escaped": "\\make test",
    "D-quoted-pytest": '"pytest"',
}


@pytest.mark.parametrize("command", UNLISTED.values(), ids=UNLISTED.keys())
def test_an_unlisted_wrapper_does_not_hide_the_full_suite(command: str) -> None:
    assert gate.command_runs_unscoped_pytest(command), command


@pytest.mark.parametrize(
    "command",
    [f"taskset -c 0 {PUSH}", f"bash <<< '{PUSH}'", f"f(){{ {PUSH}; }}; f", f"'git' {PUSH[4:]}"],
    ids=["B-taskset", "A-here-string", "C-function", "D-quoted"],
)
def test_an_unlisted_wrapper_does_not_hide_a_remote_mutation(command: str) -> None:
    assert gate.command_is_remote_mutation(command), command


@pytest.mark.parametrize(
    "command",
    [
        "echo hello",
        'grep -rn "make test" docs',
        'git commit -m "run make test later"',
        "taskset -c 0 python tool.py",
        "strace -f ls",
        "make lint",
    ],
)
def test_controls_stay_allowed(command: str) -> None:  # control
    assert not gate.command_runs_unscoped_pytest(command), command
    assert not gate.command_is_remote_mutation(command), command
