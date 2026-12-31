#!/usr/bin/env python3
"""Roles of a CTO's archived pool members (G13 auditor limit; LCTO-D9, #1446).

``archive_session`` removes a session from the CTO's pool record
(``session_role.remove_pool_member``), so an archived auditor no longer counts as one of the
pool's live auditors and a new one may be launched. The session stays the CTO's launch, and
the host's ``parent_session_id`` can bring it back into the record
(``swarm_pool_posttool.py``) as a plain child, at which point its auditor role would be
forgotten. This sidecar keeps that role, so ``swarm_role_gate.py`` refuses an unarchive that
would take the pool above ``session_role.MAX_POOL_AUDITORS`` live auditors, and the observer
restores the role when an unarchive succeeds.

``<pools dir>/<CTO pool stem>.archived.json`` (``l9.cto-pool-archived/v1``), written only by
the PostToolUse observer from the host's archive/unarchive results. An unreadable sidecar
reads as "archived as an auditor" for every session it might name: the gate fails closed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import session_role

SCHEMA = "l9.cto-pool-archived/v1"


class ArchiveUnreadable(Exception):
    """The sidecar exists but cannot be read."""


def archive_path(cto_session: str, home: Path | None = None) -> Path:
    pool = session_role.pool_path(cto_session, home)
    return pool.with_name(pool.stem + ".archived.json")


def archived_roles(cto_session: str, home: Path | None = None) -> dict[str, str]:
    """``{session: role it had when archived}``; {} without a sidecar."""
    path = archive_path(cto_session, home)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ArchiveUnreadable(f"{path}: {exc}") from exc
    roles = data.get("roles") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(roles, dict):
        raise ArchiveUnreadable(f"{path} is not {SCHEMA}")
    return {str(k): str(v) for k, v in roles.items()}


def _write(cto_session: str, roles: dict[str, str], home: Path | None) -> None:
    path = archive_path(cto_session, home)
    path.parent.mkdir(parents=True, exist_ok=True)
    document: dict[str, Any] = {"schema": SCHEMA, "cto_session": cto_session, "roles": roles}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def record_archived(cto_session: str, session: str, role: str, home: Path | None = None) -> None:
    roles = archived_roles(cto_session, home)
    roles[session] = role
    _write(cto_session, roles, home)


def take_archived(cto_session: str, session: str, home: Path | None = None) -> str | None:
    """Drop and return the archived role of ``session`` (after a successful unarchive)."""
    roles = archived_roles(cto_session, home)
    role = roles.pop(session, None)
    if role is not None:
        _write(cto_session, roles, home)
    return role
