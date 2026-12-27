"""One process of ``test_capability_bind.py``'s keyring tests: bind a name against a fake Infisical.

Run as its own process, because sharing a login between processes is what those tests prove.
The fake lives in ``<dir>/server.json`` and answers at the transport (``exchange``), so
everything above it is the real code. No request can leave the machine.

Usage: infisical_login_process.py <dir> <keyring|refused|unsupported> <name>...
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import urllib.error
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "secrets"))

import capability_bind  # noqa: E402
import infisical_http  # noqa: E402
import infisical_token_cache  # noqa: E402

SERVER = Path(sys.argv[1]) / "server.json"


@contextlib.contextmanager
def exchange(req: Any, **_kwargs: Any) -> Iterator[Any]:
    server = json.loads(SERVER.read_text(encoding="utf-8"))

    def refuse(status: int, body: dict[str, Any]) -> urllib.error.HTTPError:
        raw = io.BytesIO(json.dumps(body).encode())
        return urllib.error.HTTPError(req.full_url, status, "refused", None, raw)  # type: ignore[arg-type]

    if req.full_url.endswith("/universal-auth/login"):
        server["logins"] += 1
        SERVER.write_text(json.dumps(server), encoding="utf-8")
        if server["locked"]:
            raise refuse(401, {"message": "This identity auth method is temporarily locked"})
        token = f"CANARY_ACCESS_TOKEN_{server['logins']}"
        server["valid"].append(token)
        SERVER.write_text(json.dumps(server), encoding="utf-8")
        body = {"accessToken": token, "expiresIn": server["expires_in"], "tokenType": "Bearer"}
    else:
        token = req.get_header("Authorization").removeprefix("Bearer ")
        if token not in server["valid"]:
            raise refuse(server["reject_status"], server["reject_body"])
        name = req.full_url.split("?")[0].rsplit("/", 1)[1]
        body = {"secret": {"secretKey": name, "secretValue": "CANARY_SECRET_VALUE"}}
    yield SimpleNamespace(status=200, read=lambda: json.dumps(body).encode())


if __name__ == "__main__":
    infisical_http.exchange = exchange
    if sys.argv[2] == "unsupported":
        infisical_token_cache._SYSCALLS.clear()
    elif sys.argv[2] == "refused":
        for machine in infisical_token_cache._SYSCALLS:
            infisical_token_cache._SYSCALLS[machine] = (9998, 9999)  # ENOSYS
    capability_bind.remember_vault_names(frozenset())
    raise SystemExit(capability_bind.main(["--check", *sys.argv[3:]]))
