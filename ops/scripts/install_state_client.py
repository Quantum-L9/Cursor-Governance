#!/usr/bin/env python3
"""Install the released l9-state client wheel into the governance venv after ``uv sync``.

The CTO State backend (``ops/autonomy/cto_state_backend.py``) reaches State through
``l9_state.client.StateClient``. Every public dependency of that client is locked in
``uv.lock`` and installed by ``uv sync --locked --no-build``. The client itself is a
private GitHub Release asset of Quantum-L9/l9-state (Core's release engine publishes to
no registry), so it cannot be locked from an index. This step installs exactly the asset
``ops/config/state-binding.json`` ``state.release`` pins:

1. Skip when the installed ``l9-state`` already carries the pinned version and was
   installed from the pinned archive digest.
2. Otherwise download the named asset of the named tag with ``gh api`` (the session's
   GitHub transport; ``GITHUB_TOKEN`` is bound in-process where the surface holds one,
   as the ``state-client-install`` proof does with ``GH_TOKEN``).
3. Refuse any bytes whose sha256 is not the binding's ``wheel_sha256``.
4. Install with ``--no-deps``: nothing is resolved from the network, and nothing is
   built (a wheel only).

It runs inside SessionStart (``ensure_uv_environment.sh``), so it is fail-open and never
silent: every subprocess is bounded, nothing reads a terminal, and a failure prints its
reason and leaves the backend reporting ``State unavailable`` (it fails closed there).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BINDING = ROOT / "ops" / "config" / "state-binding.json"
GH_TIMEOUT_S = 120
INSTALL_TIMEOUT_S = 300

Run = Callable[..., subprocess.CompletedProcess]


class InstallError(RuntimeError):
    """The pinned client could not be installed; the message names why."""


def _release(binding: Mapping[str, object]) -> dict[str, str] | None:
    state = binding.get("state")
    if not isinstance(state, dict) or not isinstance(state.get("release"), dict):
        return None
    release = state["release"]
    return {
        "repository": str(state["repository"]),
        "package": str(state["package"]),
        "version": str(state["expected_package_version"]),
        "tag": str(release["tag"]),
        "asset": str(release["asset"]),
        "sha256": str(state["wheel_sha256"]),
    }


def _installed_digest(interpreter: str, package: str, run: Run) -> tuple[str, str] | None:
    """``(version, archive sha256)`` of the installed distribution, or None."""
    probe = (
        "import json,sys\n"
        "from importlib import metadata\n"
        "try:\n"
        "    d = metadata.distribution(sys.argv[1])\n"
        "except metadata.PackageNotFoundError:\n"
        "    print('{}'); raise SystemExit(0)\n"
        "print(json.dumps({'version': d.version, 'direct_url': d.read_text('direct_url.json')}))\n"
    )
    done = run(
        [interpreter, "-I", "-c", probe, package],
        capture_output=True,
        text=True,
        timeout=GH_TIMEOUT_S,
        check=False,
    )
    if done.returncode != 0:
        return None
    found = json.loads(done.stdout or "{}")
    if not found:
        return None
    origin = json.loads(found.get("direct_url") or "{}")
    hashes = (origin.get("archive_info") or {}).get("hashes") or {}
    return str(found["version"]), str(hashes.get("sha256") or "")


def _gh_env(bind: Callable[[str], str | None] | None) -> dict[str, str]:
    env = dict(os.environ)
    if bind is not None:
        token = bind("GITHUB_TOKEN")
        if token:
            env["GH_TOKEN"] = token
    return env


def _download(pin: Mapping[str, str], target: Path, run: Run, env: Mapping[str, str]) -> None:
    repo, tag, asset = pin["repository"], pin["tag"], pin["asset"]
    listed = run(
        [
            "gh",
            "api",
            f"repos/{repo}/releases/tags/{tag}",
            "--jq",
            f'.assets[] | select(.name == "{asset}") | .id',
        ],
        capture_output=True,
        text=True,
        timeout=GH_TIMEOUT_S,
        check=False,
        env=env,
    )
    asset_id = (listed.stdout or "").strip()
    if listed.returncode != 0 or not asset_id.isdigit():
        # A refused lookup is not a missing asset: a hosted session without the repository
        # attached is answered "not enabled for this session", and the remedy differs.
        said = " ".join(f"{listed.stderr or ''} {listed.stdout or ''}".split())[:200]
        why = f": {said}" if listed.returncode != 0 and said else ""
        raise InstallError(f"release {repo}@{tag} has no readable asset {asset}{why}")
    with target.open("wb") as out:
        fetched = run(
            [
                "gh",
                "api",
                "-H",
                "Accept: application/octet-stream",
                f"repos/{repo}/releases/assets/{asset_id}",
            ],
            stdout=out,
            stderr=subprocess.PIPE,
            timeout=GH_TIMEOUT_S,
            check=False,
            env=env,
        )
    if fetched.returncode != 0:
        raise InstallError(f"download of {asset} from {repo}@{tag} failed")


def install(
    interpreter: str,
    *,
    binding: Mapping[str, object] | None = None,
    run: Run = subprocess.run,
    bind: Callable[[str], str | None] | None = None,
) -> str:
    """Install the pinned client into ``interpreter``; return what was done."""
    data = binding if binding is not None else json.loads(BINDING.read_text(encoding="utf-8"))
    pin = _release(data)
    if pin is None:
        return "no State release is bound; nothing to install"
    present = _installed_digest(interpreter, pin["package"], run)
    if present == (pin["version"], pin["sha256"]):
        return f"{pin['package']} {pin['version']} already installed from the pinned wheel"
    with tempfile.TemporaryDirectory(prefix="l9-state-client-") as scratch:
        wheel = Path(scratch) / pin["asset"]
        _download(pin, wheel, run, _gh_env(bind))
        actual = hashlib.sha256(wheel.read_bytes()).hexdigest()
        if actual != pin["sha256"]:
            raise InstallError(f"{pin['asset']} sha256 {actual} is not the pinned {pin['sha256']}")
        # pip records archive_info.hashes.sha256 for a hashed local URL, which step 1
        # reads back on the next run; --no-deps keeps every dependency on the lock.
        done = run(
            [
                interpreter,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--disable-pip-version-check",
                "--no-input",
                "--no-deps",
                "--force-reinstall",
                "--only-binary",
                ":all:",
                f"{pin['package']} @ {wheel.as_uri()}#sha256={pin['sha256']}",
            ],
            capture_output=True,
            text=True,
            timeout=INSTALL_TIMEOUT_S,
            check=False,
        )
        if done.returncode != 0:
            raise InstallError(f"pip refused {pin['asset']}: {(done.stderr or '').strip()[-300:]}")
    return f"installed {pin['package']} {pin['version']} from {pin['repository']}@{pin['tag']}"


def _binder() -> Callable[[str], str | None] | None:
    secrets_dir = str(ROOT / "ops" / "secrets")
    if secrets_dir not in sys.path:
        sys.path.insert(0, secrets_dir)
    try:
        import capability_bind  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - an absent binder leaves the ambient gh transport
        return None
    return capability_bind.bind


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--interpreter", required=True)
    args = parser.parse_args(argv)
    try:
        print(f"STATE CLIENT: {install(args.interpreter, bind=_binder())}", file=sys.stderr)
    except (InstallError, OSError, subprocess.TimeoutExpired) as exc:
        print(
            f"STATE CLIENT: not installed ({exc}); the State backend stays unavailable",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
