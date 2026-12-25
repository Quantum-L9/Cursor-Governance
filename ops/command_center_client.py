#!/usr/bin/env python3
"""Read the hosted L9 Command Center: ``status``, ``read`` and ``export``.

Command Center is its own service (Quantum-L9/l9-command-center). This is the one
client Cursor-Governance keeps: the ``command_center_status`` and
``command_center_read`` MCP tools and the ``make cc-*`` readers all call it, so every
agent sees the snapshot, and the digest, that the page shows. It only sends GET
requests to one fixed host. It never collects, stores or caches.

The access token comes from ``L9_COMMAND_CENTER_TOKEN_FILE`` (the hosted container) or
is bound in-process from Infisical (every other surface). It is sent in one header and
never printed. When the service cannot be read, the answer says so: unavailable
evidence is unknown, not healthy.

Usage:
  python -m ops.command_center_client status [--window now]
  python -m ops.command_center_client read --view actions [--metric ID] [--repository o/r]
  python -m ops.command_center_client export [--window today] [--format md]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

_OPS = Path(__file__).resolve().parent
for _path in (_OPS / "lib", _OPS / "secrets"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from safe_https import exchange  # noqa: E402

HOST = "command-center.quantumaipartners.com"
TOKEN_NAME = "L9_COMMAND_CENTER_TOKEN"  # noqa: S105 - a name, not a value
TOKEN_FILE_ENV = "L9_COMMAND_CENTER_TOKEN_FILE"  # noqa: S105 - a name, not a value
TIMEOUT_SECONDS = 15.0
EXPORT_WINDOWS = ("1h", "today", "7d", "30d")


class RequestRefused(ValueError):
    """The service refused the arguments; its message says which one."""


class Unavailable(RuntimeError):
    """The service could not be read. The message carries no credential."""


def _token() -> str:
    path = (os.environ.get(TOKEN_FILE_ENV) or "").strip()
    if path:
        try:
            value = Path(path).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise Unavailable(f"the token file named by {TOKEN_FILE_ENV} is unreadable") from exc
    else:
        from capability_bind import bind  # noqa: PLC0415 - no vault login until it is needed

        value = (bind(TOKEN_NAME) or "").strip()
    if not value or not value.isascii() or any(c.isspace() for c in value):
        raise Unavailable(f"{TOKEN_NAME} is not bound on this surface")
    return value


def _error_text(exc: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(exc.read())
    except (OSError, ValueError):
        return "request refused"
    return str(body.get("error") or "request refused")[:300] if isinstance(body, dict) else ""


def fetch(path: str, arguments: dict[str, Any]) -> bytes:
    """One GET. A 404 body is returned: it is the service's own "no snapshot" answer."""
    query = urlencode(
        {k: str(v).lower() if isinstance(v, bool) else v for k, v in arguments.items()}
    )
    request = urllib.request.Request(  # noqa: S310 - https and host are fixed; exchange re-checks
        f"https://{HOST}{path}{'?' + query if query else ''}",
        headers={"Authorization": f"Bearer {_token()}", "Accept": "*/*"},
    )
    try:
        with exchange(
            request,
            timeout=TIMEOUT_SECONDS,
            allowed_https_hosts=frozenset({HOST}),
            label="Command Center URL",
        ) as response:
            if response.status != 200:
                raise Unavailable(f"Command Center answered HTTP {response.status}")
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            raise RequestRefused(_error_text(exc)) from None
        if exc.code == 404:
            return exc.read()
        if exc.code in (401, 403):
            raise Unavailable(f"Command Center refused {TOKEN_NAME}") from None
        raise Unavailable(f"Command Center answered HTTP {exc.code}") from None
    except (urllib.error.URLError, OSError):
        raise Unavailable("Command Center is unreachable") from None


def _document(path: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        document = json.loads(fetch(path, arguments))
    except ValueError as exc:
        if isinstance(exc, RequestRefused):
            raise
        raise Unavailable("Command Center returned a malformed document") from None
    if not isinstance(document, dict):
        raise Unavailable("Command Center returned a malformed document")
    return document


def _or_unavailable(path: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        return _document(path, arguments)
    except Unavailable as exc:
        return {
            "available": False,
            "window": arguments.get("window"),
            "reason": f"{exc}; operational evidence is unknown, not healthy",
        }


def status(arguments: dict[str, Any]) -> dict[str, Any]:
    """Identity, digest, freshness and coverage of the current snapshot."""
    return _or_unavailable("/api/v1/status", arguments)


def read(arguments: dict[str, Any]) -> dict[str, Any]:
    """One view of the current snapshot, optionally one metric or repository."""
    return _or_unavailable("/api/v1/read", arguments)


def export(window: str, fmt: str) -> str:
    """The brief hand-off for ``window``. Raises ``Unavailable`` when there is none."""
    text = fetch("/api/v1/export", {"window": window, "format": fmt}).decode("utf-8")
    try:
        document = json.loads(text)
    except ValueError:
        return text
    if isinstance(document, dict) and document.get("state") == "unavailable":
        raise Unavailable(str(document.get("reason") or "no snapshot for this window"))
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ops.command_center_client")
    commands = parser.add_subparsers(dest="command", required=True)
    # The service names its own views and windows and refuses any other with the list, so a
    # copy here can only fall behind it: this client once refused actions, work and health.
    status_parser = commands.add_parser("status")
    status_parser.add_argument("--window")
    read_parser = commands.add_parser("read")
    read_parser.add_argument("--view", required=True)
    read_parser.add_argument("--window")
    read_parser.add_argument("--metric")
    read_parser.add_argument("--repository")
    export_parser = commands.add_parser("export")
    export_parser.add_argument("--window", choices=EXPORT_WINDOWS, default="today")
    export_parser.add_argument("--format", choices=("json", "md"), default="md")
    options = parser.parse_args(argv)
    try:
        if options.command == "export":
            sys.stdout.write(export(options.window, options.format).rstrip("\n") + "\n")
            return 0
        arguments = {k: v for k, v in vars(options).items() if k != "command" and v}
        result = status(arguments) if options.command == "status" else read(arguments)
    except (RequestRefused, Unavailable) as exc:
        sys.stderr.write(f"command center: {exc}\n")
        return 1
    sys.stdout.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result.get("available") else 1


if __name__ == "__main__":
    raise SystemExit(main())
