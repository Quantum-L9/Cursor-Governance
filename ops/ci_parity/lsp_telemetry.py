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
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Protocol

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


def deliver(lsp: Lsp, loaded: manifest.Manifest) -> dict[str, Any]:
    """Drain one batch of the spool; returns the record. Never raises for a fault."""
    with (loaded.install_root / ".lsp-telemetry.lock").open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return {"status": "busy"}
        record: dict[str, Any] = {"attempted_at": int(time.time())}
        try:
            record["queued"] = int(lsp.contracts("telemetry-health")["queued_event_count"])
            record["status"] = _send(lsp) if record["queued"] else "empty"
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            record["status"] = f"failed:{type(exc).__name__}"
        path = loaded.install_root / RECORD
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(path)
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
