"""The network a declared generator may use: its named hosts, nothing else.

Lane PEC-GENERATORS (campaign ci-core-analyze-01). A generator such as a lock
script may need a package index; most need nothing. A `generators` entry names
the hosts it needs in `network`. Every generator run -- the worker's
`pec run-generator` and the verify re-run -- happens behind a loopback proxy bound
through the proxy environment variables. The proxy forwards a declared host
(through the ambient upstream proxy when one is set, otherwise directly) and
answers anything else with 403, recording the host. A run that asked for an
undeclared host is refused by name.

Scope, stated rather than implied: this governs the tools that honour the proxy
environment (pip, uv, npm, git over http(s), curl, urllib). A program that opens
sockets itself bypasses it. Kernel-level egress isolation is the worker
container's (`pec_container.py`), not this module's.
"""

from __future__ import annotations

import base64
import contextlib
import select
import socket
import socketserver
import threading
from collections.abc import Iterable, Mapping
from urllib.parse import unquote, urlsplit

#: Every spelling of the proxy variables the common tools read.
PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)
NO_PROXY_VARIABLES = ("NO_PROXY", "no_proxy")

_HEADER_LIMIT = 64 * 1024
_CONNECT_TIMEOUT_S = 15
_RELAY_IDLE_S = 120
_REFUSED = b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
_BAD_GATEWAY = b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
_ESTABLISHED = b"HTTP/1.1 200 Connection established\r\n\r\n"


def _read_head(conn: socket.socket) -> bytes | None:
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(4096)
        if not chunk:
            return None
        data += chunk
        if len(data) > _HEADER_LIMIT:
            return None
    return data


def _target(head: bytes) -> tuple[str, str, int, str] | None:
    """(method, host, port, origin-form request line) of a proxy request, or None."""
    line = head.split(b"\r\n", 1)[0].decode("latin-1")
    parts = line.split(" ")
    if len(parts) != 3:
        return None
    method, uri, version = parts
    if method.upper() == "CONNECT":
        host, _sep, port = uri.rpartition(":")
        if not host or not port.isdigit():
            return None
        return method.upper(), host.strip("[]").lower(), int(port), line
    split = urlsplit(uri)
    if not split.hostname:
        return None
    path = split.path or "/"
    if split.query:
        path += "?" + split.query
    default = 443 if split.scheme == "https" else 80
    return method, split.hostname.lower(), split.port or default, f"{method} {path} {version}"


def _relay(left: socket.socket, right: socket.socket) -> None:
    sockets = [left, right]
    while True:
        readable, _w, _x = select.select(sockets, [], [], _RELAY_IDLE_S)
        if not readable:
            return
        for source in readable:
            try:
                chunk = source.recv(65536)
            except OSError:
                return
            if not chunk:
                return
            (right if source is left else left).sendall(chunk)


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, guard: GeneratorNetwork) -> None:
        self.guard = guard
        super().__init__(("127.0.0.1", 0), _Handler)


class _Handler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        guard: GeneratorNetwork = self.server.guard  # type: ignore[attr-defined]
        conn: socket.socket = self.request
        conn.settimeout(_CONNECT_TIMEOUT_S)
        try:
            head = _read_head(conn)
        except OSError:
            return
        target = _target(head) if head else None
        if target is None:
            with contextlib.suppress(OSError):
                conn.sendall(_BAD_GATEWAY)
            return
        method, host, port, origin_line = target
        if host not in guard.allowed:
            guard._refuse(host)
            with contextlib.suppress(OSError):
                conn.sendall(_REFUSED)
            return
        try:
            upstream = guard._open(method, host, port, head, origin_line)
        except OSError:
            with contextlib.suppress(OSError):
                conn.sendall(_BAD_GATEWAY)
            return
        with upstream:
            conn.settimeout(None)
            upstream.settimeout(None)
            if method == "CONNECT" and not guard._upstream_for(method):
                conn.sendall(_ESTABLISHED)
            with contextlib.suppress(OSError):
                _relay(conn, upstream)


class GeneratorNetwork:
    """A loopback proxy that forwards `allowed` hosts and records every other one.

    Use as a context manager; `environment()` gives the variables to bind into the
    generator's environment, and `refused` lists the undeclared hosts it asked for.
    """

    def __init__(self, allowed: Iterable[str], ambient: Mapping[str, str]) -> None:
        self.allowed = frozenset(host.lower() for host in allowed)
        self._ambient = dict(ambient)
        self._refused: list[str] = []
        self._lock = threading.Lock()
        self._server: _Server | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> GeneratorNetwork:
        self._server = _Server(self)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    @property
    def refused(self) -> list[str]:
        with self._lock:
            return sorted(set(self._refused))

    def environment(self) -> dict[str, str]:
        if self._server is None:
            raise RuntimeError("GeneratorNetwork is not started")
        address = f"http://127.0.0.1:{self._server.server_address[1]}"
        return {
            **dict.fromkeys(PROXY_VARIABLES, address),
            **dict.fromkeys(NO_PROXY_VARIABLES, ""),
        }

    def _refuse(self, host: str) -> None:
        with self._lock:
            self._refused.append(host)

    def _upstream_for(self, method: str) -> str | None:
        names = (
            ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")
            if method == "CONNECT"
            else ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")
        )
        for name in names:
            value = self._ambient.get(name)
            if value:
                return value
        return None

    def _open(
        self, method: str, host: str, port: int, head: bytes, origin_line: str
    ) -> socket.socket:
        """A connection carrying the request onward: via the upstream proxy, or direct."""
        upstream = self._upstream_for(method)
        if upstream:
            split = urlsplit(upstream if "://" in upstream else f"http://{upstream}")
            sock = socket.create_connection(
                (split.hostname or "", split.port or 80), timeout=_CONNECT_TIMEOUT_S
            )
            if split.username is not None:
                token = base64.b64encode(
                    f"{unquote(split.username)}:{unquote(split.password or '')}".encode()
                ).decode("ascii")
                line_end = head.index(b"\r\n") + 2
                head = (
                    head[:line_end]
                    + f"Proxy-Authorization: Basic {token}\r\n".encode("ascii")
                    + head[line_end:]
                )
            sock.sendall(head)
            return sock
        sock = socket.create_connection((host, port), timeout=_CONNECT_TIMEOUT_S)
        if method != "CONNECT":
            rest = head.split(b"\r\n", 1)[1]
            sock.sendall(origin_line.encode("latin-1") + b"\r\n" + rest)
        return sock
