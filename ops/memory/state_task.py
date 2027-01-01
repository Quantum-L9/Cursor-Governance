"""State-informed Memory retrieval for a campaign participant (State–Memory Integration, M1).

State says what work is current. Memory holds what was learned. Two entries:

* :func:`participate` is automatic. The registered UserPromptSubmit memory hook calls it
  for a session the continuity lane has bound to a campaign, whatever its mode. It reads
  that binding (``ops/autonomy/session_state.py``) and never makes, guesses or verifies
  one. It retrieves when the session joins the campaign and when its objective or
  blockers change. An unchanged context makes no network call; a session bound to no
  campaign costs one local file read. :func:`resume` gives the same knowledge back to a
  bound session after a resume or a compaction, in place of the generic resume.
* :func:`run` is the original on-demand form for a CTO lane aggregate. It reads that lane
  once through the existing State read path (``cto_state_backend``) and builds ONE bounded
  ``memory_hydrate`` request for the agent to send over its own direct lane.

A participant's query is its objective and blockers, asked twice inside the bounds one
session hydrate has today: once for lessons (``procedural``, ``insight``) and once for
rulings (``constraint``, ``decision``). Memory fills a budget in class order, so one shared
budget is spent on rulings before any lesson is served. ``episodic``, ``meta`` and
``semantic`` are not asked for: they hold session-close notes, and State owns current work.

What crosses into Memory is a bounded task query: campaign, lane, lane state,
repository, the agent's own objective text and the blocker's description. The
State payload never does. Builder sessions, claims, fencing tokens and PR lists
are operational, so they stay in State and are never put in the query. The exact
lane revision is returned as a ``state_ref`` locator, for citing in any lesson
the work produces (``ops.memory.state_ref``).

Off unless ``L9_CTO_STATE_BACKEND`` is on (State enabled for Claude Code only).
With the switch off it reports ``STATE_NOT_ENABLED``, and the agent keeps the
repository-level hydrate it already has. With the switch on and State unreachable
it reports ``STATE_UNAVAILABLE`` and builds nothing: no fallback to Memory or to
a local ledger.

Receipt reuse: ``context_digest`` identifies the query. Pass the previous one
with ``--previous-digest``; an unchanged context reports ``REUSE`` and makes no
new request, so one assignment hydrates once.

A participant's own receipt is one local file per session: the digest, the bounded query,
State locators and Memory record ids. It holds no State payload and no Memory content. When a
read failed it also holds ``failure``: the last failure's type, time and code positions.

Usage::

    python -m ops.memory.state_task --campaign <c> --lane <l> [--objective "<text>"]
        [--repository owner/name] [--previous-digest <hex>]
    python -m ops.memory.state_task --session <id> [--objective "<text>"]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from ops.memory.state_ref import StateRefError, StateRevision

ORG_NAMESPACE = "quantum-l9"
#: The same bounds the session-start envelope admits (memory-hook-envelopes.json).
MAX_RECORDS = 40
TOKEN_BUDGET = 2000
OBJECTIVE_MAX = 400
BLOCKER_MAX = 200
TASK_MAX = 700

STATE_NOT_ENABLED = "STATE_NOT_ENABLED"
STATE_UNAVAILABLE = "STATE_UNAVAILABLE"
LANE_NOT_FOUND = "LANE_NOT_FOUND"
REUSE = "REUSE"
REQUEST = "REQUEST"

#: A participant's two reads. Together they stay inside MAX_RECORDS / TOKEN_BUDGET. The
#: record window is about what the token budget fits, so relevance decides what is served.
PARTICIPANT_READS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("lessons", ("procedural", "insight")),
    ("rulings", ("constraint", "decision")),
)
PARTICIPANT_MAX_RECORDS = 12
PARTICIPANT_TOKEN_BUDGET = TOKEN_BUDGET // len(PARTICIPANT_READS)
#: The hook-lane envelope the participant reads run under (memory-hook-envelopes.json).
SURFACE = "plan-prefetch"
#: An unchanged context asks State again only after this long (the plan prefetch's window).
FRESH_SECONDS = 900.0
#: A failed retrieval is not retried on every prompt.
RETRY_SECONDS = 120.0
#: How long a joining prompt waits for the State hook, which runs beside this one, to
#: verify the binding (its own registration ends at 15 s).
BINDING_WAIT_SECONDS = 16.0
#: Everything :func:`participate` does ends inside this, below the hook's 45 s slot.
DEADLINE_SECONDS = 40.0
STATE_SECONDS = 12.0
RESUME_SECONDS = 14.0
#: Fewer words than this in a brief without an OBJECTIVE section is not an objective.
OBJECTIVE_MIN_WORDS = 8
TITLE = "L9 campaign memory"
#: How many positions of a failure's traceback the receipt keeps.
TRACE_MAX = 8
RECEIPT_SCHEMA = "cursor.memory-campaign-receipt/v1"
_ROOT = Path(__file__).resolve().parents[2]


def _clip(text: str, limit: int) -> str:
    """Shorten free query text. A query is not an identity: shortening it loses no reference."""
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def build_request(
    lane_read: Mapping[str, Any],
    *,
    objective: str | None = None,
    repository: str | None = None,
) -> dict[str, Any]:
    """The bounded hydrate request for one lane read (a State ``StateReadResult``).

    ``repository`` overrides the lane's own ``repo``. It becomes
    ``prefer_repository``: lessons about that repository rank first, and other
    repositories' relevant lessons still appear. It is never the exact
    ``repository`` filter, which would hide cross-repository knowledge.
    """

    payload = lane_read.get("payload")
    if not isinstance(payload, Mapping):
        raise ValueError("the lane read carries no payload (erased or malformed)")
    state_ref = lane_read.get("state_ref")
    if not isinstance(state_ref, Mapping):
        raise ValueError("the lane read carries no state_ref")
    campaign = str(payload.get("campaign") or "").strip()
    lane = str(payload.get("lane") or "").strip()
    if not campaign or not lane:
        raise ValueError("the lane read names no campaign or lane")
    repo = (repository or str(payload.get("repo") or "")).strip()
    parts = [f"campaign {campaign} lane {lane}"]
    if payload.get("state"):
        parts.append(f"({_clip(str(payload['state']), 40)})")
    if repo:
        parts.append(f"in {repo}")
    task = " ".join(parts)
    if objective and objective.strip():
        task += f": {_clip(objective, OBJECTIVE_MAX)}"
    blocker = payload.get("blocker")
    if isinstance(blocker, Mapping) and blocker.get("what"):
        task += f"; blocked on: {_clip(str(blocker['what']), BLOCKER_MAX)}"
    task = _clip(task, TASK_MAX)

    try:
        locator: str | None = StateRevision.from_state_ref(state_ref).locator()
    except StateRefError:
        locator = None  # still hydrate; the citation is reported unavailable
    arguments: dict[str, Any] = {
        "task": task,
        "namespaces": [ORG_NAMESPACE],
        "max_records": MAX_RECORDS,
        "token_budget": TOKEN_BUDGET,
    }
    if repo:
        arguments["prefer_repository"] = repo
    digest = hashlib.sha256(
        json.dumps(arguments, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "status": REQUEST,
        "tool": "memory_hydrate",
        "arguments": arguments,
        "context_digest": digest,
        "state_ref": locator,
    }


def run(
    *,
    campaign: str,
    lane: str,
    objective: str | None = None,
    repository: str | None = None,
    previous_digest: str | None = None,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Read the lane through the existing State backend and build the request."""

    from ops.autonomy import cto_state_backend as backend  # noqa: PLC0415 - optional

    choice = backend.resolve_backend(env, port_factory)
    store = choice.store if choice.name == "state" else None
    if store is None:
        if backend.switch_on(env):
            return {"status": STATE_UNAVAILABLE, "detail": choice.line}
        return {"status": STATE_NOT_ENABLED, "detail": choice.line}
    try:
        read = store.read(backend.campaign_scope(campaign), backend.lane_object(lane))
    except backend.StateUnavailable as exc:
        return {"status": STATE_UNAVAILABLE, "detail": str(exc)}
    if read is None:
        return {"status": LANE_NOT_FOUND, "detail": f"{campaign}/{lane}"}
    request = build_request(read, objective=objective, repository=repository)
    if previous_digest and previous_digest == request["context_digest"]:
        return {
            "status": REUSE,
            "context_digest": request["context_digest"],
            "state_ref": request["state_ref"],
        }
    return request


# --------------------------------------------------------------------------- participants

_OBJECTIVE_LINE = re.compile(r"^(?:#+\s*|\*\*)?OBJECTIVE(?:\*\*)?\s*(?::\s*(?P<rest>.*))?$")
_HEADING_LINE = re.compile(r"^(?:#+\s+\S.*|(?:\*\*)?[A-Z][A-Z0-9 /&_-]{2,60}(?:\*\*)?:?)$")
#: A line that names a role, a lane, a repository or another label states no objective.
_LABEL_LINE = re.compile(
    r"^(?:[A-Z][A-Za-z -]{1,24}:\s*\S*|Role:\s.*|(?:Lane|CTO ASSIGN)\s+\S+"
    r"|(?:[-*]\s+)?`?[\w.-]+/[\w.-]+`?)$"
)


def stated_objective(prompt: str, *, joining: bool) -> str:
    """The objective a prompt states, or ``""``.

    Its OBJECTIVE section always counts. A brief that joins a campaign without one gives its
    body, less the label lines; an ordinary prompt without one changes no objective.
    """
    lines = [line.strip() for line in prompt.splitlines()]
    for index, line in enumerate(lines):
        match = _OBJECTIVE_LINE.match(line)
        if match is None:
            continue
        found = [match.group("rest") or ""]
        for later in lines[index + 1 :]:
            if _HEADING_LINE.match(later):
                break
            found.append(later)
        text = _clip(" ".join(found), OBJECTIVE_MAX)
        if text:
            return text
    if not joining:
        return ""
    body = [ln for ln in lines if ln and not ln.startswith("<") and not _LABEL_LINE.match(ln)]
    text = " ".join(body)
    return _clip(text, OBJECTIVE_MAX) if len(text.split()) >= OBJECTIVE_MIN_WORDS else ""


def _recorded_objective(work: Mapping[str, Any]) -> str:
    """What the work record says the work is: its objective without label parts, or, when too
    little of that is left to be one, its next step."""
    parts = [part.strip() for part in str(work.get("objective") or "").split(" | ")]
    text = " ".join(p for p in parts if not _LABEL_LINE.match(p) and not _HEADING_LINE.match(p))
    if len(text.split()) >= OBJECTIVE_MIN_WORDS:
        return text
    return str(work.get("next_action") or "").strip() or text


def _payload(found: object) -> Mapping[str, Any]:
    payload = found.get("payload") if isinstance(found, Mapping) else None
    return payload if isinstance(payload, Mapping) else {}


def _blockers(lane: Mapping[str, Any], work: Mapping[str, Any]) -> list[str]:
    listed = work.get("blockers")
    entries = [lane.get("blocker"), *(listed if isinstance(listed, list) else [])]
    texts = [e.get("what") if isinstance(e, Mapping) else e for e in entries]
    return list(dict.fromkeys(_clip(t, BLOCKER_MAX) for t in texts if isinstance(t, str) and t))


def _locators(view: Mapping[str, Any]) -> list[str]:
    found = []
    for name in ("campaign", "lane", "work"):
        ref = view[name].get("state_ref") if isinstance(view.get(name), Mapping) else None
        if not isinstance(ref, Mapping):
            continue
        try:
            found.append(StateRevision.from_state_ref(ref).locator())
        except StateRefError:
            continue  # the citation is unavailable; the retrieval is not
    return found


def participant_request(
    view: Mapping[str, Any], *, objective: str = "", repository: str = ""
) -> dict[str, Any] | None:
    """The bounded reads for one ``session_state.campaign_view``. ``None`` with no objective.

    Works from the campaign's own records: a lane aggregate is used when State holds one and
    is never required. ``objective`` is what the participant's brief states; without it the
    work record supplies the current one.
    """
    lane, work = _payload(view.get("lane")), _payload(view.get("work"))
    text = _clip(objective or _recorded_objective(work), OBJECTIVE_MAX)
    if not text:
        return None
    record = _payload(view.get("campaign")).get("campaign_record")
    repos = record.get("repos") if isinstance(record, Mapping) else None
    single = str(repos[0]) if isinstance(repos, list) and len(repos) == 1 else ""
    repo = str(lane.get("repo") or "") or single or repository
    task = text
    for blocker in _blockers(lane, work)[-2:]:
        task += f"; blocked on: {blocker}"
    base: dict[str, Any] = {
        "task": _clip(task, TASK_MAX),
        "namespaces": [ORG_NAMESPACE],
        "max_records": PARTICIPANT_MAX_RECORDS,
        "token_budget": PARTICIPANT_TOKEN_BUDGET,
    }
    if repo:
        base["prefer_repository"] = repo
    reads = [{**base, "memory_classes": list(classes)} for _name, classes in PARTICIPANT_READS]
    digest = hashlib.sha256(
        json.dumps(reads, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {"reads": reads, "context_digest": digest, "state_refs": _locators(view)}


def _receipt_path(session_id: str) -> Path:
    from ops.memory.session_state import state_path  # noqa: PLC0415

    return state_path(f"{session_id}.campaign")


def read_receipt(session_id: str) -> dict[str, Any]:
    try:
        data = json.loads(_receipt_path(session_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get("schema") == RECEIPT_SCHEMA else {}


def _write_receipt(session_id: str, receipt: Mapping[str, Any]) -> None:
    path = _receipt_path(session_id)
    body = json.dumps({"schema": RECEIPT_SCHEMA, **receipt}, indent=2, sort_keys=True) + "\n"
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(body, encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(path)
    except OSError:
        return  # no receipt means the next prompt asks again; it never means "delivered"


def _within(seconds: float, call: Callable[[], Any]) -> tuple[Any, Exception | None]:
    """``call``'s value or its failure, and never longer than ``seconds``."""
    held: list[tuple[Any, Exception | None]] = []

    def work() -> None:
        try:
            held.append((call(), None))
        # nosemgrep: l9.baseline.python.broad-except -- returned to the caller, which reports it
        except Exception as exc:  # noqa: BLE001 - returned to the caller, which reports it
            held.append((None, exc))

    worker = threading.Thread(target=work, name="l9-campaign-memory", daemon=True)
    worker.start()
    worker.join(max(0.1, seconds))
    return held[0] if held else (None, TimeoutError(f"no answer within {seconds:.0f}s"))


def _place(path: str, line: int | None, function: str) -> dict[str, Any]:
    """A code position. A file outside this repository keeps only its last two names."""
    file = Path(path)
    short = file.relative_to(_ROOT) if file.is_relative_to(_ROOT) else Path(*file.parts[-2:])
    return {"file": short.as_posix(), "line": line, "function": function}


def _failure(error: Exception) -> dict[str, Any]:
    """Where ``error`` was first raised: positions only, never its text, values or source.

    ``caller`` is the last position in this repository, when the error arose outside it.
    ``trace`` holds the last :data:`TRACE_MAX` positions, outermost first.
    """
    cause: BaseException = error
    while cause.__cause__ is not None:
        cause = cause.__cause__
    found: dict[str, Any] = {"type": type(cause).__name__, "at": time.time()}
    frames = []
    trace = cause.__traceback__
    while trace is not None:
        code = trace.tb_frame.f_code
        frames.append((code.co_filename, trace.tb_lineno, code.co_name))
        trace = trace.tb_next
    if frames:
        found.update(_place(*frames[-1]))
        ours = [frame for frame in frames if Path(frame[0]).is_relative_to(_ROOT / "ops")]
        if ours and ours[-1] != frames[-1]:
            found["caller"] = _place(*ours[-1])
        places = [_place(*frame) for frame in frames[-TRACE_MAX:]]
        found["trace"] = [f"{p['file']}:{p['line']} {p['function']}" for p in places]
    return found


def _where(failure: Mapping[str, Any]) -> str:
    """The position as a few words for the agent's line, or ``""`` when there is none."""
    if "file" not in failure:
        return ""
    caller = failure.get("caller")
    via = f", from {caller['file']}:{caller['line']}" if caller else ""
    return f"; at {failure['file']}:{failure['line']}{via}"


def _autonomy() -> tuple[Any, Any]:
    """The continuity lane's module and the State backend, as its own hook imports them."""
    path = str(_ROOT / "ops" / "autonomy")
    if path not in sys.path:
        sys.path.insert(0, path)
    import cto_state_backend  # noqa: PLC0415
    import session_state  # noqa: PLC0415

    return session_state, cto_state_backend


def _enabled(env: Mapping[str, str]) -> bool:
    memory = env.get("L9_MEMORY_ENABLED") or env.get("GRAPHITI_MEMORY_ENABLED") or "1"
    prefetch = env.get("L9_PLAN_MEMORY_PREFETCH") or "1"
    return memory.strip() != "0" and prefetch.strip() != "0"


def _client(session_id: str) -> Any:
    from ops.memory.control_plane_client import MemoryControlPlaneClient  # noqa: PLC0415
    from ops.memory.runtime_binding import resolve_runtime_binding  # noqa: PLC0415

    return MemoryControlPlaneClient(
        resolve_runtime_binding(), session_id=session_id, surface=SURFACE
    )


def _retrieve(
    reads: Sequence[Mapping[str, Any]], client: Any, workspace: str, seconds: float
) -> tuple[list[str], dict[str, Any]]:
    """Run the reads. (lines for the agent, receipt fields). A failed read is named."""
    lines: list[str] = []
    record_ids: list[str] = []
    receipt_ids: list[str] = []
    failures: list[str] = []
    tokens = omitted = 0
    ends = time.monotonic() + seconds
    for (name, _classes), read in zip(PARTICIPANT_READS, reads, strict=False):
        outcome, error = _within(
            ends - time.monotonic(),
            lambda read=read: client.hydrate(
                read["task"],
                workspace=workspace,
                write_namespace_hint=None,
                read_namespace_hints=read["namespaces"],
                token_budget=read["token_budget"],
                max_records=read["max_records"],
                memory_classes=read["memory_classes"],
                prefer_repository=read.get("prefer_repository"),
            ),
        )
        if error is not None:
            failures.append(f"{name}: UNAVAILABLE ({type(error).__name__}: {_clip(error, 200)})")
            continue
        status = str(getattr(outcome.status, "value", outcome.status))
        receipt = outcome.receipt
        if receipt is None or status not in {"OK", "NO_HITS", "PARTIAL_PROJECTION_DEGRADED"}:
            failures.append(f"{name}: {status} ({_clip(outcome.error or 'no reason given', 200)})")
            continue
        receipt_ids.append(receipt.receipt_id)
        tokens += receipt.tokens_used
        omitted += len(receipt.dropped_record_ids or ())
        for section in receipt.sections:
            content = str(section.content).strip()
            if not content:
                continue
            record_ids.extend(section.record_ids)
            lines.append(f"[{section.memory_class}; records {', '.join(section.record_ids)}]")
            lines.append(content)
        lines.extend(
            f"[warning: {_clip(w, 300)}]" for w in receipt.warnings if "superseded-pending" in w
        )
        if receipt.namespaces_refused:
            lines.append(f"[scope refused by Memory: {', '.join(receipt.namespaces_refused)}]")
    if omitted:
        lines.append(f"[partial: {omitted} matching record(s) did not fit the token budget]")
    lines.extend(f"[not read: {failure}; nothing stands in for it]" for failure in failures)
    status = "failed" if len(failures) == len(reads) else "partial" if failures else "delivered"
    return lines, {
        "status": status,
        "record_ids": record_ids,
        "hydrate_receipt_ids": receipt_ids,
        "tokens_used": tokens,
    }


def _heading(binding: Mapping[str, str], result: Mapping[str, Any], why: str) -> list[str]:
    where = f"campaign {binding['campaign']}"
    if binding.get("lane"):
        where += f" lane {binding['lane']}"
    if result["status"] == "failed":
        return [f"{TITLE}: UNAVAILABLE for {where} ({why}); no knowledge was retrieved"]
    served = result["record_ids"]
    if not served:
        return [f"{TITLE}: {where} ({why}): Memory holds nothing that matches this objective"]
    return [
        f"{TITLE}: {len(served)} record(s) retrieved for {where} ({why}); hydrate receipts "
        + ", ".join(result["hydrate_receipt_ids"]),
        "Earlier lessons and rulings, advisory: verify against the code before acting. When one "
        "changes what you do, record it: memory_record_reuse {event: {event_id, record_id, "
        'outcome: "applied", retrieval_ref: <hydrate receipt>, action_ref: <PR, commit or '
        "command>}}.",
    ]


def participate(
    event: Mapping[str, Any],
    *,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
    client_factory: Callable[[str], Any] = _client,
    force: bool = False,
    binding_wait: float = BINDING_WAIT_SECONDS,
    deadline: float = DEADLINE_SECONDS,
) -> str | None:
    """Knowledge for a bound participant's current work, or ``None`` when nothing is due.

    ``None`` means no campaign, State or Memory switched off, or an unchanged context; the
    first three make no network call, and neither does an unchanged context inside
    :data:`FRESH_SECONDS`. Any failure is one line and is never replaced by another source.
    """
    source = os.environ if env is None else env
    started = time.monotonic()
    session_id = str(event.get("session_id") or "")
    if not session_id or not _enabled(source):
        return None
    continuity, backend = _autonomy()
    if not (continuity.switch_on(source) and backend.switch_on(source)):
        return None
    prompt = str(event.get("prompt") or "")
    named, _problem = continuity.binding_of(prompt)

    def verified() -> dict[str, str] | None:
        held = continuity.bound(session_id, source)
        if held and named and held["campaign"] != named["campaign"]:
            return None
        if held and named and named["lane"] not in ("", held["lane"]):
            return None
        return held

    asked = time.time()

    def answered() -> bool:
        """Whether the State hook already said, for this prompt, that State did not answer."""
        pending = continuity.read_marker(session_id, source).get(continuity.PENDING_KEY)
        return isinstance(pending, Mapping) and float(pending.get("tried") or 0) >= asked

    held = verified()
    while held is None and named and time.monotonic() - started < binding_wait:
        if answered():
            break
        time.sleep(0.25)
        held = verified()
    if held is None:
        if not named:
            return None
        # Kept so that the prompt after a cold start, which may say only "continue", still
        # retrieves on what this brief asked for.
        pending = {
            "binding": {"campaign": named["campaign"], "lane": named["lane"]},
            "objective": stated_objective(prompt, joining=True),
            "status": "awaiting_binding",
        }
        _write_receipt(session_id, pending)
        return (
            f"{TITLE}: NOT RETRIEVED: State has not verified campaign {named['campaign']} for "
            "this session yet. Once the campaign continuity line says HYDRATED, the next prompt "
            'retrieves it, or run: (cd "$HOME/.cursor-governance" && .venv/bin/python -m '
            f"ops.memory.state_task --session {session_id})"
        )
    binding = {"campaign": held["campaign"], "lane": held["lane"]}
    previous = read_receipt(session_id)
    if previous.get("binding") != binding:
        previous = {}
    objective = stated_objective(prompt, joining=bool(named)) or str(
        previous.get("objective") or ""
    )
    marker = continuity.read_marker(session_id, source).get(continuity.RECEIPT_KEY)
    refs = marker.get("refs") if isinstance(marker, Mapping) else None
    seen = {"binding": binding, "objective": objective, "refs": refs}
    if previous and not force and all(previous.get(k) == v for k, v in seen.items()):
        settled = previous.get("status") in {"delivered", "no_objective"}
        age = time.time() - float(previous.get("checked_at") or 0)
        if 0 <= age < (FRESH_SECONDS if settled else RETRY_SECONDS):
            return None

    def note(**changes: Any) -> None:
        _write_receipt(session_id, {**previous, **seen, "checked_at": time.time(), **changes})

    def read_state() -> Any:
        choice = backend.resolve_backend(source, port_factory)
        if choice.name != "state" or choice.store is None:
            raise backend.StateUnavailable(choice.line)
        return continuity.campaign_view(choice.store, binding)

    view, error = _within(STATE_SECONDS, read_state)
    if error is not None:
        failure = _failure(error)
        note(status="state_unavailable", failure=failure)
        word = "REFUSED" if isinstance(error, continuity.ContinuityRefused) else "UNAVAILABLE"
        # An outage or a refusal says what happened. Any other error is a defect: say where.
        said = (backend.StateUnavailable, continuity.ContinuityRefused)
        where = "" if isinstance(error, said) else _where(failure)
        return (
            f"{TITLE}: NOT RETRIEVED: State {word} ({type(error).__name__}: "
            f"{_clip(error, 300)}{where}); nothing stands in for State"
        )
    raw_cwd = str(event.get("cwd") or "")
    workspace = Path(raw_cwd) if raw_cwd else Path.cwd()
    local = continuity.repositories(workspace)
    request = participant_request(
        view, objective=objective, repository=local[0] if len(local) == 1 else ""
    )
    if request is None:
        note(status="no_objective", context_digest=None)
        return f"{TITLE}: NOT RETRIEVED: neither the prompt nor State states an objective"
    fields = {"context_digest": request["context_digest"], "reads": request["reads"]}
    fields["state_refs"] = request["state_refs"]
    known = previous.get("delivered_digest")
    if known == request["context_digest"] and not force:
        note(**fields, status="delivered")
        return None
    why = "requested" if force else "context changed" if known else "joined"
    left = deadline - (time.monotonic() - started)
    client, error = _within(left, lambda: client_factory(session_id))
    if error is not None:
        failure = _failure(error)
        note(**fields, status="failed", failure=failure)
        return (
            f"{TITLE}: UNAVAILABLE ({type(error).__name__}: {_clip(error, 200)}{_where(failure)})"
        )
    left = deadline - (time.monotonic() - started)
    lines, result = _retrieve(request["reads"], client, str(workspace), left)
    if result["status"] == "delivered":
        fields["delivered_digest"] = request["context_digest"]
    note(**fields, **result)
    return "\n".join([*_heading(binding, result, why), *lines])


def resume(
    session_id: str,
    client: Any,
    workspace: str,
    *,
    env: Mapping[str, str] | None = None,
    seconds: float = RESUME_SECONDS,
) -> tuple[str, list[str]] | None:
    """A bound participant's last reads, asked again after a resume or a compaction.

    ``None`` when the session is bound to no campaign or has retrieved nothing yet: the
    caller keeps its generic resume. Makes no State call; the next prompt refreshes the
    context if State moved.
    """
    source = os.environ if env is None else env
    if not session_id or not _enabled(source):
        return None
    continuity, backend = _autonomy()
    if not (continuity.switch_on(source) and backend.switch_on(source)):
        return None
    held = continuity.bound(session_id, source)
    receipt = read_receipt(session_id)
    reads = receipt.get("reads")
    binding = {"campaign": held["campaign"], "lane": held["lane"]} if held else None
    if binding is None or receipt.get("binding") != binding or not isinstance(reads, list):
        return None
    lines, result = _retrieve(reads, client, workspace, seconds)
    if result["status"] == "failed":
        return "campaign read failed", [*_heading(binding, result, "resumed"), *lines]
    return "hydrated", [*_heading(binding, result, "resumed"), *lines]


_EXIT = {REQUEST: 0, REUSE: 0, STATE_NOT_ENABLED: 3, LANE_NOT_FOUND: 4, STATE_UNAVAILABLE: 5}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ops.memory.state_task", description=__doc__)
    parser.add_argument("--campaign")
    parser.add_argument("--lane")
    parser.add_argument(
        "--session", help="retrieve now for this bound session (State's binding, any mode)"
    )
    parser.add_argument("--objective", help="the lane objective from the agent's own brief")
    parser.add_argument("--repository", help="owner/name; default the lane's repo")
    parser.add_argument("--previous-digest", help="context_digest of the last hydrate")
    args = parser.parse_args(argv)
    if args.session:
        prompt = f"OBJECTIVE: {args.objective}" if args.objective else ""
        text = participate(
            {"session_id": args.session, "prompt": prompt, "cwd": os.getcwd()}, force=True
        )
        print(text or f"{TITLE}: this session is bound to no campaign, or State or Memory is off")
        return 0 if text and "NOT RETRIEVED" not in text and "UNAVAILABLE for" not in text else 5
    if not args.campaign or not args.lane:
        parser.error("name --campaign and --lane, or --session")
    result = run(
        campaign=args.campaign,
        lane=args.lane,
        objective=args.objective,
        repository=args.repository,
        previous_digest=args.previous_digest,
    )
    print(json.dumps(result, indent=2))
    return _EXIT.get(str(result.get("status")), 1)


if __name__ == "__main__":
    sys.exit(main())
