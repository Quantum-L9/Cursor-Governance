"""``command_center_status`` and ``command_center_read`` — the verified operational snapshot.

Both tools read the snapshot the command center collector already published
(``ops/command_center``, ADR-0062). They never collect, never write, and never
return a snapshot that fails its digest and integrity verification: the store's
own ``load_current`` decides what is served, exactly as it does for the dashboard
and the brief export, so every consumer of one snapshot sees one digest.

The command center is a read model. A value here is an observation of its owning
system (State, Memory, CI, Conformance, deployment), not that system's authority.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .base import RuntimeContext, ToolInputError, ToolSpec

WINDOWS = ("1h", "today", "7d", "30d")
VIEWS = ("executive", "ci", "agents", "strategy", "infrastructure", "semantics")
DEFAULT_WINDOW = "1h"
#: Characters of the result, serialised the way the transport serialises it
#: (indented, sorted keys), that a handler returns before it drops detail. It
#: stays under the transport's 16000-character cap so the text is never cut.
RESULT_BUDGET = 15_000
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_OBSERVATION_FIELDS = (
    "metric_id",
    "label",
    "state",
    "measure_kind",
    "value",
    "unit",
    "reason",
    "next_proof",
    "coverage",
    "observed_at",
    "source_locator",
    "limitations",
)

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


def _store(context: RuntimeContext) -> Any:
    root = str(context.governance_root)
    if root not in sys.path:
        sys.path.insert(0, root)
    from ops.command_center import snapshot  # noqa: PLC0415 - the read model's own store

    return snapshot


def _state_root(context: RuntimeContext) -> Path:
    configured = os.environ.get("L9_COMMAND_CENTER_STATE")
    return Path(configured) if configured else context.governance_root / ".l9" / "command-center"


def _reject_unknown(arguments: dict[str, Any], schema: dict[str, Any]) -> None:
    unknown = sorted(set(arguments) - set(schema["properties"]))
    if unknown:
        raise ToolInputError(f"unknown argument(s): {', '.join(unknown)}")


def _window(arguments: dict[str, Any]) -> str:
    window = arguments.get("window", DEFAULT_WINDOW)
    if window not in WINDOWS:
        raise ToolInputError(f"window must be one of {', '.join(WINDOWS)}")
    return str(window)


def _refresh_status(root: Path, window: str) -> dict[str, Any] | None:
    try:
        status = json.loads((root / "refresh-status.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    row = status.get(window) if isinstance(status, dict) else None
    if not isinstance(row, dict):
        return None
    return {key: row.get(key) for key in ("outcome", "attempted_at", "digest", "detail")}


def _identity(snapshot: dict[str, Any], freshness: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": snapshot.get("schema"),
        "authority": snapshot.get("authority"),
        "digest": snapshot.get("digest"),
        "generated_at": snapshot.get("generated_at"),
        "window": snapshot.get("window"),
        "stale": bool(freshness.get("stale")),
        "stale_reasons": freshness.get("reasons") or [],
        "age_hours": freshness.get("age_hours"),
    }


def _load(context: RuntimeContext, window: str) -> tuple[Any, Path, dict[str, Any] | None]:
    store = _store(context)
    root = _state_root(context)
    return store, root, store.load_current(window, root)


def _absent(root: Path, window: str) -> dict[str, Any]:
    return {
        "available": False,
        "window": window,
        "reason": (
            "no verified snapshot is published for this window; operational evidence is "
            "unknown, not healthy"
        ),
        "last_refresh": _refresh_status(root, window),
    }


def handle_status(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    _reject_unknown(arguments, STATUS_SCHEMA)
    window = _window(arguments)
    store, root, snapshot = _load(context, window)
    windows = {name: store.load_current(name, root) is not None for name in WINDOWS}
    if snapshot is None:
        return {**_absent(root, window), "windows_with_snapshot": windows}
    freshness = store.freshness(snapshot, root)
    fleet = snapshot.get("fleet") or {}
    collection = snapshot.get("collection") or {}
    repositories = collection.get("repositories") or {}
    states: dict[str, dict[str, int]] = {}
    for view, observations in (snapshot.get("views") or {}).items():
        counts: dict[str, int] = {}
        for observation in observations:
            counts[observation["state"]] = counts.get(observation["state"], 0) + 1
        states[view] = dict(sorted(counts.items()))
    return {
        "available": True,
        **_identity(snapshot, freshness),
        "scope": {
            "state": fleet.get("state"),
            "kind": fleet.get("kind"),
            "name": fleet.get("scope_name"),
            "selected": len(fleet.get("in_scope") or []),
            "collected": sum(
                1 for s in repositories.values() if (s.get("meta") or {}).get("outcome") == "ok"
            ),
            "not_collected": sorted(
                repo
                for repo in fleet.get("in_scope") or []
                if (repositories.get(repo, {}).get("meta") or {}).get("outcome") != "ok"
            ),
            "source_locator": fleet.get("source_locator"),
        },
        "collection": {
            "requests": collection.get("requests"),
            "request_budget": collection.get("request_budget"),
            "stopped": collection.get("stopped"),
        },
        "observation_states_by_view": states,
        "last_refresh": _refresh_status(root, window),
        "windows_with_snapshot": windows,
    }


def _mentions(value: Any, repository: str) -> bool:
    if isinstance(value, str):
        return repository in value
    if isinstance(value, dict):
        return any(_mentions(k, repository) or _mentions(v, repository) for k, v in value.items())
    if isinstance(value, list):
        return any(_mentions(item, repository) for item in value)
    return False


def _narrow(value: Any, repository: str) -> Any:
    """Keep only the parts of a detail structure that name ``repository``."""
    if isinstance(value, dict):
        kept = {}
        for key, item in value.items():
            if key == repository:
                kept[key] = item
            elif isinstance(item, dict | list):
                inner = _narrow(item, repository)
                if inner:
                    kept[key] = inner
            elif _mentions(item, repository):
                kept[key] = item
        return kept
    if isinstance(value, list):
        return [item for item in value if _mentions(item, repository)]
    return value


def _project(
    observation: dict[str, Any], repository: str | None, include_detail: bool
) -> dict[str, Any]:
    out = {key: observation[key] for key in _OBSERVATION_FIELDS if key in observation}
    links = observation.get("links") or []
    detail = observation.get("detail")
    if repository:
        links = [link for link in links if _mentions(link, repository)]
        detail = _narrow(detail, repository) if detail else detail
    if links:
        out["links"] = links[:10]
    if include_detail and detail:
        out["detail"] = detail
    return out


def _size(value: Any) -> int:
    return len(json.dumps(value, indent=2, sort_keys=True, default=str))


def handle_read(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    _reject_unknown(arguments, READ_SCHEMA)
    window = _window(arguments)
    view = arguments.get("view")
    if view not in VIEWS:
        raise ToolInputError(f"view must be one of {', '.join(VIEWS)}")
    metric = arguments.get("metric")
    if metric is not None and (not isinstance(metric, str) or not 0 < len(metric) <= 120):
        raise ToolInputError("metric must be a non-empty string of at most 120 characters")
    repository = arguments.get("repository")
    if repository is not None and (
        not isinstance(repository, str) or not _REPOSITORY.fullmatch(repository)
    ):
        raise ToolInputError("repository must be owner/name")
    include_detail = arguments.get("include_detail", True)
    if not isinstance(include_detail, bool):
        raise ToolInputError("include_detail must be a boolean")

    store, root, snapshot = _load(context, window)
    if snapshot is None:
        return _absent(root, window)
    freshness = store.freshness(snapshot, root)
    scope = (snapshot.get("fleet") or {}).get("in_scope") or []
    if repository and repository not in scope:
        raise ToolInputError(f"repository is not in this snapshot's scope: {repository}")
    observations = (snapshot.get("views") or {}).get(view) or []
    if metric:
        observations = [o for o in observations if o.get("metric_id") == metric]
        if not observations:
            raise ToolInputError(f"no observation {metric} in view {view}")

    result: dict[str, Any] = {
        "available": True,
        **_identity(snapshot, freshness),
        "view": view,
        "filters": {"metric": metric, "repository": repository},
        "truncated": False,
    }
    if repository:
        sections = ((snapshot.get("collection") or {}).get("repositories") or {}).get(repository)
        result["repository_collection"] = sections or {"outcome": "not collected"}
    projected = [_project(o, repository, include_detail) for o in observations]
    # Bound the response: drop the largest details first, then whole observations,
    # and say which were dropped. The note is part of what is measured.
    dropped: list[str] = []
    omitted: list[str] = []

    def assembled() -> dict[str, Any]:
        out = dict(result)
        if dropped or omitted:
            out["truncated"] = True
            out["detail_dropped_for"] = sorted(dropped)
            out["observations_omitted"] = sorted(omitted)
            out["narrow_with"] = "pass metric or repository to read the dropped parts"
        out["observations"] = projected
        return out

    for index in sorted(
        range(len(projected)), key=lambda i: _size(projected[i].get("detail")), reverse=True
    ):
        if _size(assembled()) <= RESULT_BUDGET:
            break
        if "detail" in projected[index]:
            del projected[index]["detail"]
            dropped.append(projected[index]["metric_id"])
    while projected and _size(assembled()) > RESULT_BUDGET:
        omitted.append(projected.pop()["metric_id"])
    return assembled()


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
