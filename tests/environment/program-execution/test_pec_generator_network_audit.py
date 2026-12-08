"""Auditor test for PEC-GENERATORS (#1673): every proxied request is judged, not the first.

The lane's rule: "Every generator run ... goes through a loopback proxy that forwards only
those hosts. A request to any other host is refused, and the run is refused by name"
(docs/campaigns/ci-core-analyze-01/lanes/PEC-GENERATORS.md). ``generator_network._Handler``
reads one request head, judges its host, then ``_relay``s the rest of the client connection
as raw bytes. With an ambient upstream proxy (forwarding "through the ambient upstream
proxy when one is set"), a keep-alive client's second plain-HTTP request on that connection
names any host it likes and reaches the upstream proxy unjudged: it is neither refused nor
recorded in ``refused``. urllib3's ``ProxyManager`` shares one pooled connection to the
proxy across every ``http://`` host, so this is how pip-style clients behave.

It lives outside ``environment/program-execution/`` so the PE MANIFEST.json digests stay
the builder's.
"""

from __future__ import annotations

import importlib.util
import socket
import socketserver
import sys
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MODULE = (
    REPO
    / "environment/program-execution/core/program-execution-controller-template"
    / "scripts/pec/generator_network.py"
)


def _load():
    spec = importlib.util.spec_from_file_location("pec_generator_network_audit", MODULE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_NET = _load()


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1673 @644e7a4f)
class _RecordingUpstream(socketserver.ThreadingTCPServer):
    """A keep-alive HTTP proxy stand-in: records every request line, answers each 200."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self) -> None:
        self.lines: list[str] = []
        super().__init__(("127.0.0.1", 0), _UpstreamHandler)


class _UpstreamHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        buffer = b""
        while True:
            while b"\r\n\r\n" not in buffer:
                chunk = self.request.recv(4096)
                if not chunk:
                    return
                buffer += chunk
            head, _, buffer = buffer.partition(b"\r\n\r\n")
            self.server.lines.append(head.split(b"\r\n", 1)[0].decode("latin-1"))
            self.request.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")


def _read_response(conn: socket.socket) -> bytes:
    data = b""
    while not data.endswith(b"ok"):
        chunk = conn.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


def test_audit_a_second_keep_alive_request_to_an_undeclared_host_is_judged() -> None:
    upstream = _RecordingUpstream()
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    try:
        ambient = {"HTTP_PROXY": f"http://127.0.0.1:{upstream.server_address[1]}"}
        with _NET.GeneratorNetwork(["allowed.test"], ambient) as guard:
            address = guard.environment()["HTTP_PROXY"].rpartition(":")[2]
            with socket.create_connection(("127.0.0.1", int(address)), timeout=10) as conn:
                conn.sendall(b"GET http://allowed.test/a HTTP/1.1\r\nHost: allowed.test\r\n\r\n")
                assert b"200 OK" in _read_response(conn)
                conn.sendall(
                    b"GET http://undeclared.test/b HTTP/1.1\r\nHost: undeclared.test\r\n\r\n"
                )
                conn.settimeout(5)
                try:
                    _read_response(conn)
                except OSError:
                    pass
            refused = guard.refused
        reached = [line for line in upstream.lines if "undeclared.test" in line]
        assert reached == [], f"an undeclared host reached the upstream proxy: {reached}"
        assert refused == ["undeclared.test"], refused
    finally:
        upstream.shutdown()
        upstream.server_close()


# AUDITOR-SECTION-END
