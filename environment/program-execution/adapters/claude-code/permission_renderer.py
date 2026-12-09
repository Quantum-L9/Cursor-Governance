"""Convert a validated contract into Claude tool permissions.

The renderer stays the authority for *how* an admissible command becomes a
`Bash(...)` grant. It is no longer the only layer that knows *what* is
admissible: that grammar is `peer_execution.validation_command`, shared with
the campaign-source compiler and launchability so a producer cannot emit a
command this ceiling would later refuse.

Declared commands (P1-F). A task may declare `allowed_commands`: exact commands
it needs beyond validation (`python3 tools/build_rehearsal_venv.py`,
`npm run build`), and composites of them joined by `&&`. Each component becomes
its own exact grant -- a Bash rule with no `*` matches one exact command -- and
Claude Code requires every subcommand of a compound command to be allowed, so a
composite runs only when each part is declared and a composite with one
undeclared part is refused by the host itself. Every component still passes the
same ceiling as a validation command (no `gh`, no inline code, no git write)
and names no path outside the repository. Nothing undeclared is granted.

Mediated writes (P1-B). The rendered contract's `mediated_writes` block names the
two controller operations a worker uses to write what Edit/Write cannot carry:
`pec write-from-git` and `pec run-generator`. Each renders to a grant bound to
the controller's own `pec.py`, this task id and its controller workspace --
`write-from-git` as a prefix (its source and dest are the worker's to choose,
and the controller checks both), each declared generator as one exact command.
Neither the generator's own script nor any copying command is granted.
"""

from __future__ import annotations

import shlex
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from peer_execution.validation_command import (
    declared_command_error,
    path_outside_repository,
    validate_validation_command,
)

#: The only operator a declared command may compose with.
COMPOSITE_OPERATOR = "&&"


def declared_command_grants(command: Any) -> list[str]:
    """The exact `Bash(...)` grants a declared command renders to, or ValueError.

    A composite `a && b` renders one grant per component. Each component must be
    admissible to the validation ceiling and must name no path outside the
    repository (absolute, `..`, or home-relative).
    """
    if not isinstance(command, str) or not command.strip():
        raise ValueError("allowed_commands entries must be non-empty strings")
    grants: list[str] = []
    for raw in command.strip().split(COMPOSITE_OPERATOR):
        component = raw.strip()
        if not component:
            raise ValueError(f"allowed_commands entry has an empty component: {command!r}")
        problem = declared_command_error(component)
        if problem is not None:
            raise ValueError(f"allowed_commands entry {command!r}: {problem}")
        if any(char in component for char in "*?[]{}~$\\"):
            raise ValueError(
                f"allowed_commands entry {command!r} must be exact: no glob or expansion"
            )
        outside = path_outside_repository(component)
        if outside is not None:
            raise ValueError(
                f"allowed_commands entry {command!r} names a path outside the repository: {outside}"
            )
        grants.append(f"Bash({component})")
    return grants


#: The controller operations a worker may run to make a mediated write.
MEDIATED_OPERATIONS = ("write-from-git", "run-generator")

#: Characters no token of a mediated-operation grant may carry.
_GRANT_UNSAFE = set(" \t\n;&|`$<>()*?[]{}~\\'\"")


def _controller_prefix(command: str, operation: str, task_id: str) -> list[str]:
    """`python3 <abs>/pec.py <operation> <task_id> --workspace <abs>`, checked token by token."""
    tokens = shlex.split(command)
    if len(tokens) < 6:
        raise ValueError(f"mediated write operation {command!r} is not a controller command")
    interpreter, pec, named, task, flag, workspace = tokens[:6]
    pec_path, workspace_path = Path(pec), Path(workspace)
    if (
        interpreter != "python3"
        or not pec_path.is_absolute()
        or pec_path.name != "pec.py"
        or ".." in pec_path.parts
        or not (pec_path.parent / "pec" / "controller.py").is_file()
        or named != operation
        or task != task_id
        or flag != "--workspace"
        or not workspace_path.is_absolute()
        or ".." in workspace_path.parts
        or any(set(token) & _GRANT_UNSAFE for token in tokens[:6])
    ):
        raise ValueError(
            f"mediated write operation {command!r} is not the controller's own "
            f"`pec.py {operation} {task_id}`"
        )
    return tokens[:6]


def mediated_write_grants(rendered_contract: Mapping[str, Any]) -> list[str]:
    """The grants for the contract's two mediated-write operations, or ValueError."""
    block = rendered_contract.get("mediated_writes")
    if not block:
        return []
    if not isinstance(block, Mapping) or not isinstance(block.get("operations"), list):
        raise ValueError("mediated_writes must carry a list of operations")
    task_id = str(rendered_contract.get("task_id") or "")
    if not task_id:
        raise ValueError("mediated_writes needs the contract's task_id")
    generators = rendered_contract.get("generators") or []
    grants: list[str] = []
    for item in block["operations"]:
        if not isinstance(item, Mapping):
            raise ValueError("mediated_writes operations must be objects")
        operation, command = item.get("operation"), str(item.get("command") or "")
        if operation not in MEDIATED_OPERATIONS:
            raise ValueError(f"mediated write operation {operation!r} is not a controller one")
        if not command.startswith("python3 "):
            continue  # "none: this contract declares no generators"
        prefix = _controller_prefix(command, str(operation), task_id)
        if operation == "write-from-git":
            grants.append(f"Bash({' '.join(prefix)}:*)")
            continue
        rest = shlex.split(command)[6:]
        if (
            len(rest) != 2
            or rest[0] != "--generator"
            or not rest[1].isdigit()
            or int(rest[1]) >= len(generators)
        ):
            raise ValueError(f"run-generator operation {command!r} names no declared generator")
        grants.append(f"Bash({' '.join([*prefix, *rest])})")
    return grants


def _argv(command: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(command))
    except ValueError:
        return tuple(command.split())


def generator_validation_conflicts(rendered_contract: Mapping[str, Any]) -> list[str]:
    """Generator commands that are also validation commands (lane PEC-GENERATORS).

    A validation command renders to a raw exact grant. A generator listed there
    would reach the worker unmediated -- its writes outside the effect hook and its
    network outside the Controller's proxy -- so the pair is refused, not rendered.
    """
    validations = {
        _argv(command)
        for command in rendered_contract.get("validation_commands") or []
        if isinstance(command, str)
    }
    return [
        str(item["command"])
        for item in rendered_contract.get("generators") or []
        if isinstance(item, Mapping)
        and isinstance(item.get("command"), str)
        and _argv(item["command"]) in validations
    ]


def scratch_grants(scratch: str | Path) -> list[str]:
    """Read and edit rules for the task-private scratch directory (absolute: `//`)."""
    root = Path(scratch).resolve().as_posix().rstrip("/")
    return [f"Read(/{root}/**)", f"Edit(/{root}/**)"]


def render_permissions(
    profile: Mapping[str, Any],
    rendered_contract: Mapping[str, Any],
    *,
    scratch: str | Path | None = None,
) -> dict[str, list[str]]:
    allowed_actions = set(profile.get("allowed_actions") or [])
    denied_actions = set(profile.get("denied_actions") or [])
    conflicts = generator_validation_conflicts(rendered_contract)
    if conflicts:
        raise ValueError(
            f"generator {conflicts[0]!r} is also a validation command; a generator is granted "
            "only as the Controller's run-generator operation"
        )
    allowed: list[str] = []
    if "inspect" in allowed_actions:
        allowed.extend(
            [
                "Read",
                "Grep",
                "Glob",
                "Bash(git status:*)",
                "Bash(git diff:*)",
            ]
        )
    if "local_write" in allowed_actions:
        allowed.extend(["Edit", "Write"])
    for command in rendered_contract.get("validation_commands") or []:
        if not isinstance(command, str):
            raise ValueError("validation commands must be strings")
        allowed.append(f"Bash({validate_validation_command(command)})")
    declared = rendered_contract.get("allowed_commands") or []
    if not isinstance(declared, list):
        raise ValueError("allowed_commands must be a list")
    for command in declared:
        allowed.extend(declared_command_grants(command))
    if "local_write" in allowed_actions:
        allowed.extend(mediated_write_grants(rendered_contract))
    if scratch is not None:
        allowed.extend(scratch_grants(scratch))
    # Workers may not mint a candidate commit. candidate_sha on the worker
    # receipt is JSON null; the controller records worktree HEAD after the
    # attempt. Do not grant git add/commit to "fix" that identity.
    # The window does not load the operator's user-level settings, so the
    # read denials that used to arrive from there are stated here.
    denied = [
        "Read(./.env)",
        "Read(./.mcp.json)",
        "Bash(git add:*)",
        "Bash(git commit:*)",
        "Bash(git reset --hard:*)",
        "Bash(git clean -fd:*)",
        "Bash(gh:*)",
        "mcp__github__*",
    ]
    if "push" in denied_actions or "push" not in allowed_actions:
        denied.append("Bash(git push:*)")
    return {"allowed": sorted(set(allowed)), "denied": sorted(set(denied))}
