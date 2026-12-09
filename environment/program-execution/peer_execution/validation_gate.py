"""Validation commands the worker's own execution gate would refuse.

`validation_command` is the permission-ceiling grammar; it is vendored byte for
byte into the controller template (`pec/validation_ceiling.py`), which cannot
reach the repository's `ops/` tree. This check needs that tree, so it lives
beside the grammar rather than inside it.

A validation the execution gate refuses as an unscoped / full-catalog test run
(`python -m pytest`, `pytest -q`, `make test`) can never pass: the worker
honestly reports it BLOCKED, and the controller then scores that claim against
its own passing run, failing `validation_honest`. Producers catch it here,
before dispatch.

The verdict is the gate's own classifier, `command_runs_unscoped_pytest` in
`ops/autonomy/local_execution_gate.py`. This module consumes it and never
restates its grammar (L9-OWNER-001). The gate's behaviour and its human/ops
override are neither consulted nor changed: a campaign cannot rely on an
operator breakglass.
"""

from __future__ import annotations

from pathlib import Path

from peer_execution.imports import load_module

#: The execution gate every peer worker runs under.
EXECUTION_GATE = (
    Path(__file__).resolve().parents[3] / "ops" / "autonomy" / "local_execution_gate.py"
)
EXECUTION_GATE_RULE = "full-catalog test run (local_execution_gate.command_runs_unscoped_pytest)"


def gate_refused_validation_error(command: str) -> str | None:
    """Why the worker's execution gate would refuse ``command``, or None.

    Fails closed: when the gate's classifier cannot be loaded, the command
    cannot be judged admissible.
    """
    try:
        gate = load_module(EXECUTION_GATE, "pe_local_execution_gate")
        offending = gate.command_runs_unscoped_pytest(command)
    except (ImportError, AttributeError) as exc:
        return f"cannot be checked against the execution gate ({EXECUTION_GATE_RULE}): {exc}"
    if offending is None:
        return None
    return (
        f"is refused by the worker's execution gate as a {EXECUTION_GATE_RULE}: "
        f"`{offending}`, so the worker can only report it BLOCKED. Remedy: target the "
        "test path or node, e.g. `python -m pytest tests/x/test_y.py -q` or "
        "`pytest tests/x/test_y.py::test_z`"
    )
