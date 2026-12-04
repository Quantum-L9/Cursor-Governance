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
"""

from __future__ import annotations

import shlex
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from peer_execution.validation_command import (
    ValidationCommandError,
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
        try:
            validate_validation_command(component)
        except ValidationCommandError as exc:
            raise ValueError(f"allowed_commands entry {command!r}: {exc}") from exc
        if any(char in component for char in "*?[]{}~$\\"):
            raise ValueError(
                f"allowed_commands entry {command!r} must be exact: no glob or expansion"
            )
        for token in shlex.split(component):
            # `--prefix=/x`, `DESTDIR=/x` and `FOO=/x make` all hand a path over in the
            # value of an assignment, so the value is checked as well as the token.
            for body in (token, token.split("=", 1)[1]) if "=" in token else (token,):
                if body.startswith("/") or ".." in body.split("/"):
                    raise ValueError(
                        f"allowed_commands entry {command!r} names a path outside the "
                        f"repository: {token}"
                    )
        grants.append(f"Bash({component})")
    return grants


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
