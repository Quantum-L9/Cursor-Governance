"""Snapshot store: validate, publish atomically, keep last-good, keep history (ADR-0062).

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

from ops.command_center.window import iso, make_window

REPO = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO / "schemas" / "command-center" / "l9.command-center-snapshot.v1.schema.json"
SCHEMA_ID = "l9.command-center-snapshot.v1"
DERIVATION_VERSION = "1.0.0"
RETENTION_DAYS = 35
HOURLY_RETENTION = timedelta(hours=48)
STALE_AFTER = {
    "1h": timedelta(minutes=130),
    "today": timedelta(hours=26),
    "7d": timedelta(days=2),
    "30d": timedelta(days=3),
}
# How far behind the current window a snapshot's window may be before it is
# superseded. An hourly snapshot is allowed the one hour its refresh needs.
SUPERSEDED_GRACE = {"1h": timedelta(hours=1)}
COMPARISONS = {
    "1h": (("previous_hour", timedelta(hours=1)), ("previous_day", timedelta(days=1))),
}
DEFAULT_COMPARISONS = (("previous_day", timedelta(days=1)), ("previous_week", timedelta(days=7)))


class SnapshotError(Exception):
    pass


def state_root() -> Path:
    return Path(os.environ.get("L9_COMMAND_CENTER_STATE") or REPO / ".l9" / "command-center")


def canonical(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def compute_digest(snapshot: dict[str, Any]) -> str:
    """Content identity: sha256 over the content, excluding the build time and both digests."""
    body = {k: v for k, v in snapshot.items() if k not in ("digest", "generated_at", "integrity")}
    return "sha256:" + hashlib.sha256(canonical(body)).hexdigest()


def compute_integrity(snapshot: dict[str, Any]) -> str:
    """Envelope integrity: sha256 over everything except itself, ``generated_at`` included.

    ``digest`` stays a deterministic content identity; ``integrity`` protects the
    freshness-critical metadata, so editing ``generated_at`` (and with it the stale
    decision) invalidates the snapshot.
    """
    body = {k: v for k, v in snapshot.items() if k != "integrity"}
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
    if snapshot.get("integrity") != compute_integrity(snapshot):
        raise SnapshotError("integrity does not match envelope (generated_at or digest altered)")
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
    snapshot = {k: v for k, v in snapshot.items() if k not in ("digest", "integrity")}
    snapshot["digest"] = compute_digest(snapshot)
    snapshot["integrity"] = compute_integrity(snapshot)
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
    _atomic_write(root / WINDOW_FILES[window][0], canonical(pointer))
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


# The only window names that may form a file name. A caller's string is mapped to
# one of these constants and never interpolated into a path itself.
WINDOW_FILES = {
    "1h": ("current-1h.json", "-1h-"),
    "today": ("current-today.json", "-today-"),
    "7d": ("current-7d.json", "-7d-"),
    "30d": ("current-30d.json", "-30d-"),
}


def _contained(root: Path, relative: str) -> Path | None:
    """Resolve a pointer's snapshot path, refusing anything outside ``root/snapshots``."""
    snapshots = (root / "snapshots").resolve()
    candidate = (root / relative).resolve()
    return candidate if candidate.is_relative_to(snapshots) else None


def load_current(window: str, root: Path | None = None) -> dict[str, Any] | None:
    """The last valid snapshot for ``window``, re-verified; ``None`` if there is none."""
    root = root or state_root()
    names = WINDOW_FILES.get(window)
    if names is None:
        return None
    pointer_name, _ = names
    try:
        pointer = json.loads((root / pointer_name).read_text(encoding="utf-8"))
        target = _contained(root, str(pointer["snapshot"]))
        if target is None:
            raise SnapshotError("pointer names a path outside the snapshot store")
        snapshot = json.loads(target.read_text(encoding="utf-8"))
        validate(snapshot)
        if (
            pointer.get("digest") != snapshot["digest"]
            or pointer.get("generated_at") != snapshot["generated_at"]
            or snapshot["window"]["kind"] != window
        ):
            raise SnapshotError("pointer does not match the snapshot it names")
    except (OSError, json.JSONDecodeError, KeyError, TypeError, SnapshotError):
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
    # A newer reporting window may have closed while this snapshot is still
    # young: at the cutoff it reports yesterday's window, not the current one.
    try:
        current_end = iso(make_window(window, now).end - SUPERSEDED_GRACE.get(window, timedelta()))
        reported = snapshot["window"]
        if reported["end_utc"] < current_end:
            reasons.append(
                f"window superseded: reports {reported['start_utc']} → {reported['end_utc']}; "
                f"current window ends {current_end}"
            )
    except (ValueError, KeyError):
        pass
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
    names = WINDOW_FILES.get(window)
    if names is None:
        return []
    _, infix = names
    rows = []
    for path in sorted((root / "snapshots").glob(f"*{infix}*.json")):
        rows.append({"path": path.relative_to(root).as_posix(), "name": path.name})
    return rows


def prune(
    root: Path | None = None, now: datetime | None = None, keep_days: int = RETENTION_DAYS
) -> list[str]:
    """Drop snapshots older than ``keep_days`` that no pointer references."""
    root = root or state_root()
    moment = now or datetime.now(UTC)
    cutoff = moment - timedelta(days=keep_days)
    hourly_cutoff = moment - HOURLY_RETENTION
    hourly_infix = WINDOW_FILES["1h"][1]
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
        limit = hourly_cutoff if hourly_infix in path.name else cutoff
        if stamp < limit and rel not in referenced:
            path.unlink()
            removed.append(rel)
    return sorted(removed)


def observed_population(snapshot: dict[str, Any]) -> list[str]:
    """Repositories whose metadata was read: the population every count is over."""
    repos = (snapshot.get("collection") or {}).get("repositories") or {}
    return sorted(
        repo
        for repo, sections in repos.items()
        if (sections.get("meta") or {}).get("outcome") == "ok"
    )


def _metric_index(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        obs["metric_id"]: obs
        for view in snapshot["views"].values()
        for obs in view
        if obs["measure_kind"] == "interval"
    }


def _span(window: dict[str, Any]) -> float:
    start = datetime.fromisoformat(window["start_utc"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(window["end_utc"].replace("Z", "+00:00"))
    return (end - start).total_seconds()


def comparison(snapshot: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    """Interval metrics against the nearest earlier snapshots >=1 and >=7 days older.

    A pair is ``comparable`` only when both observations are measured, cover the same
    observed repository population with the same coverage, and span intervals of equal
    length. Otherwise the reason is given and no change is implied.
    """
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
    now_metrics = _metric_index(snapshot)
    now_population = observed_population(snapshot)
    out: dict[str, Any] = {}
    for label, delta in COMPARISONS.get(window, DEFAULT_COMPARISONS):
        candidates = [(w, s) for w, s in earlier if generated - w >= delta]
        if not candidates:
            span = f"{delta.days} day(s)" if delta.days else f"{delta.seconds // 3600} hour(s)"
            out[label] = {
                "state": "unavailable",
                "reason": f"no valid snapshot at least {span} older",
            }
            continue
        _when, old = max(candidates, key=lambda pair: pair[0])
        old_population = observed_population(old)
        same_population = old_population == now_population
        same_span = _span(old["window"]) == _span(snapshot["window"])
        metrics: dict[str, Any] = {}
        for metric_id, before in _metric_index(old).items():
            after = now_metrics.get(metric_id)
            reasons = []
            if after is None:
                reasons.append("metric absent now")
            else:
                for side, obs in (("earlier", before), ("now", after)):
                    if obs["state"] not in ("available", "partial") or not isinstance(
                        obs.get("value"), int | float
                    ):
                        reasons.append(f"{side} value is {obs['state']}")
                cov_before, cov_after = before.get("coverage") or {}, after.get("coverage") or {}
                key = ("scope_declared", "scope_observed", "complete")
                if {k: cov_before.get(k) for k in key} != {k: cov_after.get(k) for k in key}:
                    reasons.append("coverage differs")
            if not same_population:
                reasons.append("observed repository population differs")
            if not same_span:
                reasons.append("interval length differs")
            metrics[metric_id] = {
                "earlier": {
                    "state": before["state"],
                    "value": before.get("value"),
                    "coverage": before.get("coverage"),
                },
                "comparable": not reasons,
                "reasons": reasons,
            }
        out[label] = {
            "state": "available",
            "digest": old["digest"],
            "generated_at": old["generated_at"],
            "window": old["window"],
            "population": {
                "same": same_population,
                "earlier_count": len(old_population),
                "now_count": len(now_population),
                "only_earlier": sorted(set(old_population) - set(now_population)),
                "only_now": sorted(set(now_population) - set(old_population)),
            },
            "metrics": metrics,
        }
    return out
