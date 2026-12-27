"""Named callers of the governance MCP: a second bearer that reaches a declared subset.

``contracts/callers.v1.yaml`` says who they are and what each may call. This module only
enforces that file; it adds no tool and widens nothing. The primary bearer is not a named
caller and is unaffected.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SCHEMA = "l9.governance-mcp.callers.v1"
CONTRACT = Path(__file__).resolve().parent / "contracts/callers.v1.yaml"


class CallerRefusedError(ValueError):
    """The caller asked for something its contract does not give it."""


@dataclass(frozen=True)
class Caller:
    name: str
    host: str
    credential: str
    tools: frozenset[str]
    fixed_arguments: dict[str, dict[str, Any]]
    refused_arguments: frozenset[str]

    def list_tools(self, tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The caller's tools, without the arguments it does not get to choose."""
        listed = []
        for tool in tools:
            if tool["name"] not in self.tools:
                continue
            shown = copy.deepcopy(tool)
            hidden = {"host", *self.refused_arguments, *self.fixed_arguments.get(tool["name"], {})}
            properties = shown["inputSchema"].get("properties", {})
            for name in hidden & properties.keys():
                del properties[name]
            listed.append(shown)
        return listed

    def arguments(self, tool: dict[str, Any] | None, name: str, supplied: Any) -> Any:
        """The arguments the tool runs with, or a refusal. Never silently drops one."""
        if tool is None or name not in self.tools:
            raise CallerRefusedError(f"tool not available to this caller: {name}")
        if not isinstance(supplied, dict):
            return supplied  # the tool dispatcher reports this
        fixed = dict(self.fixed_arguments.get(name, {}))
        if "host" in tool["inputSchema"].get("properties", {}):
            fixed["host"] = self.host
        for key, value in supplied.items():
            if key in self.refused_arguments:
                raise CallerRefusedError(f"argument not available to this caller: {key}")
            if key in fixed and value != fixed[key]:
                raise CallerRefusedError(f"argument is fixed for this caller: {key}")
        return {**supplied, **fixed}


def load_callers(path: Path = CONTRACT) -> dict[str, Caller]:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError(f"{path.name}: schema must be {SCHEMA}")
    return {
        name: Caller(
            name=name,
            host=entry["host"],
            credential=entry["credential"],
            tools=frozenset(entry["tools"]),
            fixed_arguments=entry.get("fixed_arguments") or {},
            refused_arguments=frozenset(entry.get("refused_arguments") or ()),
        )
        for name, entry in document["callers"].items()
    }


def bind_tokens(pairs: list[str], *, primary: str, callers: dict[str, Caller]) -> dict[str, Caller]:
    """``NAME=TOKEN_FILE`` arguments to a token -> caller map; anything doubtful is refused."""
    bound: dict[str, Caller] = {}
    for pair in pairs:
        name, separator, location = pair.partition("=")
        if not separator or name not in callers:
            raise ValueError(f"--caller-token-file needs NAME=PATH with a declared NAME: {name}")
        try:
            token = Path(location).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ValueError(f"could not read the token file of caller {name}: {exc}") from exc
        if not token:
            raise ValueError(f"the token file of caller {name} is empty")
        if not primary:
            raise ValueError("a named caller requires --auth-token-file")
        if token == primary or token in bound:
            raise ValueError(f"caller {name} must have a credential of its own")
        if callers[name] in bound.values():
            raise ValueError(f"caller {name} is bound twice")
        bound[token] = callers[name]
    return bound
