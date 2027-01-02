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
* The result is the machine's, not one session's. It is delivered only when it was verified
  under the governance revision now checked out; otherwise one line says that no law was
  delivered, and how to read it. The text names its verification time.
* A result older than :data:`MAX_AGE_S` is delivered as aged: a subagent started late gets the
  text with the statement that it was not verified again.
* The same law is not repeated because another session verified it. A session's own SessionStart
  calls :func:`forget`, so a resumed or compacted session is given it again.
* The marker under ``~/.l9/claude/law-delivered/`` is the receipt of a delivery. Delivery is not
  consumption, and neither shows a better decision (L9-SIGNAL-004).

Standard library only and fail-open: it runs after every tool call and decides nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
#: The binding verdicts under which the base, and so its released records, verified.
VERIFIED = frozenset({"BOUND", "DEGRADED"})
#: The age after which the text says it was not verified again (the readiness receipt's).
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


def _head_revision(repo: Path) -> str | None:
    """The commit checked out in ``repo``, read from files: no process for each tool call."""
    try:
        git = repo / ".git"
        if git.is_file():
            git = (repo / git.read_text(encoding="utf-8").partition("gitdir:")[2].strip()).resolve()
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head or None
        ref = head[5:]
        common = git
        if (git / "commondir").is_file():
            common = (git / (git / "commondir").read_text(encoding="utf-8").strip()).resolve()
        for base in (git, common):
            if (base / ref).is_file():
                return (base / ref).read_text(encoding="utf-8").strip() or None
        for line in (common / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(f" {ref}"):
                return line.split()[0]
    except OSError:
        return None
    return None


def text(result: dict[str, Any], *, aged: bool = False) -> str | None:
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
    if aged:
        head += (
            " That was over an hour ago and it was not verified again: read a record with "
            "ops/scripts/operating_plane_v2_projection.py before you cite it as current."
        )
    lines = [head, *(f"- {line}" for line in record_lines(law))]
    if law.get("absent"):
        lines.append(
            f"Not in the admitted projection, so not law here: {', '.join(law['absent'])}."
        )
    return "\n".join(lines)


def _age(recorded_at: object, now: float) -> float | None:
    try:
        then = datetime.strptime(str(recorded_at), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        return None
    return now - then.timestamp()


def _session_key(session: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", session)[:80]


def forget(session: str) -> None:
    """Drop the session's own markers: its context was started again. Subagents keep theirs."""
    for marker in marker_dir().glob(f"{_session_key(session)}.main.*.json"):
        marker.unlink(missing_ok=True)


def _claim(name: str, receipt: dict[str, Any], now: float) -> bool:
    """Write this delivery's marker. ``False`` when another tool call already delivered it."""
    folder = marker_dir()
    marker = folder / f"{name}.json"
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
    if age is None:
        return None
    body = text(result, aged=age > MAX_AGE_S)
    if body is None:
        return None
    agent = str(payload.get("agent_id") or "")
    law = json.dumps([result["law"], result.get("authority_main")], sort_keys=True)
    revision = _head_revision(REPO)
    delivered = revision is not None and result.get("governance_revision") == revision
    if not delivered:
        body = (
            "Governing law was not delivered: the default binding was last verified under another "
            "governance revision. Read it with ops/scripts/operating_plane_v2_projection.py "
            "--mode admitted --source-class invariants before you cite it."
        )
    who = "main" if not agent else hashlib.sha256(agent.encode()).hexdigest()[:16]
    digest = hashlib.sha256(f"{delivered}\n{law}".encode()).hexdigest()[:16]
    name = f"{_session_key(session)}.{who}.{digest}"
    receipt = {
        "schema": "l9.binding-law-delivery/v1",
        "session_id": session,
        "agent_id": agent,
        "delivered": delivered,
        "verified_at": result["recorded_at"],
        "authority_main": result.get("authority_main"),
        "records": [record["id"] for record in result["law"]["records"]],
        "absent": result["law"].get("absent") or [],
    }
    return body if _claim(name, receipt, moment) else None
