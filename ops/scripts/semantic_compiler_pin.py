#!/usr/bin/env python3
"""Install ``l9-semantic-compiler`` at the exact revision this repository consumes.

The consumer pin is not written here. Compiler release authority records the compiler
coordinates in every committed projection bundle (``generated/governance/*/bundle.lock.json``
``producer.revision`` / ``producer.version``), and the trusted replay workflow
(``.github/workflows/l9-projection-bundle-trusted-replay.yml``) installs the compiler from
exactly that revision. This module reads the same field, so a re-pin is a bundle regeneration
and nothing else (issue #931: sessions met an absent compiler and installed one by hand).

Fail closed:

* the bundle locks must name exactly one compiler revision; none, or several, is an error.
  That covers the per-domain locks and the binding lock inside each domain binding bundle
  (``generated/governance/domain_bindings/<binding>/``) as well as the profile bundles;
* the source checkout must hold that commit. The installed tree is ``git archive`` of the
  pin, never the checkout's working tree or HEAD;
* the install receipt is written last, so an interrupted install never passes ``check``;
* ``check`` passes only when ``l9-semantic-compiler`` in the bin dir resolves into the
  install for the pin and that install's receipt names the pin.

The compiler repository (``Quantum-L9/l9-semantic-compiler-engine``) is private, so the
source is a session-attached checkout; nothing here fetches it.

Usage:
    semantic_compiler_pin.py pin
    semantic_compiler_pin.py install --source <checkout> [--root DIR] [--bin-dir DIR]
    semantic_compiler_pin.py check [--root DIR] [--bin-dir DIR]
"""

from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLE_GLOB = "generated/governance/*/bundle.lock.json"
#: Domain binding bundles nest one bundle per required domain under a ``binding.lock.json``
#: (tools/authority/produce_projection_bundle.py ``--binding``); each records a producer too.
BINDING_BUNDLE_GLOBS = (
    "generated/governance/domain_bindings/*/binding.lock.json",
    "generated/governance/domain_bindings/*/*/bundle.lock.json",
)
BUNDLES_ROOT = "generated/governance"
PRODUCER_REPOSITORY = "Quantum-L9/l9-semantic-compiler-engine"
COMMAND = "l9-semantic-compiler"
RECEIPT = "l9-compiler-pin.json"
RECEIPT_SCHEMA = "l9.semantic-compiler-install/v1"
DEFAULT_ROOT = Path.home() / ".local" / "share" / "l9-semantic-compiler"
DEFAULT_BIN = Path.home() / ".local" / "bin"
_SHA = re.compile(r"^[0-9a-f]{40}$")


class PinError(RuntimeError):
    """The consumer pin cannot be resolved, installed or verified."""


def consumer_pin(repo: Path = REPO_ROOT) -> dict[str, str]:
    """The single compiler revision and version every committed bundle lock records."""
    seen: dict[tuple[str, str], list[str]] = {}
    locks = [p for glob in (BUNDLE_GLOB, *BINDING_BUNDLE_GLOBS) for p in repo.glob(glob)]
    for lock in sorted(locks):
        try:
            producer = json.loads(lock.read_text(encoding="utf-8")).get("producer") or {}
        except (OSError, ValueError, AttributeError) as exc:
            raise PinError(f"{lock}: unreadable bundle lock ({exc})") from exc
        revision, version = producer.get("revision"), producer.get("version")
        if producer.get("repository") != PRODUCER_REPOSITORY:
            raise PinError(f"{lock}: producer.repository is not {PRODUCER_REPOSITORY}")
        if not isinstance(revision, str) or not _SHA.match(revision):
            raise PinError(f"{lock}: producer.revision is not a 40-hex SHA")
        if not isinstance(version, str) or not version:
            raise PinError(f"{lock}: producer.version missing")
        seen.setdefault((revision, version), []).append(
            lock.parent.relative_to(repo / BUNDLES_ROOT).as_posix()
        )
    if not seen:
        globs = ", ".join((BUNDLE_GLOB, *BINDING_BUNDLE_GLOBS))
        raise PinError(f"no bundle lock under {repo} ({globs})")
    if len(seen) > 1:
        detail = "; ".join(f"{r[:12]} {v}: {', '.join(b)}" for (r, v), b in sorted(seen.items()))
        raise PinError(f"bundle locks disagree on the compiler pin ({detail})")
    (revision, version), _ = seen.popitem()
    return {"repository": PRODUCER_REPOSITORY, "revision": revision, "version": version}


def _git(source: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", "-C", str(source), *args], capture_output=True, check=False)


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise PinError(f"{' '.join(cmd[:3])} failed: {proc.stderr.strip()[-400:]}")


def install(
    source: Path, *, root: Path = DEFAULT_ROOT, bin_dir: Path = DEFAULT_BIN, repo: Path = REPO_ROOT
) -> Path:
    """Install the pinned revision from *source* into ``root/<revision>``; link the command."""
    pin = consumer_pin(repo)
    revision = pin["revision"]
    if _git(source, "cat-file", "-e", f"{revision}^{{commit}}").returncode != 0:
        raise PinError(
            f"{source} does not hold the consumer pin {revision} "
            f"({PRODUCER_REPOSITORY}); fetch it there, never install another revision"
        )
    uv = shutil.which("uv")
    if uv is None:
        raise PinError("uv is not on PATH; the compiler environment cannot be built")
    archive = _git(source, "archive", "--format=tar", revision)
    if archive.returncode != 0:
        raise PinError(f"git archive {revision} failed: {archive.stderr.decode().strip()}")
    target = root / revision
    if target.exists():
        shutil.rmtree(target)
    tree, venv = target / "src", target / "venv"
    tree.mkdir(parents=True)
    try:
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            tar.extractall(tree, filter="data")
        _run([uv, "venv", "--quiet", "--python", sys.executable, str(venv)])
        _run([uv, "pip", "install", "--quiet", "--python", str(venv / "bin" / "python"), str(tree)])
        if not (venv / "bin" / COMMAND).is_file():
            raise PinError(f"revision {revision} installs no {COMMAND} entry point")
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    (target / RECEIPT).write_text(
        json.dumps({"schema": RECEIPT_SCHEMA, **pin}, indent=2) + "\n", encoding="utf-8"
    )
    bin_dir.mkdir(parents=True, exist_ok=True)
    link = bin_dir / COMMAND
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(venv / "bin" / COMMAND)
    return target


def check(*, root: Path = DEFAULT_ROOT, bin_dir: Path = DEFAULT_BIN, repo: Path = REPO_ROOT) -> str:
    """Return a one-line OK; raise when the installed compiler is absent or off-pin."""
    pin = consumer_pin(repo)
    link = bin_dir / COMMAND
    if not link.exists():
        raise PinError(f"{COMMAND} ABSENT (consumer pin {pin['revision'][:12]} {pin['version']})")
    expected = (root / pin["revision"]).resolve()
    resolved = link.resolve()
    if expected not in resolved.parents:
        raise PinError(f"{link} resolves to {resolved}, not the install for pin {pin['revision']}")
    try:
        receipt = json.loads((expected / RECEIPT).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PinError(f"{expected / RECEIPT}: unreadable install receipt ({exc})") from exc
    if receipt.get("schema") != RECEIPT_SCHEMA or receipt.get("revision") != pin["revision"]:
        raise PinError(f"{expected / RECEIPT} does not record pin {pin['revision']}")
    return f"{COMMAND} {pin['version']} @ {pin['revision'][:12]} (consumer pin)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pin", help="print the consumer pin as JSON")
    for name in ("install", "check"):
        p = sub.add_parser(name)
        p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
        p.add_argument("--bin-dir", type=Path, default=DEFAULT_BIN)
        p.add_argument("--repo", type=Path, default=REPO_ROOT, help=argparse.SUPPRESS)
        if name == "install":
            p.add_argument("--source", type=Path, required=True, help="checkout holding the pin")
    args = parser.parse_args(argv)
    try:
        if args.command == "pin":
            print(json.dumps(consumer_pin()))
            return 0
        if args.command == "install":
            target = install(args.source, root=args.root, bin_dir=args.bin_dir, repo=args.repo)
            print(f"OK: installed {COMMAND} at {target}")
        print("OK: " + check(root=args.root, bin_dir=args.bin_dir, repo=args.repo))
        return 0
    except PinError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
