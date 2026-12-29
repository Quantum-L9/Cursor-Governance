"""Consent and delivery for what the L9 CI Debt LSP's defense pack prevented.

Wiring only. The LSP decides what an event may carry, spools it and sends it
(``l9-debt-lsp-contracts`` ``telemetry-policy-apply``, ``telemetry-health`` and
``telemetry-deliver``). This module decides when; ``defense_pack.py`` calls it.

* **Consent follows a published pack.** The organization's policy is
  ``ops/config/ci-debt-lsp-telemetry-policy.json`` (founder decision D4 of
  CI-INTELLIGENCE-LOOP-CONVERGENCE-01, 2026-12-22: organization-controlled, on
  every supported surface). It is applied only while the active pack is one
  ``defense_pack.py`` installed from a ``defense-v*`` release, and withdrawn when
  that stops being true or the policy is turned off. The server reports every
  diagnostic it publishes, with or without a pack, and an event naming no
  published pack can never become an outcome: it would only pollute an
  append-only corpus.
* **The bearer** is ``L9_INTELLIGENCE_INGRESS_TOKEN``. ``ops/secrets/
  capability_exec.py`` binds it in process and gives it to the delivery command
  alone. While it is unbound nothing is sent and the events stay queued: the
  ingress answers 401 without it, and the LSP discards a batch that is refused.
* **Nothing waits.** Delivery runs in a detached worker, at most once every
  ``DELIVER_EVERY`` seconds, and binds the bearer only when events are queued.
  The worker looks once more an interval later (``linger``): an event spooled
  behind the throttle is otherwise sent only if another edit follows it.
* **A loss is counted.** A hosted container is discarded with its spool. The
  session's end sends what is left (``finish``), and what is still unsent is
  kept as one line in the session's own l9-state record: a count and a status,
  never an event. It is withdrawn when the events go out.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import IO, Any, Protocol

HERE = Path(__file__).resolve().parent
GOV = HERE.parents[1]
for _path in (HERE, GOV / "ops" / "secrets"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import capability_exec  # noqa: E402
import manifest  # noqa: E402

POLICY = GOV / "ops" / "config" / "ci-debt-lsp-telemetry-policy.json"
EXEC_ENTRY = "ci-debt-lsp-telemetry"
CONTRACTS = "l9-debt-lsp-contracts"
RECORD = "lsp-telemetry.json"
#: What ``defense-pack.json`` records once consent was withdrawn on a machine.
WITHDRAWN = "withdrawn"
DELIVER_EVERY = 120
#: Failed attempts in a row after which a lingering worker leaves; the next edit,
#: SessionStart or SessionEnd tries again.
MAX_FAILURES = 3
#: Batches (100 events each, the LSP's own limit) one session end may send.
MAX_BATCHES = 10
#: How long a session's end waits for a worker that is sending right now.
END_WAIT = 10.0
SESSION_STATE = GOV / "ops" / "autonomy" / "session_state.py"
NOTE_TIMEOUT = 45


class Lsp(Protocol):
    """The part of ``defense_pack.Lsp`` this module uses."""

    bin: Path
    state_root: Path
    contracts: Callable[..., dict[str, Any]]


# --- consent ------------------------------------------------------------------


def published(record: Mapping[str, Any]) -> bool:
    """Whether the active pack is the one installed here from a release."""
    pack = record.get("pack_id")
    return bool(pack) and record.get("active_pack") == pack


def granted(record: Mapping[str, Any]) -> bool:
    return record.get("telemetry") not in (None, WITHDRAWN)


def reconcile(lsp: Lsp, record: Mapping[str, Any]) -> str | None:
    """Make consent follow the pack; returns what is applied, for the record.

    A change someone makes on this machine afterwards stands until the
    organization's policy or the installed pack changes, as a rollback does.
    """
    applied = record.get("telemetry")
    policy: dict[str, Any] = json.loads(POLICY.read_text(encoding="utf-8"))
    if published(record) and policy["mode"] != "disabled":
        wanted = hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
    elif applied is None:
        return None  # never applied here: leave no telemetry footprint
    else:
        wanted = WITHDRAWN
        policy.update(
            mode="disabled",
            consent="organization_disabled",
            endpoint=None,
            endpoint_allowlist=[],
        )
    if applied == wanted:
        return wanted
    with tempfile.TemporaryDirectory(prefix="l9-lsp-telemetry-") as tmp:
        source = Path(tmp) / "policy.json"
        source.write_text(json.dumps(policy), encoding="utf-8")
        lsp.contracts("telemetry-policy-apply", "--source", str(source))
    return wanted


# --- delivery -----------------------------------------------------------------


def read_record(loaded: manifest.Manifest) -> dict[str, Any]:
    try:
        data = json.loads((loaded.install_root / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def due(loaded: manifest.Manifest, pack_record: Mapping[str, Any]) -> bool:
    """Whether a worker should look at the spool now. Reads two small files."""
    if not granted(pack_record):
        return False
    attempted = read_record(loaded).get("attempted_at")
    return (
        not isinstance(attempted, int | float) or not 0 <= time.time() - attempted < DELIVER_EVERY
    )


def _send(lsp: Lsp) -> str:
    cwd = capability_exec.CACHE_ROOT
    cwd.mkdir(parents=True, exist_ok=True)
    plan = capability_exec.plan(
        EXEC_ENTRY,
        {"contracts": str(lsp.bin / CONTRACTS), "state_root": str(lsp.state_root)},
        str(cwd),
        capability_exec.load_registry(),
    )
    result = capability_exec.execute(plan)
    if result.status != "ok":
        return result.status
    return str(json.loads(result.stdout)["last_delivery_status"])


def _write_record(loaded: manifest.Manifest, record: Mapping[str, Any]) -> None:
    path = loaded.install_root / RECORD
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def _locked(handle: IO[str], wait: float) -> bool:
    deadline = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.1)


def deliver(lsp: Lsp, loaded: manifest.Manifest, *, wait: float = 0.0) -> dict[str, Any]:
    """Drain one batch of the spool; returns the record. Never raises for a fault.

    ``undelivered`` and ``refused`` are the LSP's own counts after the attempt;
    they are absent when it could not be asked, which is unknown, not zero.
    """
    with (loaded.install_root / ".lsp-telemetry.lock").open("w") as handle:
        if not _locked(handle, wait):
            return {"status": "busy"}
        record: dict[str, Any] = {"attempted_at": int(time.time())}
        told = read_record(loaded).get("told")
        if told:
            record["told"] = told
        try:
            health = lsp.contracts("telemetry-health")
            record["queued"] = int(health["queued_event_count"])
            record["status"] = _send(lsp) if record["queued"] else "empty"
            if record["queued"]:
                health = lsp.contracts("telemetry-health")
            record["undelivered"] = int(health["queued_event_count"])
            record["refused"] = int(health.get("dead_letter_count") or 0)
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            record["status"] = f"failed:{type(exc).__name__}"
        _write_record(loaded, record)
    return record


def _delivered(record: Mapping[str, Any]) -> bool:
    status = str(record.get("status") or "")
    return status == "empty" or status.startswith("succeeded:")


def linger(lsp: Lsp, loaded: manifest.Manifest) -> dict[str, Any]:
    """Deliver, then look again every interval until nothing new was spooled."""
    failures = 0
    while True:
        # Counted at once: the container may be gone before the next look.
        record = settle(deliver(lsp, loaded), loaded)
        if record["status"] in ("busy", "delivery_disabled"):
            return record
        failures = 0 if _delivered(record) else failures + 1
        if failures >= MAX_FAILURES:
            return record
        time.sleep(DELIVER_EVERY)
        try:
            if not int(lsp.contracts("telemetry-health")["queued_event_count"]):
                record["undelivered"] = 0
                return settle(record, loaded)
        except (RuntimeError, OSError, ValueError, KeyError, TypeError):
            continue  # the next attempt records the fault and counts it


def finish(lsp: Lsp, loaded: manifest.Manifest) -> dict[str, Any]:
    """The session is ending: send every batch now, and count what is left."""
    record: dict[str, Any] = {}
    for _ in range(MAX_BATCHES):
        record = deliver(lsp, loaded, wait=END_WAIT)
        if not str(record["status"]).startswith("succeeded:") or not record.get("undelivered"):
            break
    return settle(record, loaded)


# --- what was not delivered ---------------------------------------------------


def loss(record: Mapping[str, Any]) -> str:
    """One line counting what did not reach the ingress, else nothing."""
    status = str(record.get("status") or "")
    if status in ("", "off", "busy", "delivery_disabled"):
        return ""
    waiting, refused = record.get("undelivered"), record.get("refused") or 0
    parts = []
    if waiting is None:
        parts.append(f"unknown number of events undelivered ({status})")
    elif waiting:
        parts.append(f"{waiting} event(s) undelivered ({status})")
    if parts:
        parts.append("lost if this container is discarded")
    if refused:
        parts.append(f"{refused} refused by the ingress and lost")
    return "CI Debt telemetry: " + "; ".join(parts) if parts else ""


def _note(session: str, new: str, old: str) -> bool:
    """Put ``new`` in the session's State record in place of ``old``."""
    adding = ["--hold", new] if new else []
    attempts = [[*adding, "--done", old], adding] if old else [adding]
    for change in filter(None, attempts):
        argv = [sys.executable, str(SESSION_STATE), "note", "--session", session, *change]
        try:
            proc = subprocess.run(
                argv, capture_output=True, text=True, timeout=NOTE_TIMEOUT, check=False
            )
        except (OSError, subprocess.SubprocessError):
            return False
        if proc.returncode == 0:
            return True
    return False


def settle(record: dict[str, Any], loaded: manifest.Manifest) -> dict[str, Any]:
    """Make the session's State record say what is undelivered now, and only that."""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    told = record.get("told") or {}
    old = str(told.get("line") or "") if told.get("session") == session else ""
    new = loss(record)
    if record.get("status") == "busy" or not session or new == old:
        return record
    if _note(session, new, old):
        record["told"] = {"session": session, "line": new}
        _write_record(loaded, record)
    return record


def describe(record: Mapping[str, Any]) -> str:
    """One line when the last delivery needs attention, else nothing.

    ``delivery_disabled`` is someone's own choice on this machine, not a fault.
    """
    status = str(record.get("status") or "")
    quiet = ("", "off", "busy", "empty", "queue_empty", "delivery_disabled")
    if status in quiet or status.startswith("succeeded:"):
        return ""
    if status.startswith("dead_lettered:"):
        return f"lsp-telemetry: WARN the ingress refused a batch ({status}); it was set aside"
    return f"lsp-telemetry: WARN last delivery {status}; the events stay queued"
