#!/usr/bin/env python3
"""Put the verified default law in front of the agent at the moment it starts working.

``host_binding.py`` verifies the default binding and, for the records a host contract names in
``base.deliver``, keeps the exact statements its adapter released. Until 2027-01-02 a session
was told only how to read them: a pointer, not the law. In Claude Code the background
verification also usually ends after SessionStart has printed and after the first prompt (17 s
after it on 2027-01-02), so a session with one prompt never saw the result at all.

This module renders those statements, and hands them over once: to each session, and to each
native subagent, with its first tool result after the verification ended. The caller is the
``PostToolUse`` observer ``hook_timeout_posttool.py``, which already runs after every tool call.

* Only text that the adapter released as CURRENT in this run is delivered; it is never read from
  a cache, a rule or this file. ``host_binding.py`` writes the result file, RUNNING first, so a
  session that starts a verification cannot receive the one before it.
* A result older than :data:`MAX_AGE_S` is not delivered as current.
* A new verification (a resumed or compacted session starts one) is delivered again, because the
  earlier text may no longer be in context.
* The marker under ``~/.l9/claude/law-delivered/`` is the receipt of a delivery. Delivery is not
  consumption, and neither shows a better decision (L9-SIGNAL-004).

Standard library only and fail-open: it runs after every tool call and decides nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

#: The binding verdicts under which the base, and so its released records, verified.
VERIFIED = frozenset({"BOUND", "DEGRADED"})
#: The age after which a verification is no longer shown as current (the readiness receipt's).
MAX_AGE_S = 3600
#: Markers older than this are removed when a new one is written.
MARKER_KEEP_S = 7 * 86400
AT_SESSION_START = "session_start"
AT_WORK_BOUNDARY = "work_boundary"


def result_path() -> Path:
    return Path.home() / ".l9" / "claude" / "host-binding.json"


def marker_dir() -> Path:
    return Path.home() / ".l9" / "claude" / "law-delivered"


def record_lines(law: dict[str, Any]) -> list[str]:
    """One line a record: its id and its exact released statement, whitespace folded."""
    return [
        f"{record['id']}: {' '.join(str(record['statement']).split())}" for record in law["records"]
    ]


def text(result: dict[str, Any]) -> str | None:
    """The delivery for a verified result, or ``None`` when it holds no released record."""
    law = result.get("law")
    if not isinstance(law, dict) or not law.get("records"):
        return None
    main = str(result.get("authority_main") or "")[:12]
    head = (
        f"Governing law for this work, as verified at {result.get('recorded_at')} "
        f"(Quantum-L9/.github main {main}, {law.get('profile_ref')}). It grants no permission."
    )
    behind = law.get("rebind_pending")
    if isinstance(behind, dict):
        head += (
            f" Read at release {behind.get('admitted_release')}; newer: "
            f"{', '.join(behind.get('newer_releases') or [])}."
        )
    return "\n".join([head, *(f"- {line}" for line in record_lines(law))])


def _age(recorded_at: object, now: float) -> float | None:
    try:
        then = datetime.strptime(str(recorded_at), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        return None
    return now - then.timestamp()


def _claim(key: str, receipt: dict[str, Any], now: float) -> bool:
    """Write this delivery's marker. ``False`` when another tool call already delivered it."""
    folder = marker_dir()
    marker = folder / f"{hashlib.sha256(key.encode()).hexdigest()[:32]}.json"
    if marker.exists():
        return False
    folder.mkdir(parents=True, exist_ok=True)
    try:
        handle = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(receipt, out, sort_keys=True)
    for old in folder.glob("*.json"):
        try:
            if now - old.stat().st_mtime > MARKER_KEEP_S:
                old.unlink()
        except OSError:
            continue
    return True


def pending(payload: dict[str, Any], *, now: float | None = None) -> str | None:
    """The law this session, or this native subagent, has not been given yet. Once each."""
    session = str(payload.get("session_id") or "")
    if not session:
        return None
    try:
        result = json.loads(result_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(result, dict) or result.get("status") not in VERIFIED:
        return None
    moment = time.time() if now is None else now
    age = _age(result.get("recorded_at"), moment)
    if age is None or age > MAX_AGE_S:
        return None
    body = text(result)
    if body is None:
        return None
    agent = str(payload.get("agent_id") or "")
    key = "\n".join([session, agent, str(result["recorded_at"])])
    receipt = {
        "schema": "l9.binding-law-delivery/v1",
        "session_id": session,
        "agent_id": agent,
        "verified_at": result["recorded_at"],
        "authority_main": result.get("authority_main"),
        "records": [record["id"] for record in result["law"]["records"]],
        "absent": result["law"].get("absent") or [],
    }
    return body if _claim(key, receipt, moment) else None
