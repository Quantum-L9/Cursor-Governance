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


class _Stream:
    """A buffered reader over one socket: request and response heads and bodies."""

    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.buffer = b""

    def _fill(self) -> bool:
        chunk = self.sock.recv(65536)
        if not chunk:
            return False
        self.buffer += chunk
        return True

    def head(self) -> bytes | None:
        """The next message head through its blank line, or None at EOF or oversize."""
        while b"\r\n\r\n" not in self.buffer:
            if len(self.buffer) > _HEADER_LIMIT or not self._fill():
                return None
        head, _sep, self.buffer = self.buffer.partition(b"\r\n\r\n")
        return head + b"\r\n\r\n"

    def exact(self, count: int) -> bytes:
        while len(self.buffer) < count:
            if not self._fill():
                raise EOFError("connection closed inside a message body")
        data, self.buffer = self.buffer[:count], self.buffer[count:]
        return data

    def line(self) -> bytes:
        while b"\r\n" not in self.buffer:
            if len(self.buffer) > _HEADER_LIMIT or not self._fill():
                raise EOFError("connection closed inside a chunked body")
        line, _sep, self.buffer = self.buffer.partition(b"\r\n")
        return line + b"\r\n"

    def chunked(self) -> bytes:
        """A chunked body, raw: every chunk, the last-chunk and its trailers."""
        out = b""
        while True:
            size_line = self.line()
            out += size_line
            size = int(size_line.split(b";", 1)[0].strip() or b"0", 16)
            if size == 0:
                while True:
                    trailer = self.line()
                    out += trailer
                    if trailer == b"\r\n":
                        return out
            out += self.exact(size + 2)

    def to_close(self) -> bytes:
        while self._fill():
            pass
        data, self.buffer = self.buffer, b""
        return data


def _headers(head: bytes) -> dict[str, str]:
    """Lower-cased header names to their (last) values."""
    fields: dict[str, str] = {}
    for raw in head.split(b"\r\n")[1:]:
        name, sep, value = raw.decode("latin-1").partition(":")
        if sep:
            fields[name.strip().lower()] = value.strip()
    return fields


def _body(stream: _Stream, fields: Mapping[str, str]) -> bytes | None:
    """The framed body a head announces; None when only connection close ends it."""
    if "chunked" in fields.get("transfer-encoding", "").lower():
        return stream.chunked()
    if "content-length" in fields:
        return stream.exact(int(fields["content-length"]))
    return None


def _closes(fields: Mapping[str, str]) -> bool:
    tokens = (fields.get("connection", "") + "," + fields.get("proxy-connection", "")).lower()
    return "close" in {token.strip() for token in tokens.split(",")}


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
    """One client connection: every request on it is judged before it is forwarded.

    A keep-alive client (urllib3's ProxyManager, so pip) sends many plain-HTTP
    requests to many hosts over one proxy connection. Each request head is read
    and judged on its own host, its body forwarded by its framing, and the
    response relayed by its own framing, so no later request can ride an earlier
    request's admission to the upstream (auditor finding on #1673). A CONNECT
    tunnel is opaque after its one judged head, which names its only host.
    """

    def handle(self) -> None:
        guard: GeneratorNetwork = self.server.guard  # type: ignore[attr-defined]
        conn: socket.socket = self.request
        conn.settimeout(_RELAY_IDLE_S)
        client = _Stream(conn)
        upstreams: dict[tuple[str, int], tuple[socket.socket, _Stream]] = {}
        try:
            while True:
                head = client.head()
                if head is None:
                    return
                target = _target(head)
                if target is None:
                    conn.sendall(_BAD_GATEWAY)
                    return
                method, host, port, origin_line = target
                if host not in guard.allowed:
                    guard._refuse(host)
                    conn.sendall(_REFUSED)
                    return
                if method == "CONNECT":
                    self._tunnel(guard, conn, client, host, port, head)
                    return
                if not self._exchange(guard, conn, client, upstreams, target, head):
                    return
        except (OSError, EOFError, ValueError):
            with contextlib.suppress(OSError):
                conn.sendall(_BAD_GATEWAY)
        finally:
            for sock, _stream in upstreams.values():
                with contextlib.suppress(OSError):
                    sock.close()

    @staticmethod
    def _tunnel(
        guard: GeneratorNetwork,
        conn: socket.socket,
        client: _Stream,
        host: str,
        port: int,
        head: bytes,
    ) -> None:
        upstream = guard._connect("CONNECT", host, port)
        with upstream:
            if guard._upstream_for("CONNECT"):
                upstream.sendall(guard._with_proxy_auth("CONNECT", head))
            else:
                conn.sendall(_ESTABLISHED)
            if client.buffer:
                upstream.sendall(client.buffer)
                client.buffer = b""
            conn.settimeout(None)
            upstream.settimeout(None)
            with contextlib.suppress(OSError):
                _relay(conn, upstream)

    @staticmethod
    def _exchange(
        guard: GeneratorNetwork,
        conn: socket.socket,
        client: _Stream,
        upstreams: dict[tuple[str, int], tuple[socket.socket, _Stream]],
        target: tuple[str, str, int, str],
        head: bytes,
    ) -> bool:
        """Forward one judged request and relay its response; False ends the connection."""
        method, host, port, origin_line = target
        fields = _headers(head)
        body = _body(client, fields)
        if body is None:
            body = b""
        via = guard._upstream_for(method)
        key = ("upstream", 0) if via else (host, port)
        if key not in upstreams:
            sock = guard._connect(method, host, port)
            sock.settimeout(_RELAY_IDLE_S)
            upstreams[key] = (sock, _Stream(sock))
        sock, stream = upstreams[key]
        if via:
            outbound = guard._with_proxy_auth(method, head)
        else:
            outbound = origin_line.encode("latin-1") + b"\r\n" + head.split(b"\r\n", 1)[1]
        sock.sendall(outbound + body)
        while True:
            response = stream.head()
            if response is None:
                raise EOFError("upstream closed before answering")
            status_line = response.split(b"\r\n", 1)[0].split(b" ")
            status = int(status_line[1]) if len(status_line) > 1 and status_line[1].isdigit() else 0
            if 100 <= status < 200 and status != 101:
                conn.sendall(response)
                continue
            break
        answer = _headers(response)
        if method.upper() == "HEAD" or status in (204, 304):
            payload: bytes | None = b""
        else:
            payload = _body(stream, answer)
        if payload is None:
            # Framed only by close: relay to the end, then end this connection.
            conn.sendall(response + stream.to_close())
            return False
        conn.sendall(response + payload)
        return not (_closes(fields) or _closes(answer))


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

    def _connect(self, method: str, host: str, port: int) -> socket.socket:
        """A connection onward for a judged request: the upstream proxy, or the host."""
        upstream = self._upstream_for(method)
        if upstream:
            split = urlsplit(upstream if "://" in upstream else f"http://{upstream}")
            return socket.create_connection(
                (split.hostname or "", split.port or 80), timeout=_CONNECT_TIMEOUT_S
            )
        return socket.create_connection((host, port), timeout=_CONNECT_TIMEOUT_S)

    def _with_proxy_auth(self, method: str, head: bytes) -> bytes:
        """`head` with the upstream proxy's credentials, when its URL carries some."""
        upstream = self._upstream_for(method) or ""
        split = urlsplit(upstream if "://" in upstream else f"http://{upstream}")
        if split.username is None:
            return head
        token = base64.b64encode(
            f"{unquote(split.username)}:{unquote(split.password or '')}".encode()
        ).decode("ascii")
        line_end = head.index(b"\r\n") + 2
        return (
            head[:line_end]
            + f"Proxy-Authorization: Basic {token}\r\n".encode("ascii")
            + head[line_end:]
        )
