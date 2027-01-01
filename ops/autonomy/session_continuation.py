"""What a session leaves behind: the continuation fields of its State record.

L9-UNIVERSAL-AGENT-MEMORY-01 G8/G11. The session aggregate has carried ``next_action``,
``unfinished_work``, ``decisions``, ``blockers`` and ``holds`` since CC-43, and nothing wrote
them: a record proved a session existed and pushed, not what was left to do.

Two sources, never mixed up:

* **Stated** by the agent, through ``session_state.py note``. Kept until the agent says
  otherwise.
* **Derived** by the hooks from facts on disk (unpushed branches, open findings, the
  publication handoff, the last thing the agent said, and a blocker or an open question in
  it). Marked ``[auto]``, recomputed at every turn, and written only into a field the agent
  left empty. Text is redacted before it is kept.

The payload keeps the admitted ``session-aggregate.schema.json`` exactly: a byte of change there
needs a State release and strands every existing record. Nothing here grants permission: an
approval in a record is history. Only sessions bound to no campaign use this module.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
AUTO = "[auto] "
MAX_ITEMS = 50
MAX_TEXT = 500
#: Repositories asked about unpushed work, and how long the answers may take together. The
#: check may ask the remote, and it must never cost the record itself its write.
MAX_DEBT_ROOTS = 4
DEBT_SECONDS = 3.0
HANDOFF_REL = Path(".l9") / "memory" / "handoff.json"
LISTS = ("unfinished_work", "decisions", "blockers", "holds")
#: Said when an agent states something finished: the moment it knows what the work taught.
LESSON_REMINDER = (
    "If finishing this taught something a later agent would otherwise have to rediscover (a root "
    "cause, a fix you verified, a strategy that failed, who owns what), write each as one fact "
    "with memory_write_agent. Not progress, logs, guesses or secrets."
)
_CONTINUE = re.compile(
    r"\b(?:continue|resume|carry on|pick (?:it |this |that )?(?:back )?up|take over|"
    r"where (?:we|you|i|it) (?:left off|stopped)|(?:unfinished|previous|last|yesterday'?s) "
    r"(?:work|session|task))\b",
    re.IGNORECASE,
)
_MAX_CONTINUE_WORDS = 60


def asks_to_continue(prompt: str) -> bool:
    """Whether a session's first prompt asks for earlier work. A long brief is its own task."""
    return 0 < len(prompt.split()) <= _MAX_CONTINUE_WORDS and bool(_CONTINUE.search(prompt))


def clip(text: object, limit: int = MAX_TEXT) -> str:
    line = " ".join(str(text or "").split())
    return line if len(line) <= limit else line[: limit - 1].rstrip() + "…"


def _texts(items: object) -> list[str]:
    return [clip(i) for i in items if str(i).strip()] if isinstance(items, (list, tuple)) else []


def stated(items: object) -> list[str]:
    """The entries the agent stated: everything not derived."""
    return [text for text in _texts(items) if not text.startswith(AUTO)]


def stated_next(value: object) -> str:
    text = str(value or "").strip()
    return "" if text.startswith(AUTO.strip()) else text


def _merge(first: Iterable[str], *more: Iterable[str]) -> list[str]:
    out: list[str] = []
    for group in (first, *more):
        for text in group:
            if text and text not in out:
                out.append(text)
    return out


# --------------------------------------------------------------------------- taken over


def absorb(record: Mapping[str, Any], source: Mapping[str, Any], locator: str) -> dict[str, Any]:
    """``record`` with the open work of ``source``, the session it continues.

    The predecessor's objective replaces "continue where we left off". Its derived entries
    become plain ones: they were facts about its machine, and are now a claim to check.
    """
    out = dict(record)
    out["objective"] = clip(source.get("objective") or record.get("objective"))
    out["next_action"] = stated_next(source.get("next_action")) or str(
        source.get("next_action") or ""
    ).removeprefix(AUTO)
    for field in ("unfinished_work", "blockers", "holds"):
        theirs = [text.removeprefix(AUTO) for text in _texts(source.get(field))]
        out[field] = _merge(theirs, stated(record.get(field)))[:MAX_ITEMS]
    came_from = clip(f"continues session {source.get('session')} from {locator}")
    history = _merge(stated(source.get("decisions")), stated(record.get("decisions")))
    out["decisions"] = [came_from, *history[-(MAX_ITEMS - 1) :]]
    prs = [ref for ref in source.get("owned_prs") or [] if ref not in record["owned_prs"]]
    out["owned_prs"] = [*prs, *record["owned_prs"]][-100:]
    out["repositories"] = _merge(
        [str(r) for r in record.get("repositories") or []],
        [str(r) for r in source.get("repositories") or []],
    )[:20]
    return out


# --------------------------------------------------------------------------- derived


def _debt_module() -> Any:
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import session_debt  # noqa: PLC0415

    return session_debt


def _work_debt(roots: list[Path]) -> list[str]:
    """Unpushed branches and open findings of the repositories worked in, inside a time bound."""
    debt = _debt_module()
    found: dict[Path, list[str]] = {}

    def one(root: Path) -> None:
        lines: list[str] = []
        unpushed = debt.publish_debt(root)
        if unpushed:
            lines.append(f"{AUTO}push {unpushed['branch']} in {root.name}: {unpushed['detail']}")
        for item in debt.load_ledger(root).get("findings") or []:
            if isinstance(item, dict) and item.get("state") in debt.OPEN_STATES:
                lines.append(f"{AUTO}finding {item.get('id')}: {item.get('detail') or ''}")
        found[root] = lines

    workers = [threading.Thread(target=one, args=(r,), daemon=True) for r in roots]
    deadline = time.monotonic() + DEBT_SECONDS
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(max(0.0, deadline - time.monotonic()))
    return [clip(line) for root in roots for line in found.get(root, [])]


def _handoff(root: Path | None, since: str) -> dict[str, Any]:
    """The workspace's publication handoff when this session wrote it, else ``{}``."""
    if root is None:
        return {}
    path = root / HANDOFF_REL
    try:
        started = datetime.fromisoformat(since.replace("Z", "+00:00")).timestamp()
        if path.stat().st_mtime < started:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _handoff_items(handoff: Mapping[str, Any], section: str, *keys: str) -> list[str]:
    lines = []
    for item in handoff.get(section) or []:
        if isinstance(item, dict) and item.get(keys[0]):
            lines.append(clip(AUTO + ": ".join(str(item[k]) for k in keys if item.get(k))))
    return lines


def _last_text(event: Mapping[str, Any]) -> str:
    """The last thing the agent said, redacted: the hook's own field, else the transcript."""
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from ops.graphiti.hydration.redaction import redact_pii  # noqa: PLC0415

    text = str(event.get("last_assistant_message") or "")
    if not text.strip() and event.get("transcript_path"):
        from ops.graphiti.hydration.transcript import load_transcript_excerpt  # noqa: PLC0415

        excerpt, _source = load_transcript_excerpt(
            transcript_path=str(event["transcript_path"]), max_chars=4000
        )
        said = [ln for ln in excerpt.splitlines() if ln.startswith("assistant:")]
        text = said[-1].removeprefix("assistant:") if said else ""
    return str(redact_pii(text))


def last_message(event: Mapping[str, Any]) -> str:
    """:func:`_last_text` as one short line."""
    return clip(_last_text(event), 300)


_BLOCKER_LINE = re.compile(r"^(?:CTO-)?BLOCKER:\s*(\S.*)$")
_LINE_MARKUP = re.compile(r"^(?:[-*>#]+\s+)+|[*_`]")
#: A report to another session is not what a message ends with.
_REPORT_LINE = re.compile(r"^CTO-[A-Z]+:")


def said_blockers(text: str) -> list[str]:
    """What a last message says it waits for: its blocker lines, and a question it ends with."""
    lines = [_LINE_MARKUP.sub("", raw.strip()).strip() for raw in text.splitlines()]
    lines = [line for line in lines if line]
    found = [m.group(1) for line in lines if (m := _BLOCKER_LINE.match(line))]
    spoken = [line for line in lines if not _REPORT_LINE.match(line)]
    if spoken and spoken[-1].endswith("?"):
        found.append(f"open question to the operator: {spoken[-1]}")
    return [clip(AUTO + line) for line in found]


def derive(
    record: dict[str, Any], event: Mapping[str, Any], roots: list[Path], *, finished: bool = False
) -> None:
    """Refresh the derived entries of ``record`` for a Stop or SessionEnd.

    ``finished``: the agent stated that nothing is left (``--next none``) and the operator has
    not typed anything since, so its last message is not a next action.
    """
    handoff = _handoff(roots[0] if roots else None, str(record.get("started_at") or ""))
    # SessionEnd is cut short by the host, so it does not go asking remotes.
    ending = str(event.get("hook_event_name") or "") == "SessionEnd"
    previous = _texts(record.get("unfinished_work"))
    debt = (
        [t for t in previous if t.startswith(AUTO)]
        if ending
        else _work_debt(roots[:MAX_DEBT_ROOTS])
    )
    unfinished = _merge(debt, _handoff_items(handoff, "not_completed", "item", "reason"))
    # SessionEnd brings no new message: what the last turn's end derived still holds.
    waiting = (
        [t for t in _texts(record.get("blockers")) if t.startswith(AUTO)]
        if ending
        else said_blockers(_last_text(event))
    )
    blocked = _merge(waiting, _handoff_items(handoff, "blocked", "item", "blocker"))
    for field, auto in (
        ("unfinished_work", unfinished),
        ("blockers", blocked),
        ("decisions", _handoff_items(handoff, "decisions", "decision", "rationale")),
    ):
        items = stated(record.get(field)) or auto[:MAX_ITEMS]
        if items or field in record:
            record[field] = items

    if finished:
        record["next_action"] = ""
        return
    if stated_next(record.get("next_action")):
        return
    said = last_message(event)
    planned = [clip(t) for t in handoff.get("next_actions") or [] if str(t).strip()]
    if not said:
        # Nothing new was said (SessionEnd carries no message): keep what is known.
        if not record.get("next_action") and planned:
            record["next_action"] = clip(AUTO + planned[0])
        return
    if planned:
        record["next_action"] = clip(f"{AUTO}{planned[0]}")
    else:
        record["next_action"] = clip(f"{AUTO}last said: {said}")


# --------------------------------------------------------------------------- reading


def has_open_work(payload: Mapping[str, Any]) -> bool:
    """Whether a successor would find something to continue."""
    return bool(
        payload.get("next_action")
        or payload.get("unfinished_work")
        or payload.get("blockers")
        or payload.get("holds")
    )


def has_stated_work(payload: Mapping[str, Any]) -> bool:
    """Whether the agent itself said something is open. A last message alone may be a goodbye."""
    return bool(
        stated_next(payload.get("next_action"))
        or stated(payload.get("unfinished_work"))
        or stated(payload.get("blockers"))
        or stated(payload.get("holds"))
    )


def _pr(ref: object) -> str:
    return f"{ref.get('repo')}#{ref.get('number')}" if isinstance(ref, dict) else ""


def render(payload: Mapping[str, Any], *, history: int = 12) -> str:
    """The record as a reader needs it."""
    lines = [f"Objective: {payload.get('objective') or 'not recorded'}"]
    for label, key in (("Repositories", "repositories"),):
        if payload.get(key):
            lines.append(f"{label}: {', '.join(str(r) for r in payload[key])}")
    prs = [p for p in (_pr(ref) for ref in payload.get("owned_prs") or []) if p]
    if prs:
        lines.append(f"Pull requests: {', '.join(prs)}")
    if payload.get("next_action"):
        lines.append(f"Next: {payload['next_action']}")
    for label, key in (
        ("Unfinished", "unfinished_work"),
        ("Blocked", "blockers"),
        ("On hold", "holds"),
    ):
        items = _texts(payload.get(key))
        if items:
            lines += [f"{label}:", *(f"- {item}" for item in items)]
    decisions = _texts(payload.get("decisions"))
    if decisions:
        lines += ["Done and decided (latest last):", *(f"- {d}" for d in decisions[-history:])]
    pushes = [p for p in payload.get("pushes") or [] if isinstance(p, dict)]
    if pushes:
        last = pushes[-1]
        lines.append(
            f"Last push: {last.get('repository')} {last.get('branch')} "
            f"{str(last.get('head_sha') or '')[:12]} at {last.get('at')}"
        )
    return "\n".join(lines)
