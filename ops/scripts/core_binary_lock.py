#!/usr/bin/env python3
"""Install gh and gitleaks from Core's integrity-verified binary locks, fail closed.

Core owns the shared CI toolchain pins (``Quantum-L9/l9-ci-core`` #438,
``.github/actions/install-consumer-ci/locks/<tool>-<version>.json``, schema
``l9.binary-lock/v1``). Cursor-Governance vendors those files byte for byte under
``ops/config/vendor/l9-ci-core/binary-locks/`` and records their Core commit and sha256 in
``ops/config/core-binary-locks.source.json``. This module is the only reader: the shared
bootstrap, the cloud setup path, the PR security gate and the PEC container all take the
version from here, so no second gh or gitleaks pin exists in this repository.

Fail closed, at every step:

* the vendored lock must hash to its source record, carry ``l9.binary-lock/v1`` and name the
  version its file name declares;
* the release asset must hash to the lock's sha256 for this platform. A mismatching asset is
  discarded, never cached and never extracted; a previous install stays untouched;
* an unsupported platform is an error, never a fallback to an unlocked binary.

No runtime download where avoidable: a verified asset is kept in the cache directory, so the
cached cloud environment (setup path) downloads once and every later session installs from
the cache. ``--offline`` refuses to download at all.

Stdlib only: the cloud setup path runs this on the sandbox's system Python, before the
locked governance venv exists.

Usage:
    core_binary_lock.py version <tool>
    core_binary_lock.py install <tool> [--bin-dir D] [--root D] [--cache D] [--offline]
    core_binary_lock.py check <tool> [--bin-dir D]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_RECORD = Path("ops") / "config" / "core-binary-locks.source.json"
RECORD_SCHEMA = "l9.vendored-core-binary-locks/v1"
LOCK_SCHEMA = "l9.binary-lock/v1"
#: How each tool reports its version. Invocation only; the version itself is the lock's.
VERSION_ARGS = {"gh": ["--version"], "gitleaks": ["version"]}
DEFAULT_BIN = Path.home() / ".local" / "bin"
DEFAULT_ROOT = Path.home() / ".local" / "share" / "l9-core-binaries"
DEFAULT_CACHE = Path.home() / ".cache" / "l9-core-binaries"
DOWNLOAD_TIMEOUT = "600"
RECEIPT_SUFFIX = ".l9-core-lock.json"
RECEIPT_SCHEMA = "l9.core-binary-install/v1"


class LockError(RuntimeError):
    """A Core binary lock is missing, altered, unsupported here, or its asset fails."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_lock(tool: str, repo: Path = REPO_ROOT) -> dict:
    """The verified vendored Core lock for *tool*."""
    record_path = repo / SOURCE_RECORD
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LockError(f"{record_path}: unreadable source record ({exc})") from exc
    if not isinstance(record, dict) or record.get("schema") != RECORD_SCHEMA:
        raise LockError(f"{record_path}: not {RECORD_SCHEMA}")
    entry = (record.get("locks") or {}).get(tool)
    if not isinstance(entry, dict):
        raise LockError(f"{record_path}: no Core lock recorded for {tool!r}")
    vendored = repo / str(entry.get("vendored_at", ""))
    try:
        data = vendored.read_bytes()
    except OSError as exc:
        raise LockError(f"{vendored}: vendored lock unreadable ({exc})") from exc
    actual = hashlib.sha256(data).hexdigest()
    if actual != entry.get("sha256"):
        raise LockError(
            f"{vendored}: sha256 {actual} is not the recorded {entry.get('sha256')}; "
            "the vendored bytes, Core commit and digest move together"
        )
    lock = json.loads(data)
    if lock.get("schema") != LOCK_SCHEMA:
        raise LockError(f"{vendored}: not {LOCK_SCHEMA}")
    version = lock.get("version")
    if not isinstance(version, str) or vendored.name != f"{tool}-{version}.json":
        raise LockError(f"{vendored}: file name does not declare version {version!r}")
    return lock


def platform_key(system: str | None = None, machine: str | None = None) -> str:
    """Core's platform key for this host (``linux-x64`` / ``linux-arm64``)."""
    system = (system or platform.system()).lower()
    machine = (machine or platform.machine()).lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine)
    if arch is None:
        raise LockError(f"no Core lock architecture for {machine!r}")
    return f"{system}-{arch}"


def _asset(lock: dict, key: str) -> tuple[str, str, str]:
    entry = (lock.get("platforms") or {}).get(key)
    if not isinstance(entry, dict) or not entry.get("asset") or not entry.get("sha256"):
        raise LockError(f"Core lock {lock.get('version')} has no asset for {key}")
    release = str(lock.get("release", ""))
    if "/releases/tag/" not in release:
        raise LockError(f"Core lock release URL is not a GitHub release tag: {release!r}")
    url = release.replace("/releases/tag/", "/releases/download/") + "/" + entry["asset"]
    return entry["asset"], entry["sha256"], url


def _fetch(url: str, dest: Path) -> None:
    proc = subprocess.run(
        [
            "curl",
            "-fsSL",
            "--proto",
            "=https",
            "--tlsv1.2",
            "--retry",
            "3",
            "--max-time",
            DOWNLOAD_TIMEOUT,
            "-o",
            str(dest),
            url,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise LockError(f"download failed ({url}): {proc.stderr.strip()[-300:]}")


def _verified_asset(lock: dict, key: str, cache: Path, offline: bool) -> Path:
    """A cached asset whose sha256 equals the lock's; downloaded once when allowed."""
    name, sha, url = _asset(lock, key)
    cached = cache / name
    if cached.is_file():
        if _sha256(cached) == sha:
            return cached
        cached.unlink()  # a cached asset that no longer verifies is never used
    if offline:
        raise LockError(f"{name} is not in {cache} and --offline forbids a download")
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, prefix=f".{name}.", delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        _fetch(url, partial)
        actual = _sha256(partial)
        if actual != sha:
            raise LockError(
                f"{name}: sha256 {actual} is not Core's locked {sha} (refusing; nothing installed)"
            )
        partial.replace(cached)
    finally:
        partial.unlink(missing_ok=True)
    return cached


def _extract_binary(archive: Path, tool: str, dest: Path) -> None:
    with tarfile.open(archive) as tar:
        members = [
            m
            for m in tar.getmembers()
            if m.isfile()
            and PurePosixPath(m.name).name == tool
            and not PurePosixPath(m.name).is_absolute()
            and ".." not in PurePosixPath(m.name).parts
        ]
        if len(members) != 1:
            raise LockError(
                f"{archive.name}: expected exactly one {tool} binary, found {len(members)}"
            )
        source = tar.extractfile(members[0])
        if source is None:
            raise LockError(f"{archive.name}: {members[0].name} is unreadable")
        with source, dest.open("wb") as out:
            shutil.copyfileobj(source, out)
    dest.chmod(0o755)


def install(
    tool: str,
    *,
    bin_dir: Path = DEFAULT_BIN,
    root: Path = DEFAULT_ROOT,
    cache: Path = DEFAULT_CACHE,
    offline: bool = False,
    key: str | None = None,
    repo: Path = REPO_ROOT,
) -> Path:
    """Install *tool* at Core's locked version; return the installed binary."""
    lock = load_lock(tool, repo)
    key = key or platform_key()
    asset = _verified_asset(lock, key, cache, offline)
    target = root / tool / lock["version"]
    target.mkdir(parents=True, exist_ok=True)
    staged = target / f".{tool}.partial"
    receipt = target / f"{tool}{RECEIPT_SUFFIX}"
    receipt.unlink(missing_ok=True)  # a binary without its receipt never passes check
    if (target / tool).is_dir() or staged.is_dir():
        raise LockError(f"{target / tool} is a directory, not a binary; refusing to replace it")
    try:
        _extract_binary(asset, tool, staged)
        staged.replace(target / tool)
    finally:
        staged.unlink(missing_ok=True)
    _, asset_sha, _ = _asset(lock, key)
    receipt.write_text(
        json.dumps(
            {
                "schema": RECEIPT_SCHEMA,
                "tool": tool,
                "version": lock["version"],
                "platform": key,
                "asset_sha256": asset_sha,
                "binary_sha256": _sha256(target / tool),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    bin_dir.mkdir(parents=True, exist_ok=True)
    link = bin_dir / tool
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(target / tool)
    return target / tool


def reported_version(binary: Path, tool: str) -> str:
    try:
        proc = subprocess.run(
            [str(binary), *VERSION_ARGS[tool]],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return (proc.stdout + proc.stderr).strip()


def check(tool: str, *, bin_dir: Path = DEFAULT_BIN, repo: Path = REPO_ROOT) -> str:
    """One-line OK only for the *tool* in *bin_dir* that install() extracted from Core's asset.

    A binary that merely prints the locked version (image-provided, substituted, or found
    elsewhere on PATH) is refused: the bin-dir entry must resolve to a binary whose sha256
    equals its install receipt, and that receipt's asset digest must still be the lock's.
    """
    lock = load_lock(tool, repo)
    version = lock["version"]
    link = bin_dir / tool
    if not link.exists():
        raise LockError(f"{tool} ABSENT from {bin_dir} (Core lock {version})")
    binary = link.resolve()
    pattern = rf"(?<![0-9.])v?{re.escape(version)}(?![0-9.])"
    if not re.search(pattern, reported_version(binary, tool)):
        raise LockError(f"{binary} does not report Core's locked {tool} {version}")
    receipt_path = binary.parent / f"{tool}{RECEIPT_SUFFIX}"
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise LockError(
            f"{link} was not installed from Core's lock (no install receipt at {receipt_path})"
        ) from None
    platform_entry = (lock.get("platforms") or {}).get(str(receipt.get("platform")))
    if (
        receipt.get("schema") != RECEIPT_SCHEMA
        or receipt.get("tool") != tool
        or receipt.get("version") != version
        or not isinstance(platform_entry, dict)
        or receipt.get("asset_sha256") != platform_entry.get("sha256")
    ):
        raise LockError(f"{receipt_path} does not record Core's locked {tool} {version} asset")
    if _sha256(binary) != receipt.get("binary_sha256"):
        raise LockError(f"{binary} is not the binary extracted from Core's verified asset")
    return f"{tool} {version} (Core lock) at {link}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("version", "install", "check"):
        p = sub.add_parser(name)
        p.add_argument("tool", choices=sorted(VERSION_ARGS))
        if name != "version":
            p.add_argument("--bin-dir", type=Path, default=DEFAULT_BIN)
        if name == "install":
            p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
            cache = os.environ.get("L9_CORE_BINARY_CACHE") or DEFAULT_CACHE
            p.add_argument("--cache", type=Path, default=Path(cache))
            p.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "version":
            print(load_lock(args.tool)["version"])
            return 0
        if args.command == "install":
            installed = install(
                args.tool,
                bin_dir=args.bin_dir,
                root=args.root,
                cache=args.cache,
                offline=args.offline,
            )
            print(f"OK: installed {installed}")
        print("OK: " + check(args.tool, bin_dir=args.bin_dir))
        return 0
    except LockError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
