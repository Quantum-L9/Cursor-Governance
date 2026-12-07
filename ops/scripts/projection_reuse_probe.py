#!/usr/bin/env python3
"""Measure projection reuse across the CTO, architect and planner modes (lane W4-DOG).

Read-only. For every bundle a mode selects it records the lock's authority revision, the
composition digest and the producer revision; times each verifier invocation once per mode
with ``time.monotonic``; counts how often the same ``composition_digest`` is verified across
modes; and reports the reused/affected partition between each bundle's lock revision and the
current authority main (``verify_canonical_binding.selection_partition``).

It adds no cache and changes no mode: the verifier it times is the one
``projection_mode.evaluate`` runs (``run_verifier``). Output (schema
``l9.projection-reuse-probe/v1``) is printed, never written; every non-timing field is
deterministic for a fixed repository and authority, and the timing fields live under the
single key ``timing``. Temporary files the verifiers create land in one temporary directory
the probe removes. The report is evidence only: ``grants_permission`` is always false.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
SCHEMA = "l9.projection-reuse-probe/v1"
MODES = ("cto", "architect", "planner")
VERIFIER = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"

Verify = Callable[[Path, Path | None], dict[str, Any]]
Partition = Callable[[Path, str, dict[str, Any], dict[str, Any]], dict[str, Any]]


def _projection_mode() -> Any:
    autonomy = str(REPO / "ops" / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    import projection_mode  # noqa: PLC0415

    return projection_mode


def _verifier_module() -> Any:
    spec = importlib.util.spec_from_file_location("projection_reuse_probe_verifier", VERIFIER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def default_partition(
    root: Path, revision: str, lock: dict[str, Any], binding: dict[str, Any]
) -> dict[str, Any]:
    return _verifier_module().selection_partition(root, revision, lock, binding)


def authority_main(root: Path | None) -> str | None:
    if root is None:
        return None
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "-q", "refs/remotes/origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() or None


@contextmanager
def _contained_tempdir() -> Iterator[Path]:
    """Route every temporary file (in-process and in child processes) into one removed dir."""
    saved_env = {k: os.environ.get(k) for k in ("TMPDIR", "PYTHONDONTWRITEBYTECODE")}
    saved_tempdir, saved_bytecode = tempfile.tempdir, sys.dont_write_bytecode
    with tempfile.TemporaryDirectory(prefix="l9-reuse-probe-") as holder:
        os.environ["TMPDIR"] = holder
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        tempfile.tempdir = holder
        sys.dont_write_bytecode = True
        try:
            yield Path(holder)
        finally:
            tempfile.tempdir, sys.dont_write_bytecode = saved_tempdir, saved_bytecode
            for key, value in saved_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def _selection(repo: Path, mode: str) -> list[dict[str, Any]]:
    doc = yaml.safe_load((repo / f"governance/{mode}-mode/MODE.yaml").read_text("utf-8"))
    return list((doc.get("selection") or {}).get("projections") or [])


def _bundle(repo: Path, binding: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    spec = binding["input"]["bundle"]
    lock_path = Path(spec["path"]) / spec.get("lock", "bundle.lock.json")
    return str(lock_path), json.loads((repo / lock_path).read_text("utf-8"))


def probe(
    repo: Path = REPO,
    authority_root: Path | None = None,
    *,
    verify: Verify | None = None,
    partition: Partition | None = None,
    main_revision: str | None = None,
    modes: tuple[str, ...] = MODES,
) -> dict[str, Any]:
    """The probe report. *verify*/*partition*/*main_revision* default to the live mechanisms."""
    with _contained_tempdir():
        if verify is None:
            verify = _projection_mode().run_verifier
        if partition is None:
            partition = default_partition
        if main_revision is None:
            main_revision = authority_main(authority_root)
        mode_reports: dict[str, Any] = {}
        timing: dict[str, Any] = {}
        bundles: dict[str, dict[str, Any]] = {}
        digests: dict[str, dict[str, Any]] = {}
        for mode in modes:
            records, verifier_times = [], {}
            started = time.monotonic()
            for entry in _selection(repo, mode):
                binding_path = repo / entry["binding"]
                t0 = time.monotonic()
                result = verify(binding_path, authority_root)
                verifier_times[entry["ref"]] = time.monotonic() - t0
                binding = yaml.safe_load(binding_path.read_text("utf-8"))
                lock_rel, lock = _bundle(repo, binding)
                composition = (lock.get("composed") or {}).get("composition_digest")
                records.append(
                    {
                        "ref": entry["ref"],
                        "composition_digest": composition,
                        "status": result.get("status"),
                        "reason": result.get("reason"),
                    }
                )
                seen = digests.setdefault(
                    str(composition), {"ref": entry["ref"], "verifications": 0, "modes": []}
                )
                seen["verifications"] += 1
                seen["modes"].append(mode)
                if entry["ref"] not in bundles:
                    bundles[entry["ref"]] = {
                        "binding": entry["binding"],
                        "lock": lock_rel,
                        "lock_authority_revision": (lock.get("authority") or {}).get("revision"),
                        "composition_digest": composition,
                        "producer_revision": (lock.get("producer") or {}).get("revision"),
                        "producer_version": (lock.get("producer") or {}).get("version"),
                        "partition": _partition(
                            partition, authority_root, main_revision, lock, binding
                        ),
                    }
            timing[mode] = {
                "wall_seconds": time.monotonic() - started,
                "verifier_seconds": verifier_times,
            }
            mode_reports[mode] = {"verifications": len(records), "selection": records}
        for seen in digests.values():
            seen["repeated"] = seen["verifications"] - 1
        total = sum(s["verifications"] for s in digests.values())
        return {
            "schema": SCHEMA,
            "grants_permission": False,
            "authority_main_revision": main_revision,
            "modes": mode_reports,
            "bundles": dict(sorted(bundles.items())),
            "repeated_verification": {
                "by_composition_digest": dict(sorted(digests.items())),
                "total_verifications": total,
                "distinct_compositions": len(digests),
                "repeated_verifications": total - len(digests),
            },
            "timing": {"clock": "time.monotonic", "unit": "seconds", "modes": timing},
        }


def _partition(
    partition: Partition,
    root: Path | None,
    revision: str | None,
    lock: dict[str, Any],
    binding: dict[str, Any],
) -> dict[str, Any]:
    if root is None or revision is None:
        return {"status": "UNKNOWN", "reason": "AUTHORITY_MAIN_UNRESOLVED"}
    try:
        return partition(root, revision, lock, binding)
    except Exception as exc:  # an unreadable partition is reported, never guessed
        return {"status": "UNKNOWN", "reason": type(exc).__name__, "detail": str(exc)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--authority-root", type=Path, default=None)
    args = parser.parse_args(argv)
    root = _projection_mode().resolve_authority(args.authority_root, REPO)
    report = probe(REPO, root)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
