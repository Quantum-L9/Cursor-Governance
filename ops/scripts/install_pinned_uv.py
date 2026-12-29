#!/usr/bin/env python3
"""Install the pinned uv on a hosted container, before anything syncs with it.

The hosted image ships its own uv (0.11.32 on 2026-12-26). Repositories that declare
``required-version`` refuse to run under another version, so ``l9-state`` (``==0.13.8``) was
never provisioned there. ``ops/config/uv-pin.json`` names the version and the wheel digests; pip
refuses any other bytes (``--require-hashes``) and never builds (``--only-binary``).

Hosted containers only (``CLAUDE_CODE_REMOTE=true``): a workstation's uv belongs to its owner.
Fail open and never silent: when the pin cannot be installed the image's uv stays in place, the
reason is printed, and the exit code is 1 so the caller can report the degradation. Standard
library only, because it runs before the locked environment exists.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "ops" / "config" / "uv-pin.json"
BINARIES = ("uv", "uvx")
DOWNLOAD_TIMEOUT_S = 90
PROBE_TIMEOUT_S = 10

Run = Callable[..., subprocess.CompletedProcess]


class PinError(RuntimeError):
    """The pinned uv could not be installed; the message names why."""


def load_pin(path: Path = PIN) -> tuple[str, list[str]]:
    pin = json.loads(path.read_text(encoding="utf-8"))
    version, digests = str(pin["version"]), sorted(pin["wheel_sha256"].values())
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or not digests:
        raise PinError(f"{path.name} names no usable version and digests")
    if not all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in digests):
        raise PinError(f"{path.name} holds a malformed sha256")
    return version, digests


def installed_version(binary: Path, run: Run = subprocess.run) -> str | None:
    try:
        done = run(
            [str(binary), "--version"],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = re.match(r"uvx? (\d+\.\d+\.\d+)", done.stdout or "")
    return found.group(1) if done.returncode == 0 and found else None


def _wheel(version: str, digests: list[str], scratch: Path, run: Run) -> Path:
    requirements = scratch / "requirements.txt"
    requirements.write_text(
        f"uv=={version} " + " ".join(f"--hash=sha256:{digest}" for digest in digests) + "\n",
        encoding="utf-8",
    )
    out = scratch / "wheel"
    done = run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--quiet",
            "--disable-pip-version-check",
            "--no-input",
            "--no-deps",
            "--require-hashes",
            "--only-binary=:all:",
            "--dest",
            str(out),
            "--requirement",
            str(requirements),
        ],
        capture_output=True,
        text=True,
        timeout=DOWNLOAD_TIMEOUT_S,
        check=False,
    )
    if done.returncode != 0:
        reason = " ".join((done.stderr or "").split())[-300:]
        raise PinError(f"pip refused uv {version}: {reason or f'exit {done.returncode}'}")
    wheels = list(out.glob("uv-*.whl"))
    if len(wheels) != 1:
        raise PinError(f"expected one uv wheel, found {len(wheels)}")
    return wheels[0]


def _place(wheel: Path, target: Path, version: str, run: Run) -> None:
    """Replace each binary atomically, and only after the new ones ran and named their version.

    They are staged together under their own names, on the target's filesystem: ``uvx`` runs the
    ``uv`` beside it, so checking it next to the old ``uv`` would check the old one.
    """
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".uv-pin-", dir=target) as stage:
        with zipfile.ZipFile(wheel) as archive:
            for name in BINARIES:
                try:
                    source = archive.open(f"uv-{version}.data/scripts/{name}")
                except KeyError as exc:
                    raise PinError(f"{wheel.name} holds no {name}") from exc
                with source, (Path(stage) / name).open("wb") as sink:
                    shutil.copyfileobj(source, sink)
                (Path(stage) / name).chmod(0o755)
        for name in BINARIES:
            if installed_version(Path(stage) / name, run) != version:
                raise PinError(f"the {name} in {wheel.name} does not run as {version}")
        for name in BINARIES:
            (Path(stage) / name).replace(target / name)


@contextlib.contextmanager
def _single_flight(home: Path) -> Iterator[None]:
    """The installer and the dependency worker both call this at SessionStart; one installs."""
    state = home / ".l9" / "claude"
    state.mkdir(parents=True, exist_ok=True)
    with (state / "uv-pin.lock").open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def ensure(
    env: Mapping[str, str], home: Path, *, check: bool = False, run: Run = subprocess.run
) -> str:
    """Bring ``~/.local/bin/uv`` to the pin; return what was found or done."""
    if env.get("CLAUDE_CODE_REMOTE") != "true":
        return "not a hosted container; uv is left to its owner"
    version, digests = load_pin()
    target = home / ".local" / "bin"

    def current() -> bool:
        return all(installed_version(target / name, run) == version for name in BINARIES)

    if current():
        return f"uv {version} already installed"
    found = installed_version(target / "uv", run) or "absent"
    if check:
        raise PinError(f"uv is {found}, the pin is {version}")
    with _single_flight(home):
        if current():
            return f"uv {version} already installed"
        with tempfile.TemporaryDirectory(prefix="l9-uv-pin-") as scratch:
            _place(_wheel(version, digests, Path(scratch), run), target, version, run)
    return f"installed uv {version} (was {found})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report drift; install nothing")
    args = parser.parse_args(argv)
    try:
        print(f"UV PIN: {ensure(os.environ, Path.home(), check=args.check)}", file=sys.stderr)
    except (PinError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f"UV PIN: not installed ({exc}); the uv on PATH is unchanged", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# Qualification run; removed before this merges (see #2410).
