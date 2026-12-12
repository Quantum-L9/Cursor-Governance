#!/usr/bin/env python3
"""Move the memory pin in pyproject.toml and uv.lock to one release (MEM-FOLLOW-DEPLOYED).

The ``refresh`` of the ``memory`` binding in ``.l9/bindings.yaml``. Core's binding
engine (l9-ci-core ``tools/l9_bindings/apply.py`` ``refresh``) runs it in this checkout
as ``python3 ops/scripts/memory_pin_refresh.py --package {package} --version {version}
--lock {lock}``, re-reads the lock and blocks unless it pins ``version``, then rewrites
the declared fields of ``ops/config/memory-binding.json``.

``pyproject.toml`` pins the package exactly (``==X.Y.Z``, also with extras), so
``uv lock --upgrade-package`` alone cannot move it: the requirement would still say the
old version. This rewrites every exact pin of ``--package`` in ``[project]
dependencies`` to ``--version`` and only then runs the lock. Nothing else changes.

Fails closed: a version that is not MAJOR.MINOR.PATCH, a package with no exact pin to
move, or a lock that fails is a non-zero exit with the reason, never a partial success.
Standard library only, since the engine runs it before any environment exists.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
PACKAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class RefreshError(RuntimeError):
    """The pin could not be moved; the message says why."""


def pin_pattern(package: str) -> re.Pattern[str]:
    """``"<package>[extras]==X.Y.Z"`` inside a quoted dependency string."""
    return re.compile(
        r'(?P<head>"' + re.escape(package) + r"(?:\[[A-Za-z0-9_,.\- ]+\])?==)"
        r'(?P<version>\d+\.\d+\.\d+)(?P<tail>")'
    )


def rewrite_pyproject(text: str, package: str, version: str) -> tuple[str, int]:
    """Return the rewritten text and how many exact pins it carried."""
    pattern = pin_pattern(package)
    count = len(pattern.findall(text))
    if count == 0:
        raise RefreshError(f"pyproject.toml has no exact pin of {package} to move")
    return pattern.sub(lambda m: f"{m['head']}{version}{m['tail']}", text), count


def refresh(
    workspace: Path,
    package: str,
    version: str,
    lock: str,
    *,
    run: object = subprocess.run,
) -> int:
    if not VERSION_RE.fullmatch(version):
        raise RefreshError(f"version {version!r} is not MAJOR.MINOR.PATCH")
    if not PACKAGE_RE.fullmatch(package):
        raise RefreshError(f"package {package!r} is not a distribution name")
    lock_path = workspace / lock
    if lock_path.name != "uv.lock" or lock_path.parent.resolve() != workspace.resolve():
        raise RefreshError(f"lock {lock!r} is not this checkout's uv.lock")
    pyproject = workspace / "pyproject.toml"
    original = pyproject.read_text(encoding="utf-8")
    text, count = rewrite_pyproject(original, package, version)
    pyproject.write_text(text, encoding="utf-8")
    result = run(  # type: ignore[operator]
        ["uv", "lock", "--upgrade-package", f"{package}=={version}"],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        # Never leave pyproject.toml moved while the lock is not: put it back.
        pyproject.write_text(original, encoding="utf-8")
        detail = (result.stderr or result.stdout or "").strip()[:800]
        raise RefreshError(f"uv lock failed ({result.returncode}): {detail}")
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--package", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--lock", default="uv.lock")
    parser.add_argument("--workspace", default=".")
    args = parser.parse_args(argv)
    try:
        count = refresh(Path(args.workspace), args.package, args.version, args.lock)
    except (RefreshError, OSError) as exc:
        print(f"memory_pin_refresh: {exc}", file=sys.stderr)
        return 1
    print(f"memory_pin_refresh: {args.package} -> {args.version} ({count} pins, {args.lock})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
