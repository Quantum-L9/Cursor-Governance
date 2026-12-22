"""``command_center_status`` and ``command_center_read``: the hosted operational snapshot.

Both tools ask the Command Center service (Quantum-L9/l9-command-center) through the
one client this repository keeps, ``ops/command_center_client.py``. They never collect,
store or cache. The service verifies the digest of what it serves, so the page, the
export and every agent see one digest. A service that cannot be read is reported as
unavailable, never as healthy.

The command center is a read model. A value here is an observation of its owning
system (State, Memory, CI, Conformance, deployment), not that system's authority.
"""

from __future__ import annotations

import re
import sys
from typing import Any

from .base import RuntimeContext, ToolInputError, ToolSpec

WINDOWS = ("1h", "today", "7d", "30d")
VIEWS = ("executive", "ci", "agents", "strategy", "infrastructure", "semantics")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")

_WINDOW_PROPERTY = {
    "type": "string",
    "enum": list(WINDOWS),
    "description": "Reporting window. Defaults to 1h (the hourly operational snapshot).",
}

STATUS_NAME = "command_center_status"
STATUS_DESCRIPTION = (
    "Identity, digest, freshness, coverage and collection status of the verified L9 "
    "command center snapshot. Read-only; reads the published snapshot and never recollects."
)
STATUS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"window": _WINDOW_PROPERTY},
    "additionalProperties": False,
}

READ_NAME = "command_center_read"
READ_DESCRIPTION = (
    "A bounded selection of the verified L9 command center snapshot: one view, optionally "
    "one metric or one repository. Every observation carries its state, coverage, "
    "observation time and source. Read-only; unavailable or stale evidence is reported as such."
)
READ_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "view": {
            "type": "string",
            "enum": list(VIEWS),
            "description": "The view to read.",
        },
        "window": _WINDOW_PROPERTY,
        "metric": {
            "type": "string",
            "maxLength": 120,
            "description": "Return only the observation with this exact metric_id.",
        },
        "repository": {
            "type": "string",
            "maxLength": 201,
            "description": "owner/name. Narrows details and links to this in-scope repository.",
        },
        "include_detail": {
            "type": "boolean",
            "description": "Include each observation's detail. Defaults to true.",
        },
    },
    "required": ["view"],
    "additionalProperties": False,
}


def _client(context: RuntimeContext) -> Any:
    root = str(context.governance_root)
    if root not in sys.path:
        sys.path.insert(0, root)
    from ops import command_center_client  # noqa: PLC0415 - resolved from the governance root

    return command_center_client


def _checked(arguments: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    """The arguments, refused here when the published input schema refuses them."""
    unknown = sorted(set(arguments) - set(schema["properties"]))
    if unknown:
        raise ToolInputError(f"unknown argument(s): {', '.join(unknown)}")
    given = {key: value for key, value in arguments.items() if value is not None}
    if given.get("window", "1h") not in WINDOWS:
        raise ToolInputError(f"window must be one of {', '.join(WINDOWS)}")
    if "view" in schema["properties"] and given.get("view") not in VIEWS:
        raise ToolInputError(f"view must be one of {', '.join(VIEWS)}")
    metric = given.get("metric", "m")
    if not isinstance(metric, str) or not 0 < len(metric) <= 120:
        raise ToolInputError("metric must be a non-empty string of at most 120 characters")
    repository = given.get("repository", "o/r")
    if not isinstance(repository, str) or not _REPOSITORY.fullmatch(repository):
        raise ToolInputError("repository must be owner/name")
    if not isinstance(given.get("include_detail", True), bool):
        raise ToolInputError("include_detail must be a boolean")
    return given


def handle_status(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    checked = _checked(arguments, STATUS_SCHEMA)
    client = _client(context)
    try:
        result: dict[str, Any] = client.status(checked)
    except client.RequestRefused as exc:
        raise ToolInputError(str(exc)) from None
    return result


def handle_read(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    checked = _checked(arguments, READ_SCHEMA)
    client = _client(context)
    try:
        result: dict[str, Any] = client.read(checked)
    except client.RequestRefused as exc:
        raise ToolInputError(str(exc)) from None
    return result


def build_specs() -> tuple[ToolSpec, ...]:
    return (
        ToolSpec(
            name=STATUS_NAME,
            description=STATUS_DESCRIPTION,
            input_schema=STATUS_SCHEMA,
            handler=handle_status,
        ),
        ToolSpec(
            name=READ_NAME,
            description=READ_DESCRIPTION,
            input_schema=READ_SCHEMA,
            handler=handle_read,
        ),
    )
