#!/usr/bin/env python3
"""Governed, idempotent initialization of the host's PE inference route (PEC-DELEG).

    python3 environment/program-execution/container/route_init.py [--check] [--replace]

``pec_container.py`` mounts ``inference_route.host_path`` (``~/.l9/pe/inference-route.json``)
into the container. Until now nothing wrote it: an agent hand-wrote it, or the
run was BLOCKED (INFERENCE_ROUTE_FILE_MISSING). This is the one writer.

* The content is the committed canonical document ``inference-route.json``
  beside this file, serialized one fixed way, so two runs write identical
  bytes and a third finds nothing to do.
* It is validated by the route's own reader
  (``peer_execution/inference_route.py``) before it is written.
* The credential is a NAME (``DEEPSEEK_API_KEY``). Its binding is checked with
  ``ops/secrets/capability_bind.py``'s ``bind_status`` (presence and source
  only); the value never enters this process's output, the file or a log. An
  unbound credential refuses the write (ROUTE_CREDENTIAL_UNBOUND): a route
  whose key cannot bind is a run that silently uses the wrong backend.
* A route file that differs from the canonical document is never overwritten
  silently (ROUTE_FILE_DIVERGED); ``--replace`` rewrites it to the canonical
  bytes and says so.

Exit 0 written/unchanged, 3 refused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parent
GOV_ROOT = HERE.parents[2]
CANONICAL = HERE / "inference-route.json"
DEFAULT_TARGET = Path("~/.l9/pe/inference-route.json")
PROVIDER = "claude-code-direct"
CAPABILITY_BIND = GOV_ROOT / "ops" / "secrets" / "capability_bind.py"
EXIT_REFUSED = 3

StatusReader = Callable[[str], Mapping[str, Any]]


class RouteInitError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def canonical_bytes(source: Path = CANONICAL) -> bytes:
    """The canonical route, serialized one fixed way."""
    try:
        document = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RouteInitError("ROUTE_CANONICAL_UNREADABLE", f"{source}: {exc}") from exc
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _route_reader() -> Any:
    # Appended, never prepended: the subsystem root must not shadow a shared
    # top-level name for the rest of this process (test_pe_scripts_package_binding).
    root = str(PE_ROOT)
    added = root not in sys.path
    if added:
        sys.path.append(root)
    try:
        from peer_execution import inference_route  # noqa: PLC0415

        return inference_route
    finally:
        if added and root in sys.path:
            sys.path.remove(root)


def validate(content: bytes, provider: str = PROVIDER) -> Any:
    """The route the reader would load from ``content``; refused when invalid."""
    reader = _route_reader()
    with tempfile.TemporaryDirectory() as raw:
        probe = Path(raw) / "route.json"
        probe.write_bytes(content)
        try:
            route = reader.load_route(provider, {reader.ROUTE_VARIABLE: str(probe)})
        except reader.InferenceRouteError as exc:
            raise RouteInitError("ROUTE_CANONICAL_INVALID", str(exc)) from exc
    if route is None or not route.credential_name:
        raise RouteInitError(
            "ROUTE_CANONICAL_INVALID",
            f"the canonical route declares no {provider} entry with a credential",
        )
    return route


def _default_status() -> StatusReader:
    # capability_bind imports its siblings by bare name; appended, never prepended.
    secrets_dir = str(CAPABILITY_BIND.parent)
    if secrets_dir not in sys.path:
        sys.path.append(secrets_dir)
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("route_init_capability_bind", CAPABILITY_BIND)
    if spec is None or spec.loader is None:
        raise RouteInitError("ROUTE_CREDENTIAL_UNCHECKED", f"cannot load {CAPABILITY_BIND}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.bind_status


def ensure(
    target: Path | None = None,
    *,
    check_only: bool = False,
    replace: bool = False,
    status: StatusReader | None = None,
    source: Path = CANONICAL,
) -> dict[str, Any]:
    """Make ``target`` the canonical route; return what happened. Never a secret value."""
    path = (target or DEFAULT_TARGET).expanduser()
    content = canonical_bytes(source)
    route = validate(content)
    reader = status or _default_status()
    bound = dict(reader(route.credential_name))
    report: dict[str, Any] = {
        "path": str(path),
        "sha256": hashlib.sha256(content).hexdigest(),
        "provider": route.provider_id,
        "credential": route.credential_name,
        "credential_bound": bool(bound.get("bound")),
        "credential_source": str(bound.get("source") or ""),
    }
    if not bound.get("bound"):
        raise RouteInitError(
            "ROUTE_CREDENTIAL_UNBOUND",
            f"{route.credential_name} does not bind (source={report['credential_source']}); "
            "bind it in Infisical for this host's machine identity (capability_bind.py --check)",
        )
    existing = path.read_bytes() if path.is_file() else None
    if existing == content:
        return {**report, "status": "unchanged"}
    if existing is not None and not replace:
        raise RouteInitError(
            "ROUTE_FILE_DIVERGED",
            f"{path} differs from the canonical route; rerun with --replace to rewrite it",
        )
    if check_only:
        return {**report, "status": "would_write" if existing is None else "would_replace"}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_bytes(content)
    os.replace(temporary, path)
    return {**report, "status": "written" if existing is None else "replaced"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", type=Path, default=None)
    parser.add_argument("--check", action="store_true", help="report only; write nothing")
    parser.add_argument("--replace", action="store_true", help="rewrite a diverged route file")
    args = parser.parse_args(argv)
    try:
        report = ensure(args.target, check_only=args.check, replace=args.replace)
    except RouteInitError as exc:
        print(json.dumps({"status": "refused", "code": exc.code, "detail": str(exc)}))
        return EXIT_REFUSED
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
