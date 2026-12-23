#!/usr/bin/env python3
"""CTO campaign state as atomic agent-lane memory records (MEM-CTO-SNAPSHOT).

``campaign.json``, ``sends.json`` and ``decisions.json`` under ``.l9/cto-mode/``
are container-local: they die with the container, and only the decision ledger
had a remote copy (the registry comment). ``cto_campaign.py tick``,
``decide answer``, ``pool set`` and ``send record`` now also write each changed
fact of that state as one agent-lane memory record (master M-DIR-ALL-19,
M-ASN-CG-20 item a), so a successor CTO can resume from memory.

One record per changed fact, keyed by topic:

=====================  ===============================================  ==========
topic                  fact                                             class
=====================  ===============================================  ==========
``lane:<lane>``        builder, session, state, PRs of a pool lane      episodic
``pool:<session>``     a pool member with no lane                       episodic
``pr:<repo>#<n>``      PR state, head and board (tick observations)     episodic
``decision:<id>``      an answered decision: id = answer, with quote    decision
``blocker:<id>``       what blocks, and its owner                       episodic
``send:<id>``          a CTO send: kind, receiver, PR, ack state        episodic
=====================  ===============================================  ==========

Contract (master M-ANS-ALL-23(a)): every record is built by the agent-write
builder (``ops.memory.agent_write``, contract ``l9.agent_memory_write.v2``), is
tagged ``agent:<id>``, ``campaign:<id>`` and ``cto-state``, and lives in the
namespace of the campaign's primary lane repository. It never passes
``supersedes``: its idempotency key is ``<campaign>:<topic>:<UTC ts>`` and it
``references`` the previous record of its topic, so resume takes the newest
record per topic (:func:`newest_per_topic`). Unchanged state writes nothing:
``.l9/cto-mode/memory-snapshot.json`` remembers, per topic, the digest and
record id last written. It is a write cache, not a store of the facts.

Writes are best effort. A failure never blocks the ledger operation that
triggered it: it is reported in the command output with the record's built
arguments (which the CTO can pass to ``memory_write_agent`` unchanged), the
topic stays unwritten so the next snapshot retries it, and nothing falls back to
a local store.

Transport is the memory package's public agent surface (ADR-0033, the
``agent_lane_note`` of ``ops/config/memory-hook-envelopes.json``): the package's
``RemoteMemoryClient.write_agent``, which calls ``memory.write_agent`` on the hosted
``MemoryService`` as the signed agent and has no local fallback
(:func:`hosted_agent_writer`). This module constructs no hook client, spawns no
operator CLI and opens no store. Without ``L9_MEMORY_REMOTE_URL`` there is no
hosted agent door from a script, and every record is reported ``unavailable``
with its arguments.

**State is the record (MEM-COMPLEMENTS-STATE, 2026-12-21).** This snapshot was
built while the ledger was container-local. With ``L9_CTO_STATE_BACKEND`` on,
``cto_state_backend`` persists the same campaign, pool, lane, decision and inbox
records in l9-state, and a memory copy of them would be a second store of State.
The founder ruled on 2026-12-21: "Memory should complement state not be a backup
of state". So with the switch on, the four ledger commands write no ``cto-state``
record: :func:`skipped_for_state` reports one line (:data:`STATE_SKIP_LINE`)
instead. Memory keeps the knowledge around those records (lessons, rationale,
findings), citing State refs, never the records themselves. With the switch off
this module behaves exactly as described above.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SNAPSHOT_SCHEMA = "l9.cto-memory-snapshot/v1"
SNAPSHOT_FILE = "memory-snapshot.json"
STATE_TAG = "cto-state"
REMOTE_ENV = "L9_MEMORY_REMOTE_URL"

#: Statuses of a committed agent-lane write (``WriteStatus``; ``ops/memory/relay.py``).
COMMITTED = frozenset({"admitted", "duplicate"})
#: Topic prefixes each ledger command snapshots. ``tick`` re-derives everything.
SCOPES: Mapping[str, frozenset[str]] = {
    "tick": frozenset({"lane", "pool", "pr", "decision", "blocker", "send"}),
    "decide-answer": frozenset({"decision", "blocker"}),
    "pool-set": frozenset({"lane", "pool", "blocker"}),
    "send-record": frozenset({"send"}),
}
#: Pool states that are blockers, and who owns clearing them.
_BLOCKED_STATES = {"blocked": "builder", "question": "cto"}
_KEY_UNSAFE = re.compile(r"[^A-Za-z0-9._:/#@-]+")
_TAG_UNSAFE = re.compile(r"[^a-z0-9_.:/-]+")

#: The one line a ledger command reports instead of a snapshot when State is the record.
STATE_SKIP_LINE = (
    "MEMORY_SNAPSHOT skipped: State is the record (memory complements State, founder 2026-12-21)"
)

#: A writer carries one built record and returns what the service said:
#: ``{"status": ..., "record_id": ...}`` or ``{"status": "unavailable", "reason": ...}``.
Writer = Callable[[dict[str, Any]], Mapping[str, Any]]


class SnapshotError(RuntimeError):
    """The snapshot could not be prepared (no namespace, no agent identity)."""


def _memory_module(name: str) -> Any:
    """``ops.memory.<name>`` from the repository this file belongs to."""
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    import importlib  # noqa: PLC0415

    return importlib.import_module(f"ops.memory.{name}")


def skipped_for_state(scope: str) -> dict[str, Any]:
    """The report of a snapshot that writes nothing because State holds the records.

    Founder, 2026-12-21: "Memory should complement state not be a backup of state".
    Same keys as :func:`snapshot`'s report, so callers read it unchanged; nothing is
    written, nothing is cached and no writer is called.
    """
    return {
        "scope": scope,
        "backend": "state",
        "namespace": None,
        "written": [],
        "unchanged": 0,
        "failed": [],
        "skipped": "state-is-the-record",
        "lines": [STATE_SKIP_LINE],
    }


# --------------------------------------------------------------------------- facts


def _line(text: str) -> str:
    return " ".join(str(text).split())


def _clip(text: str, limit: int) -> str:
    text = _line(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _quote(text: Any) -> str:
    return '"' + _clip(str(text), 240).replace('"', "'") + '"'


def _pr_key(repo: str | None, number: Any) -> str:
    if isinstance(number, str) and "#" in number:
        return number  # C6: already owner/name#n
    return f"{repo}#{int(number)}" if repo else f"#{int(number)}"


def facts(
    campaign: Mapping[str, Any],
    decisions: Sequence[Mapping[str, Any]],
    sends: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, tuple[str, str]]:
    """Every current fact of the campaign as ``{topic: (memory_class, content)}``.

    Content is deterministic for the same state (no timestamps of the snapshot),
    so an unchanged fact has an unchanged digest and is not written again.
    """
    name = str(campaign["campaign"])
    repos = list(campaign.get("repos") or [])
    single = repos[0] if len(repos) == 1 else None
    out: dict[str, tuple[str, str]] = {}
    for entry in campaign.get("pool") or []:
        session = str(entry.get("session") or "")
        lane = entry.get("lane")
        state = str(entry.get("state") or "unknown")
        repo = entry.get("repo") or single
        prs = ", ".join(_pr_key(repo, n) for n in entry.get("prs") or []) or "none"
        parked = f"; parked on #{entry['parked_on']}" if entry.get("parked_on") else ""
        who = f"builder {entry.get('agent')} session {session or 'none'}"
        if lane:
            out[f"lane:{lane}"] = (
                "episodic",
                f"campaign {name} lane {lane}: {who}, state {state}, PRs {prs}{parked}",
            )
        elif session:
            out[f"pool:{session}"] = (
                "episodic",
                f"campaign {name} pool member {entry.get('agent')} session {session}: "
                f"no lane, state {state}",
            )
        owner_kind = _BLOCKED_STATES.get(state)
        if owner_kind and (lane or session):
            owner = session if owner_kind == "builder" else str(campaign.get("cto_session"))
            subject = f"lane {lane}" if lane else f"session {session}"
            out[f"blocker:{lane or session}"] = (
                "episodic",
                f"campaign {name} blocker: {subject} is {state} ({prs}); owner {owner}",
            )
    for key, obs in sorted((observations or {}).items()):
        head = str(obs.get("head") or "")[:12] or "unknown"
        board = obs.get("board")
        status = f", board {board}" if board else ""
        out[f"pr:{key}"] = (
            "episodic",
            f"campaign {name} PR {key}: state {obs.get('state') or 'unknown'}, head {head}{status}",
        )
    for decision in decisions:
        did = str(decision.get("id") or "")
        if not did:
            continue
        verdict = decision.get("state")
        if verdict == "answered":
            answer = str(decision.get("answer"))
            option = next(
                (o for o in decision.get("options") or [] if o.get("key") == answer), None
            )
            chosen = f"{answer} ({_clip(option['text'], 120)})" if option else answer
            quote = decision.get("note") or (option or {}).get("text") or answer
            out[f"decision:{did}"] = (
                "decision",
                f"campaign {name} decision {did} = {chosen}; operator answer {_quote(quote)}; "
                f"question {_quote(decision.get('question') or '')}",
            )
        elif verdict == "pending":
            out[f"blocker:{did}"] = (
                "episodic",
                f"campaign {name} blocker: decision {did} is pending; owner operator; "
                f"question {_quote(decision.get('question') or '')}",
            )
    for send in sends:
        sid = str(send.get("id") or "")
        if not sid:
            continue
        if send.get("acked"):
            ack = "acknowledged"
        elif send.get("aged_out"):
            ack = f"aged out ({_clip(send['aged_out'].get('why') or '', 120)})"
        else:
            ack = "not yet acknowledged"
        pr = f" on {send['pr']}" if send.get("pr") else ""
        out[f"send:{sid}"] = (
            "episodic",
            f"campaign {name} send {sid}: {send.get('kind')} to {send.get('to')}{pr}, {ack}",
        )
    return {topic: (cls, _clip(text, 590)) for topic, (cls, text) in out.items()}


# --------------------------------------------------------------------------- keys


def topic_key(campaign: str, topic: str, at: datetime) -> str:
    """``<campaign>:<topic>:<UTC ts>`` (M-ANS-ALL-23); the ts is ``YYYYMMDDTHHMMSSffffffZ``."""
    stamp = at.astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    room = 200 - len(campaign) - len(stamp) - 2
    safe = _KEY_UNSAFE.sub("-", topic)[: max(room, 1)]
    return f"{_KEY_UNSAFE.sub('-', campaign)}:{safe}:{stamp}"


def topic_of(campaign: str, idempotency_key: str) -> str | None:
    """The topic a snapshot key names, or None when it is not this campaign's key."""
    prefix = _KEY_UNSAFE.sub("-", campaign) + ":"
    if not idempotency_key.startswith(prefix) or idempotency_key.count(":") < 2:
        return None
    body = idempotency_key[len(prefix) :]
    topic, _, stamp = body.rpartition(":")
    return topic if topic and re.fullmatch(r"\d{8}T\d{6}(?:\d{6})?Z", stamp) else None


def newest_per_topic(
    campaign: str, records: Iterable[Mapping[str, Any]]
) -> dict[str, Mapping[str, Any]]:
    """Resume rule: the newest ``cto-state`` record of each topic of ``campaign``.

    ``records`` are memory records (a ``memory.search`` hit's ``record``, or any
    mapping with ``idempotency_key``). Newest is the latest key timestamp, ties
    broken by ``recorded_at``; a record of another campaign is ignored.
    """
    best: dict[str, tuple[str, str, Mapping[str, Any]]] = {}
    for record in records:
        key = str(record.get("idempotency_key") or "")
        topic = topic_of(campaign, key)
        if topic is None:
            continue
        temporal = record.get("temporal")
        recorded = str(
            record.get("recorded_at")
            or (temporal.get("recorded_at") if isinstance(temporal, Mapping) else "")
            or ""
        )
        stamp = key.rpartition(":")[2].removesuffix("Z")
        # Second-precision keys sort as microsecond keys ending in zeros.
        rank = (stamp.ljust(21, "0"), recorded)
        if topic not in best or rank > best[topic][:2]:
            best[topic] = (rank[0], rank[1], record)
    return {topic: entry[2] for topic, entry in best.items()}


# --------------------------------------------------------------------------- namespace


def campaign_repository(campaign: Mapping[str, Any]) -> str:
    """The campaign's primary lane repository (its first repo) as ``owner/name``.

    Memory ADR-111: this is the record's ``provenance.repository``, never a namespace.
    """
    repos = list(campaign.get("repos") or [])
    if not repos:
        raise SnapshotError("campaign names no repository; no repository to write about")
    repo = str(repos[0]).strip()
    for prefix in ("https://github.com/", "git@github.com:"):
        repo = repo.removeprefix(prefix)
    repo = repo.removesuffix(".git").strip("/")
    if repo.count("/") != 1 or not all(repo.split("/")):
        raise SnapshotError(f"campaign repository {repos[0]!r} is not owner/name")
    return repo


def campaign_namespace(campaign: Mapping[str, Any]) -> str:
    """The memory namespace a campaign snapshot is written to: the organization namespace.

    Memory ADR-111 collapsed the per-repository namespaces into one (``quantum-l9``); the
    campaign's repository is carried as ``provenance.repository`` (:func:`campaign_repository`).
    A campaign that names no repository still has no snapshot to write.
    """
    campaign_repository(campaign)
    return str(_memory_module("namespace_context").ORG_NAMESPACE)


# --------------------------------------------------------------------------- cache


def cache_path(state_dir: Path) -> Path:
    return state_dir / SNAPSHOT_FILE


def load_cache(state_dir: Path) -> dict[str, Any]:
    path = cache_path(state_dir)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema": SNAPSHOT_SCHEMA, "topics": {}}
    except (OSError, ValueError):
        # An unreadable cache only means every fact is written again: safe, never silent.
        return {"schema": SNAPSHOT_SCHEMA, "topics": {}, "unreadable": True}
    if not isinstance(document, dict) or not isinstance(document.get("topics"), dict):
        return {"schema": SNAPSHOT_SCHEMA, "topics": {}, "unreadable": True}
    return document


def _save_cache(state_dir: Path, document: Mapping[str, Any]) -> None:
    path = cache_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in document.items() if k != "unreadable"}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def _digest(memory_class: str, content: str) -> str:
    return hashlib.sha256(f"{memory_class}\x1f{content}".encode()).hexdigest()


# --------------------------------------------------------------------------- writer


def _value(field: Any) -> str:
    return str(getattr(field, "value", field) if field is not None else "")


def hosted_agent_writer(env: Mapping[str, str] | None = None) -> Writer:
    """The default writer: the package's hosted agent door, ``memory.write_agent``.

    ``l9_graphite_memory.remote_client.RemoteMemoryClient`` is the memory package's
    public remote client: it calls ``memory.write_agent`` on the hosted
    ``MemoryService`` as the signed agent (ADR-0031) and has no local fallback.
    (``l9-memory --remote-url write`` is ``memory.ingest``, the operator form, so it is
    not used.) Without ``L9_MEMORY_REMOTE_URL``, the signed identity or the package,
    every record is ``unavailable`` with the reason: reported, never dropped, never
    written to a local store. A service refusal is ``refused``, never retried through
    another door.
    """
    source = os.environ if env is None else env
    client: Any = None
    refusal_kind: Any = None
    unavailable = ""
    if not str(source.get(REMOTE_ENV) or "").strip():
        unavailable = (
            f"no hosted agent door for a script ({REMOTE_ENV} unset); "
            "pass the record's arguments to memory_write_agent"
        )
    else:
        try:
            from l9_graphite_memory import remote_client  # noqa: PLC0415 - optional at runtime

            client = remote_client.RemoteMemoryClient.from_environment(environ=source)
            refusal_kind = remote_client.RemoteFailureKind.TOOL_FAILURE
        except Exception as exc:  # noqa: BLE001 - configuration gaps are reported, not raised
            unavailable = f"hosted agent door not configured: {exc}"

    def write(payload: dict[str, Any]) -> Mapping[str, Any]:
        if client is None:
            return {"status": "unavailable", "reason": unavailable}
        try:
            receipt = client.write_agent(payload)
        except Exception as exc:  # noqa: BLE001 - a transport failure is reported, not raised
            kind = getattr(exc, "kind", None)
            status = "refused" if kind is not None and kind is refusal_kind else "unavailable"
            return {"status": status, "reason": f"{_value(kind) or type(exc).__name__}: {exc}"}
        return {
            "status": _value(getattr(receipt, "status", None)),
            "record_id": _value(getattr(receipt, "record_id", None)) or None,
        }

    return write


# --------------------------------------------------------------------------- snapshot


def snapshot(
    *,
    state_dir: Path,
    campaign: Mapping[str, Any],
    decisions: Sequence[Mapping[str, Any]],
    sends: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]] | None = None,
    scope: str = "tick",
    writer: Writer | None = None,
    agent_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Write every changed fact in ``scope`` as one agent-lane record; never raise.

    Returns a report: ``backend``, ``namespace``, ``written`` (topic, record id,
    status), ``unchanged`` (count), ``failed`` (topic, reason and the built
    ``arguments`` for ``memory_write_agent``), and printable ``lines``.
    """
    report: dict[str, Any] = {
        "scope": scope,
        "backend": "hosted-memory",
        "namespace": None,
        "written": [],
        "unchanged": 0,
        "failed": [],
        "lines": [],
    }
    try:
        _snapshot(
            report,
            state_dir=state_dir,
            campaign=campaign,
            decisions=decisions,
            sends=sends,
            observations=observations,
            writer=writer,
            agent_id=agent_id,
            now=now or datetime.now(UTC),
        )
    except Exception as exc:  # noqa: BLE001 - best effort: the ledger op never fails here
        report["failed"].append({"topic": "*", "reason": f"snapshot not prepared: {exc}"})
        report["backend"] = "unavailable"
    failed = report["failed"]
    report["lines"].insert(
        0,
        f"MEMORY_SNAPSHOT {scope}: backend {report['backend']}, "
        f"namespace {report['namespace'] or 'UNKNOWN'}, "
        f"wrote {len(report['written'])}, unchanged {report['unchanged']}, "
        f"failed {len(failed)}",
    )
    report["lines"].extend(
        f"MEMORY_SNAPSHOT_FAILED {item['topic']}: {item['reason']}" for item in failed
    )
    return report


def _snapshot(
    report: dict[str, Any],
    *,
    state_dir: Path,
    campaign: Mapping[str, Any],
    decisions: Sequence[Mapping[str, Any]],
    sends: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]] | None,
    writer: Writer | None,
    agent_id: str | None,
    now: datetime,
) -> None:
    prefixes = SCOPES.get(scope_name := report["scope"])
    if prefixes is None:
        raise SnapshotError(f"unknown snapshot scope {scope_name!r}")
    namespace = campaign_namespace(campaign)
    report["namespace"] = namespace
    identity = _memory_module("agent_identity")
    author = agent_id if agent_id is not None else identity.resolve_agent_id()
    if not author:
        raise SnapshotError("no derivable agent identity; memory refuses an unattributed write")
    agent_write = _memory_module("agent_write")
    name = str(campaign["campaign"])
    tags = [f"campaign:{_TAG_UNSAFE.sub('-', name.lower()).strip('-')}"[:80], STATE_TAG]
    cache = load_cache(state_dir)
    if cache.get("unreadable"):
        report["lines"].append("MEMORY_SNAPSHOT cache unreadable: every fact is written again")
    known: dict[str, Any] = cache["topics"]
    write = writer or hosted_agent_writer()
    changed = False
    current = facts(campaign, decisions, sends, observations)
    todo = {t: fact for t, fact in current.items() if t.partition(":")[0] in prefixes}
    # A topic written before that no longer applies (a cleared blocker, a retracted decision,
    # a PR leaving the campaign) gets a terminal record, so the newest record per topic is
    # never a stale fact. It is written once: its digest is cached like any other.
    for topic, entry in known.items():
        if topic in current or topic.partition(":")[0] not in prefixes:
            continue
        if isinstance(entry, dict):
            todo[topic] = ("episodic", f"campaign {name} {topic} cleared: no longer current state")
    for topic in sorted(todo):
        memory_class, content = todo[topic]
        digest = _digest(memory_class, content)
        prior = known.get(topic) if isinstance(known.get(topic), dict) else None
        if prior and prior.get("digest") == digest:
            report["unchanged"] += 1
            continue
        try:
            payload = agent_write.build(
                namespace=namespace,
                repository=campaign_repository(campaign),
                memory_class=memory_class,
                content=content,
                agent_id=author,
                tags=tags,
                idempotency_key=topic_key(name, topic, now),
            )
            if prior and prior.get("record_id"):
                # Linked, never superseded (M-ANS-ALL-23(a)): no MAINTAIN grant on the agent lane.
                payload["references"] = [str(prior["record_id"])]
                payload = agent_write.validate(payload)
        except agent_write.AgentWriteError as exc:
            report["failed"].append({"topic": topic, "reason": f"record refused by builder: {exc}"})
            continue
        try:
            receipt = dict(write(payload))
        except Exception as exc:  # noqa: BLE001 - reported, the topic is retried next time
            receipt = {"status": "unavailable", "reason": f"writer raised: {exc}"}
        status = str(receipt.get("status") or "").lower()
        record_id = receipt.get("record_id")
        if status in COMMITTED and record_id:
            known[topic] = {
                "digest": digest,
                "record_id": str(record_id),
                "idempotency_key": payload["idempotency_key"],
            }
            changed = True
            report["written"].append(
                {"topic": topic, "record_id": str(record_id), "status": status}
            )
        else:
            reason = receipt.get("reason") or f"status {status or 'missing'}, no record id"
            report["failed"].append({"topic": topic, "reason": str(reason), "arguments": payload})
            if status not in ("", "unavailable"):
                report["backend"] = "hosted-memory (refusing)"
    if report["failed"] and not report["written"] and report["backend"] == "hosted-memory":
        report["backend"] = "unavailable"
    if changed:
        cache["schema"] = SNAPSHOT_SCHEMA
        cache["namespace"] = namespace
        _save_cache(state_dir, cache)
