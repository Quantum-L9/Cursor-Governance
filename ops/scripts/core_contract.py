"""Read Core's organization runtime contract instead of carrying its values.

`Quantum-L9/l9-ci-core` `.l9/org-runtime-contract.yaml` is the one place the
organization's required check name is written (`entrypoint.required_check.name`).
Cursor-Governance code that needs that name reads it here, so renaming the check
is a Core-only change plus a re-vendor of the bytes below; no functional file in
this repository carries the literal
(tests/ops/scripts/test_core_contract.py enforces that).

The contract is vendored, not fetched at run time, so tests and the publish gate
stay offline and deterministic. `ops/config/core-org-runtime-contract.source.json`
records the Core commit, path and sha256 of the vendored bytes; a digest
mismatch is a hard error, never a fallback. `--remote` compares the vendored
bytes with Core `main` so a stale copy is visible.

Usage:
    python3 ops/scripts/core_contract.py required-check-name
    python3 ops/scripts/core_contract.py verify [--remote]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_RECORD = REPO_ROOT / "ops" / "config" / "core-org-runtime-contract.source.json"
SCHEMA = "l9.vendored-core-contract/v1"


class CoreContractError(RuntimeError):
    """The vendored Core contract is missing, altered or lacks a required key."""


def _record(root: Path = REPO_ROOT) -> dict[str, str]:
    path = root / SOURCE_RECORD.relative_to(REPO_ROOT)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CoreContractError(f"{path}: unreadable source record ({exc})") from exc
    if not isinstance(record, dict) or record.get("schema") != SCHEMA:
        raise CoreContractError(f"{path}: not {SCHEMA}")
    for key in ("repository", "path", "commit", "sha256", "vendored_at"):
        if not isinstance(record.get(key), str) or not record[key]:
            raise CoreContractError(f"{path}: missing {key}")
    return record


def _vendored_bytes(root: Path = REPO_ROOT) -> bytes:
    record = _record(root)
    path = root / record["vendored_at"]
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CoreContractError(f"{path}: vendored contract unreadable ({exc})") from exc
    digest = hashlib.sha256(data).hexdigest()
    if digest != record["sha256"]:
        raise CoreContractError(
            f"{path}: sha256 {digest} does not match the source record "
            f"({record['sha256']}); the vendored bytes, commit and digest move together"
        )
    return data


def load(root: Path = REPO_ROOT) -> dict[str, Any]:
    """Return the verified vendored Core contract."""
    try:
        data = yaml.safe_load(_vendored_bytes(root))
    except yaml.YAMLError as exc:
        raise CoreContractError(f"vendored Core contract is not valid YAML ({exc})") from exc
    if not isinstance(data, dict):
        raise CoreContractError("vendored Core contract is not a mapping")
    return data


def required_check_name(root: Path = REPO_ROOT) -> str:
    """The organization's required Core check name (`entrypoint.required_check.name`)."""
    entry = load(root).get("entrypoint")
    check = entry.get("required_check") if isinstance(entry, dict) else None
    name = check.get("name") if isinstance(check, dict) else None
    if not isinstance(name, str) or not name.strip():
        raise CoreContractError("Core contract has no entrypoint.required_check.name")
    return name


def _remote_bytes(record: dict[str, str]) -> bytes:
    """Core main's copy of the contract, read over git (no API token needed)."""
    url = f"https://github.com/{record['repository']}"
    proc = subprocess.run(
        ["git", "archive", "--remote", url, "main", record["path"]],
        capture_output=True,
        check=False,
    )
    if proc.returncode == 0:
        import io
        import tarfile

        with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
            member = tar.extractfile(record["path"])
            if member is not None:
                return member.read()
    raw = f"https://raw.githubusercontent.com/{record['repository']}/main/{record['path']}"
    curl = subprocess.run(["curl", "-fsSL", raw], capture_output=True, check=False)
    if curl.returncode != 0:
        raise CoreContractError(f"cannot read {record['repository']}@main:{record['path']}")
    return curl.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("required-check-name", help="print the required Core check name")
    verify = sub.add_parser("verify", help="verify the vendored contract digest")
    verify.add_argument(
        "--remote", action="store_true", help="also compare with Core main (network)"
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "required-check-name":
            print(required_check_name())
            return 0
        name = required_check_name()
        record = _record()
        print(f"OK: vendored Core contract @{record['commit'][:12]}: required check {name!r}")
        if args.remote:
            remote = _remote_bytes(record)
            if hashlib.sha256(remote).hexdigest() != record["sha256"]:
                print(
                    "STALE: Core main's .l9/org-runtime-contract.yaml differs from the "
                    "vendored copy; re-vendor it and update the source record",
                    file=sys.stderr,
                )
                return 1
            print("OK: vendored copy equals Core main")
        return 0
    except CoreContractError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
