#!/usr/bin/env python3
"""Cursor beforeMCPExecution: ``ops/autonomy/merge_gate.py`` for every MCP tool call.

D-02 F4: Claude PreToolUse ran the merge gate on MCP tools; Cursor ran none, so an MCP merge
or auto-merge tool reached GitHub unjudged. This hook gives Cursor the same brain.

Cursor names an MCP tool without its server (``merge_pull_request``) and may pass
``tool_input`` as a JSON string. The tool is judged as ``mcp__<server>__<tool>``, the form
Claude uses, so merge_gate's action-based matcher (F13) sees the same name on both hosts.

Fail closed: an event the hook cannot read, a merge gate it cannot load, or an exception
inside it denies the call. ``before_mcp_code_graph_gate.sh`` runs this first and stops on a
deny; an allow prints nothing, so that script's own gate decides next.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

HOOKS = Path(__file__).resolve().parent
OPS = HOOKS.parent
GATE = OPS / "autonomy" / "merge_gate.py"
_SERVER_WORD = re.compile(r"[^A-Za-z0-9_-]+")

INTERNAL_EVALUATION_ERROR = (
    "INTERNAL_EVALUATION_ERROR: the merge gate could not complete a policy evaluation "
    "for this MCP call, so it denied it (D-02 F4/F14, fail closed). This is a gate "
    "fault, not a policy decision about the call."
)


def _emit(permission: str, message: str | None = None) -> int:
    payload: dict[str, str] = {"permission": permission}
    if message:
        payload["user_message"] = message
        payload["agent_message"] = message
    print(json.dumps(payload))
    return 0


def _load_gate() -> ModuleType:
    autonomy = str(GATE.parent)
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    spec = importlib.util.spec_from_file_location("l9_merge_gate_mcp", GATE)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(str(GATE))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _server(event: dict[str, Any]) -> str:
    """A server label for ``mcp__<server>__<tool>``: the named server, else its URL host
    or command, else ``cursor``."""
    for key in ("server", "server_name", "serverName", "mcp_server"):
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            return _SERVER_WORD.sub("_", value.strip()).strip("_") or "cursor"
    url = event.get("url")
    if isinstance(url, str) and "://" in url:
        host = url.split("://", 1)[1].split("/", 1)[0]
        return _SERVER_WORD.sub("_", host).strip("_") or "cursor"
    command = event.get("command")
    if isinstance(command, str) and command.strip():
        return _SERVER_WORD.sub("_", Path(command.split()[0]).name).strip("_") or "cursor"
    return "cursor"


def normalize(event: Any) -> tuple[dict[str, Any] | None, str | None]:
    """(merge_gate event, None) or (None, why it cannot be read)."""
    if not isinstance(event, dict):
        return None, f"the event is a {type(event).__name__}, not a JSON object"
    name = event.get("tool_name") or event.get("tool") or event.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, "the event names no MCP tool"
    tool_input: Any = event.get("tool_input")
    if tool_input is None:
        tool_input = event.get("parameters") or event.get("arguments") or event.get("args")
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input) if tool_input.strip() else {}
        except json.JSONDecodeError as exc:
            return None, f"tool_input is not JSON ({exc})"
    if tool_input is None:
        tool_input = {}
    if not isinstance(tool_input, dict):
        return None, f"tool_input is a {type(tool_input).__name__}, not an object"
    name = name.strip()
    if not name.startswith("mcp__"):
        name = f"mcp__{_server(event)}__{name}"
    return {**event, "tool_name": name, "tool_input": tool_input}, None


def verdict(raw: str) -> tuple[str, str | None]:
    try:
        event = json.loads(raw) if raw.strip() else None
    except json.JSONDecodeError as exc:
        event, detail = None, f"not JSON: {exc}"
    else:
        detail = None
    # nosemgrep: l9.baseline.python.broad-except -- fail closed: deny
    try:
        gate = _load_gate()
    except Exception:  # noqa: BLE001 — hook must fail closed
        return "deny", INTERNAL_EVALUATION_ERROR
    normalized, why = normalize(event) if detail is None else (None, detail)
    if normalized is None:
        return "deny", gate.MALFORMED_EVENT_REASON.format(detail=why)
    # nosemgrep: l9.baseline.python.broad-except -- fail closed: deny
    try:
        reason = gate.evaluate(
            normalized["tool_name"],
            normalized["tool_input"],
            root=gate.workspace_from_event(normalized),
            event=normalized,
        )
    except Exception:  # noqa: BLE001 — hook must fail closed
        return "deny", INTERNAL_EVALUATION_ERROR
    return ("deny", reason) if reason else ("allow", None)


def main() -> int:
    # nosemgrep: l9.baseline.python.broad-except -- fail closed: deny
    try:
        permission, message = verdict(sys.stdin.read())
    except Exception:  # noqa: BLE001 — hook must fail closed
        return _emit("deny", INTERNAL_EVALUATION_ERROR)
    if permission == "deny":
        return _emit("deny", message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
