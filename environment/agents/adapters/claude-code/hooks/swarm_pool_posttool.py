#!/usr/bin/env python3
"""PostToolUse observer: record a CTO's pool of launched sessions (G13 item 4, D6).

After a successful ``mcp__claude-code-remote__create_session`` the new session joins the
calling CTO's pool record (``ops/autonomy/session_role.py`` ``add_pool_member``), with the
role its launch prompt registers: ``auditor`` (``register-auditor``), ``cto``
(``register-cto``) or ``swarm_child``. After ``archive_session`` the archived sessions
leave the pool. ``ops/autonomy/swarm_role_gate.py`` reads the record to refuse steering
outside the pool and a third live auditor.

A ``list_sessions`` or ``get_session`` result also records, as ``swarm_child``, every
session whose host-reported ``parent_session_id`` is the caller (#1446, CL8): its local
host id, or its own cross-session id ``session_<suffix>``, which is how the host names a
parent (MC-G01). That is the
host's own statement of who launched the session, so a CTO whose record missed a launch
(a response the id was not read from, a launch before this hook, an archived child it now
unarchives) recovers it, and a session it did not launch is never added: the parent comes
from the host, not from anything the CTO writes. A recorded member keeps its role.

An observer: it never blocks and never prints a decision. A pool that is not recorded
leaves the pool rule unchanged (no record, no rule); an unreadable record makes the gate
fail closed, so this hook never overwrites one it cannot read.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

for _autonomy in (
    Path(__file__).resolve().parents[5] / "ops" / "autonomy",
    Path.home() / ".cursor-governance" / "ops" / "autonomy",
):
    if _autonomy.is_dir():
        if str(_autonomy) not in sys.path:
            sys.path.insert(0, str(_autonomy))
        break  # this checkout first; the installed clone only when it is absent

REMOTE_PREFIX = "mcp__claude-code-remote__"
_SESSION_ID = re.compile(r"\bsession_[A-Za-z0-9]+\b")


def _response_text(response: Any) -> str:
    if isinstance(response, str):
        return response
    try:
        return json.dumps(response)
    except (TypeError, ValueError):
        return str(response)


def _member_roles(pool: Any) -> dict[str, str]:
    members = pool.get("members", []) if isinstance(pool, dict) else []
    return {
        str(m.get("session_id")): str(m.get("role") or "")
        for m in members
        if isinstance(m, dict) and m.get("session_id")
    }


def created_session_id(response: Any) -> str | None:
    """The new session's id from a create_session result, or None."""
    if isinstance(response, dict):
        for key in ("session_id", "id"):
            value = response.get(key)
            if isinstance(value, str) and value.startswith("session_"):
                return value
    found = _SESSION_ID.findall(_response_text(response))
    return found[0] if found else None


def _parsed(text: str) -> Any:
    """The JSON a host result's text holds, or None.

    The host puts another session's record inside its untrusted envelope. The one strict
    parser for that envelope is ``session_role.unwrap_untrusted``: a malformed or repeated one
    is None, and what it holds is judged by shape alone, as an unwrapped result is.
    """
    import session_role  # noqa: PLC0415 - sibling on the autonomy path

    unwrapped = session_role.unwrap_untrusted(text)
    if unwrapped is None:
        return None
    try:
        return json.loads(unwrapped)
    except (json.JSONDecodeError, ValueError):
        return None


def _decoded(response: Any) -> Any:
    """The host's own structure: the response, with MCP ``text`` content items parsed.

    Only the response itself and the ``text`` of a content item are parsed. A string field
    inside the host's record (a title, a prompt, a summary) is text a session wrote, never
    the host's statement of who launched whom, so JSON inside it is left a string.
    """
    if isinstance(response, str):
        return _parsed(response)
    if isinstance(response, list):
        return [_decoded(item) if isinstance(item, dict | list) else item for item in response]
    if isinstance(response, dict):
        if response.get("type") == "text" and isinstance(response.get("text"), str):
            return _parsed(response["text"])
        return {
            key: _decoded(value) if isinstance(value, dict | list) else value
            for key, value in response.items()
        }
    return response


def _session_of(row: dict[str, Any]) -> str | None:
    for key in ("session_id", "id"):
        value = row.get(key)
        if isinstance(value, str) and _SESSION_ID.fullmatch(value):
            return value
    return None


def children_of(owner: str, response: Any, aliases: tuple[str, ...] = ()) -> list[str]:
    """Sessions the host reports as launched by the caller, in response order.

    The caller is ``owner`` (the hook payload's ``session_id``, the host's local id) or one
    of ``aliases``: the caller's own cross-session id (``session_<suffix>``), which is how
    ``get_session`` and ``list_sessions`` name a parent. ``record`` takes aliases only from
    this hook process's environment (``session_role.remote_session_id``), never from a tool
    input or a response, so a foreign parent never matches (MC-G01).
    """
    selves = {owner, *(alias for alias in aliases if alias)}
    found: list[str] = []
    stack = [_decoded(response)]
    while stack:
        node = stack.pop(0)
        if isinstance(node, dict):
            member = _session_of(node)
            if member and member not in selves and node.get("parent_session_id") in selves:
                found.append(member)
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return list(dict.fromkeys(found))


def launched_role(tool_input: Any, roles: Any) -> str:
    prompt = tool_input.get("append_system_prompt") if isinstance(tool_input, dict) else None
    text = prompt if isinstance(prompt, str) else ""
    if "register-cto" in text:
        return roles.ROLE_CTO
    if "register-auditor" in text:
        return roles.ROLE_AUDITOR
    return roles.ROLE_CHILD


def record(event: dict[str, Any], roles: Any) -> str | None:
    """Apply one PostToolUse event to the pool record; returns what was done, or None."""
    tool = str(event.get("tool_name") or "")
    if not tool.startswith(REMOTE_PREFIX):
        return None
    short = tool[len(REMOTE_PREFIX) :]
    owner = str(event.get("session_id") or "")
    if not owner:
        return None
    tool_input = event.get("tool_input")
    if short == "create_session":
        member = created_session_id(event.get("tool_response"))
        if not member:
            return None
        role = launched_role(tool_input, roles)
        roles.add_pool_member(owner, member, role)
        return f"added {member} ({role})"
    if short == "archive_session":
        ids: list[str] = []
        if isinstance(tool_input, dict):
            value = tool_input.get("session_id")
            if isinstance(value, str):
                ids.append(value)
        import pool_archive  # noqa: PLC0415 - sibling of session_role on the same path

        role_of = _member_roles(roles.read_pool(owner))
        removed = [m for m in ids if roles.remove_pool_member(owner, m)]
        # The archived role is kept aside (pool_archive): the member leaves the pool, so it is
        # no longer the live auditor, but a host-parent recovery must not forget it was one.
        for member in removed:
            pool_archive.record_archived(owner, member, role_of.get(member, roles.ROLE_CHILD))
        return f"removed {', '.join(removed)}" if removed else None
    if short == "unarchive_session":
        import pool_archive  # noqa: PLC0415

        target = tool_input.get("session_id") if isinstance(tool_input, dict) else None
        if not isinstance(target, str):
            return None
        role = pool_archive.take_archived(owner, target)
        if role is None:
            return None
        roles.add_pool_member(owner, target, role)
        return f"restored {target} ({role})"
    if short in ("list_sessions", "get_session"):
        own_remote = getattr(roles, "remote_session_id", lambda: "")()
        children = children_of(owner, event.get("tool_response"), (own_remote,))
        if not children:
            return None
        pool = roles.read_pool(owner)
        known = roles.pool_member_ids(pool) if pool else set()
        added = [m for m in children if m not in known]
        for member in added:
            roles.add_pool_member(owner, member, roles.ROLE_CHILD)
        return f"recorded children {', '.join(added)}" if added else None
    return None


def confirm_ledger_dispatch(event: dict[str, Any]) -> str | None:
    """C2: the host finished a ledger-gated ASSIGN or launch, so its attempt is consumed.

    The PreToolUse gate recorded the attempt before the call; this stamps it sent with the
    host's own result (the launched session id for a launch). An attempt this never confirms
    (the session died mid-call) stays unconfirmed, and the gate refuses every retry until the
    coordinator reconciles it against host evidence.
    """
    tool = str(event.get("tool_name") or "")
    if not tool.startswith(REMOTE_PREFIX):
        return None
    short = tool[len(REMOTE_PREFIX) :]
    if short not in ("send_message", "create_session"):
        return None
    caller = str(event.get("session_id") or "")
    if not caller:
        return None
    import cto_campaign  # noqa: PLC0415 - siblings on the autonomy path
    import swarm_role_gate  # noqa: PLC0415

    target = swarm_role_gate.ledger_dispatch_target(short, event, caller)
    if target is None:
        return None
    item_id, send_id = swarm_role_gate._target_ids(cto_campaign, target)
    if not item_id:
        return None
    session = created_session_id(event.get("tool_response")) if short == "create_session" else None
    if short == "create_session" and not session:
        return None  # no host evidence of the launch: leave it for reconcile-dispatch
    stamped = cto_campaign.ledger_confirm_attempt(
        target["workspace"],
        item_id=item_id,
        send_id=send_id,
        kind=target["kind"],
        session=session,
        caller=caller,
    )
    return f"confirmed {item_id}" if stamped else None


def record_ledger_message(event: dict[str, Any]) -> str | None:
    """Record a sent CTO DIRECTIVE or CTO REMEDIATE in the campaign ledger, or return None.

    The message has already gone out, so nothing is refused here and the CTO does nothing more.
    """
    tool = str(event.get("tool_name") or "")
    caller = str(event.get("session_id") or "")
    if not tool.startswith(REMOTE_PREFIX) or not caller:
        return None
    import swarm_role_gate  # noqa: PLC0415 - sibling on the autonomy path

    target = swarm_role_gate.ledger_message_target(tool[len(REMOTE_PREFIX) :], event, caller)
    if target is None:
        return None
    import cto_campaign  # noqa: PLC0415

    where = cto_campaign.ledger_record_message(
        target["workspace"], text=target["text"], to=target["recipient"], caller=caller
    )
    return f"recorded on {where}"


def main() -> int:
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(event, dict):
        return 0
    try:
        import session_role as roles
    except ImportError:
        return 0
    try:
        record(event, roles)
    except Exception as exc:  # noqa: BLE001 - an observer never blocks a finished tool call
        print(
            f"swarm_pool_posttool: pool not recorded ({type(exc).__name__}: {exc})", file=sys.stderr
        )
    try:
        confirm_ledger_dispatch(event)
    except Exception as exc:  # noqa: BLE001 - observer; an unconfirmed attempt is reconciled
        print(
            f"swarm_pool_posttool: ledger dispatch not confirmed ({type(exc).__name__}: {exc}); "
            "reconcile it: cto_campaign.py ledger reconcile-dispatch",
            file=sys.stderr,
        )
    try:
        record_ledger_message(event)
    except Exception as exc:  # noqa: BLE001 - the message is sent; say it is not on the record
        notice = (
            "The CTO message was sent, but the campaign ledger did not record it "
            f"({type(exc).__name__}: {exc})."
        )
        answer = {"hookEventName": "PostToolUse", "additionalContext": notice}
        print(json.dumps({"hookSpecificOutput": answer}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
