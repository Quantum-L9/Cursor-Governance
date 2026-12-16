"""Snapshot store: validate, publish atomically, keep last-good, keep history (ADR-0058).

Layout under the state root (default ``<repo>/.l9/command-center``, override with
``L9_COMMAND_CENTER_STATE``):

* ``snapshots/<UTC stamp>-<window>-<digest12>.json`` — immutable, timestamped;
* ``current-<window>.json`` — pointer to the last valid snapshot for that window;
* ``refresh-status.json`` — the last attempt's outcome, success or failure.

Publication order is the guarantee: a candidate is schema-validated and its digest
recomputed in memory, written to a temporary file in the same directory, fsynced,
re-read and re-verified from disk, then ``os.replace``-d into place; only then is
the pointer replaced the same way. A failure at any step leaves the previous
pointer and snapshot untouched and records the failure in ``refresh-status.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema

REPO = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO / "schemas" / "command-center" / "l9.command-center-snapshot.v1.schema.json"
SCHEMA_ID = "l9.command-center-snapshot.v1"
DERIVATION_VERSION = "1.0.0"
RETENTION_DAYS = 35
STALE_AFTER = {"today": timedelta(hours=26), "7d": timedelta(days=2), "30d": timedelta(days=3)}


class SnapshotError(Exception):
    pass


def state_root() -> Path:
    return Path(os.environ.get("L9_COMMAND_CENTER_STATE") or REPO / ".l9" / "command-center")


def canonical(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def compute_digest(snapshot: dict[str, Any]) -> str:
    """sha256 over everything but the digest and the build time (identity excludes build time)."""
    body = {k: v for k, v in snapshot.items() if k not in ("digest", "generated_at")}
    return "sha256:" + hashlib.sha256(canonical(body)).hexdigest()


def _schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate(snapshot: dict[str, Any]) -> None:
    try:
        jsonschema.validate(snapshot, _schema())
    except jsonschema.ValidationError as exc:
        raise SnapshotError(f"schema: {exc.message} at {list(exc.absolute_path)}") from exc
    if snapshot.get("digest") != compute_digest(snapshot):
        raise SnapshotError("digest does not match content")
    for view, observations in snapshot["views"].items():
        for obs in observations:
            if obs["state"] in ("unavailable", "not_applicable") and obs.get("value") is not None:
                raise SnapshotError(f"{view}/{obs['metric_id']}: {obs['state']} carries a value")
            coverage = obs.get("coverage")
            if obs["state"] == "available" and coverage and not coverage.get("complete"):
                raise SnapshotError(
                    f"{view}/{obs['metric_id']}: available with incomplete coverage"
                )


def seal(snapshot: dict[str, Any]) -> dict[str, Any]:
    snapshot = dict(snapshot)
    snapshot["digest"] = compute_digest(snapshot)
    return snapshot


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    dir_fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def publish(snapshot: dict[str, Any], root: Path | None = None) -> Path:
    """Validate, write and verify a sealed snapshot, then advance its window pointer."""
    root = root or state_root()
    validate(snapshot)
    window = snapshot["window"]["kind"]
    stamp = snapshot["generated_at"].replace(":", "").replace("-", "")
    target = root / "snapshots" / f"{stamp}-{window}-{snapshot['digest'][7:19]}.json"
    _atomic_write(target, canonical(snapshot))
    reread = json.loads(target.read_text(encoding="utf-8"))
    validate(reread)
    pointer = {
        "snapshot": target.relative_to(root).as_posix(),
        "digest": snapshot["digest"],
        "generated_at": snapshot["generated_at"],
        "window": window,
    }
    _atomic_write(root / f"current-{window}.json", canonical(pointer))
    return target


def record_status(
    outcome: str,
    detail: str,
    window: str,
    root: Path | None = None,
    at: str | None = None,
    **extra: Any,
) -> None:
    """Record the last refresh attempt for ``window`` (atomic; never touches snapshots)."""
    root = root or state_root()
    path = root / "refresh-status.json"
    try:
        status = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        status = {}
    status[window] = {
        "outcome": outcome,
        "detail": detail[:2000],
        "attempted_at": at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **extra,
    }
    _atomic_write(path, canonical(status))


def load_current(window: str, root: Path | None = None) -> dict[str, Any] | None:
    """The last valid snapshot for ``window``, re-verified; ``None`` if there is none."""
    root = root or state_root()
    try:
        pointer = json.loads((root / f"current-{window}.json").read_text(encoding="utf-8"))
        snapshot = json.loads((root / pointer["snapshot"]).read_text(encoding="utf-8"))
        validate(snapshot)
    except (OSError, json.JSONDecodeError, KeyError, SnapshotError):
        return None
    return snapshot


def freshness(
    snapshot: dict[str, Any], root: Path | None = None, now: datetime | None = None
) -> dict[str, Any]:
    """Whether the served snapshot is stale: too old, or a later refresh failed."""
    root = root or state_root()
    window = snapshot["window"]["kind"]
    generated = datetime.fromisoformat(snapshot["generated_at"].replace("Z", "+00:00"))
    age = (now or datetime.now(UTC)) - generated
    reasons = []
    if age > STALE_AFTER.get(window, timedelta(hours=26)):
        reasons.append(f"snapshot is {age.total_seconds() / 3600:.1f} h old")
    try:
        status = (
            json.loads((root / "refresh-status.json").read_text(encoding="utf-8")).get(window) or {}
        )
    except (OSError, json.JSONDecodeError):
        status = {}
    if (
        status.get("outcome") == "failed"
        and status.get("attempted_at", "") > snapshot["generated_at"]
    ):
        reasons.append(
            f"refresh failed at {status['attempted_at']}: {status.get('detail', '')[:200]}"
        )
    return {
        "stale": bool(reasons),
        "reasons": reasons,
        "age_hours": round(age.total_seconds() / 3600, 2),
    }


def history(window: str, root: Path | None = None) -> list[dict[str, Any]]:
    root = root or state_root()
    rows = []
    for path in sorted((root / "snapshots").glob(f"*-{window}-*.json")):
        rows.append({"path": path.relative_to(root).as_posix(), "name": path.name})
    return rows


def prune(
    root: Path | None = None, now: datetime | None = None, keep_days: int = RETENTION_DAYS
) -> list[str]:
    """Drop snapshots older than ``keep_days`` that no pointer references."""
    root = root or state_root()
    cutoff = (now or datetime.now(UTC)) - timedelta(days=keep_days)
    referenced = set()
    for pointer in root.glob("current-*.json"):
        try:
            referenced.add(json.loads(pointer.read_text(encoding="utf-8"))["snapshot"])
        except (OSError, json.JSONDecodeError, KeyError):
            continue
    removed = []
    for path in (root / "snapshots").glob("*.json"):
        rel = path.relative_to(root).as_posix()
        try:
            stamp = datetime.strptime(path.name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
        except ValueError:
            continue
        if stamp < cutoff and rel not in referenced:
            path.unlink()
            removed.append(rel)
    return sorted(removed)


def comparison(snapshot: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    """Interval metrics against the nearest earlier snapshots >=1 and >=7 days older."""
    root = root or state_root()
    window = snapshot["window"]["kind"]
    generated = datetime.fromisoformat(snapshot["generated_at"].replace("Z", "+00:00"))
    earlier: list[tuple[datetime, dict[str, Any]]] = []
    for row in history(window, root):
        try:
            old = json.loads((root / row["path"]).read_text(encoding="utf-8"))
            validate(old)
        except (OSError, json.JSONDecodeError, SnapshotError):
            continue
        when = datetime.fromisoformat(old["generated_at"].replace("Z", "+00:00"))
        if when < generated:
            earlier.append((when, old))
    out: dict[str, Any] = {}
    for label, delta in (("previous_day", timedelta(days=1)), ("previous_week", timedelta(days=7))):
        candidates = [(w, s) for w, s in earlier if generated - w >= delta]
        if not candidates:
            out[label] = {
                "state": "unavailable",
                "reason": f"no valid snapshot at least {delta.days} day(s) older",
            }
            continue
        when, old = max(candidates, key=lambda pair: pair[0])
        out[label] = {
            "state": "available",
            "digest": old["digest"],
            "generated_at": old["generated_at"],
            "window": old["window"],
            "metrics": {
                obs["metric_id"]: {"state": obs["state"], "value": obs.get("value")}
                for view in old["views"].values()
                for obs in view
                if obs["measure_kind"] == "interval" and isinstance(obs.get("value"), int | float)
            },
        }
    return out
