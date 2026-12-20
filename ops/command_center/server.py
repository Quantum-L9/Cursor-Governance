"""Localhost-only, GET-only dashboard server.

Serves the static page under ``web/`` and the last valid snapshot per window. It
reads snapshots only through ``snapshot.load_current`` (re-verified on every
request), so a corrupt or half-written file is never served; any non-GET method
is refused. It has no dependency on CI and CI has none on it.

Every request must name this server by a loopback Host (``127.0.0.1``,
``localhost`` or ``[::1]`` with the bound port). Binding 127.0.0.1 alone does not
stop DNS rebinding: a page on a foreign origin rebound to 127.0.0.1 is
same-origin with the server, but its requests still carry the foreign Host, so
they are refused with 421 before any route is served.

Hosted mode (ADR-0062 amendment, 2026-12-20): bound to a non-loopback address the
server refuses to start without a bearer token, and every request must then carry
it, either as ``Authorization: Bearer <token>`` (agents) or as the password of
HTTP Basic auth (browsers; any user name). The public names the TLS ingress uses
are added to the Host allow-list explicitly; nothing else widens it. Snapshots are
still only read, never collected: the collector container is the single writer.
"""

from __future__ import annotations

import base64
import binascii
import hmac
import json
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ops.command_center import export_brief
from ops.command_center import snapshot as store
from ops.command_center.window import ALL_KINDS as KINDS

WEB = Path(__file__).resolve().parent / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


JSON_TYPE = "application/json; charset=utf-8"
#: Paths the dashboard serves; the governance MCP mounts the same set (hosted mode).
ROUTES = frozenset({*STATIC, "/api/snapshot", "/api/windows"})


def route(path: str) -> tuple[int, bytes, str] | None:
    """The dashboard response for a GET path, or None when the path is not ours.

    Shared by this server and the governance MCP's HTTP handler, so both serve
    byte-identical pages and the same verified snapshot. Auth is the caller's.
    """
    url = urlparse(path)
    if url.path in STATIC:
        name, content_type = STATIC[url.path]
        return 200, (WEB / name).read_bytes(), content_type
    if url.path == "/api/snapshot":
        window = (parse_qs(url.query).get("window") or ["today"])[0]
        if window not in KINDS:
            return 400, json.dumps({"error": "unknown window"}).encode("utf-8"), JSON_TYPE
        status, payload = api_payload(window)
        return status, json.dumps(payload).encode("utf-8"), JSON_TYPE
    if url.path == "/api/windows":
        return 200, json.dumps(windows_payload()).encode("utf-8"), JSON_TYPE
    return None


def api_payload(window: str) -> tuple[int, dict[str, Any]]:
    loaded = export_brief.load(window)
    if loaded is None:
        return 404, {
            "state": "unavailable",
            "window": window,
            "reason": "no valid snapshot published for this window yet",
            "next_proof": f"make cc-refresh WINDOW={window}",
        }
    snap, fresh = loaded
    return 200, {"snapshot": snap, "freshness": fresh}


def windows_payload() -> dict[str, Any]:
    out = {}
    for kind in KINDS:
        snap = store.load_current(kind)
        out[kind] = (
            {"digest": snap["digest"], "generated_at": snap["generated_at"]} if snap else None
        )
    return out


LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "[::1]")


BIND_LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
REALM = 'Basic realm="L9 Command Center", charset="UTF-8"'


def allowed_hosts(port: int, public_hosts: frozenset[str] = frozenset()) -> frozenset[str]:
    """Host header values that name this server; a bare name only on port 80.

    ``public_hosts`` are the exact names the TLS ingress forwards (with or without
    a port, as configured); they are accepted verbatim, lowercased.
    """
    names = {f"{host}:{port}" for host in LOOPBACK_HOSTS}
    if port == 80:
        names.update(LOOPBACK_HOSTS)
    names.update(public_hosts)
    return frozenset(names)


def _supplied_token(header: str) -> str | None:
    scheme, _, value = header.strip().partition(" ")
    value = value.strip()
    if scheme.lower() == "bearer":
        return value
    if scheme.lower() == "basic":
        try:
            decoded = base64.b64decode(value, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return None
        return decoded.partition(":")[2]
    return None


def authorized(header: str, token: str) -> bool:
    """True when no token is configured (loopback only), or the header carries it."""
    if not token:
        return True
    supplied = _supplied_token(header or "")
    return supplied is not None and hmac.compare_digest(supplied.encode(), token.encode())


def load_token(path: str | None) -> str:
    """The bearer token from a file; never logged. An empty file is refused."""
    if not path:
        return ""
    token = Path(path).read_text(encoding="utf-8").strip()
    if not token:
        msg = f"auth token file is empty: {path}"
        raise ValueError(msg)
    return token


class CommandCenterServer(ThreadingHTTPServer):
    """The dashboard server with its auth token and public Host names."""

    auth_token: str = ""
    public_hosts: frozenset[str] = frozenset()


class Handler(BaseHTTPRequestHandler):
    server_version = "l9-command-center"

    def _cc(self) -> CommandCenterServer | None:
        return self.server if isinstance(self.server, CommandCenterServer) else None

    def _port(self) -> int:
        address = self.server.server_address
        return int(address[1]) if isinstance(address, tuple) else 0

    def _host_allowed(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        cc = self._cc()
        public = cc.public_hosts if cc else frozenset()
        return host in allowed_hosts(self._port(), public)

    def _authorized(self) -> bool:
        cc = self._cc()
        token = cc.auth_token if cc else ""
        if authorized(self.headers.get("Authorization", ""), token):
            return True
        body = json.dumps({"error": "authentication required"}).encode("utf-8")
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", REALM)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
        return False

    def _refuse_host(self) -> None:
        self._json(HTTPStatus.MISDIRECTED_REQUEST, {"error": "host not allowed: loopback only"})

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: Any) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        if not self._host_allowed():
            self._refuse_host()
            return
        if not self._authorized():
            return
        status, body, content_type = route(self.path) or (
            404,
            json.dumps({"error": "not found"}).encode("utf-8"),
            JSON_TYPE,
        )
        self._send(status, body, content_type)

    def _refuse(self) -> None:
        if not self._host_allowed():
            self._refuse_host()
            return
        if not self._authorized():
            return
        self._json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "read-only: GET only"})

    do_POST = do_PUT = do_PATCH = do_DELETE = _refuse  # noqa: N815

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("command-center %s\n" % (fmt % args))


def make_server(
    port: int,
    *,
    host: str = "127.0.0.1",
    token: str = "",
    public_hosts: tuple[str, ...] = (),
) -> CommandCenterServer:
    """Loopback by default. Any other bind requires a token (fail closed)."""
    if host not in BIND_LOOPBACK and not token:
        msg = f"refusing to bind {host}: a non-loopback bind requires an auth token"
        raise ValueError(msg)
    httpd = CommandCenterServer((host, port), Handler)
    httpd.auth_token = token
    httpd.public_hosts = frozenset(name.strip().lower() for name in public_hosts if name.strip())
    return httpd


def _env_public_hosts() -> tuple[str, ...]:
    raw = os.environ.get("L9_COMMAND_CENTER_PUBLIC_HOSTS", "")
    return tuple(part for part in raw.split(",") if part.strip())


def serve(
    port: int,
    *,
    host: str | None = None,
    token_file: str | None = None,
    public_hosts: tuple[str, ...] | None = None,
) -> int:
    host = host or os.environ.get("L9_COMMAND_CENTER_HOST") or "127.0.0.1"
    token = load_token(token_file or os.environ.get("L9_COMMAND_CENTER_TOKEN_FILE"))
    hosts = public_hosts if public_hosts is not None else _env_public_hosts()
    httpd = make_server(port, host=host, token=token, public_hosts=hosts)
    print(
        f"L9 command center on http://{host}:{httpd.server_address[1]}/ "
        f"(GET only; auth={'token' if token else 'none'})",
        file=sys.stderr,
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
