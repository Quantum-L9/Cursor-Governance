# G35: the execution gate sees through command wrappers (F-GATE-WRAPPER)

Repository: Quantum-L9/Cursor-Governance. Kind: code, protected gate. Auditor acceptance first.

## Defect

`ops/autonomy/local_execution_gate.py` refuses a full-suite run in a chat turn (`command_runs_unscoped_pytest`,
:551-574, applied at :753-755). It inspects each segment from `ops/autonomy/command_parse.split_segments` (:113), which
splits on `&&`, `||`, `;`, `|`, `&` and newline but does not unwrap a subshell `( … )`, `time`, `env [VAR=…]`, `nice`,
or `bash -c '…'` / `sh -c '…'`. `(time make test)` therefore runs the full suite unrefused. The same blind spot applies
to every other per-segment check that reads the leading word of a segment.

## Change

One unwrapping helper in `command_parse.py`, used by the per-segment checks, that peels (recursively, bounded depth):
a leading `(`/`)` subshell; `time` (with `-p`); `env` with its `-i`/`-u NAME` options and `NAME=value` assignments;
`nice` with `-n N`; `nohup`; `command`; `exec`; `bash|sh -c <string>` (the string is split again). An unparseable
wrapper fails closed for the check that asked (treated as the unwrapped worst case), never open.

## Acceptance (auditor writes first; builder never edits)

`tests/ops/autonomy/test_gate_command_wrappers.py`: each of `(make test)`, `(time make test)`, `time make test`,
`env FOO=1 make test`, `nice -n 5 pytest`, `bash -c 'make test'`, `sh -c "pytest ."`, `nohup pytest &` is refused
with the full-suite reason; each targeted form (`(time pytest tests/x.py)`, `bash -c 'pytest tests/x.py'`) is allowed;
the existing `tests/ops/autonomy/test_gate_full_pytest.py` and `tests/ops/autonomy/test_command_parse.py` stay green
unchanged; a malformed `bash -c` (unterminated quote) fails closed.

## Paths

`ops/autonomy/command_parse.py`, `ops/autonomy/local_execution_gate.py` (call site only), the new test file.

## runtime-impact

Every Claude PreToolUse and Cursor beforeShellExecution call goes through this parser: a wrapped command that was
silently allowed becomes refused. Override unchanged (`L9_FULL_PYTEST_AUTHORIZED`, human/ops only).
