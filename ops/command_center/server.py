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
"""

from __future__ import annotations

import json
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


def allowed_hosts(port: int) -> frozenset[str]:
    """Host header values that name this server; a bare name only on port 80."""
    names = {f"{host}:{port}" for host in LOOPBACK_HOSTS}
    if port == 80:
        names.update(LOOPBACK_HOSTS)
    return frozenset(names)


class Handler(BaseHTTPRequestHandler):
    server_version = "l9-command-center"

    def _host_allowed(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        return host in allowed_hosts(self.server.server_address[1])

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
        url = urlparse(self.path)
        if url.path in STATIC:
            name, content_type = STATIC[url.path]
            self._send(200, (WEB / name).read_bytes(), content_type)
            return
        if url.path == "/api/snapshot":
            window = (parse_qs(url.query).get("window") or ["today"])[0]
            if window not in KINDS:
                self._json(400, {"error": "unknown window"})
                return
            status, payload = api_payload(window)
            self._json(status, payload)
            return
        if url.path == "/api/windows":
            self._json(200, windows_payload())
            return
        self._json(404, {"error": "not found"})

    def _refuse(self) -> None:
        if not self._host_allowed():
            self._refuse_host()
            return
        self._json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "read-only: GET only"})

    do_POST = do_PUT = do_PATCH = do_DELETE = _refuse  # noqa: N815

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("command-center %s\n" % (fmt % args))


def make_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port: int) -> int:
    httpd = make_server(port)
    print(
        f"L9 command center on http://127.0.0.1:{httpd.server_address[1]}/ (GET only)",
        file=sys.stderr,
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
