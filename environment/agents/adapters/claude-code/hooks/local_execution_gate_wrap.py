#!/usr/bin/env python3
"""Claude PreToolUse wrapper: forward the event to the root execution gate.

The wrapper does not authorize and does not schedule. It resolves the existing
``ops/autonomy`` execution gate, sends the byte-identical hook stdin, and
propagates that gate's verdict (0 or 2). A gate that cannot be resolved or
invoked, or that exits with any other status, is a denial.

Exit codes are Claude Code's hook contract: 0 proceed, 2 block.

Decision deadline (lane GATE-TIMEOUT-FAIL-OPEN, 2026-12-11). Claude Code cancels
a PreToolUse hook that outlives its registered ``timeout`` and, unless the
registration says ``onFailure: "block"``, runs the tool call unchecked. The gate's
publication path for a ``git push`` to a branch with an open PR makes up to five
serial network round trips (open-PR probe, PR base, PR files, ``ls-remote``,
queue membership), each with its own 10-60 s limit, so its wall time has no bound
below the host's. This wrapper therefore owns the bound: the gate gets
``DECISION_BUDGET_S`` to decide, and a gate that has not decided by then is
killed with its whole process group and the call is DENIED. The budget sits
below the registered timeout (pinned by ``test_gate_decision_deadline.py``), so
the denial reaches the host before the host's cancel would.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

#: Seconds the execution gate has to reach a verdict. Not read from the
#: environment: a caller able to raise it past the host's registered timeout
#: would turn the gate's own slowness back into an allow.
DECISION_BUDGET_S = 12.0


def _governance_root() -> Path:
    """The clone this hook was launched from, never one the environment names.

    `l9_hook_exec.sh` execs this file out of the governance tree it validated,
    so the tree above this file is the authoritative one. Resolving it from an
    environment variable instead would let a caller point a gate at its own
    policy.
    """
    here = Path(__file__).resolve()
    candidate = here.parents[5]
    if (candidate / "CANONICAL_LAW.md").is_file():
        return candidate
    return Path.home() / ".cursor-governance"


def _workspace_hint() -> Path | None:
    for key in ("CLAUDE_PROJECT_DIR", "CURSOR_PROJECT", "L9_L4_WORKSPACE"):
        raw = os.environ.get(key, "").strip()
        if raw:
            return Path(raw)
    return None


def _default_gate() -> Path | None:
    """Same file Cursor's beforeShellExecution loads — one resolver."""
    autonomy = _governance_root() / "ops" / "autonomy"
    resolver = autonomy / "resolve_execution_gate.py"
    fallback = autonomy / "local_execution_gate.py"
    if not resolver.is_file():
        return fallback if fallback.is_file() else None
    if str(autonomy) not in sys.path:
        sys.path.insert(0, str(autonomy))
    # nosemgrep: l9.baseline.python.broad-except -- resolver fault: no gate path
    try:
        from resolve_execution_gate import resolve_gate  # noqa: PLC0415

        return resolve_gate(workspace=_workspace_hint(), hook_file=None)
    except FileNotFoundError:
        return fallback if fallback.is_file() else None
    except Exception:
        return None


GATE = _default_gate()


def _deny(reason: str) -> int:
    print(f"l9-autonomy: BLOCKED — {reason}", file=sys.stderr)
    return 2


def _kill_group(proc: subprocess.Popen[bytes]) -> None:
    """SIGKILL the gate's process group, then reap the gate. Never raises."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def main() -> int:
    raw = sys.stdin.buffer.read()
    gate = GATE
    if gate is None or not Path(gate).is_file():
        return _deny(f"ops local execution gate is missing at {gate}")
    try:
        # Own session: the deadline kills the gate AND the git/gh children it spawned.
        proc = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
            [sys.executable, str(gate), "claude"],
            stdin=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as exc:
        return _deny(f"ops local execution gate could not be invoked: {exc}")
    try:
        proc.communicate(input=raw, timeout=DECISION_BUDGET_S)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        return _deny(
            f"ops local execution gate did not decide within {DECISION_BUDGET_S:g}s "
            "(its publication path waits on GitHub/remote round trips); an undecided "
            "gate is a denial, never an allow. Retry once the network answers."
        )
    code = int(proc.returncode)
    if code in (0, 2):
        return code
    # Any other status is a gate that crashed before deciding (an import-time error,
    # an interpreter fault). Claude Code treats a non-2 exit as non-blocking, so
    # propagating it would turn a broken gate into an allow.
    return _deny(f"ops local execution gate exited {code} without a decision")


if __name__ == "__main__":
    raise SystemExit(main())
