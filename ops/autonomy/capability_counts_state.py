#!/usr/bin/env python3
"""Daily capability-utilization counts, written to State from the Stop hook.

L9-SCU-OPERATIONAL-CONSUMPTION-01, S8 step 2 (LANE-SPEC.md, "S8 design proposal: counts that
reach Command Center"). One State record per repository and UTC day, under the schema
``governance/cto-mode/state/schemas/capability-utilization-daily.schema.json``. The record
holds one slot per writer; a writer replaces only its own slot with its totals so far, so a
repeated write never counts twice and two writers do not overwrite each other.

**Off, three ways, and it stays off today.**

1. :data:`ENABLED` is ``False``. It is a constant here, not an environment variable, so the
   default is committed and a change to it is reviewed. No existing file under ``ops/config``
   describes this writer, and ``consumer-contract.yaml`` was not to be edited in this change.
   Off, :func:`record` reads nothing and calls nothing.
2. The State backend must know the record kind: ``cto_state_backend.SCHEMAS`` must map
   :data:`KIND` to :data:`SCHEMA_REF`. ``CtoStateStore.put`` takes its schema ref and digest
   from that table and from nowhere else, and this change does not add the entry. Until it is
   added the writer makes no State call.
3. State must admit the schema. A refusal (``SCHEMA_NOT_ADMITTED`` or any other answer that is
   not a commit), State being unreachable, and State being slow are each remembered in the
   local counts file for the rest of the UTC day and not tried again at every stop.

**What a slot holds.** Counts only, under fixed names: per capability (vault, topology, graph,
skills) declared, recommended, invoked, consumed and effective; enforcement decisions by
obligation and decision; organization reads by who recorded them; router outcomes; hook runs
per time range. A name outside the fixed ones is counted under ``other`` and never stored. No
session id, workspace, subject, obligation key or prompt text can reach a slot: the slot is
built from numbers only. The counting is ``capability_utilization_report.build``, given only
the rows of one UTC day. A row with no ``ts`` belongs to no day and is not counted; a session
that runs past midnight adds to each day only that day's rows.

**The writer key and the log live and die together.** The key is a random token in
``skill-usage.key``, beside the usage log. It names no session, machine or person.

- Key missing, log present: the log's rows may already be in State under a key that is gone,
  so counting them under a new key could count them twice. A new key starts and records the
  moment it started; only rows stamped at or after that moment are counted under it. The log
  itself is left as it is, because the enforcement checks and the local report read it: a
  session's earlier evidence stays visible to them. The cost is that rows written before the
  key started are never sent. This is also what happens the first time the writer runs on a
  machine.
- Log missing, key present: the key's slot in State holds totals from a log that is gone.
  Writing the new, smaller totals under the same key would lose them, so a new key starts with
  a new empty log and the old slot stays in State as it was.

Either way no other writer's slot is touched.

**Writes only when a number changed.** The digest of the last slot written per repository and
day is kept in ``skill-usage.counts.json`` beside the key. An unchanged slot makes no State
call.

**The State write** is the existing backend and nothing else: ``CtoStateStore.read``, then
``CtoStateStore.put`` with the record just read as ``current`` (or ``expect_absent`` when there
was none), which fences the write on that revision and digest. A conflict is read again and
retried, :data:`ATTEMPTS` times at most. The whole State part runs inside
:data:`BUDGET_SECONDS`; past it :func:`record` returns ``slow`` and the hook leaves.

**Retention.** Daily records are kept for the period the operator decides for State, applied
by State's own lifecycle. Until that is decided nothing here deletes a record and no retention
period is claimed. This module has no deletion.

:func:`record` never raises and prints nothing.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
for _path in (str(Path(__file__).resolve().parent), str(_ROOT / "ops" / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import capability_evidence  # noqa: E402

#: The committed switch. Off until l9-state admits the schema and the backend knows the kind.
ENABLED = False

KIND = "capability_utilization_daily"
RECORD_KIND = "capability.utilization.daily"
SCHEMA_REF = "governance/cto-mode/state/schemas/capability-utilization-daily.schema.json"
LABEL = "capability-counts"
MAX_SLOTS = 128
MAX_COUNT = 1_000_000
ATTEMPTS = 3
BUDGET_SECONDS = 4.0
_GIT_TIMEOUT = 2.0

CAPABILITIES = ("vault", "topology", "graph", "skills")
OBLIGATIONS = ("credential_request", "unavailability_claim", "reuse_discovery")
DECISIONS = ("deny", "blocked", "released", "satisfied", "unchecked", "deferred")
READ_SOURCES = ("reader", "transcript")
ROUTER_OUTCOMES = ("routed", "no_route", "disabled", "degraded")
#: Upper bounds in milliseconds; a run at or over the last one is ``ge_1000ms``.
LATENCY_BOUNDS = (100, 250, 500, 1000)
REGISTRY = _ROOT / "ops" / "generated" / "skill-registry.json"

_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_KEY = re.compile(r"^[0-9a-f]{32}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

StoreFactory = Callable[[], Any]


# --------------------------------------------------------------------------- names


def scope(repository: str) -> str:
    return f"l9.capability-utilization/{repository}"


def object_id(day: str) -> str:
    return f"day.{day}"


def key_path() -> Path:
    return capability_evidence.log_path().with_name("skill-usage.key")


def counts_path() -> Path:
    return capability_evidence.log_path().with_name("skill-usage.counts.json")


def timings_path() -> Path:
    override = os.environ.get("L9_HOOK_TIMING_LOG")
    return Path(override) if override else Path.home() / ".l9" / "claude" / "hook-timings.jsonl"


# --------------------------------------------------------------------------- counting


def day_rows(path: Path, days: Iterable[str], since: str = "") -> dict[str, list[dict[str, Any]]]:
    """The rows of ``path`` whose ``ts`` falls on each of ``days`` (UTC). No ``ts``, no day.

    With ``since`` (a UTC stamp of the same form), rows stamped before it are left out.
    """
    found: dict[str, list[dict[str, Any]]] = {day: [] for day in days}
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if not any(day in line for day in found):
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                stamp = row.get("ts") if isinstance(row, dict) else None
                if not isinstance(stamp, str) or stamp[:10] not in found or stamp[10:11] != "T":
                    continue
                if since and stamp[:19] < since[:19]:
                    continue
                found[stamp[:10]].append(row)
    except OSError:
        pass
    return found


def _count(value: object) -> int:
    return min(int(value), MAX_COUNT) if isinstance(value, int) and value > 0 else 0


def _maybe(value: object) -> int | None:
    return None if value is None else _count(value)


def _named(counts: Mapping[str, Any], names: tuple[str, ...]) -> dict[str, int]:
    """``counts`` under ``names``; every other name is added into ``other`` and dropped."""
    out = {name: _count(counts.get(name)) for name in names}
    out["other"] = _count(sum(_count(v) for k, v in counts.items() if k not in names))
    return out


def _report() -> Any:
    """The report's counting, imported only when there is something to count."""
    import capability_utilization_report  # noqa: PLC0415

    return capability_utilization_report


def _latency(timings: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for hook in _report().HOOKS:
        ranges = {f"lt_{bound}ms": 0 for bound in LATENCY_BOUNDS}
        ranges[f"ge_{LATENCY_BOUNDS[-1]}ms"] = 0
        for row in timings:
            elapsed = row.get("elapsed_ms")
            if row.get("hook") != hook or not isinstance(elapsed, int) or isinstance(elapsed, bool):
                continue
            name = next(
                (f"lt_{bound}ms" for bound in LATENCY_BOUNDS if elapsed < bound),
                f"ge_{LATENCY_BOUNDS[-1]}ms",
            )
            ranges[name] = min(ranges[name] + 1, MAX_COUNT)
        out[hook] = ranges
    return out


def slot_for_day(
    usage: list[dict[str, Any]],
    timings: list[dict[str, Any]],
    declared_skills: int | None = None,
) -> dict[str, Any]:
    """One writer's slot from rows that are already those of one UTC day. Numbers only."""
    built = _report().build(usage, timings, declared_skills)
    funnel = built["funnel"]
    enforced: dict[str, dict[str, int]] = {}
    for pair, number in built["enforced"].items():
        obligation, _, decision = str(pair).partition(":")
        bucket = enforced.setdefault(obligation if obligation in OBLIGATIONS else "other", {})
        bucket[decision] = bucket.get(decision, 0) + _count(number)
    return {
        "capabilities": {
            name: {
                "declared": _maybe(funnel[name]["declared"]),
                "recommended": _count(funnel[name]["recommended"]),
                "invoked": _count(funnel[name]["invoked"]),
                "consumed": _maybe(funnel[name]["consumed"]),
                "effective": _count(funnel[name]["effective"]),
            }
            for name in CAPABILITIES
        },
        "enforcement": {
            obligation: _named(enforced.get(obligation, {}), DECISIONS)
            for obligation in (*OBLIGATIONS, "other")
        },
        "organization_reads": _named(built["read_source"], READ_SOURCES),
        "router_outcomes": _named(built["router_outcomes"], ROUTER_OUTCOMES),
        "hook_latency": _latency(timings),
    }


def slot_digest(slot: Mapping[str, Any]) -> str:
    canonical = json.dumps(slot, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- key and log


def _write_whole(path: Path, text: str) -> None:
    partial = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}")
    try:
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(partial, path)
    except OSError:
        partial.unlink(missing_ok=True)
        raise


def _read_key_file() -> tuple[str, str] | None:
    """The key and the moment it started, or ``None`` when the file is absent or malformed."""
    try:
        lines = key_path().read_text(encoding="utf-8").split()
    except OSError:
        return None
    if len(lines) != 2 or not _KEY.fullmatch(lines[0]) or not _STAMP.fullmatch(lines[1]):
        return None
    return lines[0], lines[1]


def _read_key() -> str | None:
    held = _read_key_file()
    return held[0] if held else None


def key_started() -> str:
    """The UTC moment this log's key started; rows before it are not this key's to count."""
    held = _read_key_file()
    return held[1] if held else ""


def writer_key(now: datetime | None = None) -> str | None:
    """This log's writer key, starting a new key and a new log together when one is missing.

    See the module docstring for why each case does what it does. ``None`` when the directory
    cannot be written; nothing is sent then.
    """
    log = capability_evidence.log_path()
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        held = os.open(log.parent, os.O_RDONLY)
    except OSError:
        return None
    try:
        fcntl.flock(held, fcntl.LOCK_EX)
        key = _read_key()
        if key is not None and log.exists():
            return key
        # A new key, started now, and nothing remembered as written under the old one. The
        # log is not moved or emptied: rows before this moment are simply not this key's.
        key = secrets.token_hex(16)
        started = (now or datetime.now(tz=UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with log.open("a", encoding="utf-8"):
            pass
        _write_whole(key_path(), f"{key}\n{started}\n")
        return key
    except OSError:
        return None
    finally:
        os.close(held)


def _load_counts(key: str | None = None) -> dict[str, Any]:
    try:
        raw = json.loads(counts_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    written = raw.get("written")
    mine = isinstance(written, dict) and (key is None or raw.get("key") == key)
    off = raw.get("off")
    return {
        "key": raw.get("key") if key is None else key,
        "written": dict(written) if mine and isinstance(written, dict) else {},
        "off": dict(off) if isinstance(off, dict) else {},
    }


def _save_counts(state: Mapping[str, Any]) -> None:
    try:
        _write_whole(counts_path(), json.dumps(state, sort_keys=True))
    except OSError:
        pass


def _off_today(today: str) -> str:
    """Why State is not to be asked again today, or ``""``."""
    off = _load_counts()["off"]
    return str(off.get("reason") or "refused") if off.get("day") == today else ""


def _remember_off(today: str, reason: str) -> None:
    state = _load_counts()
    state["off"] = {"day": today, "reason": reason[:80]}
    _save_counts(state)


# --------------------------------------------------------------------------- State


def repository_of(workspace: str | None) -> str | None:
    """``owner/name`` of the workspace's git origin, or None."""
    if not workspace:
        return None
    try:
        done = subprocess.run(
            ["git", "-C", workspace, "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    import session_state  # noqa: PLC0415 - only when the writer is on

    name = session_state.repo_name(done.stdout.strip())
    return name if _REPOSITORY.fullmatch(name) and len(name) <= 200 else None


def backend_knows_kind() -> bool:
    import cto_state_backend as backend  # noqa: PLC0415 - only when the writer is on

    return backend.SCHEMAS.get(KIND) == SCHEMA_REF


def _live_store() -> Any:
    import cto_state_backend as backend  # noqa: PLC0415

    tenant = str(os.environ.get(backend.TENANT_ENV) or backend.DEFAULT_TENANT).strip()
    return backend.CtoStateStore(backend.open_live_port(tenant or backend.DEFAULT_TENANT))


def write_day(store: Any, repository: str, day: str, key: str, slot: Mapping[str, Any]) -> str:
    """Replace this writer's slot in the day's record. ``written`` or the reason it was not.

    ``store`` is a ``cto_state_backend.CtoStateStore``. Raises what the store raises.
    """
    for _attempt in range(ATTEMPTS):
        found = store.read(scope(repository), object_id(day))
        payload: dict[str, Any] = {
            "kind": RECORD_KIND,
            "grants_permission": False,
            "repository": repository,
            "day": day,
            "slots": {},
        }
        if found is not None:
            held = found.get("payload")
            slots = held.get("slots") if isinstance(held, dict) else None
            if (
                not isinstance(held, dict)
                or not isinstance(slots, dict)
                or held.get("kind") != RECORD_KIND
                or held.get("repository") != repository
                or held.get("day") != day
            ):
                return "refused:not-a-daily-record"
            payload["slots"] = dict(slots)
        if key not in payload["slots"] and len(payload["slots"]) >= MAX_SLOTS:
            return "refused:record-full"
        payload["slots"][key] = dict(slot)
        outcome = store.put(
            scope(repository),
            object_id(day),
            KIND,
            payload,
            label=LABEL,
            current=found,
            expect_absent=found is None,
        )
        if outcome.status in {"committed", "unchanged"}:
            return "written"
        if outcome.status != "conflict":
            return "refused:" + (",".join(outcome.reason_codes) or str(outcome.status))
    return "conflict"


def _send(
    store_factory: StoreFactory,
    repository: str,
    key: str,
    changed: Mapping[str, Mapping[str, Any]],
    today: str,
    guard: threading.Lock,
    left: threading.Event,
    result: dict[str, str],
) -> None:
    # nosemgrep: l9.baseline.python.broad-except
    try:
        store = store_factory()
        statuses = {
            day: write_day(store, repository, day, key, slot) for day, slot in changed.items()
        }
    except Exception as exc:  # noqa: BLE001 - an observer: any fault is "not written", never raised
        statuses = {day: f"unavailable:{type(exc).__name__}" for day in changed}
    with guard:
        if left.is_set():
            return
        state = _load_counts(key)
        failed = ""
        for day, status in statuses.items():
            if status == "written":
                state["written"][f"{repository}|{day}"] = slot_digest(changed[day])
            elif status != "conflict":
                failed = failed or status
        keep = {(datetime.now(tz=UTC) - timedelta(days=n)).strftime("%Y-%m-%d") for n in range(3)}
        keep.update(changed)
        state["written"] = {
            name: digest for name, digest in state["written"].items() if name[-10:] in keep
        }
        if failed:
            state["off"] = {"day": today, "reason": failed[:80]}
        _save_counts(state)
        if failed:
            result["status"] = "off:" + failed
        elif all(status == "written" for status in statuses.values()):
            result["status"] = "written"
        else:
            result["status"] = "conflict"


def record(
    payload: Mapping[str, Any],
    *,
    store_factory: StoreFactory | None = None,
    now: datetime | None = None,
    budget: float | None = None,
) -> str:
    """Send this writer's counts for today and yesterday when a number changed. Never raises.

    Returns one word for the caller and the tests: ``off`` (the switch, the backend table, or
    a refusal remembered today), ``exempt`` (a subagent or a Program Execution worker),
    ``no-repository``, ``no-key``, ``unchanged``, ``written``, ``conflict`` (tried again at the
    next stop) or ``slow``.
    """
    # nosemgrep: l9.baseline.python.broad-except
    try:
        if not ENABLED:
            return "off"
        if payload.get("agent_id") or capability_evidence.is_pe_worker(dict(payload)):
            return "exempt"
        if not backend_knows_kind():
            return "off:backend-does-not-know-the-kind"
        moment = (now or datetime.now(tz=UTC)).astimezone(UTC)
        today = moment.strftime("%Y-%m-%d")
        reason = _off_today(today)
        if reason:
            return "off:" + reason
        repository = repository_of(str(payload.get("cwd") or ""))
        if repository is None:
            return "no-repository"
        key = writer_key(moment)
        if key is None:
            return "no-key"
        since = key_started()
        days = ((moment - timedelta(days=1)).strftime("%Y-%m-%d"), today)
        usage = day_rows(capability_evidence.log_path(), days, since)
        timings = day_rows(timings_path(), days, since)
        declared = _report().declared_skill_count(REGISTRY)
        written = _load_counts(key)["written"]
        changed: dict[str, dict[str, Any]] = {}
        for day in days:
            if not usage[day] and not timings[day]:
                continue
            slot = slot_for_day(usage[day], timings[day], declared)
            if written.get(f"{repository}|{day}") != slot_digest(slot):
                changed[day] = slot
        if not changed:
            return "unchanged"
        guard, left, result = threading.Lock(), threading.Event(), {"status": "slow"}
        worker = threading.Thread(
            target=_send,
            args=(
                store_factory or _live_store,
                repository,
                key,
                changed,
                today,
                guard,
                left,
                result,
            ),
            name="l9-capability-counts",
            daemon=True,
        )
        worker.start()
        worker.join(BUDGET_SECONDS if budget is None else budget)
        with guard:
            if result["status"] == "slow":
                left.set()
                _remember_off(today, "slow")
            return result["status"]
    except Exception:  # noqa: BLE001 - an observer never fails a stop
        return "error"


__all__ = [
    "ENABLED",
    "KIND",
    "SCHEMA_REF",
    "day_rows",
    "key_started",
    "record",
    "repository_of",
    "slot_digest",
    "slot_for_day",
    "write_day",
    "writer_key",
]
