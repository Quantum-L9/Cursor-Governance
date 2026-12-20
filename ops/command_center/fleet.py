"""Fleet scope: which repositories the command center reports on.

The canonical list is ``Quantum-L9/.github`` ``semantics/repository_registry.yaml``,
read only through ``ops/scripts/org_dotgithub.read_org_file`` (the single sanctioned
``.github`` reader). When that read fails, refresh keeps reporting on the scope of
the last valid snapshot, labelled ``stale`` with its original observation time;
it never invents a scope. An operator-selected ``--repos`` list is reported as
such and never as the fleet.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import org_dotgithub  # noqa: E402

OWNER = "Quantum-L9"
REGISTRY_PATH = "semantics/repository_registry.yaml"

Reader = Callable[[str, str], Any]


def default_reader(owner: str, path: str) -> Any:
    return org_dotgithub.read_org_file(owner, path)


def parse_registry(text: str, owner: str = OWNER) -> tuple[list[str], list[dict[str, str]]]:
    data = yaml.safe_load(text) or {}
    in_scope: list[str] = []
    excluded: list[dict[str, str]] = []
    for entry in data.get("repositories") or []:
        coordinate = entry.get("coordinate") or {}
        if coordinate.get("provider") != "github" or coordinate.get("organization") != owner:
            continue
        name = f"{owner}/{coordinate.get('repository')}"
        lifecycle = str(entry.get("lifecycle") or "unknown")
        if lifecycle == "current":
            in_scope.append(name)
        else:
            excluded.append({"repository": name, "lifecycle": lifecycle})
    return sorted(in_scope), sorted(excluded, key=lambda row: row["repository"])


SCOPES_DIR = Path(__file__).resolve().parent / "scopes"
_SCOPE_NAME = re.compile(r"^[a-z][a-z0-9-]{0,40}$")


def registry_coordinates(text: str, owner: str = OWNER) -> dict[str, str]:
    """Registry ``id`` -> exact ``owner/name`` for current GitHub repositories of ``owner``."""
    data = yaml.safe_load(text) or {}
    out: dict[str, str] = {}
    for entry in data.get("repositories") or []:
        coordinate = entry.get("coordinate") or {}
        if (
            coordinate.get("provider") == "github"
            and coordinate.get("organization") == owner
            and entry.get("lifecycle") == "current"
            and entry.get("id")
        ):
            out[str(entry["id"])] = f"{owner}/{coordinate.get('repository')}"
    return out


def load_scope(
    name: str,
    observed_at: str,
    *,
    previous: dict[str, Any] | None = None,
    reader: Reader = default_reader,
    owner: str = OWNER,
) -> dict[str, Any]:
    """A named operator scope: registry ids resolved to exact repositories.

    An id the registry does not know is listed as unresolved, never dropped and
    never guessed. The scope is labelled operator-selected, never the fleet.
    """
    if not _SCOPE_NAME.fullmatch(name):
        raise ValueError(f"invalid scope name: {name!r}")
    path = SCOPES_DIR / f"{name}.yaml"
    rows = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("repositories") or []
    ids = [str(row["id"]) for row in rows]
    locator = f"ops/command_center/scopes/{name}.yaml"
    try:
        org_file = reader(owner, REGISTRY_PATH)
        known = registry_coordinates(org_file.text, owner)
    except Exception as exc:  # noqa: BLE001 - any reader failure is the same evidence gap
        if previous and previous.get("in_scope") and previous.get("scope_name") == name:
            return {
                **previous,
                "state": "stale",
                "reason": f"registry unreadable now ({type(exc).__name__}: {exc}); "
                "scope carried from the last valid snapshot",
            }
        return {
            "state": "unavailable",
            "kind": "operator_selected",
            "scope_name": name,
            "in_scope": [],
            "excluded": [],
            "source_locator": locator,
            "observed_at": observed_at,
            "reason": f"registry unreadable ({type(exc).__name__}: {exc}) and no prior scope",
        }
    return {
        "state": "available",
        "kind": "operator_selected",
        "scope_name": name,
        "in_scope": sorted(known[i] for i in ids if i in known),
        "excluded": [],
        "unresolved_ids": sorted(i for i in ids if i not in known),
        "source_locator": f"{locator} resolved through "
        f"https://github.com/{owner}/.github/blob/{org_file.sha}/{REGISTRY_PATH}",
        "revision": org_file.sha,
        "observed_at": observed_at,
        "limitations": ["operator-selected scope: not the fleet; no fleet-wide claim"],
    }


def load_fleet(
    observed_at: str,
    *,
    explicit: list[str] | None = None,
    previous: dict[str, Any] | None = None,
    reader: Reader = default_reader,
    owner: str = OWNER,
) -> dict[str, Any]:
    if explicit:
        return {
            "state": "available",
            "kind": "operator_selected",
            "in_scope": sorted(explicit),
            "excluded": [],
            "source_locator": "operator --repos argument",
            "observed_at": observed_at,
            "limitations": ["operator-selected scope: not the fleet; no fleet-wide claim"],
        }
    try:
        org_file = reader(owner, REGISTRY_PATH)
        in_scope, excluded = parse_registry(org_file.text, owner)
    except Exception as exc:  # noqa: BLE001 - any reader failure is the same evidence gap
        if previous and previous.get("in_scope"):
            return {
                **previous,
                "state": "stale",
                "reason": f"registry unreadable now ({type(exc).__name__}: {exc}); "
                "scope carried from the last valid snapshot",
            }
        return {
            "state": "unavailable",
            "kind": "registry",
            "in_scope": [],
            "excluded": [],
            "source_locator": f"{owner}/.github:{REGISTRY_PATH}",
            "observed_at": observed_at,
            "reason": f"registry unreadable ({type(exc).__name__}: {exc}) and no prior scope",
        }
    return {
        "state": "available",
        "kind": "registry",
        "in_scope": in_scope,
        "excluded": excluded,
        "source_locator": f"https://github.com/{owner}/.github/blob/{org_file.sha}/{REGISTRY_PATH}",
        "revision": org_file.sha,
        "transport": org_file.transport,
        "observed_at": observed_at,
        "limitations": [],
    }
